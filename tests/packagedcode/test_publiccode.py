#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import os

from packagedcode import publiccode
from packages_test_utils import PackageTester
from scancode_config import REGEN_TEST_FIXTURES


class TestPubliccode(PackageTester):
    test_data_dir = os.path.join(os.path.dirname(__file__), 'data')

    def test_publiccode_yml_is_package_data_file(self):
        test_file = self.get_test_loc('publiccode/publiccode.yml')
        assert publiccode.PubliccodeYmlHandler.is_datafile(test_file)

    def test_publiccode_yaml_is_package_data_file(self):
        test_file = self.get_test_loc('publiccode/minimal/publiccode.yaml')
        assert publiccode.PubliccodeYmlHandler.is_datafile(test_file)

    def test_parse_publiccode_yml(self):
        test_file = self.get_test_loc('publiccode/publiccode.yml')
        expected_loc = self.get_test_loc(
            'publiccode/publiccode.yml-expected.json'
        )
        packages_data = list(publiccode.PubliccodeYmlHandler.parse(test_file))
        self.check_packages_data(
            packages_data, expected_loc, regen=REGEN_TEST_FIXTURES
        )

    def test_parse_publiccode_yaml_minimal(self):
        test_file = self.get_test_loc('publiccode/minimal/publiccode.yaml')
        expected_loc = self.get_test_loc(
            'publiccode/minimal/publiccode.yaml-expected.json'
        )
        packages_data = list(publiccode.PubliccodeYmlHandler.parse(test_file))
        self.check_packages_data(
            packages_data, expected_loc, regen=REGEN_TEST_FIXTURES
        )
