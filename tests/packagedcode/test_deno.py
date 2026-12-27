#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import os.path

from packagedcode import deno
from packages_test_utils import PackageTester
from scancode_config import REGEN_TEST_FIXTURES

test_data_dir = os.path.join(os.path.dirname(__file__), 'data')


class TestDeno(PackageTester):
    test_data_dir = test_data_dir

    def test_deno_json_is_package_data_file(self):
        test_file = self.get_test_loc('deno/deno.json')
        assert deno.DenoJsonHandler.is_datafile(test_file)

    def test_deno_lock_is_package_data_file(self):
        test_file = self.get_test_loc('deno/deno.lock')
        assert deno.DenoLockHandler.is_datafile(test_file)

    def test_parse_deno_json(self):
        test_loc = self.get_test_loc('deno/deno.json')
        expected_loc = self.get_test_loc('deno/deno.json-expected.json')
        package_data = deno.DenoJsonHandler.parse(test_loc)
        self.check_packages_data(
            package_data, expected_loc, regen=REGEN_TEST_FIXTURES
        )

    def test_parse_deno_lock(self):
        test_loc = self.get_test_loc('deno/deno.lock')
        expected_loc = self.get_test_loc('deno/deno.lock-expected.json')
        package_data = deno.DenoLockHandler.parse(test_loc)
        self.check_packages_data(
            package_data, expected_loc, regen=REGEN_TEST_FIXTURES
        )


def test_parse_specifier():
    assert deno.parse_specifier('jsr:@std/path@^1.0.0') == dict(
        registry='jsr',
        namespace='@std',
        name='path',
        requirement='^1.0.0',
        subpath=None,
    )
    assert deno.parse_specifier('npm:chalk@^5.6.2')['name'] == 'chalk'
    assert deno.parse_specifier('npm:@actions/core@1.11.1') == dict(
        registry='npm',
        namespace='@actions',
        name='core',
        requirement='1.11.1',
        subpath=None,
    )
    assert deno.parse_specifier('npm:lodash@^4.17.21/fp')['subpath'] == 'fp'
    assert deno.parse_specifier('jsr:@std/path/posix')['subpath'] == 'posix'
    assert deno.parse_specifier('npm:chalk')['requirement'] is None
    assert deno.parse_specifier('https://deno.land/std/path/mod.ts') is None
    assert deno.parse_specifier('./local/mod.ts') is None
    assert deno.parse_specifier('node:fs') is None
    assert deno.parse_specifier(None) is None


def test_strip_jsonc_keeps_strings():
    content = '{"url": "https://example.com/a//b", /* comment */ "a": 1,}'
    assert deno.strip_jsonc(content) == (
        '{"url": "https://example.com/a//b",  "a": 1}'
    )


def test_integrity_checksums():
    assert deno.integrity_checksums('jsr', 'abc123') == {'sha256': 'abc123'}
    # base64 for the three bytes 0x01 0x02 0x03
    assert deno.integrity_checksums('npm', 'sha512-AQID') == {
        'sha512': '010203'
    }
    assert deno.integrity_checksums('npm', 'not-a-checksum') == {}
