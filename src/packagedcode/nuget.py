#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import json
import os

import xmltodict
from packageurl import PackageURL

from packagedcode import models
from packagedcode.utils import build_description

"""
Handle NuGet packages and their manifests.
"""


def get_dependencies(nuspec):
    """
    Yield DependentPackage found in a NuGet ``nuspec`` object.
    """
    # This is either a list of dependency or a list of group/dependency
    # or a single dep or a single group mapping

    dependencies = nuspec.get('dependencies') or []
    if isinstance(dependencies, dict):
        # wrap the mapping in a list if we have more than one dependencies
        dependencies = [dependencies]

    for depends in dependencies:
        groups = depends.get('group') or []
        if groups:
            if isinstance(groups, dict):
                # wrap the mapping in a list
                groups = [groups]

            for group in groups:
                extra_data = dict(framework=group['@targetFramework'])
                deps = group.get('dependency') or []
                yield from _get_dep_packs(deps, extra_data)
        else:
            # {'dependency': {'@id': 'jQuery', '@version': '1.9.1'}}
            deps = depends.get('dependency') or []
            yield from _get_dep_packs(deps, extra_data={})


def _get_dep_packs(deps, extra_data):
    """
    Yield DependentPackage found in a NuGet ``deps`` mapping or list of mappings.
    """
    if not deps:
        return

    if isinstance(deps, dict):
        # wrap the mapping in a list
        deps = [deps]

    for dep in deps:
        extra = dict(extra_data) or {}
        include = dep.get('@include')
        if include:
            extra['include'] = include
        exclude = dep.get('@exclude')
        if exclude:
            extra['exclude'] = exclude

        yield models.DependentPackage(
            purl=str(PackageURL(type='nuget', name=dep.get('@id'))),
            # this is a range, not a version
            extracted_requirement=dep.get('@version'),
            scope='dependency',
            is_runtime=True,
            is_optional=False,
            is_pinned=False,
            extra_data=extra,
        )


def get_urls(name, version, **kwargs):
    return dict(
        repository_homepage_url=f'https://www.nuget.org/packages/{name}/{version}',
        repository_download_url=f'https://www.nuget.org/api/v2/package/{name}/{version}',
        # the name is lowercased as in
        # https://api.nuget.org/v3/registration3/newtonsoft.json/10.0.1.json
        api_data_url=f'https://api.nuget.org/v3/registration3/{name.lower()}/{version}.json',
    )


class NugetNupkgHandler(models.NonAssemblableDatafileHandler):
    datasource_id = 'nuget_nupkg'
    path_patterns = ('*.nupkg',)
    default_package_type = 'nuget'
    filetypes = ('zip archive', 'microsoft ooxml',)
    description = 'NuGet nupkg package archive'
    documentation_url = 'https://en.wikipedia.org/wiki/Open_Packaging_Conventions'


class NugetNuspecHandler(models.DatafileHandler):
    datasource_id = 'nuget_nupsec'
    path_patterns = ('*.nuspec',)
    default_package_type = 'nuget'
    description = 'NuGet nuspec package manifest'
    documentation_url = 'https://docs.microsoft.com/en-us/nuget/reference/nuspec'

    @classmethod
    def parse(cls, location, package_only=False):
        with open(location, 'rb') as loc:
            parsed = xmltodict.parse(loc)

        if not parsed:
            return

        pack = parsed.get('package') or {}
        nuspec = pack.get('metadata')
        if not nuspec:
            return

        name = nuspec.get('id')
        version = nuspec.get('version')

        # Summary: A short description of the package for UI display. If omitted, a
        # truncated version of description is used.
        description = build_description(nuspec.get('summary'), nuspec.get('description'))

        # title: A human-friendly title of the package, typically used in UI
        # displays as on nuget.org and the Package Manager in Visual Studio. If not
        # specified, the package ID is used.
        title = nuspec.get('title')
        if title and title != name:
            description = build_description(title, description)

        parties = []
        authors = nuspec.get('authors')
        if authors:
            parties.append(models.Party(name=authors, role='author'))

        owners = nuspec.get('owners')
        if owners:
            parties.append(models.Party(name=owners, role='owner'))

        vcs_url = None

        repo = nuspec.get('repository') or {}
        vcs_repository = repo.get('@url') or ''
        if vcs_repository:
            vcs_tool = repo.get('@type') or ''
            if vcs_tool:
                vcs_url = f'{vcs_tool}+{vcs_repository}'
            else:
                vcs_url = vcs_repository

        urls = get_urls(name, version)

        extracted_license_statement = None
        # See https://docs.microsoft.com/en-us/nuget/reference/nuspec#license
        # This is a SPDX license expression
        if 'license' in nuspec:
            extracted_license_statement = nuspec.get('license')
        # Deprecated and not a license expression, just a URL
        elif 'licenseUrl' in nuspec:
            extracted_license_statement = nuspec.get('licenseUrl')

        package_data = dict(
            datasource_id=cls.datasource_id,
            type=cls.default_package_type,
            name=name,
            version=version,
            description=description or None,
            homepage_url=nuspec.get('projectUrl') or None,
            parties=parties,
            dependencies=list(get_dependencies(nuspec)),
            extracted_license_statement=extracted_license_statement,
            copyright=nuspec.get('copyright') or None,
            vcs_url=vcs_url,
            **urls,
        )
        yield models.PackageData.from_data(package_data, package_only)


class NugetPackagesLockHandler(models.DatafileHandler):
    datasource_id = 'nuget_packages_lock'
    path_patterns = ('*packages.lock.json',)
    default_package_type = 'nuget'
    description = 'NuGet packages.lock.json file'
    documentation_url = 'https://learn.microsoft.com/en-us/nuget/reference/cli-reference/cli-ref-restore'

    @classmethod
    def get_dependencies(cls, package_info, scope):
        dependencies = []
        dependencies_mapping = package_info.get("dependencies") or {}
        for name, version in dependencies_mapping.items():
            dependency = models.DependentPackage(
                purl=str(PackageURL(type='nuget', name=name, version=version)),
                extracted_requirement=version,
                is_pinned=True,
                scope=scope,
                is_optional=False,
                is_runtime=True,
                is_direct=True,
            )
            dependencies.append(dependency)
        return dependencies

    @classmethod
    def parse(cls, location, package_only=False):
        with open(location) as loc:
            parsed = json.load(loc)

        if not parsed:
            return

        top_dependencies = []
        for target_framework, packages in parsed.get('dependencies', {}).items():
            extra_data = dict(
                target_framework=target_framework,
            )
            for package_name, package_info in packages.items():
                dependencies = cls.get_dependencies(package_info=package_info, scope=target_framework)
                resolved_package_mapping = dict(
                datasource_id=cls.datasource_id,
                type=cls.default_package_type,
                primary_language=cls.default_primary_language,
                name=package_name,
                dependencies=[
                    dep.to_dict() for dep in dependencies
                ],
                is_virtual=True,
                version=package_info.get('resolved'),
                )
                resolved_package = models.PackageData.from_data(resolved_package_mapping)
                package_type = package_info.get('type')
                if package_type == "Direct":
                    is_direct = True
                elif package_type == "Transitive":
                    is_direct = False
                else:
                    raise Exception(f"Unknown package type: {package_type} for package {package_name} in {location}")
                    

                version = package_info.get('resolved')
                requested = package_info.get('requested')
                dependency = models.DependentPackage(
                    purl=str(PackageURL(type='nuget', name=package_name, version=version)),
                    extracted_requirement=requested or version,
                    is_pinned=True,
                    resolved_package=resolved_package.to_dict(),
                    # We use the target framework as scope since there is no concept of scope in .NET
                    # and we may have different resolutions for different target frameworks
                    scope=target_framework,
                    is_optional=False,
                    is_runtime=True,
                    is_direct=is_direct,
                )
                top_dependencies.append(dependency.to_dict())
        package_data = dict(
            datasource_id=cls.datasource_id,
            type=cls.default_package_type,
            primary_language=cls.default_primary_language,
            extra_data=extra_data,
            dependencies=top_dependencies,
        )
        yield models.PackageData.from_data(package_data, package_only)


def _as_list(value):
    """
    Return ``value`` as a list. xmltodict returns a mapping for a single XML
    element and a list when the same element repeats.
    """
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def _is_pinned_nuget_version(version):
    """
    Return True if ``version`` looks like a pinned NuGet version rather than a
    version range or floating version.
    """
    if not version or not isinstance(version, str):
        return False
    if any(char in version for char in '[](),'):
        return False
    if '*' in version:
        return False
    return True


def _nuget_dependent_package(
    name,
    version,
    datasource_id,
    scope='dependency',
    is_optional=False,
    extra_data=None,
    package_only=False,
):
    """
    Return a DependentPackage for a NuGet dependency. When ``version`` is
    pinned, attach a skinny resolved_package mapping.
    """
    is_pinned = _is_pinned_nuget_version(version)
    purl = PackageURL(
        type='nuget',
        name=name,
        version=version if is_pinned else None,
    )
    resolved_package = {}
    if is_pinned:
        resolved_package_mapping = dict(
            datasource_id=datasource_id,
            type='nuget',
            name=name,
            version=version,
            is_virtual=True,
        )
        resolved_package = models.PackageData.from_data(
            resolved_package_mapping,
            package_only=True,
        ).to_dict()

    return models.DependentPackage(
        purl=str(purl),
        extracted_requirement=version,
        scope=scope,
        is_runtime=not is_optional,
        is_optional=is_optional,
        is_pinned=is_pinned,
        is_direct=True,
        resolved_package=resolved_package,
        extra_data=extra_data or {},
    )


# Assembly order: project file first (provides package name), then packages.config.
NUGET_ASSEMBLY_DATAFILE_PATTERNS = (
    '*.csproj',
    '*.vbproj',
    '*.fsproj',
    'packages.config',
)


class BaseNugetManifestHandler(models.DatafileHandler):
    """
    Shared assembly for NuGet project files and packages.config that live in the
    same directory.
    """

    @classmethod
    def assemble(cls, package_data, resource, codebase, package_adder):
        if resource.has_parent():
            directory = resource.parent(codebase)
        else:
            directory = resource

        yield from cls.assemble_from_many_datafiles(
            datafile_name_patterns=NUGET_ASSEMBLY_DATAFILE_PATTERNS,
            directory=directory,
            codebase=codebase,
            package_adder=package_adder,
        )


class NugetPackagesConfigHandler(BaseNugetManifestHandler):
    datasource_id = 'nuget_packages_config'
    path_patterns = ('*packages.config',)
    default_package_type = 'nuget'
    description = 'NuGet packages.config dependencies'
    documentation_url = 'https://learn.microsoft.com/en-us/nuget/reference/packages-config'

    @classmethod
    def parse(cls, location, package_only=False):
        """
        Yield one PackageData with dependencies from a packages.config file.
        packages.config has no package identity fields of its own.
        """
        with open(location, 'rb') as loc:
            parsed = xmltodict.parse(loc)

        if not parsed:
            return

        dependencies = []
        packages = _as_list((parsed.get('packages') or {}).get('package'))
        for package in packages:
            if not isinstance(package, dict):
                continue
            name = package.get('@id')
            version = package.get('@version')
            if not name:
                continue

            extra_data = {}
            target_framework = package.get('@targetFramework')
            if target_framework:
                extra_data['target_framework'] = target_framework

            is_optional = (
                str(package.get('@developmentDependency') or '').lower() == 'true'
            )

            dependencies.append(
                _nuget_dependent_package(
                    name=name,
                    version=version,
                    datasource_id=cls.datasource_id,
                    is_optional=is_optional,
                    extra_data=extra_data,
                    package_only=package_only,
                )
            )

        package_data = dict(
            datasource_id=cls.datasource_id,
            type=cls.default_package_type,
            dependencies=dependencies,
        )
        yield models.PackageData.from_data(package_data, package_only)


class NugetProjectFileHandler(BaseNugetManifestHandler):
    datasource_id = 'nuget_project_file'
    path_patterns = ('*.csproj', '*.vbproj', '*.fsproj')
    default_package_type = 'nuget'
    description = 'NuGet PackageReference in a Visual Studio project file'
    documentation_url = (
        'https://learn.microsoft.com/en-us/nuget/consume-packages/'
        'package-references-in-project-files'
    )

    @classmethod
    def parse(cls, location, package_only=False):
        """
        Yield one PackageData named after the project file stem, with
        dependencies from PackageReference elements.
        """
        with open(location, 'rb') as loc:
            parsed = xmltodict.parse(loc)

        if not parsed:
            return

        dependencies = []
        item_groups = _as_list((parsed.get('Project') or {}).get('ItemGroup'))
        for group in item_groups:
            if not isinstance(group, dict):
                continue
            for package in _as_list(group.get('PackageReference')):
                if not isinstance(package, dict):
                    continue
                name = package.get('@Include') or package.get('Include')
                version = package.get('@Version') or package.get('Version')
                if isinstance(version, dict):
                    version = version.get('#text')
                if not name:
                    continue

                private_assets = package.get('PrivateAssets') or package.get('@PrivateAssets')
                is_optional = False
                if isinstance(private_assets, str) and private_assets.lower() == 'all':
                    is_optional = True

                dependencies.append(
                    _nuget_dependent_package(
                        name=name,
                        version=version,
                        datasource_id=cls.datasource_id,
                        is_optional=is_optional,
                        package_only=package_only,
                    )
                )

        package_data = dict(
            datasource_id=cls.datasource_id,
            type=cls.default_package_type,
            name=os.path.splitext(os.path.basename(location))[0],
            dependencies=dependencies,
        )
        yield models.PackageData.from_data(package_data, package_only)

