#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import io

import saneyaml
from packageurl import PackageURL

from packagedcode import models

"""
Collect package-like data from publiccode.yml files.

publiccode.yml is a YAML metadata standard used mainly for software
developed or acquired by public administrations. It describes the software
in a repository: its name and version, where the source code lives, a
localized description, its license, who publishes and maintains it, and
the proprietary software and hardware it needs at runtime.

See https://github.com/publiccodeyml/publiccode.yml for the specification.
"""


class PubliccodeYmlHandler(models.DatafileHandler):
    datasource_id = 'publiccode_yml'
    path_patterns = ('*/publiccode.yml', '*/publiccode.yaml',)
    # publiccode.yml describes arbitrary software rather than packages from
    # a specific ecosystem or registry, hence the generic package type.
    default_package_type = 'generic'
    description = 'publiccode.yml manifest'
    documentation_url = 'https://github.com/publiccodeyml/publiccode.yml'

    @classmethod
    def parse(cls, location, package_only=False):
        with io.open(location, encoding='utf-8') as loc:
            publiccode_data = saneyaml.load(loc.read())

        if not isinstance(publiccode_data, dict) or not publiccode_data:
            return

        package_data = build_package(publiccode_data, package_only)
        if package_data:
            yield package_data


def build_package(publiccode_data, package_only=False):
    """
    Return a PackageData object from a publiccode.yml mapping or None.
    """
    legal = as_dict(publiccode_data.get('legal'))
    description_language, description_data = get_description(publiccode_data)

    name = as_str(publiccode_data.get('name'))
    version = as_str(publiccode_data.get('softwareVersion'))
    url = as_str(publiccode_data.get('url'))
    homepage_url = as_str(publiccode_data.get('landingURL'))
    release_date = as_str(publiccode_data.get('releaseDate'))

    short_description = as_str(description_data.get('shortDescription'))
    long_description = as_str(description_data.get('longDescription'))
    description = '\n\n'.join(
        part for part in (short_description, long_description) if part
    ) or None

    extracted_license_statement = (
        as_str(legal.get('license')) or as_str(legal.get('licence'))
    )
    holder = as_str(legal.get('mainCopyrightOwner'))

    package_data = dict(
        datasource_id=PubliccodeYmlHandler.datasource_id,
        type=PubliccodeYmlHandler.default_package_type,
        name=name,
        version=version,
        description=description,
        release_date=release_date,
        parties=collect_parties(publiccode_data),
        keywords=as_string_list(publiccode_data.get('categories')),
        homepage_url=homepage_url,
        code_view_url=url if url and url.startswith(('http://', 'https://')) else None,
        vcs_url=url,
        holder=holder,
        extracted_license_statement=extracted_license_statement,
        extra_data=collect_extra_data(
            publiccode_data,
            description_language=description_language,
            description_data=description_data,
        ),
        dependencies=collect_dependencies(publiccode_data),
    )
    return models.PackageData.from_data(package_data, package_only)


def get_description(publiccode_data):
    """
    Return a (language, description mapping) tuple for the preferred
    localized description. English is preferred when present, otherwise
    the first language in the file is used.
    """
    descriptions = as_dict(publiccode_data.get('description'))
    if not descriptions:
        return None, {}

    for language in descriptions:
        if language == 'en' or str(language).lower().startswith('en-'):
            return language, as_dict(descriptions.get(language))

    language = next(iter(descriptions))
    return language, as_dict(descriptions.get(language))


def collect_parties(publiccode_data):
    """
    Return Party objects for the publisher, maintainers and funders
    declared in a publiccode.yml mapping.
    """
    parties = []

    organisation = as_dict(publiccode_data.get('organisation'))
    if organisation:
        add_party(
            parties,
            type=models.party_org,
            role='publisher',
            name=as_str(organisation.get('name')),
            url=as_str(organisation.get('uri')),
        )

    legal = as_dict(publiccode_data.get('legal'))
    repo_owner = as_str(legal.get('repoOwner'))
    if repo_owner:
        add_party(
            parties,
            type=models.party_org,
            role='owner',
            name=repo_owner,
        )

    maintenance = as_dict(publiccode_data.get('maintenance'))
    for contractor in as_list(maintenance.get('contractors')):
        contractor = as_dict(contractor)
        add_party(
            parties,
            type=models.party_org,
            role='maintainer',
            name=as_str(contractor.get('name')),
            email=as_str(contractor.get('email')),
            url=as_str(contractor.get('website')),
        )

    for contact in as_list(maintenance.get('contacts')):
        contact = as_dict(contact)
        add_party(
            parties,
            type=models.party_person,
            role='maintainer',
            name=as_str(contact.get('name')),
            email=as_str(contact.get('email')),
        )

    for funder in as_list(publiccode_data.get('fundedBy')):
        funder = as_dict(funder)
        add_party(
            parties,
            type=models.party_org,
            role='funder',
            name=as_str(funder.get('name')),
            url=as_str(funder.get('uri')),
        )

    return parties


def add_party(parties, type, role, name=None, email=None, url=None):
    if not (name or email or url):
        return
    party = models.Party(
        type=type,
        role=role,
        name=name,
        email=email,
        url=url,
    )
    if party not in parties:
        parties.append(party)


def collect_dependencies(publiccode_data):
    """
    Return DependentPackage objects for the proprietary runtime
    dependencies declared in the dependsOn/proprietary section.

    Hardware dependencies are not software packages, so they are kept
    in extra_data instead (see collect_extra_data).
    """
    dependencies = []
    depends_on = as_dict(publiccode_data.get('dependsOn'))
    for dependency in as_list(depends_on.get('proprietary')):
        dependency = as_dict(dependency)
        name = as_str(dependency.get('name'))
        if not name:
            continue

        # A publiccode "version" is the only compatible major version,
        # including its later patch releases, so it is a requirement
        # rather than a pinned, resolved version.
        version = as_str(dependency.get('version'))
        version_min = as_str(dependency.get('versionMin'))
        version_max = as_str(dependency.get('versionMax'))
        if version:
            extracted_requirement = f'=={version}.*'
        else:
            requirements = []
            if version_min:
                requirements.append(f'>={version_min}')
            if version_max:
                requirements.append(f'<={version_max}')
            extracted_requirement = ', '.join(requirements) or None

        dependencies.append(models.DependentPackage(
            purl=PackageURL(type='generic', name=name).to_string(),
            extracted_requirement=extracted_requirement,
            scope='proprietary',
            is_runtime=True,
            is_optional=bool(dependency.get('optional')),
            is_pinned=False,
            is_direct=True,
        ))

    return dependencies


def collect_extra_data(publiccode_data, description_language, description_data):
    """
    Return publiccode-specific data that has no dedicated PackageData
    field, preserving it in extra_data rather than dropping it.
    """
    extra_data = {}

    def add(key, value):
        if value not in (None, '', [], {}):
            extra_data[key] = value

    add('publiccode_yml_version', as_str(publiccode_data.get('publiccodeYmlVersion')))
    add('application_suite', as_str(publiccode_data.get('applicationSuite')))
    add('software_type', as_str(publiccode_data.get('softwareType')))
    add('platforms', as_string_list(publiccode_data.get('platforms')))
    add('development_status', as_str(publiccode_data.get('developmentStatus')))
    add('description_language', description_language)
    add('localised_name', as_str(description_data.get('localisedName')))
    add('generic_name', as_str(description_data.get('genericName')))
    add('documentation_url', as_str(description_data.get('documentation')))
    add('api_documentation_url', as_str(description_data.get('apiDocumentation')))
    add('features', as_string_list(description_data.get('features')))
    add('screenshots', as_string_list(description_data.get('screenshots')))
    add('awards', as_string_list(description_data.get('awards')))
    add('logo', as_str(publiccode_data.get('logo')))
    add('roadmap_url', as_str(publiccode_data.get('roadmap')))
    add('is_based_on', as_string_list(publiccode_data.get('isBasedOn')))
    add('intended_audience', as_dict(publiccode_data.get('intendedAudience')))
    add('localisation', as_dict(publiccode_data.get('localisation')))

    supports = []
    for support in as_list(publiccode_data.get('supports')):
        support_id = as_str(as_dict(support).get('id'))
        if support_id:
            supports.append(support_id)
    add('supports', supports)

    legal = as_dict(publiccode_data.get('legal'))
    add('legal_authors_file', as_str(legal.get('authorsFile')))

    maintenance = as_dict(publiccode_data.get('maintenance'))
    add('maintenance_type', as_str(maintenance.get('type')))
    # The contractor "until" date and contact affiliation/phone have no
    # Party field, so keep the raw maintenance entries as well.
    add('maintenance_contractors', as_list(maintenance.get('contractors')))
    add('maintenance_contacts', as_list(maintenance.get('contacts')))

    depends_on = as_dict(publiccode_data.get('dependsOn'))
    add('hardware_dependencies', as_list(depends_on.get('hardware')))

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
    return [item for item in (as_str(item) for item in as_list(value)) if item]
