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
import json
import os
import re
import shutil

import pytest
import xmltodict
import yaml

from commoncode import testcase as testcase_module
from commoncode.testcase import FileDrivenTesting

from scancode.cli_test_utils import run_scan_click
from scancode.cli_test_utils import run_scan_plain
from scancode_config import REGEN_TEST_FIXTURES


test_env = FileDrivenTesting()
test_env.test_data_dir = os.path.join(os.path.dirname(__file__), 'data')


def _safe_test_path(location, roots=('data', 'temp')):
    """
    Return `location` as a resolved path after verifying it lives under a
    known test directory.
    """
    real = os.path.realpath(location)
    normalized_real = os.path.normcase(real)

    allowed = {
        'data': os.path.realpath(test_env.test_data_dir),
    }

    if 'temp' in roots:
        test_temp_root = testcase_module.test_run_temp_dir
        if test_temp_root:
            allowed['temp'] = os.path.realpath(test_temp_root)

    for name in roots:
        root = allowed.get(name)
        if root:
            normalized_root = os.path.normcase(os.path.realpath(root))
            if (
                normalized_real == normalized_root
                or normalized_real.startswith(normalized_root + os.sep)
            ):
                return real
    raise ValueError(f'unexpected test path outside safe roots: {real}')


def strip_variable_text(rdf_text):
    """
    Return rdf_text stripped from variable parts such as rdf nodeids
    """

    namespace_regex = re.compile('SpdxDocument rdf:about="(.+)#SPDXRef-DOCUMENT"')
    namespace = namespace_regex.search(rdf_text).group(1)
    rdf_text = re.compile(namespace).sub('', rdf_text)

    replace_nid = re.compile('rdf:nodeID="[^\\"]*"').sub
    rdf_text = replace_nid('', rdf_text)

    replace_creation = re.compile(r'<spdx:creationInfo>.*?</spdx:creationInfo>', re.DOTALL).sub
    rdf_text = replace_creation('', rdf_text)

    return rdf_text


def sort_nested(data):
    """
    Return a new ordered and sorted mapping or sequence from a `data` mapping or
    sequence with any nested sequences or mappings sorted recursively.
    """
    seqtypes = list, tuple
    maptypes = dict, dict
    coltypes = seqtypes + maptypes

    if isinstance(data, maptypes):
        new_data = []
        for k, v in data.items():
            if isinstance(v, coltypes):
                v = sort_nested(v)
            new_data.append((k, v))
        return dict(sorted(new_data, key=_sorter))

    elif isinstance(data, seqtypes):
        new_data = []
        for v in data:
            if isinstance(v, coltypes):
                v = sort_nested(v)
            new_data.append(v)
        return sorted(new_data, key=_sorter)


def _sorter(data):
    """
    Return a tree of tuples (type, items sequence) for each items in a nested
    data structure composed of mappings and sequences. Used as a sorting key.
    """
    seqtypes = list, tuple
    maptypes = dict, dict
    coltypes = seqtypes + maptypes

    if isinstance(data, maptypes):
        new_data = []
        for k, v in data.items():
            if isinstance(v, coltypes):
                v = _sorter(v)
            new_data.append((k, v))
        return repr(tuple(sorted(new_data)))

    elif isinstance(data, seqtypes):
        new_data = []
        for v in data:
            if isinstance(v, coltypes):
                v = _sorter(v)
            new_data.append(v)
        return repr(tuple(new_data))
    else:
        return repr(data)


def _clean_spdx_mapping(data, doc_root=None):
    """
    Return plain Python nested data for an SPDX mapping with variable
    document fields removed.
    """
    if not isinstance(data, dict):
        raise ValueError('Expected an SPDX document mapping')

    target = data.get(doc_root) if doc_root else data

    if not isinstance(target, dict):
        raise ValueError(
            f'Expected an SPDX document mapping under {doc_root!r}'
        )

    target.pop('creationInfo', None)
    target.pop('documentNamespace', None)

    return sort_nested(data)


def load_and_clean_rdf(location):
    """
    Return plain Python nested data for the SPDX RDF file at location
    suitable for comparison. The file content is cleaned from variable
    parts such as dates, generated UUIDs and versions

    NOTE: we use plain dicts to avoid ordering issues in XML. the SPDX
    tool and lxml do not seem to return a consistent ordering that is
    needed for tests.
    """
    with io.open(_safe_test_path(location), encoding='utf-8') as co:
        content = co.read()
    content = strip_variable_text(content)
    data = xmltodict.parse(content, dict_constructor=dict)
    return sort_nested(data)


def load_and_clean_tv(location):
    """
    Return a mapping for the SPDX TV file at location suitable for
    comparison. The file content is cleaned from variable parts such as
    dates, generated UUIDs and versions
    """
    with io.open(_safe_test_path(location), encoding='utf-8') as co:
        content = co.read()
    lines = []
    lines_append = lines.append

    dns = 'DocumentNamespace: http://spdx.org/spdxdocs/'

    for line in content.splitlines(False):
        line = line.strip()
        if not line:
            continue
        if line.startswith('LicenseListVersion'):
            continue
        if line.startswith(('Creator: ', 'Created: ',)):
            continue
        if line.startswith(dns):
            # only keep the left side of
            # DocumentNamespace: http://spdx.org/spdxdocs/unicode-ea31be0f-16de-4eab-9fc7-4e3bafb753d3
            line, _, _ = line.partition('-')

        lines_append(line)

    return '\n'.join(lines)


def load_and_clean_json(location):
    with io.open(_safe_test_path(location), encoding='utf-8') as co:
        data = json.load(co)

    return _clean_spdx_mapping(data)


def load_and_clean_yaml(location):
    with io.open(_safe_test_path(location), encoding='utf-8') as co:
        data = yaml.safe_load(co)

    return _clean_spdx_mapping(data)


def load_and_clean_xml(location):
    with io.open(_safe_test_path(location), encoding='utf-8') as co:
        content = co.read()

    data = xmltodict.parse(content, dict_constructor=dict)

    return _clean_spdx_mapping(data, doc_root='Document')


def check_spdx_scan(
    expected_file,
    result_file,
    loader,
    regen=REGEN_TEST_FIXTURES,
):
    """
    Check that expected and result_file are equal.
    Both are compared as normalized data.
    """
    result = loader(result_file)

    if regen:
        safe_result_file = _safe_test_path(result_file, roots=('temp',))
        safe_expected_file = _safe_test_path(expected_file, roots=('data',))

        shutil.copyfile(safe_result_file, safe_expected_file)
        expected = result
    else:
        expected = loader(expected_file)

    assert result == expected


def check_rdf_scan(expected_file, result_file, regen=REGEN_TEST_FIXTURES):
    """
    Check that expected and result_file are equal.
    Both are paths to SPDX RDF XML files, UTF-8 encoded.
    """
    check_spdx_scan(expected_file, result_file, load_and_clean_rdf, regen=regen)


def check_tv_scan(expected_file, result_file, regen=REGEN_TEST_FIXTURES):
    """
    Check that expected and result_file are equal.
    Both are paths to plain SPDX TV text files, UTF-8 encoded.
    """
    check_spdx_scan(expected_file, result_file, load_and_clean_tv, regen=regen)


def check_json_scan(expected_file, result_file, regen=REGEN_TEST_FIXTURES):
    """
    Check that expected and result_file are equal.
    Both are SPDX JSON files, compared as normalized Python dictionaries.
    """
    check_spdx_scan(expected_file, result_file, load_and_clean_json, regen=regen)


def check_yaml_scan(expected_file, result_file, regen=REGEN_TEST_FIXTURES):
    """
    Check that expected and result_file are equal.
    Both are SPDX YAML files, compared as normalized Python dictionaries.
    """
    check_spdx_scan(expected_file, result_file, load_and_clean_yaml, regen=regen)


def check_xml_scan(expected_file, result_file, regen=REGEN_TEST_FIXTURES):
    """
    Check that expected and result_file are equal.
    Both are SPDX XML files, compared as normalized Python dictionaries.
    """
    check_spdx_scan(expected_file, result_file, load_and_clean_xml, regen=regen)


def test_spdx_rdf_basic():
    test_file = test_env.get_test_loc('spdx/simple/test.txt')
    result_file = test_env.get_temp_file('rdf')
    expected_file = test_env.get_test_loc('spdx/simple/expected.rdf')
    run_scan_click([test_file, '-clip', '--spdx-rdf', result_file])
    check_rdf_scan(expected_file, result_file)


def test_spdx_tv_basic():
    test_file = test_env.get_test_loc('spdx/simple/test.txt')
    result_file = test_env.get_temp_file('tv')
    expected_file = test_env.get_test_loc('spdx/simple/expected.tv')
    run_scan_click([test_file, '-clip', '--spdx-tv', result_file])
    check_tv_scan(expected_file, result_file)


def test_spdx_json_basic():
    test_file = test_env.get_test_loc('spdx/simple/test.txt')
    result_file = test_env.get_temp_file('json')
    expected_file = test_env.get_test_loc('spdx/simple/expected.json')
    run_scan_click([test_file, '-clip', '--spdx-json', result_file])
    check_json_scan(expected_file, result_file)


def test_spdx_yaml_basic():
    test_file = test_env.get_test_loc('spdx/simple/test.txt')
    result_file = test_env.get_temp_file('yaml')
    expected_file = test_env.get_test_loc('spdx/simple/expected.yaml')
    run_scan_click([test_file, '-clip', '--spdx-yaml', result_file])
    check_yaml_scan(expected_file, result_file)


def test_spdx_xml_basic():
    test_file = test_env.get_test_loc('spdx/simple/test.txt')
    result_file = test_env.get_temp_file('xml')
    expected_file = test_env.get_test_loc('spdx/simple/expected.xml')
    run_scan_click([test_file, '-clip', '--spdx-xml', result_file])
    check_xml_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_tv_with_known_licenses():
    test_dir = test_env.get_test_loc('spdx/license_known/scan')
    result_file = test_env.get_temp_file('tv')
    expected_file = test_env.get_test_loc('spdx/license_known/expected.tv')
    run_scan_click([test_dir, '-clip', '--spdx-tv', result_file])
    check_tv_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_rdf_with_known_licenses():
    test_dir = test_env.get_test_loc('spdx/license_known/scan')
    result_file = test_env.get_temp_file('rdf')
    expected_file = test_env.get_test_loc('spdx/license_known/expected.rdf')
    run_scan_click([test_dir, '-clip', '--spdx-rdf', result_file])
    check_rdf_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_json_with_known_licenses():
    test_dir = test_env.get_test_loc('spdx/license_known/scan')
    result_file = test_env.get_temp_file('json')
    expected_file = test_env.get_test_loc('spdx/license_known/expected.json')
    run_scan_click([test_dir, '-clip', '--spdx-json', result_file])
    check_json_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_yaml_with_known_licenses():
    test_dir = test_env.get_test_loc('spdx/license_known/scan')
    result_file = test_env.get_temp_file('yaml')
    expected_file = test_env.get_test_loc('spdx/license_known/expected.yaml')
    run_scan_click([test_dir, '-clip', '--spdx-yaml', result_file])
    check_yaml_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_xml_with_known_licenses():
    test_dir = test_env.get_test_loc('spdx/license_known/scan')
    result_file = test_env.get_temp_file('xml')
    expected_file = test_env.get_test_loc('spdx/license_known/expected.xml')
    run_scan_click([test_dir, '-clip', '--spdx-xml', result_file])
    check_xml_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_tv_with_license_ref():
    test_dir = test_env.get_test_loc('spdx/license_ref/scan')
    result_file = test_env.get_temp_file('tv')
    expected_file = test_env.get_test_loc('spdx/license_ref/expected.tv')
    run_scan_click([test_dir, '-clip', '--spdx-tv', result_file])
    check_tv_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_rdf_with_license_ref():
    test_dir = test_env.get_test_loc('spdx/license_ref/scan')
    result_file = test_env.get_temp_file('rdf')
    expected_file = test_env.get_test_loc('spdx/license_ref/expected.rdf')
    run_scan_click([test_dir, '-clip', '--spdx-rdf', result_file])
    check_rdf_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_json_with_license_ref():
    test_dir = test_env.get_test_loc('spdx/license_ref/scan')
    result_file = test_env.get_temp_file('json')
    expected_file = test_env.get_test_loc('spdx/license_ref/expected.json')
    run_scan_click([test_dir, '-clip', '--spdx-json', result_file])
    check_json_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_yaml_with_license_ref():
    test_dir = test_env.get_test_loc('spdx/license_ref/scan')
    result_file = test_env.get_temp_file('yaml')
    expected_file = test_env.get_test_loc('spdx/license_ref/expected.yaml')
    run_scan_click([test_dir, '-clip', '--spdx-yaml', result_file])
    check_yaml_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_xml_with_license_ref():
    test_dir = test_env.get_test_loc('spdx/license_ref/scan')
    result_file = test_env.get_temp_file('xml')
    expected_file = test_env.get_test_loc('spdx/license_ref/expected.xml')
    run_scan_click([test_dir, '-clip', '--spdx-xml', result_file])
    check_xml_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_tv_with_known_licenses_with_text():
    test_dir = test_env.get_test_loc('spdx/license_known/scan')
    result_file = test_env.get_temp_file('tv')
    expected_file = test_env.get_test_loc('spdx/license_known/expected_with_text.tv')
    run_scan_click(['-clip', '--license-text', test_dir, '--spdx-tv', result_file])
    check_tv_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_rdf_with_known_licenses_with_text():
    test_dir = test_env.get_test_loc('spdx/license_known/scan')
    result_file = test_env.get_temp_file('rdf')
    expected_file = test_env.get_test_loc('spdx/license_known/expected_with_text.rdf')
    run_scan_click(['-clip', '--license-text', test_dir, '--spdx-rdf', result_file])
    check_rdf_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_json_with_known_licenses_with_text():
    test_dir = test_env.get_test_loc('spdx/license_known/scan')
    result_file = test_env.get_temp_file('json')
    expected_file = test_env.get_test_loc('spdx/license_known/expected_with_text.json')
    run_scan_click(['-clip', '--license-text', test_dir, '--spdx-json', result_file])
    check_json_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_yaml_with_known_licenses_with_text():
    test_dir = test_env.get_test_loc('spdx/license_known/scan')
    result_file = test_env.get_temp_file('yaml')
    expected_file = test_env.get_test_loc('spdx/license_known/expected_with_text.yaml')
    run_scan_click(['-clip', '--license-text', test_dir, '--spdx-yaml', result_file])
    check_yaml_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_xml_with_known_licenses_with_text():
    test_dir = test_env.get_test_loc('spdx/license_known/scan')
    result_file = test_env.get_temp_file('xml')
    expected_file = test_env.get_test_loc('spdx/license_known/expected_with_text.xml')
    run_scan_click(['-clip', '--license-text', test_dir, '--spdx-xml', result_file])
    check_xml_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_tv_with_license_ref_with_text():
    test_dir = test_env.get_test_loc('spdx/license_ref/scan')
    result_file = test_env.get_temp_file('tv')
    expected_file = test_env.get_test_loc('spdx/license_ref/expected_with_text.tv')
    run_scan_click(['-clip', '--license-text', test_dir, '--spdx-tv', result_file])
    check_tv_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_rdf_with_license_ref_with_text():
    test_dir = test_env.get_test_loc('spdx/license_ref/scan')
    result_file = test_env.get_temp_file('rdf')
    expected_file = test_env.get_test_loc('spdx/license_ref/expected_with_text.rdf')
    run_scan_click(['-clip', '--license-text', test_dir, '--spdx-rdf', result_file])
    check_rdf_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_json_with_license_ref_with_text():
    test_dir = test_env.get_test_loc('spdx/license_ref/scan')
    result_file = test_env.get_temp_file('json')
    expected_file = test_env.get_test_loc('spdx/license_ref/expected_with_text.json')
    run_scan_click(['-clip', '--license-text', test_dir, '--spdx-json', result_file])
    check_json_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_yaml_with_license_ref_with_text():
    test_dir = test_env.get_test_loc('spdx/license_ref/scan')
    result_file = test_env.get_temp_file('yaml')
    expected_file = test_env.get_test_loc('spdx/license_ref/expected_with_text.yaml')
    run_scan_click(['-clip', '--license-text', test_dir, '--spdx-yaml', result_file])
    check_yaml_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_xml_with_license_ref_with_text():
    test_dir = test_env.get_test_loc('spdx/license_ref/scan')
    result_file = test_env.get_temp_file('xml')
    expected_file = test_env.get_test_loc('spdx/license_ref/expected_with_text.xml')
    run_scan_click(['-clip', '--license-text', test_dir, '--spdx-xml', result_file])
    check_xml_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_tv_tree():
    test_dir = test_env.get_test_loc('spdx/tree/scan')
    result_file = test_env.get_temp_file('tv')
    expected_file = test_env.get_test_loc('spdx/tree/expected.tv')
    run_scan_click(['-clip', test_dir, '--spdx-tv', result_file])
    check_tv_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_rdf_tree():
    test_dir = test_env.get_test_loc('spdx/tree/scan')
    result_file = test_env.get_temp_file('rdf')
    expected_file = test_env.get_test_loc('spdx/tree/expected.rdf')
    run_scan_click(['-clip', test_dir, '--spdx-rdf', result_file])
    check_rdf_scan(expected_file, result_file)


def test_get_license_units_keeps_license_with_exception_together():
    # See https://github.com/aboutcode-org/scancode-toolkit/issues/5546
    from license_expression import Licensing
    from formattedcode.output_spdx import get_license_units

    licensing = Licensing()
    expression = licensing.parse(
        'gpl-2.0 WITH mysql-linking-exception-2018 '
        'AND (mit OR gpl-2.0) '
        'AND gpl-2.0 WITH universal-foss-exception-1.0 '
        'AND mit'
    )
    results = [str(unit) for unit in get_license_units(expression)]
    expected = [
        'gpl-2.0 WITH mysql-linking-exception-2018',
        'mit',
        'gpl-2.0',
        'gpl-2.0 WITH universal-foss-exception-1.0',
    ]
    assert results == expected


def test_get_license_units_with_single_license():
    from license_expression import Licensing
    from formattedcode.output_spdx import get_license_units

    licensing = Licensing()
    results = [str(unit) for unit in get_license_units(licensing.parse('mit'))]
    assert results == ['mit']


@pytest.mark.scanslow
def test_spdx_tv_with_license_exception():
    # See https://github.com/aboutcode-org/scancode-toolkit/issues/5546
    test_dir = test_env.get_test_loc('spdx/license_exception/scan')
    result_file = test_env.get_temp_file('tv')
    expected_file = test_env.get_test_loc('spdx/license_exception/expected.tv')
    run_scan_click([test_dir, '-clip', '--spdx-tv', result_file])
    check_tv_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_json_with_license_exception():
    test_dir = test_env.get_test_loc('spdx/license_exception/scan')
    result_file = test_env.get_temp_file('json')
    expected_file = test_env.get_test_loc('spdx/license_exception/expected.json')
    run_scan_click([test_dir, '-clip', '--spdx-json', result_file])
    check_json_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_tv_with_license_exception_has_valid_license_expressions():
    # A detected "license WITH exception" must not be split into a license and
    # a standalone exception, which spdx-tools rejects as invalid SPDX.
    # See https://github.com/aboutcode-org/scancode-toolkit/issues/5546
    from spdx_tools.spdx.parser.parse_anything import parse_file
    from spdx_tools.spdx.validation.license_expression_validator import (
        validate_license_expressions,
    )

    test_dir = test_env.get_test_loc('spdx/license_exception/scan')
    result_file = test_env.get_temp_file('spdx')
    run_scan_click([test_dir, '-clip', '--spdx-tv', result_file])

    document = parse_file(result_file)
    messages = []
    for package in document.packages:
        messages.extend(validate_license_expressions(
            package.license_info_from_files, document, package.spdx_id
        ))
    for spdx_file in document.files:
        messages.extend(validate_license_expressions(
            spdx_file.license_info_in_file, document, spdx_file.spdx_id
        ))
    assert [m.validation_message for m in messages] == []

    license_info_in_file = [str(lic) for lic in document.files[0].license_info_in_file]
    assert license_info_in_file == [
        'GPL-2.0-only WITH LicenseRef-scancode-mysql-linking-exception-2018'
    ]


@pytest.mark.scanslow
def test_spdx_json_tree():
    test_dir = test_env.get_test_loc('spdx/tree/scan')
    result_file = test_env.get_temp_file('json')
    expected_file = test_env.get_test_loc('spdx/tree/expected.json')
    run_scan_click(['-clip', test_dir, '--spdx-json', result_file])
    check_json_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_yaml_tree():
    test_dir = test_env.get_test_loc('spdx/tree/scan')
    result_file = test_env.get_temp_file('yaml')
    expected_file = test_env.get_test_loc('spdx/tree/expected.yaml')
    run_scan_click(['-clip', test_dir, '--spdx-yaml', result_file])
    check_yaml_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_xml_tree():
    test_dir = test_env.get_test_loc('spdx/tree/scan')
    result_file = test_env.get_temp_file('xml')
    expected_file = test_env.get_test_loc('spdx/tree/expected.xml')
    run_scan_click(['-clip', test_dir, '--spdx-xml', result_file])
    check_xml_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_tv_with_unicode_license_text_does_not_fail():
    test_file = test_env.get_test_loc('spdx/unicode/et131x.h')
    result_file = test_env.get_temp_file('tv')
    expected_file = test_env.get_test_loc('spdx/unicode/expected.tv')
    args = ['--license', '--copyright', '--info', '--strip-root', '--license-text',
            test_file, '--spdx-tv', result_file]
    run_scan_plain(args)
    check_tv_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_rdf_with_unicode_license_text_does_not_fail():
    test_file = test_env.get_test_loc('spdx/unicode/et131x.h')
    result_file = test_env.get_temp_file('rdf')
    expected_file = test_env.get_test_loc('spdx/unicode/expected.rdf')
    args = ['--license', '--copyright', '--info', '--strip-root',
            '--license-text', test_file, '--spdx-rdf', result_file]
    run_scan_plain(args)
    check_rdf_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_json_with_unicode_license_text_does_not_fail():
    test_file = test_env.get_test_loc('spdx/unicode/et131x.h')
    result_file = test_env.get_temp_file('json')
    expected_file = test_env.get_test_loc('spdx/unicode/expected.json')
    args = [
        '--license', '--copyright', '--info', '--strip-root',
        '--license-text', test_file, '--spdx-json', result_file,
    ]
    run_scan_plain(args)
    check_json_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_yaml_with_unicode_license_text_does_not_fail():
    test_file = test_env.get_test_loc('spdx/unicode/et131x.h')
    result_file = test_env.get_temp_file('yaml')
    expected_file = test_env.get_test_loc('spdx/unicode/expected.yaml')
    args = [
        '--license', '--copyright', '--info', '--strip-root',
        '--license-text', test_file, '--spdx-yaml', result_file,
    ]
    run_scan_plain(args)
    check_yaml_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_xml_with_unicode_license_text_does_not_fail():
    test_file = test_env.get_test_loc('spdx/unicode/et131x.h')
    result_file = test_env.get_temp_file('xml')
    expected_file = test_env.get_test_loc('spdx/unicode/expected.xml')
    args = [
        '--license', '--copyright', '--info', '--strip-root',
        '--license-text', test_file, '--spdx-xml', result_file,
    ]
    run_scan_plain(args)
    check_xml_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_rdf_with_or_later_license_does_not_fail():
    test_file = test_env.get_test_loc('spdx/or_later/test.java')
    result_file = test_env.get_temp_file('rdf')
    expected_file = test_env.get_test_loc('spdx/or_later/expected.rdf')
    args = ['--license', '--copyright', '--info', '--strip-root',
            '--license-text', test_file, '--spdx-rdf', result_file]
    run_scan_plain(args)
    check_rdf_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_json_with_or_later_license_does_not_fail():
    test_file = test_env.get_test_loc('spdx/or_later/test.java')
    result_file = test_env.get_temp_file('json')
    expected_file = test_env.get_test_loc('spdx/or_later/expected.json')
    args = [
        '--license', '--copyright', '--info', '--strip-root',
        '--license-text', test_file, '--spdx-json', result_file,
    ]
    run_scan_plain(args)
    check_json_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_yaml_with_or_later_license_does_not_fail():
    test_file = test_env.get_test_loc('spdx/or_later/test.java')
    result_file = test_env.get_temp_file('yaml')
    expected_file = test_env.get_test_loc('spdx/or_later/expected.yaml')
    args = [
        '--license', '--copyright', '--info', '--strip-root',
        '--license-text', test_file, '--spdx-yaml', result_file,
    ]
    run_scan_plain(args)
    check_yaml_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_xml_with_or_later_license_does_not_fail():
    test_file = test_env.get_test_loc('spdx/or_later/test.java')
    result_file = test_env.get_temp_file('xml')
    expected_file = test_env.get_test_loc('spdx/or_later/expected.xml')
    args = [
        '--license', '--copyright', '--info', '--strip-root',
        '--license-text', test_file, '--spdx-xml', result_file,
    ]
    run_scan_plain(args)
    check_xml_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_tv_with_empty_scan():
    test_file = test_env.get_test_loc('spdx/empty/scan')
    result_file = test_env.get_temp_file('spdx.tv')
    expected_file = test_env.get_test_loc('spdx/empty/expected.tv')
    args = ['--license', '--strip-root', '--info', '--only-findings', test_file, '--spdx-tv', result_file]
    run_scan_plain(args)
    check_tv_scan(expected_file, result_file, regen=REGEN_TEST_FIXTURES)


@pytest.mark.scanslow
def test_spdx_rdf_with_empty_scan():
    test_file = test_env.get_test_loc('spdx/empty/scan')
    result_file = test_env.get_temp_file('spdx.rdf')
    expected_file = test_env.get_test_loc('spdx/empty/expected.rdf')
    args = ['--license', '--strip-root', '--info', '--only-findings', test_file, '--spdx-rdf', result_file]
    run_scan_plain(args)
    check_rdf_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_json_with_empty_scan():
    test_file = test_env.get_test_loc('spdx/empty/scan')
    result_file = test_env.get_temp_file('json')
    expected_file = test_env.get_test_loc('spdx/empty/expected.json')
    args = ['--license', '--strip-root', '--info', '--only-findings', test_file, '--spdx-json', result_file]
    run_scan_plain(args)
    check_json_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_yaml_with_empty_scan():
    test_file = test_env.get_test_loc('spdx/empty/scan')
    result_file = test_env.get_temp_file('yaml')
    expected_file = test_env.get_test_loc('spdx/empty/expected.yaml')
    args = ['--license', '--strip-root', '--info', '--only-findings', test_file, '--spdx-yaml', result_file]
    run_scan_plain(args)
    check_yaml_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_spdx_xml_with_empty_scan():
    test_file = test_env.get_test_loc('spdx/empty/scan')
    result_file = test_env.get_temp_file('xml')
    expected_file = test_env.get_test_loc('spdx/empty/expected.xml')
    args = ['--license', '--strip-root', '--info', '--only-findings', test_file, '--spdx-xml', result_file]
    run_scan_plain(args)
    check_xml_scan(expected_file, result_file)


@pytest.mark.scanslow
def test_output_spdx_rdf_can_handle_non_ascii_paths():
    test_file = test_env.get_test_loc('spdx/unicode.json')
    result_file = test_env.get_temp_file(extension='spdx', file_name='test_spdx')
    run_scan_click(['--from-json', test_file, '--spdx-rdf', result_file])
    with io.open(_safe_test_path(result_file, roots=('temp',)), encoding='utf-8') as res:
        results = res.read()
    assert 'han/据.svg' in results


def test_output_spdx_tv_can_handle_non_ascii_paths():
    test_file = test_env.get_test_loc('spdx/unicode.json')
    result_file = test_env.get_temp_file(extension='spdx', file_name='test_spdx')
    run_scan_click(['--from-json', test_file, '--spdx-tv', result_file])
    with io.open(_safe_test_path(result_file, roots=('temp',)), encoding='utf-8') as res:
        results = res.read()
    assert 'han/据.svg' in results


def test_output_spdx_json_can_handle_non_ascii_paths():
    test_file = test_env.get_test_loc('spdx/unicode.json')
    result_file = test_env.get_temp_file(extension='json', file_name='test_spdx')
    run_scan_click(['--from-json', test_file, '--spdx-json', result_file])

    with io.open(_safe_test_path(result_file, roots=('temp',)), encoding='utf-8') as res:
        data = json.load(res)

    assert any(
        'han/据.svg' in file_data.get('fileName', '')
        for file_data in data.get('files', [])
    )


def test_output_spdx_yaml_can_handle_non_ascii_paths():
    test_file = test_env.get_test_loc('spdx/unicode.json')
    result_file = test_env.get_temp_file('yaml')
    run_scan_click(['--from-json', test_file, '--spdx-yaml', result_file])

    with io.open(_safe_test_path(result_file, roots=('temp',)), encoding='utf-8') as res:
        data = yaml.safe_load(res)

    assert any(
        'han/据.svg' in file_data.get('fileName', '')
        for file_data in data.get('files', [])
    )


def test_output_spdx_xml_can_handle_non_ascii_paths():
    test_file = test_env.get_test_loc('spdx/unicode.json')
    result_file = test_env.get_temp_file('xml')
    run_scan_click(['--from-json', test_file, '--spdx-xml', result_file])
    with io.open(_safe_test_path(result_file, roots=('temp',)), encoding='utf-8') as res:
        results = res.read()
    assert 'han/据.svg' in results


def test_output_spdx_tv_sha1_of_empty_file():
    test_dir = test_env.get_test_loc('spdx/empty/scan/somefile')
    result_file = test_env.get_temp_file(extension='spdx', file_name='test_spdx')
    run_scan_click([test_dir, '-clip', '--spdx-tv', result_file])
    with io.open(_safe_test_path(result_file, roots=('temp',)), encoding='utf-8') as res:
        results = res.read()
    assert 'FileChecksum: SHA1: da39a3ee5e6b4b0d3255bfef95601890afd80709' in results


def test_output_spdx_rdf_sha1_of_empty_file():
    test_dir = test_env.get_test_loc('spdx/empty/scan/somefile')
    result_file = test_env.get_temp_file('rdf')
    run_scan_click([test_dir, '-clip', '--spdx-rdf', result_file])
    with io.open(_safe_test_path(result_file, roots=('temp',)), encoding='utf-8') as res:
        results = res.read()
    assert 'da39a3ee5e6b4b0d3255bfef95601890afd80709' in results


def test_output_spdx_json_sha1_of_empty_file():
    test_dir = test_env.get_test_loc('spdx/empty/scan/somefile')
    result_file = test_env.get_temp_file('json')
    run_scan_click([test_dir, '-clip', '--spdx-json', result_file])
    with io.open(_safe_test_path(result_file, roots=('temp',)), encoding='utf-8') as res:
        results = res.read()
    assert 'da39a3ee5e6b4b0d3255bfef95601890afd80709' in results


def test_output_spdx_yaml_sha1_of_empty_file():
    test_dir = test_env.get_test_loc('spdx/empty/scan/somefile')
    result_file = test_env.get_temp_file('yaml')
    run_scan_click([test_dir, '-clip', '--spdx-yaml', result_file])
    with io.open(_safe_test_path(result_file, roots=('temp',)), encoding='utf-8') as res:
        results = res.read()
    assert 'da39a3ee5e6b4b0d3255bfef95601890afd80709' in results


def test_output_spdx_xml_sha1_of_empty_file():
    test_dir = test_env.get_test_loc('spdx/empty/scan/somefile')
    result_file = test_env.get_temp_file('xml')
    run_scan_click([test_dir, '-clip', '--spdx-xml', result_file])
    with io.open(_safe_test_path(result_file, roots=('temp',)), encoding='utf-8') as res:
        results = res.read()
    assert 'da39a3ee5e6b4b0d3255bfef95601890afd80709' in results
