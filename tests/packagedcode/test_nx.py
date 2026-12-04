#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import os

from packagedcode import nx
from packages_test_utils import PackageTester
from scancode.cli_test_utils import check_json_scan, run_scan_click
from scancode_config import REGEN_TEST_FIXTURES


class TestNx(PackageTester):
    test_data_dir = os.path.join(os.path.dirname(__file__), 'data')

    def test_nx_json_is_datafile(self):
        test_file = self.get_test_loc('nx/nx-examples/nx.json')
        assert nx.NxJsonHandler.is_datafile(test_file)

    def test_nx_json_parse(self):
        test_file = self.get_test_loc('nx/nx-examples/nx.json')
        expected_loc = self.get_test_loc('nx/nx.expected.json')
        packages = nx.NxJsonHandler.parse(test_file)
        self.check_packages_data(packages, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_nx_workspace_package_scan(self):
        test_dir = self.get_test_loc('nx/nx-examples')
        result_file = self.get_temp_file('json')
        expected_file = self.get_test_loc(
            'nx/nx.scan.expected.json',
            must_exist=False,
        )
        run_scan_click(['--package', '--json-pp', result_file, test_dir])
        check_json_scan(
            expected_file,
            result_file,
            remove_uuid=True,
            regen=REGEN_TEST_FIXTURES,
        )