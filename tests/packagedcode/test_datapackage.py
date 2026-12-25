#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import os

from packagedcode import datapackage
from packages_test_utils import PackageTester
from scancode_config import REGEN_TEST_FIXTURES


class TestDatapackage(PackageTester):
    test_data_dir = os.path.join(os.path.dirname(__file__), 'data')

    def test_datapackage_json_is_package_data_file(self):
        test_file = self.get_test_loc('datapackage/datapackage.json')
        assert datapackage.DatapackageJsonHandler.is_datafile(test_file)

    def test_parse_datapackage_json(self):
        test_file = self.get_test_loc('datapackage/datapackage.json')
        expected_loc = self.get_test_loc(
            'datapackage/datapackage.json-expected.json'
        )
        packages_data = list(datapackage.DatapackageJsonHandler.parse(test_file))
        self.check_packages_data(
            packages_data, expected_loc, regen=REGEN_TEST_FIXTURES
        )

    def test_parse_datapackage_json_minimal(self):
        test_file = self.get_test_loc('datapackage/minimal/datapackage.json')
        expected_loc = self.get_test_loc(
            'datapackage/minimal/datapackage.json-expected.json'
        )
        packages_data = list(datapackage.DatapackageJsonHandler.parse(test_file))
        self.check_packages_data(
            packages_data, expected_loc, regen=REGEN_TEST_FIXTURES
        )
