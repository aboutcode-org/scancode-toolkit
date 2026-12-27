# -*- coding: utf-8 -*-
#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import base64
import io
import json
import re

from packageurl import PackageURL

from packagedcode import models

"""
Collect package data from Deno manifests and lockfiles.

A Deno project declares its dependencies in the ``imports`` map of a
``deno.json`` (or ``deno.jsonc``) configuration file, using ``npm:`` and
``jsr:`` specifiers such as ``npm:chalk@^5.6.2`` or ``jsr:@std/path@^1.0.0``.
The same file may also carry the ``name`` and ``version`` of a package
published to the JSR registry.

The ``deno.lock`` lockfile (format versions 3, 4 and 5) records the exact
resolved version and integrity hash of every direct and transitive
dependency in its ``jsr`` and ``npm`` sections. Its ``workspace`` section
lists the direct dependencies declared in the manifest.

See https://docs.deno.com/runtime/fundamentals/configuration/ and
https://docs.deno.com/examples/dependency_lockfile_tutorial/
"""


class BaseDenoHandler(models.DatafileHandler):
    default_package_type = 'deno'
    default_primary_language = 'TypeScript'
    documentation_url = 'https://docs.deno.com/runtime/fundamentals/configuration/'


class DenoJsonHandler(BaseDenoHandler):
    datasource_id = 'deno_json'
    path_patterns = ('*/deno.json', '*/deno.jsonc')
    description = 'Deno deno.json manifest'

    @classmethod
    def parse(cls, location, package_only=False):
        data = load_jsonc(location)
        if not isinstance(data, dict) or not data:
            return

        namespace, name = split_scoped_name(data.get('name'))
        dependencies = []
        for alias, specifier in (data.get('imports') or {}).items():
            dependency = dependency_from_specifier(specifier)
            if dependency:
                if alias and alias != dependency_name(dependency):
                    extra_data = dict(dependency.extra_data or {})
                    extra_data['alias'] = alias
                    dependency.extra_data = extra_data
                dependencies.append(dependency)

        extra_data = {}
        workspace = data.get('workspace')
        if workspace:
            extra_data['workspace'] = workspace

        package_data = dict(
            datasource_id=cls.datasource_id,
            type=cls.default_package_type,
            namespace=namespace,
            name=name,
            version=data.get('version'),
            primary_language=cls.default_primary_language,
            dependencies=dependencies,
            extra_data=extra_data,
        )
        yield models.PackageData.from_data(package_data, package_only)


class DenoLockHandler(BaseDenoHandler):
    datasource_id = 'deno_lock'
    path_patterns = ('*/deno.lock',)
    description = 'Deno deno.lock lockfile'

    @classmethod
    def parse(cls, location, package_only=False):
        data = load_jsonc(location)
        if not isinstance(data, dict) or not data:
            return

        direct = direct_dependency_keys(data)
        dependencies = []
        for registry in ('jsr', 'npm'):
            section = data.get(registry) or {}
            if not isinstance(section, dict):
                continue
            for package_id, package_info in section.items():
                dependency = locked_dependency(
                    registry=registry,
                    package_id=package_id,
                    package_info=package_info if isinstance(package_info, dict) else {},
                    is_direct=(registry, package_id) in direct,
                )
                if dependency:
                    dependencies.append(dependency)

        extra_data = {}
        if data.get('version'):
            extra_data['lockfile_version'] = data['version']

        package_data = dict(
            datasource_id=cls.datasource_id,
            type=cls.default_package_type,
            primary_language=cls.default_primary_language,
            dependencies=dependencies,
            extra_data=extra_data,
        )
        yield models.PackageData.from_data(package_data, package_only)


def load_jsonc(location):
    """
    Return the mapping loaded from a JSON or JSONC file at ``location``
    or None if the file cannot be parsed.
    """
    with io.open(location, encoding='utf-8') as loc:
        content = loc.read()
    try:
        return json.loads(strip_jsonc(content))
    except ValueError:
        return None


def strip_jsonc(content):
    """
    Return ``content`` with JSONC comments and trailing commas removed,
    leaving string literals untouched.
    """
    result = []
    index = 0
    in_string = False
    escaped = False
    while index < len(content):
        char = content[index]
        following = content[index + 1] if index + 1 < len(content) else ''
        if in_string:
            result.append(char)
            if escaped:
                escaped = False
            elif char == '\\':
                escaped = True
            elif char == '"':
                in_string = False
            index += 1
        elif char == '"':
            in_string = True
            result.append(char)
            index += 1
        elif char == '/' and following == '/':
            while index < len(content) and content[index] != '\n':
                index += 1
        elif char == '/' and following == '*':
            index += 2
            while index + 1 < len(content) and content[index:index + 2] != '*/':
                index += 1
            index += 2
        else:
            result.append(char)
            index += 1

    # Remove trailing commas before a closing bracket or brace.
    cleaned = ''.join(result)
    result = []
    in_string = False
    escaped = False
    for index, char in enumerate(cleaned):
        if in_string:
            result.append(char)
            if escaped:
                escaped = False
            elif char == '\\':
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
            result.append(char)
        elif char == ',':
            rest = cleaned[index + 1:].lstrip()
            if rest[:1] in (']', '}'):
                continue
            result.append(char)
        else:
            result.append(char)
    return ''.join(result)


def split_scoped_name(name):
    """
    Return a ``(namespace, name)`` tuple from a possibly scoped package
    ``name`` such as ``@std/path``.
    """
    if not name or not isinstance(name, str):
        return None, None
    if name.startswith('@') and '/' in name:
        namespace, _, bare_name = name.partition('/')
        return namespace, bare_name or None
    return None, name


def parse_specifier(specifier):
    """
    Return a mapping describing an ``npm:`` or ``jsr:`` dependency
    ``specifier`` or None for other specifiers (``https:``, ``node:``,
    relative paths and bare specifiers are not registry packages).

    For example, ``npm:@actions/core@^1.11.1`` and ``jsr:@std/path@^1.0.0``
    are parsed with their registry, namespace, name and version
    requirement. A trailing subpath such as ``npm:lodash@^4/fp`` is
    reported separately and is not part of the package identity.
    """
    if not specifier or not isinstance(specifier, str):
        return None
    registry, separator, rest = specifier.partition(':')
    if not separator or registry not in ('npm', 'jsr') or not rest:
        return None

    # The version requirement starts at the last '@' that is not the
    # leading scope marker of a scoped name.
    name_part, at_sign, requirement = rest.rpartition('@')
    if not at_sign or not name_part:
        name_part, requirement = rest, None

    # A subpath may follow the requirement (or the name when there is
    # no requirement), as in npm:lodash@^4/fp or jsr:@std/path/posix.
    subpath = None
    if requirement and '/' in requirement:
        requirement, _, subpath = requirement.partition('/')
    namespace, name = split_scoped_name(name_part)
    if namespace and name and '/' in name:
        name, _, subpath = name.partition('/')
    elif not namespace and name and '/' in name:
        name, _, subpath = name.partition('/')
    if not name:
        return None

    return dict(
        registry=registry,
        namespace=namespace,
        name=name,
        requirement=requirement or None,
        subpath=subpath or None,
    )


def dependency_name(dependency):
    purl = PackageURL.from_string(dependency.purl)
    if purl.namespace:
        return f'{purl.namespace}/{purl.name}'
    return purl.name


def dependency_from_specifier(specifier):
    """
    Return a DependentPackage for an ``npm:`` or ``jsr:`` ``specifier``
    from a deno.json imports map, or None.
    """
    parsed = parse_specifier(specifier)
    if not parsed:
        return None

    requirement = parsed['requirement']
    is_pinned = bool(requirement) and requirement[0].isdigit()
    extra_data = {}
    if parsed['subpath']:
        extra_data['subpath'] = parsed['subpath']

    return models.DependentPackage(
        purl=PackageURL(
            type=parsed['registry'],
            namespace=parsed['namespace'],
            name=parsed['name'],
            version=requirement if is_pinned else None,
        ).to_string(),
        extracted_requirement=requirement,
        scope='imports',
        is_runtime=True,
        is_optional=False,
        is_pinned=is_pinned,
        is_direct=True,
        extra_data=extra_data or None,
    )


def direct_dependency_keys(lock_data):
    """
    Return a set of ``(registry, package_id)`` tuples for the direct
    dependencies of a deno.lock mapping, resolved through its
    ``specifiers`` section from the ``workspace`` dependencies.
    """
    specifiers = lock_data.get('specifiers') or {}
    workspace = lock_data.get('workspace') or {}
    declared = list(workspace.get('dependencies') or [])
    for member in (workspace.get('members') or {}).values():
        if isinstance(member, dict):
            declared.extend(member.get('dependencies') or [])
    direct = set()
    for specifier in declared:
        parsed = parse_specifier(specifier)
        if not parsed:
            continue
        resolved = specifiers.get(specifier)
        if not resolved:
            continue
        if parsed['namespace']:
            package_name = f"{parsed['namespace']}/{parsed['name']}"
        else:
            package_name = parsed['name']
        direct.add((parsed['registry'], f'{package_name}@{resolved}'))
    return direct


def locked_dependency(registry, package_id, package_info, is_direct):
    """
    Return a DependentPackage for one locked package entry of a
    deno.lock ``jsr`` or ``npm`` section, or None.

    A ``package_id`` is ``name@version`` or ``@scope/name@version``; npm
    entries may carry a peer-dependency resolution suffix after an
    underscore, as in ``@actions/github@9.0.0_@octokit+core@7.0.6``, which
    is not part of the package version.
    """
    match = re.match(
        r'^(?P<name>@[^/]+/[^@]+|[^@]+)@(?P<version>[^_]+)'
        r'(?:_(?P<peer_suffix>.*))?$',
        package_id,
    )
    if not match:
        return None
    name_part = match.group('name')
    version = match.group('version')
    peer_suffix = match.group('peer_suffix')
    namespace, name = split_scoped_name(name_part)
    if not name:
        return None

    resolved_package = dict(
        type=registry,
        namespace=namespace,
        name=name,
        version=version,
    )
    integrity = package_info.get('integrity')
    if integrity:
        resolved_package.update(integrity_checksums(registry, integrity))

    extra_data = {}
    if peer_suffix:
        extra_data['peer_dependencies_suffix'] = peer_suffix
    for key in ('os', 'cpu', 'bin', 'scripts'):
        if package_info.get(key) is not None:
            extra_data[key] = package_info[key]
    if package_info.get('dependencies'):
        extra_data['dependencies'] = package_info['dependencies']
    if package_info.get('optionalDependencies'):
        extra_data['optional_dependencies'] = package_info['optionalDependencies']

    return models.DependentPackage(
        purl=PackageURL(
            type=registry,
            namespace=namespace,
            name=name,
            version=version,
        ).to_string(),
        extracted_requirement=version,
        scope='dependencies',
        is_runtime=True,
        is_optional=bool(package_info.get('os') or package_info.get('cpu')),
        is_pinned=True,
        is_direct=is_direct,
        resolved_package=resolved_package,
        extra_data=extra_data or None,
    )


def integrity_checksums(registry, integrity):
    """
    Return a mapping of checksum algorithm to hex digest for a locked
    package ``integrity`` value: a hex SHA-256 for JSR packages and a
    base64-encoded ``sha512-...`` value for npm packages.
    """
    if registry == 'jsr':
        return {'sha256': integrity}
    algo, separator, encoded = integrity.partition('-')
    if not separator or algo not in ('sha1', 'sha256', 'sha512'):
        return {}
    try:
        return {algo: base64.b64decode(encoded.encode('ascii')).hex()}
    except (ValueError, UnicodeEncodeError):
        return {}
