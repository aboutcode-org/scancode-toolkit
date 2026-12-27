#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import os.path

from packagedcode import swift
from packages_test_utils import PackageTester
from scancode.cli_test_utils import check_json_scan
from scancode.cli_test_utils import run_scan_click
from scancode_config import REGEN_TEST_FIXTURES


class TestSwiftHandler(PackageTester):
    test_data_dir = os.path.join(os.path.dirname(__file__), "data/swift")

    def test_swift_manifest_json_dump_is_datafile(self):
        test_file = self.get_test_loc(
            "packages/mapboxmaps_manifest_and_resolved/Package.swift.json"
        )
        assert swift.SwiftManifestJsonHandler.is_datafile(test_file)

    def test_swift_package_resolved_is_datafile(self):
        test_file = self.get_test_loc(
            "packages/mapboxmaps_manifest_and_resolved/Package.resolved"
        )
        assert swift.SwiftPackageResolvedHandler.is_datafile(test_file)

    def test_swift_show_dependencies_deplock_is_datafile(self):
        test_file = self.get_test_loc(
            "packages/vercelui/swift-show-dependencies.deplock"
        )
        assert swift.SwiftShowDependenciesDepLockHandler.is_datafile(test_file)

    def test_parse_for_mapboxmaps_manifest(self):
        test_file = self.get_test_loc(
            "packages/mapboxmaps_manifest_and_resolved/Package.swift.json"
        )
        expected_loc = self.get_test_loc("swift-maboxmaps-manifest-parse-expected.json")
        packages = swift.SwiftManifestJsonHandler.parse(test_file)
        self.check_packages_data(packages, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_for_mapboxmaps_resolved(self):
        test_file = self.get_test_loc(
            "packages/mapboxmaps_manifest_and_resolved/Package.resolved"
        )
        expected_loc = self.get_test_loc("swift-maboxmaps-resolved-parse-expected.json")
        packages = swift.SwiftPackageResolvedHandler.parse(test_file)
        self.check_packages_data(packages, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_for_show_dependencies_deplock(self):
        test_file = self.get_test_loc(
            "packages/vercelui/swift-show-dependencies.deplock"
        )
        expected_loc = self.get_test_loc(
            "swift-vercelui-show-dependencies-parse-expected.json"
        )
        packages = swift.SwiftShowDependenciesDepLockHandler.parse(test_file)
        self.check_packages_data(packages, expected_loc, regen=REGEN_TEST_FIXTURES)


class TestSwiftEndtoEnd(PackageTester):
    test_data_dir = os.path.join(os.path.dirname(__file__), "data/swift")

    def test_package_scan_swift_end_to_end_full_mapboxmaps_manifest_only(self):
        test_dir = self.get_test_loc("packages/mapboxmaps_manifest")
        result_file = self.get_temp_file("json")
        expected_file = self.get_test_loc(
            "swift-mapboxmaps-manifest-package-expected.json"
        )
        run_scan_click(
            [
                "--package",
                "--strip-root",
                "--processes",
                "-1",
                test_dir,
                "--json",
                result_file,
            ]
        )
        check_json_scan(
            expected_file, result_file, remove_uuid=True, regen=REGEN_TEST_FIXTURES
        )

    def test_package_scan_swift_end_to_end_full_mapboxmaps_manifest_and_resolved(self):
        test_dir = self.get_test_loc("packages/mapboxmaps_manifest_and_resolved")
        result_file = self.get_temp_file("json")
        expected_file = self.get_test_loc(
            "swift-mapboxmaps-manifest-and-resolved-package-expected.json"
        )
        run_scan_click(
            [
                "--package",
                "--strip-root",
                "--processes",
                "-1",
                test_dir,
                "--json",
                result_file,
            ]
        )
        check_json_scan(
            expected_file, result_file, remove_uuid=True, regen=REGEN_TEST_FIXTURES
        )

    def test_package_scan_swift_end_to_end_full_mapboxmaps_resolved_only(self):
        test_dir = self.get_test_loc("packages/fastlane_resolved_v1")
        result_file = self.get_temp_file("json")
        expected_file = self.get_test_loc(
            "swift-fastlane-resolved-v1-package-expected.json"
        )
        run_scan_click(
            [
                "--package",
                "--strip-root",
                "--processes",
                "-1",
                test_dir,
                "--json",
                result_file,
            ]
        )
        check_json_scan(
            expected_file, result_file, remove_uuid=True, regen=REGEN_TEST_FIXTURES
        )

    def test_package_scan_swift_end_to_end_full_vercelui(self):
        test_dir = self.get_test_loc("packages/vercelui")
        result_file = self.get_temp_file("json")
        expected_file = self.get_test_loc("swift-vercelui-expected.json")
        run_scan_click(
            [
                "--package",
                "--strip-root",
                "--processes",
                "-1",
                test_dir,
                "--json",
                result_file,
            ]
        )
        check_json_scan(
            expected_file, result_file, remove_uuid=True, regen=REGEN_TEST_FIXTURES
        )

    def test_package_scan_swift_end_to_end_full_vercelui_show_dependencies_only(self):
        test_dir = self.get_test_loc("packages/vercelui_show_dependencies")
        result_file = self.get_temp_file("json")
        expected_file = self.get_test_loc(
            "swift-vercelui-show-dependencies-expected.json"
        )
        run_scan_click(
            [
                "--package",
                "--strip-root",
                "--processes",
                "-1",
                test_dir,
                "--json",
                result_file,
            ]
        )
        check_json_scan(
            expected_file, result_file, remove_uuid=True, regen=REGEN_TEST_FIXTURES
        )


class TestSwiftGetNamespaceAndName(PackageTester):
    test_data_dir = os.path.join(os.path.dirname(__file__), "data/swift")

    def test_get_namespace_and_name_from_https_url(self):
        assert swift.get_namespace_and_name(
            "https://github.com/example/private-kit.git"
        ) == ["github.com/example", "private-kit"]

    def test_get_namespace_and_name_from_scp_style_ssh_url(self):
        assert swift.get_namespace_and_name(
            "git@github.com:example/private-kit.git"
        ) == ["github.com/example", "private-kit"]

    def test_get_namespace_and_name_from_scp_style_ssh_url_without_user(self):
        assert swift.get_namespace_and_name("github.com:example/private-kit.git") == [
            "github.com/example",
            "private-kit",
        ]

    def test_get_namespace_and_name_from_ssh_scheme_url(self):
        assert swift.get_namespace_and_name(
            "ssh://git@github.com/example/private-kit.git"
        ) == ["github.com/example", "private-kit"]

    def test_get_namespace_and_name_only_strips_trailing_dot_git(self):
        assert swift.get_namespace_and_name(
            "git@github.com:example/my.git.repo.git"
        ) == ["github.com/example", "my.git.repo"]

    def test_parse_package_resolved_with_scp_style_ssh_url(self):
        import json
        import tempfile

        resolved = {
            "pins": [
                {
                    "identity": "private-kit",
                    "kind": "remoteSourceControl",
                    "location": "git@github.com:example/private-kit.git",
                    "state": {
                        "revision": "0123456789abcdef0123456789abcdef01234567",
                        "version": "2.1.0",
                    },
                }
            ],
            "version": 2,
        }
        with tempfile.TemporaryDirectory() as tmp:
            location = os.path.join(tmp, "Package.resolved")
            with open(location, "w") as f:
                json.dump(resolved, f)
            packages = list(swift.SwiftPackageResolvedHandler.parse(location))

        assert len(packages) == 1
        package = packages[0]
        assert package.namespace == "github.com/example"
        assert package.name == "private-kit"
        assert package.version == "2.1.0"
