# -*- coding: utf-8 -*-
#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import io
import re

# Pixi manifests use TOML 1.1 multi-line inline tables, which the
# stdlib tomllib (TOML 1.0) cannot parse, so prefer tomli when present.
try:
    import tomli as tomllib
except ModuleNotFoundError:
    import tomllib

import saneyaml
from packageurl import PackageURL

from packagedcode import models

"""
Collect package data from Pixi manifests and lockfiles.

Pixi (https://pixi.sh) is a package manager built on the conda ecosystem.
A project declares its workspace in a ``pixi.toml`` manifest: the
``[workspace]`` (or legacy ``[project]``) table carries the name, version,
description, authors, license and homepage, conda dependencies are
declared in ``[dependencies]`` tables and PyPI dependencies in
``[pypi-dependencies]`` tables. Both kinds of tables can also appear
under ``[feature.<name>]``, ``[environments.<name>]`` and
``[target.<platform>]`` sections, and a ``[package]`` section declares
build, host and run dependencies for a package built with Pixi.

The ``pixi.lock`` lockfile (format versions 6 and 7) records every
resolved package in its top-level ``packages`` list: conda packages by
their download URL with build, channel, subdir and checksums, and PyPI
packages by name and version. Its ``environments`` section maps each
environment and platform to the packages installed in it.

Conda dependencies use ``pkg:conda`` purls with ``build``, ``channel``
and ``subdir`` qualifiers, as defined by the Package URL specification,
and PyPI dependencies use ``pkg:pypi`` purls.

See https://pixi.sh/latest/reference/pixi_manifest/ and
https://pixi.sh/latest/reference/pixi_lock/
"""

# Tables that declare dependencies, mapped to the package type of the
# dependencies they contain.
DEPENDENCY_TABLES = {
    'dependencies': 'conda',
    'pypi-dependencies': 'pypi',
    'dev': 'conda',
}

# Keys of an inline dependency table such as
# ``numpy = {version = ">=1.26", channel = "conda-forge"}``.
DEPENDENCY_SPEC_KEYS = frozenset([
    'version', 'channel', 'build', 'path', 'git', 'url', 'extras',
    'index', 'rev', 'branch', 'tag', 'subdirectory', 'editable',
])


class BasePixiHandler(models.DatafileHandler):
    default_package_type = 'pixi'
    default_primary_language = 'Python'
    documentation_url = 'https://pixi.sh/latest/reference/pixi_manifest/'


class PixiTomlHandler(BasePixiHandler):
    datasource_id = 'pixi_toml'
    path_patterns = ('*/pixi.toml',)
    description = 'Pixi pixi.toml manifest'

    @classmethod
    def parse(cls, location, package_only=False):
        with io.open(location, 'rb') as loc:
            try:
                data = tomllib.load(loc)
            except tomllib.TOMLDecodeError:
                return
        if not isinstance(data, dict) or not data:
            return

        workspace = data.get('workspace') or data.get('project') or {}
        package = data.get('package') or {}
        if not isinstance(workspace, dict):
            workspace = {}
        if not isinstance(package, dict):
            package = {}

        dependencies = []
        dependencies.extend(collect_dependencies(data, scope_prefix=''))
        for section in ('feature', 'environments'):
            groups = data.get(section) or {}
            if not isinstance(groups, dict):
                continue
            for group_name, group in groups.items():
                if isinstance(group, dict):
                    dependencies.extend(collect_dependencies(
                        group,
                        scope_prefix=f'{section[:-1] if section == "environments" else section}:{group_name}',
                        is_optional=True,
                    ))
        dependencies.extend(package_dependencies(package))

        extra_data = {}
        for key in ('channels', 'platforms'):
            if workspace.get(key):
                extra_data[key] = workspace[key]

        version = workspace.get('version') or package.get('version')
        package_data = dict(
            datasource_id=cls.datasource_id,
            type=cls.default_package_type,
            name=workspace.get('name') or package.get('name'),
            version=version if isinstance(version, str) else None,
            description=workspace.get('description'),
            homepage_url=workspace.get('homepage') or package.get('homepage'),
            extracted_license_statement=license_statement(
                workspace.get('license') or package.get('license')
            ),
            parties=parse_authors(
                workspace.get('authors') or package.get('authors')
            ),
            primary_language=cls.default_primary_language,
            dependencies=dependencies,
            extra_data=extra_data,
            is_private=True,
        )
        yield models.PackageData.from_data(package_data, package_only)


class PixiLockHandler(BasePixiHandler):
    datasource_id = 'pixi_lock'
    path_patterns = ('*/pixi.lock',)
    description = 'Pixi pixi.lock lockfile'
    documentation_url = 'https://pixi.sh/latest/reference/pixi_lock/'

    @classmethod
    def parse(cls, location, package_only=False):
        with io.open(location, encoding='utf-8') as loc:
            data = saneyaml.load(loc.read())
        if not isinstance(data, dict) or not data:
            return

        membership = environment_membership(data.get('environments') or {})
        dependencies = []
        for entry in data.get('packages') or []:
            if not isinstance(entry, dict):
                continue
            dependency = locked_dependency(entry, membership)
            if dependency:
                dependencies.append(dependency)

        extra_data = {}
        if data.get('version') is not None:
            extra_data['lockfile_version'] = data['version']
        environments = data.get('environments') or {}
        if isinstance(environments, dict) and environments:
            extra_data['environments'] = sorted(environments)

        package_data = dict(
            datasource_id=cls.datasource_id,
            type=cls.default_package_type,
            primary_language=cls.default_primary_language,
            dependencies=dependencies,
            extra_data=extra_data,
            is_private=True,
        )
        yield models.PackageData.from_data(package_data, package_only)


def license_statement(license_value):
    """
    Return a license statement string from a manifest ``license`` value,
    which is either a string or a table such as ``{text = "MIT"}``.
    """
    if isinstance(license_value, str):
        return license_value
    if isinstance(license_value, dict):
        return license_value.get('text')
    return None


def parse_authors(authors):
    """
    Return a list of Party for manifest ``authors`` entries such as
    ``"Jane Doe <jane@example.com>"`` or ``{name = ..., email = ...}``.
    """
    parties = []
    for author in authors or []:
        if isinstance(author, dict):
            name = author.get('name')
            email = author.get('email')
        elif isinstance(author, str):
            match = re.match(r'^\s*(?P<name>.*?)\s*<(?P<email>[^>]+)>\s*$', author)
            if match:
                name = match.group('name') or None
                email = match.group('email')
            else:
                name, email = author, None
        else:
            continue
        if name or email:
            parties.append(models.Party(
                type='person', role='author', name=name, email=email,
            ))
    return parties


def collect_dependencies(table, scope_prefix, is_optional=False):
    """
    Return the DependentPackage list declared in one manifest ``table``
    (the top level, a feature or an environment), including its
    ``target.<platform>`` dependency tables.
    """
    dependencies = []
    for table_name, package_type in DEPENDENCY_TABLES.items():
        declared = table.get(table_name)
        if isinstance(declared, dict):
            scope = f'{scope_prefix}:{table_name}' if scope_prefix else table_name
            dependencies.extend(declared_dependencies(
                declared, package_type, scope, is_optional=is_optional,
            ))
    targets = table.get('target') or {}
    if isinstance(targets, dict):
        for platform, target in targets.items():
            if not isinstance(target, dict):
                continue
            prefix = f'{scope_prefix}:target:{platform}' if scope_prefix else f'target:{platform}'
            for table_name, package_type in DEPENDENCY_TABLES.items():
                declared = target.get(table_name)
                if isinstance(declared, dict):
                    dependencies.extend(declared_dependencies(
                        declared, package_type, f'{prefix}:{table_name}',
                        is_optional=True,
                    ))
    return dependencies


def package_dependencies(package):
    """
    Return the DependentPackage list from the ``[package]`` build, host
    and run dependency tables, including conditional subtables such as
    ``[package.build-dependencies."if(linux)"]``.
    """
    dependencies = []
    for table_name in ('build-dependencies', 'host-dependencies', 'run-dependencies'):
        declared = package.get(table_name)
        if not isinstance(declared, dict):
            continue
        is_runtime = table_name == 'run-dependencies'
        dependencies.extend(declared_dependencies(
            declared, 'conda', f'package:{table_name}',
            is_optional=not is_runtime, is_runtime=is_runtime,
        ))
    return dependencies


def declared_dependencies(declared, package_type, scope, is_optional=False, is_runtime=True):
    """
    Return DependentPackage objects for one dependency table mapping
    names to a version requirement string or an inline spec table.
    A nested table that is not a dependency spec is a conditional group
    of dependencies, as in ``[package.build-dependencies."if(linux)"]``.
    """
    dependencies = []
    for name, spec in declared.items():
        if isinstance(spec, dict) and not DEPENDENCY_SPEC_KEYS.intersection(spec):
            dependencies.extend(declared_dependencies(
                spec, package_type, f'{scope}:{name}',
                is_optional=is_optional, is_runtime=is_runtime,
            ))
            continue
        dependency = declared_dependency(
            name, spec, package_type, scope, is_optional, is_runtime,
        )
        if dependency:
            dependencies.append(dependency)
    return dependencies


def declared_dependency(name, spec, package_type, scope, is_optional, is_runtime):
    """
    Return a DependentPackage for one declared dependency. ``spec`` is
    either a version requirement string such as ``">=3.11,<3.12"`` or an
    inline table such as ``{version = ">=1.26", channel = "conda-forge"}``
    or ``{git = "https://github.com/example/project"}``.
    """
    if isinstance(spec, str):
        requirement = spec
        spec = {}
    elif isinstance(spec, dict):
        requirement = spec.get('version')
        if requirement is not None and not isinstance(requirement, str):
            requirement = str(requirement)
    else:
        return None

    version, is_pinned = pinned_version(requirement)
    qualifiers = {}
    if package_type == 'conda':
        if spec.get('channel'):
            qualifiers['channel'] = spec['channel']
        if spec.get('build'):
            qualifiers['build'] = spec['build']

    extra_data = {}
    for key in ('path', 'git', 'url', 'index', 'rev', 'branch', 'tag',
                'subdirectory', 'editable', 'extras'):
        if spec.get(key) is not None:
            extra_data[key] = spec[key]

    return models.DependentPackage(
        purl=PackageURL(
            type=package_type,
            name=name,
            version=version,
            qualifiers=qualifiers or None,
        ).to_string(),
        extracted_requirement=requirement,
        scope=scope,
        is_runtime=is_runtime,
        is_optional=is_optional,
        is_pinned=is_pinned,
        is_direct=True,
        extra_data=extra_data or None,
    )


def pinned_version(requirement):
    """
    Return a ``(version, is_pinned)`` tuple for a version ``requirement``.
    Only an exact ``==1.2.3`` requirement (without wildcards) pins a
    version that can be used in a purl.
    """
    if not requirement or not isinstance(requirement, str):
        return None, False
    requirement = requirement.strip()
    if requirement.startswith('=='):
        version = requirement[2:].strip()
        if version and '*' not in version and ',' not in version:
            return version, True
    return None, False


def environment_membership(environments):
    """
    Return a mapping of locked package URL to the set of environment
    names it is installed in, from the lockfile ``environments`` section.
    """
    membership = {}
    if not isinstance(environments, dict):
        return membership
    for env_name, environment in environments.items():
        if not isinstance(environment, dict):
            continue
        packages = environment.get('packages') or {}
        # Packages are mapped by platform; older lockfiles used a list.
        if isinstance(packages, dict):
            entries = [entry for entries in packages.values() for entry in entries or []]
        else:
            entries = packages
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            for url in (entry.get('conda'), entry.get('pypi')):
                if url:
                    membership.setdefault(url, set()).add(env_name)
    return membership


def locked_dependency(entry, membership):
    """
    Return a DependentPackage for one entry of the lockfile ``packages``
    list: a conda package identified by its download URL, or a PyPI
    package identified by name and version.
    """
    if entry.get('conda'):
        return locked_conda_dependency(entry, membership)
    if entry.get('pypi') or entry.get('name'):
        return locked_pypi_dependency(entry, membership)
    return None


def parse_conda_url(url):
    """
    Return a mapping with the name, version, build, subdir and channel
    of a conda package download ``url`` such as
    ``https://conda.anaconda.org/conda-forge/linux-64/numpy-1.26.4-py311h_0.conda``,
    or None if the URL does not look like a conda package URL.
    """
    if not url or not isinstance(url, str):
        return None
    path = url.split('?')[0].rstrip('/')
    segments = [segment for segment in path.split('/') if segment]
    if len(segments) < 3:
        return None
    filename, subdir = segments[-1], segments[-2]
    for suffix in ('.conda', '.tar.bz2'):
        if filename.endswith(suffix):
            filename = filename[:-len(suffix)]
            break
    else:
        return None
    parts = filename.rsplit('-', 2)
    if len(parts) != 3 or not all(parts):
        return None
    name, version, build = parts
    return dict(
        name=name,
        version=version,
        build=build,
        subdir=subdir,
        channel=segments[-3],
        channel_url='/'.join(path.split('/')[:-2]),
    )


def locked_conda_dependency(entry, membership):
    url = entry['conda']
    parsed = parse_conda_url(url)
    if not parsed:
        return None

    resolved_package = dict(
        type='conda',
        name=parsed['name'],
        version=parsed['version'],
        download_url=url,
    )
    for key in ('sha256', 'md5', 'size'):
        if entry.get(key) is not None:
            resolved_package[key] = entry[key]
    if entry.get('license'):
        resolved_package['extracted_license_statement'] = entry['license']

    extra_data = {'channel_url': parsed['channel_url']}
    if entry.get('depends'):
        extra_data['depends'] = entry['depends']
    if entry.get('license_family'):
        extra_data['license_family'] = entry['license_family']
    environments = membership.get(url)
    if environments:
        extra_data['environments'] = sorted(environments)

    return models.DependentPackage(
        purl=PackageURL(
            type='conda',
            name=parsed['name'],
            version=parsed['version'],
            qualifiers=dict(
                build=parsed['build'],
                channel=parsed['channel'],
                subdir=parsed['subdir'],
            ),
        ).to_string(),
        extracted_requirement=parsed['version'],
        scope='dependencies',
        is_runtime=True,
        is_optional=False,
        is_pinned=True,
        is_direct=False,
        resolved_package=resolved_package,
        extra_data=extra_data,
    )


def locked_pypi_dependency(entry, membership):
    name = entry.get('name')
    version = entry.get('version')
    if not name:
        return None
    if version is not None and not isinstance(version, str):
        version = str(version)
    url = entry.get('pypi')

    resolved_package = dict(type='pypi', name=name, version=version)
    if url and url.startswith('http'):
        resolved_package['download_url'] = url
    for key in ('sha256', 'md5', 'size'):
        if entry.get(key) is not None:
            resolved_package[key] = entry[key]

    extra_data = {}
    if url and not url.startswith('http'):
        extra_data['source_url'] = url
    if entry.get('requires_dist'):
        extra_data['requires_dist'] = entry['requires_dist']
    if entry.get('requires_python'):
        extra_data['requires_python'] = entry['requires_python']
    environments = membership.get(url) if url else None
    if environments:
        extra_data['environments'] = sorted(environments)

    return models.DependentPackage(
        purl=PackageURL(type='pypi', name=name, version=version).to_string(),
        extracted_requirement=version,
        scope='dependencies',
        is_runtime=True,
        is_optional=False,
        is_pinned=bool(version),
        is_direct=False,
        resolved_package=resolved_package,
        extra_data=extra_data or None,
    )
