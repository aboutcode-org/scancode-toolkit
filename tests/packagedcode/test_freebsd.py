#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import os.path
import saneyaml

from packagedcode import freebsd
from packages_test_utils import PackageTester
from scancode_config import REGEN_TEST_FIXTURES


class TestFreeBSD(PackageTester):
    test_data_dir = os.path.join(os.path.dirname(__file__), 'data')

    def test_is_manifest_compact_manifest(self):
        test_file = self.get_test_loc('freebsd/multi_license/+COMPACT_MANIFEST')
        assert freebsd.CompactManifestHandler.is_datafile(test_file)

    def test_parse_with_multi_licenses(self):
        test_file = self.get_test_loc('freebsd/multi_license/+COMPACT_MANIFEST')
        expected_loc = self.get_test_loc('freebsd/multi_license/+COMPACT_MANIFEST.expected')
        package = freebsd.CompactManifestHandler.parse(test_file)
        self.check_packages_data(package, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_with_dual_licenses2(self):
        test_file = self.get_test_loc('freebsd/dual_license2/+COMPACT_MANIFEST')
        expected_loc = self.get_test_loc('freebsd/dual_license2/+COMPACT_MANIFEST.expected')
        package = freebsd.CompactManifestHandler.parse(test_file)
        self.check_packages_data(package, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_with_dual_licenses(self):
        test_file = self.get_test_loc('freebsd/dual_license/+COMPACT_MANIFEST')
        expected_loc = self.get_test_loc('freebsd/dual_license/+COMPACT_MANIFEST.expected')
        package = freebsd.CompactManifestHandler.parse(test_file)
        self.check_packages_data(package, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_without_licenses(self):
        test_file = self.get_test_loc('freebsd/no_licenses/+COMPACT_MANIFEST')
        expected_loc = self.get_test_loc('freebsd/no_licenses/+COMPACT_MANIFEST.expected')
        package = freebsd.CompactManifestHandler.parse(test_file)
        self.check_packages_data(package, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_basic2(self):
        test_file = self.get_test_loc('freebsd/basic2/+COMPACT_MANIFEST')
        expected_loc = self.get_test_loc('freebsd/basic2/+COMPACT_MANIFEST.expected')
        package = freebsd.CompactManifestHandler.parse(test_file)
        self.check_packages_data(package, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_basic(self):
        test_file = self.get_test_loc('freebsd/basic/+COMPACT_MANIFEST')
        expected_loc = self.get_test_loc('freebsd/basic/+COMPACT_MANIFEST.expected')
        package = freebsd.CompactManifestHandler.parse(test_file)
        self.check_packages_data(package, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_basic_package_only(self):
        test_file = self.get_test_loc('freebsd/basic/+COMPACT_MANIFEST')
        expected_loc = self.get_test_loc('freebsd/basic/+COMPACT_MANIFEST-package-only.expected')
        package = freebsd.CompactManifestHandler.parse(location=test_file, package_only=True)
        self.check_packages_data(package, expected_loc, regen=REGEN_TEST_FIXTURES, package_only=True)

    def test_parse_not_yaml(self):
        test_file = self.get_test_loc('freebsd/not_yaml/+COMPACT_MANIFEST')
        try:
            freebsd.CompactManifestHandler.parse(test_file)
        except saneyaml.YAMLError as e:
            assert 'while parsing a block node' in str(e)

    def test_parse_scalar_licenses_and_categories(self):
        test_file = self.get_temp_file('+COMPACT_MANIFEST')
        with open(test_file, 'w', encoding='utf-8') as f:
            f.write(
                '{"name": "x", "version": "1.0", "licenselogic": "single",'
                ' "licenses": "BSD2CLAUSE", "categories": "devel"}'
            )

        packages = list(freebsd.CompactManifestHandler.parse(test_file))
        assert len(packages) == 1
        package = packages[0]
        assert package.extracted_license_statement == (
            "{'licenses': ['BSD2CLAUSE'], 'licenselogic': 'single'}"
        )
        assert package.keywords == ['devel']

        test_file_spdx = self.get_temp_file('+COMPACT_MANIFEST')
        with open(test_file_spdx, 'w', encoding='utf-8') as f:
            f.write(
                '{"name": "y", "version": "1.0", "licenselogic": "single",'
                ' "licenses": "GPLv2", "categories": "devel"}'
            )
        packages_spdx = list(freebsd.CompactManifestHandler.parse(test_file_spdx))
        assert len(packages_spdx) == 1
        assert packages_spdx[0].declared_license_expression_spdx == 'GPL-2.0-only'

    def test_parse_empty_scalar_and_list_documents_yield_none(self):
        for content in ('', '"just-a-string"', '["a", "b"]'):
            test_file = self.get_temp_file('+COMPACT_MANIFEST')
            with open(test_file, 'w', encoding='utf-8') as f:
                f.write(content)
            assert list(freebsd.CompactManifestHandler.parse(test_file)) == []

    def test_parse_ignores_non_string_field_values(self):
        test_file = self.get_temp_file('+COMPACT_MANIFEST')
        with open(test_file, 'w', encoding='utf-8') as f:
            f.write(
                '{"name": ["x"], "version": ["1.0"], "www": ["https://example.com"],'
                ' "desc": ["desc"], "maintainer": ["a@example.com"],'
                ' "origin": ["devel/x"], "arch": ["amd64"],'
                ' "licenses": ["MIT", ["nested"]], "licenselogic": ["single"],'
                ' "categories": ["devel", ["sub"]]}'
            )

        packages = list(freebsd.CompactManifestHandler.parse(test_file, package_only=True))
        assert len(packages) == 1
        package = packages[0]
        assert package.name is None
        assert package.version is None
        assert package.homepage_url is None
        assert package.description is None
        assert package.parties == []
        assert package.qualifiers == {}
        assert package.code_view_url is None
        assert package.download_url is None
        assert package.keywords == ['devel']
        assert package.extracted_license_statement == {'licenses': ['MIT']}

        direct = freebsd.CompactManifestHandler._parse(
            {'name': 123, 'licenses': 'MIT', 'categories': 42},
            package_only=True,
        )
        assert direct.name is None
        assert direct.keywords == []
        assert direct.extracted_license_statement == {'licenses': ['MIT']}
