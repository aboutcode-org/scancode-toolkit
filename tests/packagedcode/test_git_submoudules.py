#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import os.path

from packagedcode import git_submodules
from packages_test_utils import PackageTester
from scancode_config import REGEN_TEST_FIXTURES
from scancode.cli_test_utils import run_scan_click
from scancode.cli_test_utils import check_json_scan


class TestGitSubmodules(PackageTester):
    test_data_dir = os.path.join(os.path.dirname(__file__), 'data')

    def test_can_detect_gitmodules1(self):
        test_dir = self.extract_test_zip('gitmodules/gitmodules1.zip')
        test_file = os.path.join(test_dir, '.gitmodules')
        assert git_submodules.GitSubmodulesHandler.is_datafile(test_file)

    def test_can_detect_gitmodules2(self):
        test_dir = self.extract_test_zip('gitmodules/gitmodules2.zip')
        test_file = os.path.join(test_dir, '.gitmodules')
        assert git_submodules.GitSubmodulesHandler.is_datafile(test_file)

    def test_parse_gitmodules1(self):
        test_dir = self.extract_test_zip('gitmodules/gitmodules1.zip')
        test_file = os.path.join(test_dir, '.gitmodules')
        packages = git_submodules.GitSubmodulesHandler.parse(test_file)
        expected_loc = self.get_test_loc('gitmodules/repo.parse.expected1.json')
        self.check_packages_data(packages, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_gitmodules2(self):
        test_dir = self.extract_test_zip('gitmodules/gitmodules2.zip')
        test_file = os.path.join(test_dir, '.gitmodules')
        packages = git_submodules.GitSubmodulesHandler.parse(test_file)
        expected_loc = self.get_test_loc('gitmodules/repo.parse.expected2.json')
        self.check_packages_data(packages, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_scan_cli_works1(self):
        test_dir = self.extract_test_zip('gitmodules/gitmodules1.zip')
        expected_file = self.get_test_loc('gitmodules/repo.scan.expected1.json')
        result_file = self.get_temp_file('results1.json')
        run_scan_click(['--package', test_dir, '--json', result_file])
        check_json_scan(
            expected_file, result_file, remove_uuid=True, regen=REGEN_TEST_FIXTURES,
        )

    def test_scan_cli_works2(self):
        test_dir = self.extract_test_zip('gitmodules/gitmodules2.zip')
        expected_file = self.get_test_loc('gitmodules/repo.scan.expected2.json')
        result_file = self.get_temp_file('results2.json')
        run_scan_click(['--package', test_dir, '--json', result_file])
        check_json_scan(
            expected_file, result_file, remove_uuid=True, regen=REGEN_TEST_FIXTURES,
        )