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
import re

from packagedcode import models

"""
Collect package-like data from datapackage.json files.

datapackage.json is the descriptor file of the Frictionless Data Package
specification. It describes a dataset (or a collection of datasets): its
name and version, a title and description, its licenses, its authors and
contributors, where it comes from, and the data resources it contains.

See https://specs.frictionlessdata.io/data-package/ for the specification.
"""

# "Name <email> (url)" as used by the legacy "author" string.
AUTHOR_RE = re.compile(
    r'^\s*(?P<name>[^<(]+?)?\s*(?:<(?P<email>[^>]+)>)?\s*(?:\((?P<url>[^)]+)\))?\s*$'
)


class DatapackageJsonHandler(models.DatafileHandler):
    datasource_id = 'datapackage_json'
    path_patterns = ('*/datapackage.json',)
    # A data package describes a dataset rather than a package from a
    # specific ecosystem or registry, hence the generic package type.
    default_package_type = 'generic'
    description = 'Frictionless datapackage.json manifest'
    documentation_url = 'https://specs.frictionlessdata.io/data-package/'

    @classmethod
    def parse(cls, location, package_only=False):
        with io.open(location, encoding='utf-8') as loc:
            try:
                datapackage_data = json.load(loc)
            except ValueError:
                return

        if not isinstance(datapackage_data, dict) or not datapackage_data:
            return

        package_data = build_package(datapackage_data, package_only)
        if package_data:
            yield package_data


def build_package(datapackage_data, package_only=False):
    """
    Return a PackageData object from a datapackage.json mapping or None.
    """
    title = as_str(datapackage_data.get('title'))
    description = as_str(datapackage_data.get('description'))
    if title and description and title != description:
        description = f'{title}\n\n{description}'
    else:
        description = description or title

    package_data = dict(
        datasource_id=DatapackageJsonHandler.datasource_id,
        type=DatapackageJsonHandler.default_package_type,
        name=as_str(datapackage_data.get('name')),
        version=as_str(datapackage_data.get('version')),
        description=description,
        homepage_url=as_str(datapackage_data.get('homepage')),
        keywords=as_string_list(datapackage_data.get('keywords')),
        parties=collect_parties(datapackage_data),
        extracted_license_statement=collect_licenses(datapackage_data),
        extra_data=collect_extra_data(datapackage_data),
    )
    return models.PackageData.from_data(package_data, package_only)


def collect_licenses(datapackage_data):
    """
    Return an extracted license statement from the "licenses" list.

    Each license is a mapping with a "name" (an SPDX or Open Definition
    identifier when possible), a "path" URL and/or a "title". The name is
    preferred, then the title, then the path.
    """
    licenses = []
    for license_data in as_list(datapackage_data.get('licenses')):
        if isinstance(license_data, str):
            licenses.append(license_data)
            continue
        license_data = as_dict(license_data)
        license_name = (
            as_str(license_data.get('name'))
            or as_str(license_data.get('title'))
            or as_str(license_data.get('path'))
        )
        if license_name:
            licenses.append(license_name)
    return ' AND '.join(licenses) or None


def collect_parties(datapackage_data):
    """
    Return Party objects for the author and contributors.

    The legacy "author" is a string such as "Name <email> (url)".
    "contributors" is a list of mappings with "title", "email", "path"
    and an optional "role" (author, publisher, maintainer, wrangler or
    contributor).
    """
    parties = []

    author = as_str(datapackage_data.get('author'))
    if author:
        match = AUTHOR_RE.match(author)
        if match:
            parties.append(models.Party(
                type=models.party_person,
                role='author',
                name=as_str(match.group('name')) or author,
                email=as_str(match.group('email')),
                url=as_str(match.group('url')),
            ))

    for contributor in as_list(datapackage_data.get('contributors')):
        contributor = as_dict(contributor)
        name = as_str(contributor.get('title'))
        if not name:
            continue
        parties.append(models.Party(
            type=models.party_person,
            role=as_str(contributor.get('role')) or 'contributor',
            name=name,
            email=as_str(contributor.get('email')),
            url=as_str(contributor.get('path')),
        ))

    return parties


def collect_extra_data(datapackage_data):
    """
    Return datapackage-specific fields that have no PackageData equivalent:
    the profile and id, creation date, image, sources, the full license
    details, and the list of data resources the package contains.
    """
    extra_data = {}
    for key in ('profile', 'id', 'created', 'image', 'datapackage_version'):
        value = datapackage_data.get(key)
        if value:
            extra_data[key] = value

    sources = [as_dict(source) for source in as_list(datapackage_data.get('sources'))]
    sources = [source for source in sources if source]
    if sources:
        extra_data['sources'] = sources

    licenses = [as_dict(lic) for lic in as_list(datapackage_data.get('licenses'))]
    licenses = [lic for lic in licenses if lic]
    if licenses:
        extra_data['licenses'] = licenses

    resources = []
    for resource in as_list(datapackage_data.get('resources')):
        resource = as_dict(resource)
        if not resource:
            continue
        resources.append({
            key: resource[key]
            for key in ('name', 'title', 'path', 'format', 'mediatype',
                        'encoding', 'bytes', 'hash')
            if resource.get(key) is not None
        })
    if resources:
        extra_data['resources'] = resources

    return extra_data


def as_dict(value):
    return value if isinstance(value, dict) else {}


def as_list(value):
    return value if isinstance(value, list) else []


def as_str(value):
    if value is None:
        return None
    value = str(value).strip()
    return value or None


def as_string_list(value):
    return [item for item in (as_str(v) for v in as_list(value)) if item]
