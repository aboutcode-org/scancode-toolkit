#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#
import os
from pathlib import Path

from packagedcode import git_submodules
from packages_test_utils import PackageTester
from scancode_config import REGEN_TEST_FIXTURES
from scancode.cli_test_utils import check_json_scan
from scancode.cli_test_utils import run_scan_click


class TestGitSubmodules(PackageTester):
    test_data_dir = os.path.join(os.path.dirname(__file__), "data")

    def get_git_repo_dir(self, fixture_path):
        test_dir = self.get_test_loc(fixture_path, copy=True)
        os.rename(
            os.path.join(test_dir, "dot_git"),
            os.path.join(test_dir, ".git"),
        )
        return test_dir

    def test_can_detect_gitmodules1(self):
        test_file = self.get_test_loc("gitmodules/instant-meshes/.gitmodules")
        assert git_submodules.GitSubmodulesHandler.is_datafile(test_file)

    def test_can_detect_gitmodules2(self):
        test_file = self.get_test_loc(
            "gitmodules/example-use-git-submodule-for-shared-code/.gitmodules"
        )
        assert git_submodules.GitSubmodulesHandler.is_datafile(test_file)

    def test_parse_gitmodules1(self):
        test_dir = self.get_git_repo_dir("gitmodules/instant-meshes")
        test_file = os.path.join(test_dir, ".gitmodules")
        packages = git_submodules.GitSubmodulesHandler.parse(test_file)
        expected_loc = self.get_test_loc("gitmodules/repo.parse.expected1.json")
        self.check_packages_data(packages, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_gitmodules2(self):
        test_dir = self.get_git_repo_dir("gitmodules/example-use-git-submodule-for-shared-code")
        test_file = os.path.join(test_dir, ".gitmodules")
        packages = git_submodules.GitSubmodulesHandler.parse(test_file)
        expected_loc = self.get_test_loc("gitmodules/repo.parse.expected2.json")
        self.check_packages_data(packages, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_scan_cli_works1(self):
        test_dir = self.get_git_repo_dir("gitmodules/instant-meshes")
        expected_file = self.get_test_loc("gitmodules/repo.scan.expected1.json")
        result_file = self.get_temp_file("results1.json")
        run_scan_click(["--package", test_dir, "--json", result_file])
        check_json_scan(
            expected_file,
            result_file,
            remove_uuid=True,
            regen=REGEN_TEST_FIXTURES,
        )

    def test_scan_cli_works2(self):
        test_dir = self.get_git_repo_dir("gitmodules/example-use-git-submodule-for-shared-code")
        expected_file = self.get_test_loc("gitmodules/repo.scan.expected2.json")
        result_file = self.get_temp_file("results2.json")
        run_scan_click(["--package", test_dir, "--json", result_file])
        check_json_scan(
            expected_file,
            result_file,
            remove_uuid=True,
            regen=REGEN_TEST_FIXTURES,
        )

    def test_get_gitlink_commits1(self):
        # https://github.com/wjakob/instant-meshes
        test_file = self.get_test_loc("gitmodules/instant-meshes/dot_git/index")
        gitlinks_entries = git_submodules.get_gitlink_commits(test_file)

        assert gitlinks_entries == {
            "ext/nanogui": "2a61f03cdf1b94c4766a00199799794df91a528e",
            "ext/pcg32": "0ef13e68ca0be5506e1cfc0db76831e6f916e9e9",
            "ext/dset": "7967ef0e6041cd9d73b9c7f614ab8ae92e9e587a",
            "ext/tbb": "550c18b1132ae1b06285b2488f0344617c46f0ed",
            "ext/pss": "a91da33ea2e22f90d1babfb99c4882c485467af4",
        }

    def test_get_gitlink_commits2(self):
        # https://github.com/robocorp/example-use-git-submodule-for-shared-code
        test_file = self.get_test_loc(
            "gitmodules/example-use-git-submodule-for-shared-code/dot_git/index"
        )
        gitlinks_entries = git_submodules.get_gitlink_commits(test_file)

        assert gitlinks_entries == {
            "shared": "17dff6baeee6db3af84da8f60e98f8cce4b319b5",
        }

    def test_get_head_commit1(self):
        dot_git = Path(self.get_test_loc("gitmodules/instant-meshes/dot_git"))
        commit = git_submodules.get_head_commit(dot_git / "HEAD", dot_git=dot_git)
        assert commit == "7b3160864a2e1025af498c84cfed91cbfb613698"

    def test_get_head_commit2(self):
        dot_git = Path(
            self.get_test_loc("gitmodules/example-use-git-submodule-for-shared-code/dot_git")
        )
        commit = git_submodules.get_head_commit(dot_git / "HEAD", dot_git=dot_git)
        assert commit == "5e12dcd9141b98524e8a262b8525837a7b615fd0"

    def test_get_repo_remote_url1(self):
        dot_git = Path(self.get_test_loc("gitmodules/instant-meshes/dot_git"))
        url = git_submodules.get_repo_remote_url(dot_git)
        assert url == "https://github.com/wjakob/instant-meshes.git"

    def test_get_repo_remote_url2(self):
        dot_git = Path(
            self.get_test_loc("gitmodules/example-use-git-submodule-for-shared-code/dot_git")
        )
        url = git_submodules.get_repo_remote_url(dot_git)
        assert url == "https://github.com/robocorp/example-use-git-submodule-for-shared-code"
