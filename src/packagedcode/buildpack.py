#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import toml
from packagedcode import models
from packageurl import PackageURL
import yaml


def as_string(value):
    """
    Return ``value`` as a string, coercing numbers (an unquoted TOML
    version such as ``version = 1.2``) and dropping other types.
    """
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(value)
    return None


def as_keywords(value):
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [keyword for keyword in value if isinstance(keyword, str)]
    return []

class BuildpackHandler(models.NonAssemblableDatafileHandler):
    """
    Handle buildpack.toml manifests.
    See https://buildpacks.io/ for details on buildpack format.
    """
    datasource_id = "buildpack_toml"
    path_patterns = ("*buildpack.toml",)
    default_package_type = "generic"
    description = "Cloud Native Buildpack manifest"
    documentation_url = "https://buildpacks.io/"

    @classmethod
    def parse(cls, location, package_only=False):
        """
        Parse the buildpack.toml file at `location` and yield PackageData.
        """
        with open(location, "r", encoding="utf-8") as f:
            data = toml.load(f)

        api_version = data.get("api")
        buildpack = data.get("buildpack", {})
        if not isinstance(buildpack, dict) or not buildpack:
            return

        buildpack_id = as_string(buildpack.get("id"))
        name = as_string(buildpack.get("name"))
        namespace = None

        if buildpack_id and "/" in buildpack_id:
            namespace, name = buildpack_id.split("/", 1)
        version = as_string(buildpack.get("version"))
        if version and "{{" in version and "}}" in version:
            version = None
        
        # Initialize common package data
        package_data = dict(
            datasource_id=cls.datasource_id,
            type=cls.default_package_type,
            name=name,
            namespace=namespace,
            version=version,
            description=as_string(buildpack.get("description")),
            homepage_url=as_string(buildpack.get("homepage")),
            keywords=as_keywords(buildpack.get("keywords", [])),
            extracted_license_statement=None,
            extra_data={},
        )

        if api_version:
            package_data["extra_data"]["api_version"] = api_version

        if buildpack_id:
            package_data["extra_data"]["id"] = buildpack_id

        metadata = data.get("metadata", {})
        if not isinstance(metadata, dict):
            metadata = {}
        include_files = metadata.get("include-files", [])
        if include_files:
            package_data["extra_data"]["include_files"] = include_files

        # Handle Paketo-specific fields if present
        if "api" in data:
            cls.handle_paketo_buildpack(data, buildpack, package_data)

        # Handle Heroku-specific fields if present
        elif isinstance(data.get("publish"), dict) and "Ignore" in data["publish"]:
            cls.handle_heroku_buildpack(data, buildpack, package_data)

        yield models.PackageData.from_data(package_data, package_only)

    @staticmethod
    def handle_paketo_buildpack(data, buildpack, package_data):
        package_data.update({
            "description": as_string(buildpack.get("description")),
            "homepage_url": as_string(buildpack.get("homepage")),
            "keywords": as_keywords(buildpack.get("keywords", [])),
        })

        licenses = buildpack.get("licenses", [])
        if isinstance(licenses, (str, dict)):
            licenses = [licenses]
        if isinstance(licenses, list) and licenses:
            license_types = []
            for license_entry in licenses:
                if isinstance(license_entry, str):
                    license_types.append(license_entry)
                elif isinstance(license_entry, dict) and license_entry.get("type"):
                    license_types.append(license_entry["type"])
            license_statements = [
                yaml.dump({"type": license_type}).strip()
                for license_type in license_types
            ]
            if license_statements:
                package_data["extracted_license_statement"] = "\n".join(license_statements)

        dependencies = []
        metadata = data.get("metadata", {})
        if not isinstance(metadata, dict):
            metadata = {}
        metadata_dependencies = metadata.get("dependencies", [])
        if not isinstance(metadata_dependencies, list):
            metadata_dependencies = []
        for dep in metadata_dependencies:
            if not isinstance(dep, dict):
                continue
            dep_purl = as_string(dep.get("purl"))
            dep_name = as_string(dep.get("name"))
            dep_version = as_string(dep.get("version"))
            dep_cpes = dep.get("cpes", [])
            
            resolved_package = {}
            
            for field in ["id", "name", "sha256", "stacks", "uri", "licenses", "homepage"]:
                if field in dep:
                    resolved_package[field] = dep[field]
            
            if dep_cpes:
                resolved_package["cpes"] = dep_cpes
            
            if "arch" in dep:
                resolved_package["arch"] = dep["arch"]
            
            if "license" in dep:
                resolved_package["license"] = dep["license"]
            
            if "uri" in dep:
                resolved_package["download_url"] = dep["uri"]
            
            for checksum_type in ["sha256", "sha512", "md5"]:
                if checksum_type in dep:
                    resolved_package[checksum_type] = dep[checksum_type]
            
            extra_data = {}
            for key, value in dep.items():
                if key not in ["purl", "name", "version", "cpes", "id", "sha256", 
                              "stacks", "uri", "licenses", "license", "homepage", 
                              "arch", "sha512", "md5"]:
                    extra_data[key] = value
            
            if not dep_purl and dep_name and dep_version:
                qualifiers = {}
                if as_string(dep.get("arch")):
                    qualifiers["arch"] = as_string(dep["arch"])
                
                dep_purl = PackageURL(
                    type="generic", 
                    name=dep_name, 
                    version=dep_version,
                    qualifiers=qualifiers if qualifiers else None
                ).to_string()

            if dep_purl:
                dependencies.append(
                    models.DependentPackage(
                        purl=dep_purl,
                        scope="runtime",
                        is_runtime=True,
                        is_optional=False,
                        is_pinned=True if "sha256" in dep else False,
                        is_direct=True,
                        resolved_package=resolved_package,
                        extra_data=extra_data if extra_data else None,
                    )
                )

        orders = data.get("order", [])
        if not isinstance(orders, list):
            orders = []
        for order in orders:
            if not isinstance(order, dict):
                continue
            groups = order.get("group", [])
            if not isinstance(groups, list):
                continue
            for group in groups:
                if not isinstance(group, dict):
                    continue
                group_id = as_string(group.get("id"))
                group_version = as_string(group.get("version"))
                if group_id and group_version:
                    resolved_package = {
                        "id": group_id,
                        "version": group_version
                    }
                    
                    for key, value in group.items():
                        if key not in ["id", "version", "optional"]:
                            resolved_package[key] = value
                    
                    dependencies.append(
                        models.DependentPackage(
                            purl=PackageURL(type="buildpack", name=group_id, version=group_version).to_string(),
                            scope="runtime",
                            is_runtime=True,
                            is_optional=group.get("optional", False),
                            is_pinned=False, 
                            is_direct=True,   
                            resolved_package=resolved_package,
                        )
                    )

        package_data["dependencies"] = dependencies

        targets = data.get("targets", [])
        if targets:
            package_data["extra_data"]["targets"] = targets

    @staticmethod
    def handle_heroku_buildpack(data, buildpack, package_data):
        publish_section = data.get("publish", {})
        if not isinstance(publish_section, dict):
            publish_section = {}
        if "Ignore" in publish_section:
            ignore = publish_section["Ignore"]
            ignore_files = ignore.get("files", []) if isinstance(ignore, dict) else []
            if ignore_files:  
                package_data["extra_data"]["ignore_files"] = ignore_files
            else:
                package_data["extra_data"]["ignore_files"] = []
        else:
            package_data["extra_data"]["ignore_files"] = []

        package_data["description"] = f"Heroku buildpack for {buildpack.get('name')}"