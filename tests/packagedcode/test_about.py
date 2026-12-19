#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import os.path
import tempfile

from packagedcode import about
from packages_test_utils import PackageTester
from scancode_config import REGEN_TEST_FIXTURES
from scancode.cli_test_utils import run_scan_click
from scancode.cli_test_utils import check_json_scan


class TestAbout(PackageTester):
    test_data_dir = os.path.join(os.path.dirname(__file__), 'data')

    def test_can_detect_aboutfile(self):
        test_file = self.get_test_loc('about/aboutfiles/apipkg.ABOUT')
        assert about.AboutFileHandler.is_datafile(test_file)

    def test_parse_about_file_home_url(self):
        test_file = self.get_test_loc('about/aboutfiles/apipkg.ABOUT')
        package = about.AboutFileHandler.parse(test_file)
        expected_loc = self.get_test_loc('about/apipkg.ABOUT-expected')
        self.check_packages_data(package, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_about_file_homepage_url(self):
        test_file = self.get_test_loc('about/aboutfiles/appdirs.ABOUT')
        package = about.AboutFileHandler.parse(test_file)
        expected_loc = self.get_test_loc('about/appdirs.ABOUT-expected')
        self.check_packages_data(package, expected_loc, regen=REGEN_TEST_FIXTURES)

    def write_about_file(self, file_name, content):
        temp_dir = tempfile.mkdtemp()
        test_file = os.path.join(temp_dir, file_name)
        with open(test_file, 'w') as out:
            out.write(content)
        return test_file

    def test_parse_about_file_without_owner_has_no_parties(self):
        test_file = self.write_about_file('foo.ABOUT',
            'name: foo\n'
            'version: 1.0\n'
            'license_expression: mit\n'
        )
        packages = list(about.AboutFileHandler.parse(test_file))
        assert len(packages) == 1
        assert packages[0].parties == []

    def test_parse_about_file_keeps_purl_namespace(self):
        test_file = self.write_about_file('bar.ABOUT',
            'name: commons-lang3\n'
            'version: 3.12.0\n'
            'purl: pkg:maven/org.apache.commons/commons-lang3@3.12.0\n'
            'owner: Apache\n'
        )
        packages = list(about.AboutFileHandler.parse(test_file))
        assert len(packages) == 1
        assert packages[0].type == 'maven'
        assert packages[0].namespace == 'org.apache.commons'
        assert [party.name for party in packages[0].parties] == ['Apache']

    def test_parse_empty_about_file_yields_nothing(self):
        test_file = self.write_about_file('empty.ABOUT', '')
        assert list(about.AboutFileHandler.parse(test_file)) == []

    def test_parse_about_file_with_invalid_purl(self):
        test_file = self.write_about_file('bad.ABOUT',
            'name: bad\n'
            'purl: not a purl at all\n'
        )
        packages = list(about.AboutFileHandler.parse(test_file))
        assert len(packages) == 1
        assert packages[0].name == 'bad'
        assert packages[0].type == 'about'

    def test_scan_cli_works(self):
        test_file = self.get_test_loc('about/aboutfiles')
        expected_file = self.get_test_loc('about/aboutfiles.expected.json')
        result_file = self.get_temp_file('results.json')
        run_scan_click(['--package', test_file, '--json', result_file])
        check_json_scan(
            expected_file, result_file, remove_uuid=True, regen=REGEN_TEST_FIXTURES
        )
