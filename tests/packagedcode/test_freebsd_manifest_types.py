# SPDX-License-Identifier: Apache-2.0

import json

import pytest

from packagedcode import freebsd


def parse_manifest(tmp_path, data):
    manifest = tmp_path / '+COMPACT_MANIFEST'
    manifest.write_text(data, encoding='utf-8')
    return list(freebsd.CompactManifestHandler.parse(str(manifest), package_only=True))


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
