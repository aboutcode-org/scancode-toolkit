#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import os.path
from unittest.mock import patch

from packagedcode import pubspec
from packages_test_utils  import build_tests
from packages_test_utils import PackageTester
from scancode_config import REGEN_TEST_FIXTURES

test_data_dir = os.path.join(os.path.dirname(__file__), 'data')


class TestPubspecDatadriven(PackageTester):
    test_data_dir = test_data_dir

    def test_pubspec_lock_is_package_data_file(self):
        test_file = self.get_test_loc('pubspec/locks/dart-pubspec.lock')
        assert pubspec.DartPubspecLockHandler.is_datafile(test_file)

    def test_pubspec_yaml_is_package_data_file(self):
        test_file = self.get_test_loc('pubspec/specs/authors-pubspec.yaml')
        assert pubspec.DartPubspecYamlHandler.is_datafile(test_file)

    def test_parse_lock(self):
        test_loc = self.get_test_loc('pubspec/mini-pubspec.lock')
        expected_loc = self.get_test_loc('pubspec/mini-pubspec.lock-expected.json')
        package_data = pubspec.DartPubspecLockHandler.parse(test_loc)
        self.check_packages_data(package_data, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_pubspec_yaml_reads_utf8(self):
        test_file = self.get_temp_file('pubspec.yaml')
        description = 'It\u2019s \u65e5\u672c\u8a9e'
        with open(test_file, 'w', encoding='utf-8') as out:
            out.write(f'name: utf8_demo\ndescription: "{description}"\n')

        real_open = open

        def open_with_cp1252_default(file, mode='r', *args, **kwargs):
            if 'b' not in mode and 'encoding' not in kwargs:
                kwargs['encoding'] = 'cp1252'
            return real_open(file, mode, *args, **kwargs)

        with patch('builtins.open', side_effect=open_with_cp1252_default):
            packages = list(pubspec.DartPubspecYamlHandler.parse(test_file))

        assert len(packages) == 1
        assert packages[0].description == description

    def test_parse_pubspec_lock_reads_utf8(self):
        test_file = self.get_temp_file('pubspec.lock')
        content = (
            '# \u3081\n'
            'packages:\n'
            '  demo:\n'
            '    dependency: "direct main"\n'
            '    source: hosted\n'
            '    version: "1.0.0"\n'
        )
        with open(test_file, 'w', encoding='utf-8') as out:
            out.write(content)

        real_open = open

        def open_with_cp1252_default(file, mode='r', *args, **kwargs):
            if 'b' not in mode and 'encoding' not in kwargs:
                kwargs['encoding'] = 'cp1252'
            return real_open(file, mode, *args, **kwargs)

        with patch('builtins.open', side_effect=open_with_cp1252_default):
            packages = list(pubspec.DartPubspecLockHandler.parse(test_file))

        assert len(packages) == 1


def pub_tester(location,):
    manifests = []
    for package_data in pubspec.DartPubspecYamlHandler.parse(location):
        manifests.append(package_data.to_dict())
    return manifests


def lock_tester(location,):
    manifests = []
    for package_data in pubspec.DartPubspecLockHandler.parse(location):
        manifests.append(package_data.to_dict())
    return manifests


build_tests(
    test_dir=os.path.join(test_data_dir, 'pubspec/specs'),
    clazz=TestPubspecDatadriven,
    test_method_prefix='test_pubspec_yaml',
    tested_function=pub_tester,
    test_file_suffix='pubspec.yaml',
    regen=REGEN_TEST_FIXTURES,
)

build_tests(
    test_dir=os.path.join(test_data_dir, 'pubspec/locks'),
    clazz=TestPubspecDatadriven,
    test_method_prefix='test_pubspec_lock',
    tested_function=lock_tester,
    test_file_suffix='pubspec.lock',
    regen=REGEN_TEST_FIXTURES,
)
