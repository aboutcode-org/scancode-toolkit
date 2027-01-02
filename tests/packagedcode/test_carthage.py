#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import os

from packagedcode import carthage
from packagedcode.models import PackageData
from packages_test_utils import PackageTester
from scancode_config import REGEN_TEST_FIXTURES
from scancode.cli_test_utils import check_json_scan
from scancode.cli_test_utils import run_scan_click


class TestCarthage(PackageTester):
    test_data_dir = os.path.join(os.path.dirname(__file__), "data")

    def test_parse_cartfile(self):
        test_file = self.get_test_loc("recon/carthage/Cartfile")
        packages = list(carthage.CartfileHandler.parse(test_file))
        assert len(packages) == 1
        pkg = packages[0]
        assert isinstance(pkg, PackageData)
        assert pkg.datasource_id == "carthage_cartfile"
        assert pkg.type == "carthage"
        assert pkg.primary_language == "Swift"

        deps = [(d.purl, d.extracted_requirement, d.is_pinned) for d in pkg.dependencies]
        assert deps == [
            ("pkg:github/alamofire/alamofire", "~> 5.0", False),
            ("pkg:github/reactivex/rxswift@6.5.0", "== 6.5.0", True),
            (
                "pkg:generic/org/InternalKit?vcs_url=https://git.example.com/org/InternalKit",
                "main",
                False,
            ),
            ("pkg:github/snapkit/snapkit", ">= 5.6.0", False),
            (
                "pkg:generic/owner/SomeRepo?vcs_url=https://bitbucket.org/owner/SomeRepo.git%23frag",
                "release-1",
                False,
            ),
            ("pkg:github/realm/realm-swift", "master", False),
            (
                "pkg:generic/Sparkle?download_url=https://sparkle-project.org/Carthage/Sparkle.json",
                "~> 2.6",
                False,
            ),
            ("pkg:github/quick/quick", None, False),
        ]

    def test_parse_cartfile_resolved(self):
        test_file = self.get_test_loc("recon/carthage/Cartfile.resolved")
        packages = list(carthage.CartfileResolvedHandler.parse(test_file))
        assert len(packages) == 1
        pkg = packages[0]
        assert pkg.datasource_id == "carthage_cartfile_resolved"
        assert pkg.type == "carthage"

        deps = [(d.purl, d.extracted_requirement, d.is_pinned) for d in pkg.dependencies]
        assert deps == [
            ("pkg:github/macpass/keepasskit@3.3.2", "3.3.2", True),
            (
                "pkg:github/macpass/kissxml@503fc012b73a4507965019720cbf1c157e849657",
                "503fc012b73a4507965019720cbf1c157e849657",
                True,
            ),
            (
                "pkg:generic/Sparkle@2.6.4?download_url=https://sparkle-project.org/Carthage/Sparkle.json",
                "2.6.4",
                True,
            ),
        ]

    def test_parse_cartfile_malformed_and_comments(self):
        text = """
        # Comment line
        invalid line without quotes
        git "git@gitlab.example.com:team/Lib.git" "1.2.3" # trailing comment
        binary "https://example.com/MyLib.framework.zip" "1.0.0"
        """
        deps = carthage.parse_cartfile(text, resolved=True)
        assert [(d.purl, d.extracted_requirement, d.is_pinned) for d in deps] == [
            (
                "pkg:generic/team/Lib@1.2.3?vcs_url=git%40gitlab.example.com:team/Lib.git",
                "1.2.3",
                True,
            ),
            (
                "pkg:generic/MyLib.framework.zip@1.0.0?download_url=https://example.com/MyLib.framework.zip",
                "1.0.0",
                True,
            ),
        ]

    def test_end2end_cartfile_scan(self):
        test_dir = self.get_test_loc("recon/carthage")
        result_file = self.get_temp_file("json")
        run_scan_click(["--package", test_dir, "--json-pp", result_file])
        expected_file = self.get_test_loc("carthage/scan-expected.json", must_exist=False)
        if REGEN_TEST_FIXTURES and not os.path.exists(expected_file):
            os.makedirs(os.path.dirname(expected_file), exist_ok=True)
        check_json_scan(expected_file, result_file, regen=REGEN_TEST_FIXTURES)
