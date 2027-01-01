# SPDX-License-Identifier: Apache-2.0

import json

import pytest

from packagedcode import freebsd


def parse_manifest(tmp_path, data, package_only=True):
    manifest = tmp_path / '+COMPACT_MANIFEST'
    manifest.write_text(data, encoding='utf-8')
    return list(freebsd.CompactManifestHandler.parse(str(manifest), package_only=package_only))


def test_scalar_license_and_category(tmp_path):
    [package] = parse_manifest(tmp_path, json.dumps({
        'name': 'example', 'version': '1.0',
        'licenses': 'BSD2CLAUSE', 'licenselogic': 'single', 'categories': 'devel',
    }))
    assert package.extracted_license_statement == {
        'licenses': ['BSD2CLAUSE'], 'licenselogic': 'single',
    }
    assert package.keywords == ['devel']


def test_mixed_license_and_category_lists(tmp_path):
    [package] = parse_manifest(tmp_path, json.dumps({
        'name': 'example', 'version': '1.0',
        'licenses': [' MIT ', 5, None, 'BSD2CLAUSE'], 'licenselogic': 'dual',
        'categories': ['devel', False, 'python'],
    }))
    assert package.extracted_license_statement == {
        'licenses': ['MIT', 'BSD2CLAUSE'], 'licenselogic': 'dual',
    }
    assert package.keywords == ['devel', 'python']


@pytest.mark.parametrize('content', ['', 'null', '[]', '"text"'])
def test_non_mapping_manifest_yields_no_package(tmp_path, content):
    assert parse_manifest(tmp_path, content) == []


def test_non_string_fields_are_ignored(tmp_path):
    [package] = parse_manifest(tmp_path, json.dumps({
        'name': ['example'], 'version': 1, 'maintainer': ['a@example.com'],
    }))
    assert not package.name
    assert not package.version
    assert not package.parties


def test_valid_manifest_preserves_lists_and_maintainer(tmp_path):
    [package] = parse_manifest(tmp_path, json.dumps({
        'name': 'example', 'version': '1.0', 'licenses': ['MIT', 'BSD2CLAUSE'],
        'licenselogic': 'dual', 'categories': ['devel', 'python'],
        'maintainer': 'a@example.com',
    }))
    assert package.name == 'example'
    assert package.version == '1.0'
    assert package.extracted_license_statement == {
        'licenses': ['MIT', 'BSD2CLAUSE'], 'licenselogic': 'dual',
    }
    assert package.keywords == ['devel', 'python']
    assert package.parties[0].email == 'a@example.com'


@pytest.mark.parametrize('licenses', ['GPLv2', ['GPLv2']], ids=['scalar', 'list'])
def test_full_parse_detects_scalar_license(tmp_path, licenses):
    # The existing FreeBSD basic fixture establishes the expected GPLv2
    # mapping. Exercise license detection, not just package-only extraction.
    [package] = parse_manifest(tmp_path, json.dumps({
        'name': 'example',
        'version': '1.0',
        'licenses': licenses,
        'licenselogic': 'single',
    }), package_only=False)

    assert package.declared_license_expression == 'gpl-2.0'
    assert package.declared_license_expression_spdx == 'GPL-2.0-only'
    assert package.license_detections


def test_invalid_origin_and_arch_do_not_generate_urls(tmp_path):
    [package] = parse_manifest(tmp_path, json.dumps({
        'name': 'example',
        'version': '1.0',
        'origin': ['devel/example'],
        'arch': {'name': 'freebsd:10:x86:64'},
    }))

    assert not package.code_view_url
    assert not package.download_url


@pytest.mark.parametrize('name, version', [
    (None, '1.0'),
    ('example', None),
    (['example'], '1.0'),
    ('example', 1),
    ('   ', '1.0'),
])
def test_incomplete_package_identity_does_not_generate_download_url(tmp_path, name, version):
    [package] = parse_manifest(tmp_path, json.dumps({
        'name': name,
        'version': version,
        'arch': 'freebsd:10:x86:64',
    }))

    assert not package.download_url
    assert package.qualifiers['arch'] == 'freebsd:10:x86:64'


def test_complete_package_identity_generates_download_url(tmp_path):
    [package] = parse_manifest(tmp_path, json.dumps({
        'name': 'example',
        'version': '1.0',
        'arch': 'freebsd:10:x86:64',
    }))

    assert package.download_url == 'https://pkg.freebsd.org/freebsd:10:x86:64/latest/All/example-1.0.txz'
