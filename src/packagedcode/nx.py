#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import io
import json

from packageurl import PackageURL
from packagedcode import models
from packagedcode.npm import split_scoped_package_name


class NxJsonHandler(models.DatafileHandler):
    datasource_id = 'nx_json'
    path_patterns = ('*/nx.json',)
    default_package_type = 'npm'
    default_primary_language = 'JavaScript'
    description = 'Nx workspace configuration'
    documentation_url = 'https://nx.dev/docs/reference/nx-json'

    # Keep workspace identity/topology fields; skip schematic & cache noise
    # (generators, namedInputs, targetDefaults, parallel, analytics, sync)
    EXTRA_DATA_FIELDS = (
        'defaultProject',
        'defaultBase',
        'workspaceLayout',
        'plugins',
        'extends',
        'release',
        'nxCloudId',
        'nxCloudUrl',
    )

    @classmethod
    def parse(cls, location, package_only=False):
        with io.open(location, encoding='utf-8-sig') as f:
            data = json.load(f)

        if not isinstance(data, dict):
            return

        extra_data = {}
        for field in cls.EXTRA_DATA_FIELDS:
            value = data.get(field)
            if value not in (None, '', {}, []):
                extra_data[field] = value

        plugins = data.get('plugins')
        dependencies = (
            cls._extract_plugin_dependencies(plugins)
            if isinstance(plugins, list)
            else []
        )

        if extra_data or dependencies:
            yield models.PackageData.from_data(
                dict(
                    datasource_id=cls.datasource_id,
                    type=cls.default_package_type,
                    primary_language=cls.default_primary_language,
                    dependencies=dependencies,
                    extra_data=extra_data,
                ),
                package_only,
            )

    @classmethod
    def _extract_plugin_dependencies(cls, plugins):
        """
        Extract npm package dependencies from Nx ``plugins`` entries, which may
        be strings (``"@nx/dotnet"``) or dicts (``{"plugin": "@nx/eslint/plugin", ...}``).
        """
        deps_by_purl = {}
        for entry in plugins:
            if isinstance(entry, str):
                plugin_spec = entry
            elif isinstance(entry, dict):
                plugin_spec = entry.get('plugin')
            else:
                continue

            if not isinstance(plugin_spec, str):
                continue

            plugin_spec = plugin_spec.strip()
            if not plugin_spec or plugin_spec.startswith(('.', '/')):
                # Skip relative or absolute local plugin paths
                continue

            # Strip subpath exports: "@nx/eslint/plugin" -> "@nx/eslint",
            # "nx-plugin/register" -> "nx-plugin"
            parts = plugin_spec.split('/')
            if plugin_spec.startswith('@'):
                if len(parts) < 2 or len(parts[0]) < 2 or not parts[1]:
                    continue
                pkg_name = f'{parts[0]}/{parts[1]}'
            else:
                pkg_name = parts[0]

            ns, name = split_scoped_package_name(pkg_name)
            if not name:
                continue

            purl = PackageURL(
                type=cls.default_package_type,
                namespace=ns,
                name=name,
            ).to_string()

            if purl not in deps_by_purl:
                deps_by_purl[purl] = models.DependentPackage(
                    purl=purl,
                    scope='plugins',
                    is_runtime=False,
                    is_optional=False,
                    is_pinned=False,
                    is_direct=True,
                ).to_dict()

        return list(deps_by_purl.values())

    @classmethod
    def assemble(cls, package_data, resource, codebase, package_adder=models.add_to_package):
        """
        Defer to NpmPackageJsonHandler when a sibling package.json with
        recognized package data exists in the same directory so nx.json
        metadata and plugin dependencies attach to that package once.
        """
        if not codebase.has_single_resource and resource.has_parent():
            siblings = resource.siblings(codebase)
            if any(r.name == 'package.json' and r.package_data for r in siblings):
                return

        yield from super().assemble(
            package_data=package_data,
            resource=resource,
            codebase=codebase,
            package_adder=package_adder,
        )