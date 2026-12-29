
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


def test_dependency_mapper_renamed_package():
    deps = {
        "my_regex": {"version": "1.5.0", "package": "regex"},
        "serde": "1.0",
    }
    mapped = {dep.purl: dep for dep in cargo.dependency_mapper(deps)}

    assert "pkg:cargo/regex" in mapped
    assert mapped["pkg:cargo/regex"].extracted_requirement == "1.5.0"
    assert mapped["pkg:cargo/regex"].extra_data == {"alias": "my_regex", "version": "1.5.0"}

    assert "pkg:cargo/serde" in mapped
    assert mapped["pkg:cargo/serde"].extracted_requirement == "1.0"
    assert mapped["pkg:cargo/serde"].extra_data == {}


def test_cargo_workspace_inherited_renamed_dependency(tmp_path):
    import json

    workspace = tmp_path / "workspace"
    workspace.mkdir()
    member = workspace / "member"
    member.mkdir()

    (workspace / "Cargo.toml").write_text(
        '[workspace]\n'
        'members = ["member"]\n'
        'resolver = "2"\n'
        '[workspace.dependencies]\n'
        'foo = { package = "serde", version = "1.0" }\n',
        encoding="utf-8",
    )

    (member / "Cargo.toml").write_text(
        '[package]\n'
        'name = "demo-member"\n'
        'version = "0.1.0"\n'
        'edition = "2021"\n'
        '[dependencies]\n'
        'foo = { workspace = true }\n',
        encoding="utf-8",
    )

    result_file = tmp_path / "result.json"
    run_scan_click([
        "--package",
        str(workspace),
        "--json",
        str(result_file),
    ])

    result = json.loads(result_file.read_text(encoding="utf-8"))
    dependencies = [
        dep for dep in result["dependencies"]
        if dep["datafile_path"].endswith("member/Cargo.toml")
    ]

    assert len(dependencies) == 1
    dependency = dependencies[0]
    assert dependency["purl"] == "pkg:cargo/serde"
    assert dependency["extracted_requirement"] == "1.0"
    assert dependency["extra_data"]["alias"] == "foo"
