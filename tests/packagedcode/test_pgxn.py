#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import os.path

from packagedcode import misc
from packagedcode import pgxn
from packages_test_utils import PackageTester
from scancode.cli_test_utils import check_json_scan
from scancode.cli_test_utils import run_scan_click
from scancode_config import REGEN_TEST_FIXTURES


class TestPgxn(PackageTester):
    test_data_dir = os.path.join(os.path.dirname(__file__), 'data')

    def test_is_datafile_pgxn_vs_cpan(self):
        pgvector_meta = self.get_test_loc('pgxn/pgvector/META.json')
        pgtap_meta = self.get_test_loc('pgxn/pgtap/META.json')
        cpan_meta = self.get_test_loc('pgxn/cpan_meta/META.json')
        non_manifest = self.get_test_loc('pgxn/not_a_manifest.json')

        assert pgxn.PgxnMetaJsonHandler.is_datafile(pgvector_meta)
        assert pgxn.PgxnMetaJsonHandler.is_datafile(pgtap_meta)
        assert not pgxn.PgxnMetaJsonHandler.is_datafile(cpan_meta)
        assert not pgxn.PgxnMetaJsonHandler.is_datafile(non_manifest)

        # Ensure PGXN META.json files are excluded from CPAN META.json handling
        assert not misc.CpanMetaJsonHandler.is_datafile(pgvector_meta)
        assert not misc.CpanMetaJsonHandler.is_datafile(pgtap_meta)
        assert misc.CpanMetaJsonHandler.is_datafile(cpan_meta)

    def test_parse_pgvector_meta_json(self):
        test_file = self.get_test_loc('pgxn/pgvector/META.json')
        packages = pgxn.PgxnMetaJsonHandler.parse(test_file)
        expected_loc = self.get_test_loc('pgxn/pgvector-expected.json')
        self.check_packages_data(packages, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_pgtap_meta_json(self):
        test_file = self.get_test_loc('pgxn/pgtap/META.json')
        packages = pgxn.PgxnMetaJsonHandler.parse(test_file)
        expected_loc = self.get_test_loc('pgxn/pgtap-expected.json')
        self.check_packages_data(packages, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_pgxn_license_shortcuts_and_package_only(self):
        expected_by_token = {
            'freebsd': 'bsd-simplified',
            'sun': 'sun-sissl-1.0',
            'ssleay': 'ssleay',
            'mozilla_1_0': 'mpl-1.0',
            'perl_5': 'artistic-perl-1.0 OR gpl-1.0-plus',
            'open_source': 'free-unknown',
            'restricted': 'proprietary-license',
        }
        for token, expected_expr in expected_by_token.items():
            pkg = pgxn.PgxnMetaJsonHandler._parse(
                {'name': 'ext', 'version': '1.0.0', 'license': token},
                package_only=False,
            )
            assert pkg.declared_license_expression == expected_expr

        pkg_only = pgxn.PgxnMetaJsonHandler._parse(
            {'name': 'ext', 'version': '1.0.0', 'license': 'postgresql'},
            package_only=True,
        )
        assert pkg_only.declared_license_expression is None
        assert pkg_only.license_detections == []
        assert pkg_only.extracted_license_statement == 'postgresql'

    def test_end2end_pgxn_scan(self):
        test_dir = self.get_test_loc('pgxn/pgvector')
        expected_file = self.get_test_loc('pgxn/pgvector-scan-expected.json')
        result_file = self.get_temp_file('results.json')
        run_scan_click(['--package', test_dir, '--json-pp', result_file])
        check_json_scan(expected_file, result_file, regen=REGEN_TEST_FIXTURES)
