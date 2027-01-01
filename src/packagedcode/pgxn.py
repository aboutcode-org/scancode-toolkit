#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import functools
import io
import json

from commoncode import filetype
from license_expression import LicenseSymbolLike
from packageurl import PackageURL

from packagedcode import models
from packagedcode.utils import parse_maintainer_name_email

"""
Handle PGXN (PostgreSQL Extension Network) distribution metadata manifests.
See https://pgxn.org/meta/spec.txt
"""

# Official PGXN Meta Spec v1.0.0 license string shortcuts mapped to ScanCode license expressions.
PGXN_LICENSE_BY_STRING = {
    'agpl_3': 'agpl-3.0',
    'apache_1_1': 'apache-1.1',
    'apache_2_0': 'apache-2.0',
    'artistic_1': 'artistic-perl-1.0',
    'artistic_2': 'artistic-2.0',
    'bsd': 'bsd-new',
    'freebsd': 'bsd-simplified',
    'gfdl_1_2': 'gfdl-1.2',
    'gfdl_1_3': 'gfdl-1.3',
    'gpl_1': 'gpl-1.0',
    'gpl_2': 'gpl-2.0',
    'gpl_3': 'gpl-3.0',
    'lgpl_2_1': 'lgpl-2.1',
    'lgpl_3_0': 'lgpl-3.0',
    'mit': 'mit',
    'mozilla_1_0': 'mpl-1.0',
    'mozilla_1_1': 'mpl-1.1',
    'openssl': 'openssl',
    'perl_5': 'artistic-perl-1.0 OR gpl-1.0-plus',
    'postgresql': 'postgresql',
    'qpl_1_0': 'qpl-1.0',
    'ssleay': 'ssleay',
    'sun': 'sun-sissl-1.0',
    'zlib': 'zlib',
    'open_source': 'free-unknown',
    'restricted': 'proprietary-license',
    'unrestricted': 'free-unknown',
    'unknown': 'unknown',
}


def is_pgxn_meta_json(location):
    """
    Return True if ``location`` points to a PGXN META.json manifest (and not a
    CPAN Perl META.json manifest).
    """
    try:
        with io.open(location, encoding='utf-8') as loc:
            data = json.load(loc)
    except (OSError, ValueError, TypeError):
        return False

    if not isinstance(data, dict):
        return False

    meta_spec = data.get('meta-spec')
    if isinstance(meta_spec, dict):
        spec_url = str(meta_spec.get('url') or '').lower()
        if 'pgxn.org' in spec_url:
            return True
        if 'cpan' in spec_url:
            return False

    provides = data.get('provides')
    if isinstance(provides, dict):
        files = [
            str(entry.get('file') or '').strip().lower()
            for entry in provides.values()
            if isinstance(entry, dict)
        ]
        if any(f.endswith('.sql') for f in files):
            return True
        if any(f.endswith('.pm') for f in files):
            return False

    prereqs = data.get('prereqs')
    if isinstance(prereqs, dict):
        dep_names = {
            str(dep).strip().lower()
            for rels in prereqs.values()
            if isinstance(rels, dict)
            for deps in rels.values()
            if isinstance(deps, dict)
            for dep in deps
        }
        if dep_names & {'postgresql', 'plpgsql'}:
            return True
        if 'perl' in dep_names:
            return False

    lic = data.get('license')
    if isinstance(lic, dict) and any('postgresql' in str(k).lower() for k in lic):
        return True
    if isinstance(lic, str) and lic.strip().lower() == 'postgresql':
        return True

    return False


def _clean_str(value):
    if isinstance(value, str):
        value = value.strip()
        if value:
            return value
    return None


def _clean_str_list(value):
    if isinstance(value, str):
        cleaned = _clean_str(value)
        return [cleaned] if cleaned else []
    if isinstance(value, list):
        return [s for item in value if (s := _clean_str(item))]
    return []


def _parse_prereqs(prereqs, package_type):
    dependencies = []
    if not isinstance(prereqs, dict):
        return dependencies

    for phase, rels in prereqs.items():
        if not isinstance(rels, dict):
            continue
        phase_key = str(phase).strip()
        for rel, deps in rels.items():
            if not isinstance(deps, dict):
                continue
            rel_key = str(rel).strip()
            scope = f'{phase_key}:{rel_key}' if phase_key and rel_key else (phase_key or rel_key or None)
            is_runtime = phase_key == 'runtime' and rel_key != 'conflicts'
            is_optional = rel_key != 'requires' or phase_key != 'runtime'
            for dep_name, ver_range in deps.items():
                dep_name_clean = _clean_str(dep_name)
                if not dep_name_clean:
                    continue
                req = None if ver_range is None else str(ver_range).strip()
                is_pinned = bool(
                    req
                    and req != '0'
                    and not any(op in req for op in ('<', '>', '=', '!', ','))
                )
                purl = PackageURL(
                    type=package_type,
                    name=dep_name_clean,
                    version=req if is_pinned else None,
                ).to_string()
                dependencies.append(
                    models.DependentPackage(
                        purl=purl,
                        extracted_requirement=req or None,
                        scope=scope,
                        is_runtime=is_runtime,
                        is_optional=is_optional,
                        is_pinned=is_pinned,
                    )
                )
    return dependencies


class PgxnMetaJsonHandler(models.DatafileHandler):
    datasource_id = 'pgxn_meta_json'
    path_patterns = ('*/META.json',)
    default_package_type = 'pgxn'
    default_primary_language = 'SQL'
    description = 'PostgreSQL extension PGXN META.json'
    documentation_url = 'https://pgxn.org/meta/spec.txt'

    @classmethod
    def is_datafile(cls, location, filetypes=tuple(), _bare_filename=False):
        if not super().is_datafile(location, filetypes=filetypes, _bare_filename=_bare_filename):
            return False
        return filetype.is_file(location) and is_pgxn_meta_json(location)

    @classmethod
    def _parse(cls, json_data, package_only=False):
        if not isinstance(json_data, dict):
            return

        name = _clean_str(json_data.get('name'))
        version = _clean_str(json_data.get('version'))

        abstract = _clean_str(json_data.get('abstract'))
        long_desc = _clean_str(json_data.get('description'))
        if abstract and long_desc:
            description = long_desc if long_desc.startswith(abstract) else f'{abstract}\n{long_desc}'
        else:
            description = long_desc or abstract

        parties = []
        for maint in _clean_str_list(json_data.get('maintainer')):
            maint_name, maint_email = parse_maintainer_name_email(maint)
            parties.append(
                models.Party(
                    type=models.party_person,
                    role='maintainer',
                    name=maint_name or None,
                    email=maint_email or None,
                )
            )

        resources = json_data.get('resources') if isinstance(json_data.get('resources'), dict) else {}
        homepage_url = _clean_str(resources.get('homepage'))

        bugtracker = resources.get('bugtracker') if isinstance(resources.get('bugtracker'), dict) else {}
        bug_tracking_url = _clean_str(bugtracker.get('web'))
        if not bug_tracking_url:
            mailto = _clean_str(bugtracker.get('mailto'))
            if mailto:
                bug_tracking_url = f'mailto:{mailto}'

        repository = resources.get('repository') if isinstance(resources.get('repository'), dict) else {}
        code_view_url = _clean_str(repository.get('web'))
        repo_url = _clean_str(repository.get('url'))
        repo_type = _clean_str(repository.get('type'))
        if (
            repo_url
            and repo_type
            and not repo_url.startswith(f'{repo_type}://')
            and '+' not in repo_url.split('://')[0]
        ):
            vcs_url = f'{repo_type}+{repo_url}'
        else:
            vcs_url = repo_url

        dist = name.lower() if name else None
        repository_homepage_url = f'https://pgxn.org/dist/{dist}/' if dist else None
        api_data_url = f'https://api.pgxn.org/dist/{dist}/{version}/META.json' if (dist and version) else None
        download_url = (
            f'https://api.pgxn.org/dist/{dist}/{version}/{dist}-{version}.zip'
            if (dist and version)
            else None
        )

        extra_data = {}
        for key in ('provides', 'release_status', 'generated_by', 'no_index', 'meta-spec'):
            val = json_data.get(key)
            if val:
                extra_data[key] = val

        package_data = models.PackageData(
            datasource_id=cls.datasource_id,
            type=cls.default_package_type,
            primary_language=cls.default_primary_language,
            name=name,
            version=version,
            description=description,
            parties=parties,
            keywords=_clean_str_list(json_data.get('tags')),
            homepage_url=homepage_url,
            bug_tracking_url=bug_tracking_url,
            code_view_url=code_view_url,
            vcs_url=vcs_url,
            download_url=download_url,
            repository_homepage_url=repository_homepage_url,
            repository_download_url=download_url,
            api_data_url=api_data_url,
            extracted_license_statement=json_data.get('license') or None,
            dependencies=_parse_prereqs(json_data.get('prereqs'), cls.default_package_type),
            extra_data=extra_data,
        )

        if not package_only:
            cls.populate_license_fields(package_data)
        else:
            package_data.normalize_extracted_license_statement()

        return package_data

    @classmethod
    def parse(cls, location, package_only=False):
        with io.open(location, encoding='utf-8') as loc:
            json_data = json.load(loc)

        package_data = cls._parse(json_data, package_only=package_only)
        if package_data:
            yield package_data

    @staticmethod
    def get_license_detections_and_expression(package_data):
        from packagedcode.licensing import get_license_detections_and_expression
        from packagedcode.licensing import get_license_detections_for_extracted_license_statement
        from packagedcode.licensing import get_mapping_and_expression_from_detections

        stmt = package_data.extracted_license_statement
        if not stmt:
            return [], None

        expression_symbols = _get_pgxn_expression_symbols()

        def _detect_token(token, fallback_text=None):
            mapped = PGXN_LICENSE_BY_STRING.get(str(token).strip().lower())
            if mapped:
                return get_license_detections_for_extracted_license_statement(
                    mapped,
                    expression_symbols=expression_symbols,
                )
            dets = get_license_detections_for_extracted_license_statement(
                token,
                expression_symbols=expression_symbols,
            )
            if dets or not fallback_text:
                return dets
            return get_license_detections_for_extracted_license_statement(
                fallback_text,
                expression_symbols=expression_symbols,
            )

        if isinstance(stmt, dict):
            detections = []
            for lic_name, lic_url in stmt.items():
                detections.extend(_detect_token(lic_name, lic_url))
            if detections:
                return get_mapping_and_expression_from_detections(
                    license_detections=detections,
                    relation='AND',
                )
            return get_license_detections_and_expression(
                stmt,
                expression_symbols=expression_symbols,
            )

        if isinstance(stmt, list):
            detections = []
            for entry in stmt:
                detections.extend(_detect_token(entry))
            if detections:
                return get_mapping_and_expression_from_detections(
                    license_detections=detections,
                    relation='AND',
                )
            return get_license_detections_and_expression(
                stmt,
                expression_symbols=expression_symbols,
            )

        if isinstance(stmt, str):
            mapped = PGXN_LICENSE_BY_STRING.get(stmt.strip().lower(), stmt)
            return get_license_detections_and_expression(
                mapped,
                expression_symbols=expression_symbols,
            )

        return get_license_detections_and_expression(
            stmt,
            expression_symbols=expression_symbols,
        )


@functools.lru_cache(maxsize=1)
def _get_pgxn_expression_symbols():
    """
    Build symbol mapping combining SPDX symbols with ScanCode license keys so
    all PGXN Meta Spec v1.0.0 license string shortcuts resolve accurately.
    """
    from licensedcode.cache import get_licenses_db
    from licensedcode.cache import get_spdx_symbols

    symbols = dict(get_spdx_symbols())
    for key, lic in get_licenses_db().items():
        symbols[key.lower()] = LicenseSymbolLike(lic)
    return symbols
