#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import os
import tempfile
from packagedcode import buildpack
from packages_test_utils import PackageTester
from scancode.cli_test_utils import check_json_scan
from scancode.cli_test_utils import run_scan_click
from scancode_config import REGEN_TEST_FIXTURES

class TestBuildpack(PackageTester):
    test_data_dir = os.path.join(os.path.dirname(__file__), 'data')


    def test_parse_heroku_buildpack_java_toml(self):
        test_file = self.get_test_loc('buildpack/heroku-buildpacks/heroku-buildpack-java/buildpack.toml')
        expected_loc = self.get_test_loc('buildpack/heroku-buildpacks/heroku-buildpack-java/expectedoutput.json')
        packages_data = list(buildpack.BuildpackHandler.parse(test_file))
        self.check_packages_data(packages_data, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_heroku_buildpack_php_toml(self):
        test_file = self.get_test_loc('buildpack/heroku-buildpacks/heroku-buildpack-php/buildpack.toml')
        expected_loc = self.get_test_loc('buildpack/heroku-buildpacks/heroku-buildpack-php/expectedoutput.json')
        packages_data = list(buildpack.BuildpackHandler.parse(test_file))
        self.check_packages_data(packages_data, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_paketo_dotnet_execute_buildpack_toml(self):
        test_file = self.get_test_loc('buildpack/paketo-buildpacks/dotnet-execute/buildpack.toml')
        expected_loc = self.get_test_loc('buildpack/paketo-buildpacks/dotnet-execute/expectedoutput.json')
        packages_data = list(buildpack.BuildpackHandler.parse(test_file))
        self.check_packages_data(packages_data, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_paketo_java_memory_assistant_buildpack_toml(self):
        test_file = self.get_test_loc('buildpack/paketo-buildpacks/java-memory-assistant/buildpack.toml')
        expected_loc = self.get_test_loc('buildpack/paketo-buildpacks/java-memory-assistant/expectedoutput.json')
        packages_data = list(buildpack.BuildpackHandler.parse(test_file))
        self.check_packages_data(packages_data, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_paketo_git_buildpack_toml(self):
        test_file = self.get_test_loc('buildpack/paketo-buildpacks/git/buildpack.toml')
        expected_loc = self.get_test_loc('buildpack/paketo-buildpacks/git/expectedoutput.json')
        packages_data = list(buildpack.BuildpackHandler.parse(test_file))
        self.check_packages_data(packages_data, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_paketo_opentelemetry_buildpack_toml(self):
        test_file = self.get_test_loc('buildpack/paketo-buildpacks/opentelemetry/buildpack.toml')
        expected_loc = self.get_test_loc('buildpack/paketo-buildpacks/opentelemetry/expectedoutput.json')
        packages_data = list(buildpack.BuildpackHandler.parse(test_file))
        self.check_packages_data(packages_data, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_paketo_pipeline_builder_canary_buildpack_toml(self):
        test_file = self.get_test_loc('buildpack/paketo-buildpacks/pipeline-builder-canary/buildpack.toml')
        expected_loc = self.get_test_loc('buildpack/paketo-buildpacks/pipeline-builder-canary/expectedoutput.json')
        packages_data = list(buildpack.BuildpackHandler.parse(test_file))
        self.check_packages_data(packages_data, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_paketo_source_removal_buildpack_toml(self):
        test_file = self.get_test_loc('buildpack/paketo-buildpacks/source-removal/buildpack.toml')
        expected_loc = self.get_test_loc('buildpack/paketo-buildpacks/source-removal/expectedoutput.json')
        packages_data = list(buildpack.BuildpackHandler.parse(test_file))
        self.check_packages_data(packages_data, expected_loc, regen=REGEN_TEST_FIXTURES)
    
    def test_scanworks_on_heroku_buildpack(self):
        test_file = self.get_test_loc('buildpack/heroku-buildpacks/heroku-buildpack-php/buildpack.toml')
        expected_file = self.get_test_loc('buildpack/heroku-buildpacks/heroku-results.json')
        result_file = self.get_temp_file('results.json')
        run_scan_click(['--package', test_file, '--json-pp', result_file])
        check_json_scan(expected_file, result_file, regen=REGEN_TEST_FIXTURES)
    
    def test_scanworks_on_paketo_buildpack(self):
        test_file = self.get_test_loc('buildpack/paketo-buildpacks/pipeline-builder-canary/buildpack.toml')
        expected_file = self.get_test_loc('buildpack/paketo-buildpacks/paketo-results.json')
        result_file = self.get_temp_file('results.json')
        run_scan_click(['--package', test_file, '--json-pp', result_file])
        check_json_scan(expected_file, result_file, regen=REGEN_TEST_FIXTURES)


def parse_buildpack(content):
    with tempfile.NamedTemporaryFile(
        'w', suffix='buildpack.toml', delete=False
    ) as test_file:
        test_file.write(content)
        location = test_file.name
    try:
        return list(buildpack.BuildpackHandler.parse(location))
    finally:
        os.unlink(location)


class TestBuildpackTypeVariations:
    def test_numeric_version_and_id(self):
        packages = parse_buildpack(
            'api = "0.2"\n[buildpack]\nid = "foo/bar"\nversion = 1.2\n'
        )
        assert packages[0].version == '1.2'

        packages = parse_buildpack(
            'api = "0.2"\n[buildpack]\nid = 42\nversion = 2\n'
        )
        assert packages[0].version == '2'
        assert packages[0].extra_data['id'] == '42'

    def test_string_licenses_and_keywords(self):
        packages = parse_buildpack(
            'api = "0.2"\n[buildpack]\nid = "foo/bar"\nversion = "1.0"\n'
            'keywords = "java"\nlicenses = ["Apache-2.0"]\n'
        )
        assert packages[0].keywords == ['java']
        assert 'Apache-2.0' in packages[0].extracted_license_statement

    def test_non_table_dependencies_and_order_groups_are_skipped(self):
        packages = parse_buildpack(
            'api = "0.2"\n[buildpack]\nid = "foo/bar"\nversion = "1.0"\n'
            '[metadata]\ndependencies = ["bar"]\n'
            '[[order]]\ngroup = ["x"]\n'
        )
        assert packages[0].dependencies == []

    def test_dependency_with_numeric_version(self):
        packages = parse_buildpack(
            'api = "0.2"\n[buildpack]\nid = "foo/bar"\nversion = "1.0"\n'
            '[[metadata.dependencies]]\nname = "bar"\nversion = 2\n'
        )
        assert packages[0].dependencies[0].purl == 'pkg:generic/bar@2'

    def test_non_table_sections_do_not_crash(self):
        assert parse_buildpack('buildpack = "foo"\n') == []
        packages = parse_buildpack(
            'api = "0.2"\nmetadata = "x"\norder = "x"\n'
            '[buildpack]\nid = "foo/bar"\nversion = "1.0"\n'
        )
        assert packages[0].name == 'bar'
        packages = parse_buildpack(
            '[buildpack]\nid = "foo/bar"\nversion = "1.0"\n'
            '[publish]\nIgnore = "files"\n'
        )
        assert packages[0].name == 'bar'

