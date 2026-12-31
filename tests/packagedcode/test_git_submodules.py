#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import os

from packagedcode import git_submodules
from packages_test_utils import PackageTester
from scancode.cli_test_utils import check_json_scan
from scancode.cli_test_utils import run_scan_click
from scancode_config import REGEN_TEST_FIXTURES


class TestGitSubmodules(PackageTester):
    test_data_dir = os.path.join(os.path.dirname(__file__), "data")

    def test_can_detect_gitmodules1(self):
        test_file = self.get_test_loc("gitmodules/instant-meshes/.gitmodules")
        assert git_submodules.GitSubmodulesHandler.is_datafile(test_file)

    def test_can_detect_gitmodules2(self):
        test_file = self.get_test_loc("gitmodules/git/.gitmodules")
        assert git_submodules.GitSubmodulesHandler.is_datafile(test_file)

    def test_parse_gitmodules1(self):
        test_file = self.get_test_loc("gitmodules/instant-meshes/.gitmodules")
        packages = git_submodules.GitSubmodulesHandler.parse(test_file)
        expected_loc = self.get_test_loc(
            "gitmodules/repo.parse.expected1.json",
            must_exist=False,
        )
        self.check_packages_data(packages, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_gitmodules2(self):
        test_file = self.get_test_loc("gitmodules/git/.gitmodules")
        packages = git_submodules.GitSubmodulesHandler.parse(test_file)
        expected_loc = self.get_test_loc(
            "gitmodules/repo.parse.expected2.json",
            must_exist=False,
        )
        self.check_packages_data(packages, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_scan_cli_works1(self):
        test_dir = self.get_test_loc("gitmodules/instant-meshes")
        expected_file = self.get_test_loc(
            "gitmodules/repo.scan.expected1.json",
            must_exist=False,
        )
        result_file = self.get_temp_file("results1.json")
        run_scan_click(["--package", test_dir, "--json", result_file])
        check_json_scan(
            expected_file,
            result_file,
            remove_uuid=True,
            regen=REGEN_TEST_FIXTURES,
        )

    def test_scan_cli_works2(self):
        test_dir = self.get_test_loc("gitmodules/git")
        expected_file = self.get_test_loc(
            "gitmodules/repo.scan.expected2.json",
            must_exist=False,
        )
        result_file = self.get_temp_file("results2.json")
        run_scan_click(["--package", test_dir, "--json", result_file])
        check_json_scan(
            expected_file,
            result_file,
            remove_uuid=True,
            regen=REGEN_TEST_FIXTURES,
        )
