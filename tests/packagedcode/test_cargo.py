
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import os
import pytest

from packagedcode import cargo
from packages_test_utils import PackageTester
from scancode_config import REGEN_TEST_FIXTURES
from scancode.cli_test_utils import run_scan_click
from scancode.cli_test_utils import check_json_scan


class TestCargo(PackageTester):
    test_data_dir = os.path.join(os.path.dirname(__file__), 'data')

    def test_is_datafile_cargo_toml(self):
        test_file = self.get_test_loc('cargo/cargo_toml/clap/Cargo.toml')
        assert cargo.CargoTomlHandler.is_datafile(test_file)

    def test_is_datafile_cargo_lock(self):
        test_file = self.get_test_loc('cargo/cargo_lock/sample1/Cargo.lock')
        assert cargo.CargoLockHandler.is_datafile(test_file)

    def test_is_datafile_accepts_lowercase_cargo_toml_and_cargo_lock(self):
        test_file = self.get_test_loc('cargo/lowercase/cargo.toml')
        assert cargo.CargoTomlHandler.is_datafile(test_file)

        test_file = self.get_test_loc('cargo/lowercase/cargo.lock')
        assert cargo.CargoLockHandler.is_datafile(test_file)

    def test_parse_cargo_toml_clap(self):
        test_file = self.get_test_loc('cargo/cargo_toml/clap/Cargo.toml')
        expected_loc = self.get_test_loc('cargo/cargo_toml/clap/Cargo.toml.expected')
        packages_data = cargo.CargoTomlHandler.parse(test_file)
        self.check_packages_data(packages_data, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_cargo_toml_clippy(self):
        test_file = self.get_test_loc('cargo/cargo_toml/clippy/Cargo.toml')
        expected_loc = self.get_test_loc('cargo/cargo_toml/clippy/Cargo.toml.expected')
        packages_data = cargo.CargoTomlHandler.parse(test_file)
        self.check_packages_data(packages_data, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_cargo_toml_mdbook(self):
        test_file = self.get_test_loc('cargo/cargo_toml/mdbook/Cargo.toml')
        expected_loc = self.get_test_loc('cargo/cargo_toml/mdbook/Cargo.toml.expected')
        packages_data = cargo.CargoTomlHandler.parse(test_file)
        self.check_packages_data(packages_data, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_cargo_toml_rustfmt(self):
        test_file = self.get_test_loc('cargo/cargo_toml/rustfmt/Cargo.toml')
        expected_loc = self.get_test_loc('cargo/cargo_toml/rustfmt/Cargo.toml.expected')
        packages_data = cargo.CargoTomlHandler.parse(test_file)
        self.check_packages_data(packages_data, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_cargo_toml_rustup(self):
        test_file = self.get_test_loc('cargo/cargo_toml/rustup/Cargo.toml')
        expected_loc = self.get_test_loc('cargo/cargo_toml/rustup/Cargo.toml.expected')
        packages_data = cargo.CargoTomlHandler.parse(test_file)
        self.check_packages_data(packages_data, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_cargo_toml_tauri_workspace(self):
        test_file = self.get_test_loc('cargo/cargo_toml/tauri/Cargo.toml')
        expected_loc = self.get_test_loc('cargo/cargo_toml/tauri/Cargo.toml.expected')
        packages_data = cargo.CargoTomlHandler.parse(test_file)
        self.check_packages_data(packages_data, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_cargo_toml_workspace_with_dependencies(self):
        test_file = self.get_test_loc('cargo/cargo_toml/boring-main/Cargo.toml')
        expected_loc = self.get_test_loc('cargo/cargo_toml/boring-main/Cargo.toml.expected')
        packages_data = cargo.CargoTomlHandler.parse(test_file)
        self.check_packages_data(packages_data, expected_loc, regen=REGEN_TEST_FIXTURES)
    
    def test_parse_cargo_toml_workspace_with_dependencies_child(self):
        test_file = self.get_test_loc('cargo/cargo_toml/boring-child/Cargo.toml')
        expected_loc = self.get_test_loc('cargo/cargo_toml/boring-child/Cargo.toml.expected')
        packages_data = cargo.CargoTomlHandler.parse(test_file)
        self.check_packages_data(packages_data, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_cargo_toml_single_file_no_crash(self):
        test_file = self.get_test_loc('cargo/cargo_toml/single-file-scan/Cargo.toml')
        expected_file = self.get_test_loc('cargo/cargo_toml/single-file-scan/Cargo.toml.expected')
        result_file = self.get_temp_file('results.json')
        run_scan_click(['--package', test_file, '--json', result_file])
        check_json_scan(
            expected_file, result_file, remove_uuid=True, regen=REGEN_TEST_FIXTURES
        )

    def test_parse_cargo_toml_tauri_workspace_in_version(self):
        test_file = self.get_test_loc('cargo/cargo_toml/tauri-examples/Cargo.toml')
        expected_loc = self.get_test_loc('cargo/cargo_toml/tauri-examples/Cargo.toml.expected')
        packages_data = cargo.CargoTomlHandler.parse(test_file)
        self.check_packages_data(packages_data, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_cargo_lock_sample1(self):
        test_file = self.get_test_loc('cargo/cargo_lock/sample1/Cargo.lock')
        expected_loc = self.get_test_loc('cargo/cargo_lock/sample1/output.expected.json')
        packages_data = cargo.CargoLockHandler.parse(test_file)
        self.check_packages_data(packages_data, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_cargo_lock_sample2(self):
        test_file = self.get_test_loc('cargo/cargo_lock/sample2/Cargo.lock')
        expected_loc = self.get_test_loc('cargo/cargo_lock/sample2/output.expected.json')
        packages_data = cargo.CargoLockHandler.parse(test_file)
        self.check_packages_data(packages_data, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_cargo_lock_sample3(self):
        test_file = self.get_test_loc('cargo/cargo_lock/sample3/Cargo.lock')
        expected_loc = self.get_test_loc('cargo/cargo_lock/sample3/output.expected.json')
        packages_data = cargo.CargoLockHandler.parse(test_file)
        self.check_packages_data(packages_data, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_cargo_lock_sample4(self):
        test_file = self.get_test_loc('cargo/cargo_lock/sample4/Cargo.lock')
        expected_loc = self.get_test_loc('cargo/cargo_lock/sample4/output.expected.json')
        packages_data = cargo.CargoLockHandler.parse(test_file)
        self.check_packages_data(packages_data, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_parse_cargo_lock_sample5(self):
        test_file = self.get_test_loc('cargo/cargo_lock/sample5/Cargo.lock')
        expected_loc = self.get_test_loc('cargo/cargo_lock/sample5/output.expected.json')
        packages_data = cargo.CargoLockHandler.parse(test_file)
        self.check_packages_data(packages_data, expected_loc, regen=REGEN_TEST_FIXTURES)

    def test_scan_cli_works(self):
        test_file = self.get_test_loc('cargo/scan')
        expected_file = self.get_test_loc('cargo/scan.expected.json')
        result_file = self.get_temp_file('results.json')
        run_scan_click(['--package', test_file, '--json', result_file])
        check_json_scan(
            expected_file, result_file, remove_uuid=True, regen=REGEN_TEST_FIXTURES
        )

    def test_scan_cli_works_package_only(self):
        test_file = self.get_test_loc('cargo/scan')
        expected_file = self.get_test_loc('cargo/scan-package-only.expected.json')
        result_file = self.get_temp_file('results.json')
        run_scan_click(['--package-only', test_file, '--json', result_file])
        check_json_scan(
            expected_file, result_file, remove_uuid=True, regen=REGEN_TEST_FIXTURES
        )

    def test_scan_works_on_cargo_workspace_tauri(self):
        test_file = self.get_test_loc('cargo/cargo-with-workspace/tauri/')
        expected_file = self.get_test_loc('cargo/cargo-with-workspace/tauri.expected.json')
        result_file = self.get_temp_file('results.json')
        run_scan_click(['--package', test_file, '--json', result_file])
        check_json_scan(
            expected_file, result_file, remove_uuid=True, regen=REGEN_TEST_FIXTURES
        )

    def test_scan_works_on_cargo_workspace_boring(self):
        test_file = self.get_test_loc('cargo/cargo-with-workspace/boring/')
        expected_file = self.get_test_loc('cargo/cargo-with-workspace/boring.expected.json')
        result_file = self.get_temp_file('results.json')
        run_scan_click(['--package', test_file, '--json', result_file])
        check_json_scan(
            expected_file, result_file, remove_uuid=True, regen=REGEN_TEST_FIXTURES
        )

    def test_scan_works_on_rust_binary_with_inspector(self):
        test_file = self.get_test_loc('cargo/binary/cargo_dependencies')
        expected_file = self.get_test_loc('cargo/binary/cargo-binary.expected.json')
        result_file = self.get_temp_file('results.json')
        run_scan_click(['--package-in-compiled', test_file, '--json', result_file])
        check_json_scan(
            expected_file, result_file, remove_uuid=True, regen=REGEN_TEST_FIXTURES
        )

    def test_cargo_crate_files_are_assigned_to_package(self):
        import json

        crate_dir = self.get_temp_dir('crate')
        src_dir = os.path.join(crate_dir, 'src')
        os.makedirs(src_dir)

        with open(os.path.join(crate_dir, 'Cargo.toml'), 'w') as f:
            f.write(
                '[package]\n'
                'name = "example_crate"\n'
                'version = "0.1.0"\n'
                'license = "MIT"\n'
            )
        with open(os.path.join(crate_dir, 'Cargo.lock'), 'w') as f:
            f.write('version = 3\n')
        with open(os.path.join(crate_dir, 'README.md'), 'w') as f:
            f.write('# Example\n')
        with open(os.path.join(src_dir, 'lib.rs'), 'w') as f:
            f.write('pub fn hello() {}\n')

        result_file = self.get_temp_file('results.json')
        run_scan_click(['--package', crate_dir, '--json', result_file])
        with open(result_file) as f:
            scan_data = json.load(f)

        assert len(scan_data['packages']) == 1
        package_uid = scan_data['packages'][0]['package_uid']
        for resource in scan_data['files']:
            assert package_uid in resource['for_packages'], resource['path']

    def test_cargo_nested_crate_is_not_assigned_to_parent(self):
        import json

        parent_dir = self.get_temp_dir('parent')
        parent_src = os.path.join(parent_dir, 'src')
        child_dir = os.path.join(parent_dir, 'child')
        child_src = os.path.join(child_dir, 'src')
        os.makedirs(parent_src)
        os.makedirs(child_src)

        with open(os.path.join(parent_dir, 'Cargo.toml'), 'w') as f:
            f.write('[package]\nname = "parent"\nversion = "0.1.0"\n')
        with open(os.path.join(parent_src, 'lib.rs'), 'w') as f:
            f.write('pub fn parent() {}\n')
        with open(os.path.join(child_dir, 'Cargo.toml'), 'w') as f:
            f.write('[package]\nname = "child"\nversion = "0.1.0"\n')
        with open(os.path.join(child_src, 'lib.rs'), 'w') as f:
            f.write('pub fn child() {}\n')

        result_file = self.get_temp_file('results.json')
        run_scan_click(['--package', parent_dir, '--json', result_file])
        with open(result_file) as f:
            scan_data = json.load(f)

        uids_by_name = {pkg['name']: pkg['package_uid'] for pkg in scan_data['packages']}
        parent_uid = uids_by_name['parent']
        child_uid = uids_by_name['child']

        by_path = {res['path']: res['for_packages'] for res in scan_data['files']}
        assert by_path['parent/Cargo.toml'] == [parent_uid]
        assert by_path['parent/src/lib.rs'] == [parent_uid]
        assert by_path['parent/child'] == [child_uid]
        assert by_path['parent/child/Cargo.toml'] == [child_uid]
        assert by_path['parent/child/src/lib.rs'] == [child_uid]


PERSON_PARSER_TEST_TABLE = [
    ('Barney Rubble <b@rubble.com>', ('Barney Rubble ', '<b@rubble.com>')),
    ('Barney Rubble', ('Barney Rubble', None)),
    ('Some Good Guy <hisgoodmail@email.com>', ('Some Good Guy ', '<hisgoodmail@email.com>')),
    ('Some Good Guy', ('Some Good Guy', None)),
]

PERSON_NO_NAME_PARSER_TEST_TABLE = [
    ('<b@rubble.com>', (None, '<b@rubble.com>')),
    ('<anotherguy@email.com>', (None, '<anotherguy@email.com>')),
]


class TestRegex(object):

    @pytest.mark.parametrize('person, expected_person', PERSON_PARSER_TEST_TABLE)
    def test_person_parser(self, person, expected_person):
        parsed_person = cargo.person_parser(person)
        person_information = parsed_person.groupdict()
        name, email = person_information.get('name'), person_information.get('email')
        assert (name, email) == expected_person

    def test_person_parser_no_name_failure(self):
        person = '<emailwithoutname@email.com>'
        parsed_person = cargo.person_parser(person)
        assert parsed_person is None

    @pytest.mark.parametrize('person, expected_person', PERSON_NO_NAME_PARSER_TEST_TABLE)
    def test_person_parser_no_name(self, person, expected_person):
        parsed_person = cargo.person_parser_no_name(person)
        person_information = parsed_person.groupdict()
        name, email = person_information.get('name'), person_information.get('email')
        assert (name, email) == expected_person
