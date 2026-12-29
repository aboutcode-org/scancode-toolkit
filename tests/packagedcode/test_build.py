#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import os.path

from commoncode.resource import Codebase

from packagedcode import build
from packagedcode import models
from packagedcode.plugin_package import PackageScanner
from packages_test_utils import PackageTester
from packages_test_utils import compare_package_results
from scancode.cli_test_utils import check_json_scan
from scancode.cli_test_utils import run_scan_click
from scancode_config import REGEN_TEST_FIXTURES



class TestBuild(PackageTester):
    test_data_dir = os.path.join(os.path.dirname(__file__), 'data/build')

    def test_end2end_scan_can_detect_bazel(self):
        test_file = self.get_test_loc('bazel/end2end')
        expected_file = self.get_test_loc('bazel/end2end-expected.json')
        result_file = self.get_temp_file('results.json')
        run_scan_click(['--package', test_file, '--json-pp', result_file])
        check_json_scan(expected_file, result_file, regen=REGEN_TEST_FIXTURES)

    def test_end2end_scan_can_detect_buck(self):
        test_file = self.get_test_loc('buck/end2end')
        expected_file = self.get_test_loc('buck/end2end-expected.json')
        result_file = self.get_temp_file('results.json')
        run_scan_click(['--package', test_file, '--json-pp', result_file])
        check_json_scan(expected_file, result_file, regen=REGEN_TEST_FIXTURES)

    def test_BazelPackage_parse(self):
        test_file = self.get_test_loc('bazel/parse/BUILD')
        result_packages = build.BazelBuildHandler.parse(test_file)
        expected_packages = [
            models.PackageData(
                name='hello-greet',
                type=build.BazelBuildHandler.default_package_type,
                datasource_id=build.BazelBuildHandler.datasource_id,
            ),
            models.PackageData(
                name='hello-world',
                type=build.BazelBuildHandler.default_package_type,
                datasource_id=build.BazelBuildHandler.datasource_id,
            )
        ]
        compare_package_results(expected_packages, result_packages)

    def test_BuckPackage_parse(self):
        test_file = self.get_test_loc('buck/parse/BUCK')
        result_packages = build.BuckPackageHandler.parse(test_file)
        expected_packages = [
            models.PackageData(
                name='app',
                type=build.BuckPackageHandler.default_package_type,
                datasource_id=build.BuckPackageHandler.datasource_id,
            ),
            models.PackageData(
                name='app2',
                type=build.BuckPackageHandler.default_package_type,
                datasource_id=build.BuckPackageHandler.datasource_id,
            ),
        ]
        compare_package_results(expected_packages, result_packages)

    def test_BuckPackage_recognize_with_license(self):
        test_file = self.get_test_loc('buck/parse/license/BUCK')
        test_loc = self.get_test_loc('buck/parse/license/')
        result_package = list(build.BuckPackageHandler.parse(test_file))[0]
        codebase = Codebase(test_loc)
        resource = codebase.get_resource('license/BUCK')
        _detections, license_expression = build.get_license_detections_and_expression(
            result_package, resource, codebase
        )
        assert license_expression == 'apache-2.0'

    def test_MetadataBzl_parse(self):
        test_file = self.get_test_loc('metadatabzl/METADATA.bzl')
        result_packages = build.BuckMetadataBzlHandler.parse(test_file, package_only=True)
        package_data = dict(
            datasource_id=build.BuckMetadataBzlHandler.datasource_id,
            type='github',
            name='example',
            version='0.0.1',
            extracted_license_statement=['BSD-3-Clause'],
            parties=[
                models.Party(
                    type=models.party_org,
                    name='oss_foundation',
                    role='maintainer'
                )
            ],
            extra_data=dict(upstream_hash='deadbeef'),
            homepage_url='https://github.com/example/example',
        )
        expected_packages = [models.PackageData.from_data(package_data=package_data, package_only=True)]
        compare_package_results(expected_packages, result_packages)
    
    def test_MetadataBzl_parse_with_package_url(self):
        test_file = self.get_test_loc('metadatabzl/with-package-url/METADATA.bzl')
        result_packages = build.BuckMetadataBzlHandler.parse(test_file, package_only=True)
        package_data = dict(
            datasource_id=build.BuckMetadataBzlHandler.datasource_id,
            name='animation',
            namespace='androidx.compose.animation',
            type='maven',
            version='0.0.1',
            extracted_license_statement=['BSD-3-Clause'],
            parties=[
                models.Party(
                    type=models.party_org,
                    name='oss_foundation',
                    role='maintainer'
                )
            ],
            homepage_url='https://developer.android.com/jetpack/androidx/releases/compose-animation#0.0.1',
        )
        expected_packages = [models.PackageData.from_data(package_data=package_data, package_only=True)]
        compare_package_results(expected_packages, result_packages)

    def test_MetadataBzl_recognize_new_format(self):
        test_file = self.get_test_loc('metadatabzl/new-format/METADATA.bzl')
        result_packages = build.BuckMetadataBzlHandler.parse(test_file, package_only=True)
        package_data = dict(
            datasource_id=build.BuckMetadataBzlHandler.datasource_id,
            type='github',
            name='example/example',
            version='0.0.1',
            extracted_license_statement='BSD-3-Clause',
            parties=[
                models.Party(
                    type=models.party_org,
                    name='example_org',
                    role='maintainer'
                )
            ],
            download_url='',
            sha1='',
            homepage_url='https://github.com/example/example',
            vcs_url='https://github.com/example/example.git',
            extra_data=dict(vcs_commit_hash="deadbeef")
        )
        expected_packages = [models.PackageData.from_data(package_data=package_data, package_only=True)]
        compare_package_results(expected_packages, result_packages)


class TestBazelModule(PackageTester):
    test_data_dir = os.path.join(os.path.dirname(__file__), 'data/build/bazel/module')

    @staticmethod
    def get_dependencies(package_data):
        return [models.DependentPackage.from_dict(dep) for dep in package_data.dependencies]

    def test_BazelModuleHandler_is_datafile(self):
        assert build.BazelModuleHandler.is_datafile('foo/MODULE.bazel', _bare_filename=True)
        assert not build.BazelModuleHandler.is_datafile('foo/MODULE.bazel.lock', _bare_filename=True)
        assert build.BazelModuleLockHandler.is_datafile('foo/MODULE.bazel.lock', _bare_filename=True)
        assert not build.BazelModuleLockHandler.is_datafile('foo/MODULE.bazel', _bare_filename=True)

    def test_BazelModuleHandler_parse_with_module_deps_and_overrides(self):
        # Based on https://github.com/bazelbuild/bazel-skylib/blob/main/MODULE.bazel
        test_file = self.get_test_loc('basic/MODULE.bazel')
        packages_data = list(build.BazelModuleHandler.parse(test_file))
        expected_loc = 'basic/MODULE.bazel-expected.json'
        self.check_packages_data(packages_data, expected_loc, must_exist=False, regen=REGEN_TEST_FIXTURES)

    def test_BazelModuleHandler_parse_dependency_details(self):
        test_file = self.get_test_loc('basic/MODULE.bazel')
        package_data = list(build.BazelModuleHandler.parse(test_file))[0]
        assert package_data.purl == 'pkg:bazel/bazel_skylib@1.9.2'
        assert package_data.repository_homepage_url == 'https://registry.bazel.build/modules/bazel_skylib/1.9.2'
        assert package_data.extra_data['compatibility_level'] == 1
        assert package_data.extra_data['includes'] == ['//:dev.MODULE.bazel']
        # overrides of transitive modules are kept at the package level
        transitive_overrides = [o['module_name'] for o in package_data.extra_data['overrides']]
        assert transitive_overrides == ['rules_java', 'rules_python']

        dependencies = {dep.purl: dep for dep in self.get_dependencies(package_data)}

        # single_version_override pins a version from a custom registry
        platforms = dependencies['pkg:bazel/platforms@0.0.11?repository_url=https://registry.example.com/bazel']
        assert platforms.extracted_requirement == '0.0.10'
        assert platforms.is_pinned
        assert platforms.is_runtime
        assert platforms.extra_data['override_type'] == 'single_version_override'

        rules_license = dependencies['pkg:bazel/rules_license@1.0.0']
        assert not rules_license.is_pinned
        assert rules_license.extra_data['override_type'] == 'git_override'
        assert rules_license.extra_data['max_compatibility_level'] == 2

        stardoc = dependencies['pkg:bazel/stardoc@0.8.0']
        assert stardoc.scope == 'dev_dependencies'
        assert not stardoc.is_runtime
        assert stardoc.is_optional
        assert stardoc.is_direct
        assert stardoc.extra_data == {'repo_name': 'io_bazel_stardoc'}

        rules_cc = dependencies['pkg:bazel/rules_cc@0.0.17?repository_url=https://registry.example.com/bazel']
        assert rules_cc.extra_data['override_type'] == 'multiple_version_override'
        assert not rules_cc.is_pinned

        gazelle_plugin = dependencies['pkg:bazel/bazel_skylib_gazelle_plugin']
        assert gazelle_plugin.extracted_requirement is None
        assert gazelle_plugin.extra_data == {'override_type': 'local_path_override', 'path': 'gazelle'}

    def test_BazelModuleHandler_parse_without_module_directive(self):
        # From https://github.com/google/allocation-instrumenter/blob/master/MODULE.bazel
        test_file = self.get_test_loc('allocation-instrumenter/MODULE.bazel')
        package_data = list(build.BazelModuleHandler.parse(test_file))[0]
        assert package_data.name is None
        assert package_data.version is None
        assert not package_data.purl
        assert [dep.purl for dep in self.get_dependencies(package_data)] == [
            'pkg:bazel/bazel_skylib@1.9.2',
            'pkg:bazel/rules_java@9.9.0',
            'pkg:bazel/rules_shell@0.10.0',
            'pkg:bazel/google_bazel_common',
        ]
        google_bazel_common = self.get_dependencies(package_data)[-1]
        assert google_bazel_common.extra_data == {
            'override_type': 'git_override',
            'commit': '8ae1b9270ebb7562cfbd7d90e1159e582d89a36d',
            'remote': 'https://github.com/google/bazel-common',
        }

    def test_BazelModuleLockHandler_parse_modern_lockfile(self):
        # Trimmed from https://github.com/google/allocation-instrumenter/blob/master/MODULE.bazel.lock
        test_file = self.get_test_loc('lock-modern/MODULE.bazel.lock')
        packages_data = list(build.BazelModuleLockHandler.parse(test_file))
        expected_loc = 'lock-modern/MODULE.bazel.lock-expected.json'
        self.check_packages_data(packages_data, expected_loc, must_exist=False, regen=REGEN_TEST_FIXTURES)

    def test_BazelModuleLockHandler_parse_modern_lockfile_reports_selected_versions(self):
        test_file = self.get_test_loc('lock-modern/MODULE.bazel.lock')
        package_data = list(build.BazelModuleLockHandler.parse(test_file))[0]
        assert not package_data.purl
        assert package_data.extra_data == {'lock_file_version': 28}

        # MODULE.bazel files are listed for all candidate versions but only the
        # selected version has a source.json
        assert [dep.purl for dep in self.get_dependencies(package_data)] == [
            'pkg:bazel/bazel_skylib@1.9.2',
            'pkg:bazel/internal_lib@1.2.3?repository_url=https://registry.example.com/bazel',
            'pkg:bazel/platforms@1.0.0',
            'pkg:bazel/rules_java@9.9.0',
            'pkg:bazel/rules_pkg@1.0.1',
            'pkg:bazel/toml.bzl@0.3.0',
        ]
        dependencies = self.get_dependencies(package_data)
        for dep in dependencies:
            assert dep.is_pinned
            assert not dep.is_direct
            assert dep.is_runtime
            assert dep.resolved_package['purl'] == dep.purl
            assert dep.resolved_package['is_virtual']
            assert dep.resolved_package['sha256'] is None

        internal_lib = dependencies[1].resolved_package
        assert internal_lib['api_data_url'] == 'https://registry.example.com/bazel/modules/internal_lib/1.2.3/source.json'
        assert internal_lib['repository_homepage_url'] is None

        rules_pkg = dependencies[4].resolved_package
        assert rules_pkg['repository_homepage_url'] == 'https://registry.bazel.build/modules/rules_pkg/1.0.1'
        assert rules_pkg['extra_data'] == {
            'source_json_sha256': 'bd82e5d7b9ce2d31e380dd9f50c111d678c3bdaca190cb76b0e1c71b05e1ba8a',
            'module_bazel_sha256': '5b1df97dbc29623bccdf2b0dcd0f5cb08e2f2c9050aab1092fd39a41e82686ff',
        }

    def test_BazelModuleLockHandler_parse_legacy_lockfile(self):
        # Trimmed from https://github.com/bazelbuild/bazel/blob/7.1.1/MODULE.bazel.lock
        test_file = self.get_test_loc('lock-legacy/MODULE.bazel.lock')
        packages_data = list(build.BazelModuleLockHandler.parse(test_file))
        expected_loc = 'lock-legacy/MODULE.bazel.lock-expected.json'
        self.check_packages_data(packages_data, expected_loc, must_exist=False, regen=REGEN_TEST_FIXTURES)

    def test_BazelModuleLockHandler_parse_legacy_lockfile_details(self):
        test_file = self.get_test_loc('lock-legacy/MODULE.bazel.lock')
        package_data = list(build.BazelModuleLockHandler.parse(test_file))[0]
        assert package_data.purl == 'pkg:bazel/bazel'
        assert package_data.extra_data == {'lock_file_version': 6}

        dependencies = {dep.purl: dep for dep in self.get_dependencies(package_data)}
        # built-in Bazel modules are not reported
        assert 'pkg:bazel/bazel_tools' not in dependencies
        assert 'pkg:bazel/local_config_platform' not in dependencies

        rules_cc = dependencies['pkg:bazel/rules_cc@0.0.9']
        assert rules_cc.is_pinned
        assert rules_cc.is_direct
        resolved = rules_cc.resolved_package
        assert resolved['download_url'] == 'https://github.com/bazelbuild/rules_cc/releases/download/0.0.9/rules_cc-0.0.9.tar.gz'
        assert resolved['sha256'] == '2037875b9a4456dce4a79d112a8ae885bbc4aad968e6587dca6e64f3a0900cdf'

        # transitive dependency
        assert not dependencies['pkg:bazel/buildozer@6.4.0.2'].is_direct

        # local_path_override module without a version
        remoteapis = dependencies['pkg:bazel/remoteapis']
        assert remoteapis.is_direct
        assert not remoteapis.is_pinned

    def test_BazelModuleLockHandler_parse_legacy_v1_lockfile_with_prefixed_attributes(self):
        # Trimmed from https://github.com/caseyduquettesc/rules_python_pytest/blob/331e0e511130cf4859b7589a479db6c553974abf/MODULE.bazel.lock
        test_file = self.get_test_loc('lock-legacy-v1/MODULE.bazel.lock')
        package_data = list(build.BazelModuleLockHandler.parse(test_file))[0]
        assert package_data.purl == 'pkg:bazel/caseyduquettesc_rules_python_pytest@0.0.0'
        assert [(dep.purl, dep.is_direct) for dep in self.get_dependencies(package_data)] == [
            ('pkg:bazel/bazel_skylib@1.4.2', True),
            ('pkg:bazel/gazelle@0.29.0', True),
            ('pkg:bazel/platforms@0.0.5', True),
            ('pkg:bazel/rules_cc@0.0.2', False),
        ]
        gazelle = self.get_dependencies(package_data)[1].resolved_package
        assert gazelle['download_url'] == 'https://github.com/bazelbuild/bazel-gazelle/archive/refs/tags/v0.29.0.tar.gz'
        assert gazelle['extra_data'] == {
            'repo_rule': 'http_archive',
            'integrity': 'sha256-G0yOKy59ICNoEDYtYSiP2q0ZLs2048SblTzgxc7oJYo=',
            'strip_prefix': 'bazel-gazelle-0.29.0',
        }

    def test_get_sha256_from_integrity(self):
        assert build.get_sha256_from_integrity('sha256-0gyVGWDtd8t7NBwqWUiFNOSU1a0dMMSBjHNtV3cqn+8=') == (
            'd20c951960ed77cb7b341c2a59488534e494d5ad1d30c4818c736d57772a9fef'
        )
        assert build.get_sha256_from_integrity('sha512-abc') is None
        assert build.get_sha256_from_integrity('sha256-not base64!') is None
        assert build.get_sha256_from_integrity(None) is None

    def test_get_bazel_qualifiers_and_homepage_for_default_and_custom_registries(self):
        assert build.get_bazel_qualifiers(None) == {}
        assert build.get_bazel_qualifiers('https://bcr.bazel.build/') == {}
        assert build.get_bazel_qualifiers('https://example.com/registry/') == {
            'repository_url': 'https://example.com/registry'
        }
        assert build.get_bazel_repository_homepage_url('foo') == 'https://registry.bazel.build/modules/foo'
        assert build.get_bazel_repository_homepage_url('foo', '1.0') == 'https://registry.bazel.build/modules/foo/1.0'
        assert build.get_bazel_repository_homepage_url('foo', '1.0', 'https://example.com/registry') is None
        assert build.get_bazel_repository_homepage_url(None) is None

    def test_end2end_scan_can_assemble_bazel_module_with_lockfile_and_build(self):
        # A module with MODULE.bazel, MODULE.bazel.lock, a root BUILD with a
        # target named after the module and another target, and a subdir/BUILD
        test_dir = self.get_test_loc('end2end')
        expected_file = self.get_test_loc('end2end-expected.json', must_exist=False)
        result_file = self.get_temp_file('results.json')
        run_scan_click(['--package', '--strip-root', test_dir, '--json-pp', result_file])
        check_json_scan(expected_file, result_file, remove_uuid=True, regen=REGEN_TEST_FIXTURES)

    def test_end2end_scan_can_assemble_bazel_root_module_without_module_directive(self):
        # Based on https://github.com/google/allocation-instrumenter
        test_dir = self.get_test_loc('allocation-instrumenter')
        expected_file = self.get_test_loc('allocation-instrumenter-expected.json', must_exist=False)
        result_file = self.get_temp_file('results.json')
        run_scan_click(['--package', '--strip-root', test_dir, '--json-pp', result_file])
        check_json_scan(expected_file, result_file, remove_uuid=True, regen=REGEN_TEST_FIXTURES)

    def test_bazel_module_assembly_does_not_depend_on_datafiles_visit_order(self):
        test_dir = self.get_test_loc('end2end')

        def assemble_from(datafile_name):
            codebase = Codebase(
                location=test_dir,
                resource_attributes=PackageScanner.resource_attributes,
            )
            for resource in codebase.walk():
                if not resource.is_file:
                    continue
                for handler in (build.BazelBuildHandler, build.BazelModuleHandler, build.BazelModuleLockHandler):
                    if handler.is_datafile(resource.location):
                        resource.package_data = [
                            pd.to_dict() for pd in handler.parse(resource.location)
                        ]
                        resource.save(codebase)

            resource = codebase.get_resource(f'end2end/{datafile_name}')
            package_data = models.PackageData.from_dict(resource.package_data[0])
            handler = {
                'BUILD': build.BazelBuildHandler,
                'MODULE.bazel': build.BazelModuleHandler,
                'MODULE.bazel.lock': build.BazelModuleLockHandler,
            }[datafile_name]
            items = list(handler.assemble(package_data, resource, codebase, models.add_to_package))
            packages = [
                (item.purl, item.datafile_paths, item.datasource_ids)
                for item in items if isinstance(item, models.Package)
            ]
            dependencies = [
                (item.purl, item.datafile_path, item.for_package_uid and item.for_package_uid.split('?')[0])
                for item in items if isinstance(item, models.Dependency)
            ]
            resources = [item.path for item in items if not isinstance(item, (models.Package, models.Dependency))]
            return packages, dependencies, resources

        # the BUILD file defers to the module handlers when next to MODULE.bazel
        assert assemble_from('BUILD') == ([], [], [])

        from_module = assemble_from('MODULE.bazel')
        from_lockfile = assemble_from('MODULE.bazel.lock')
        assert from_module == from_lockfile

        packages, dependencies, resources = from_module
        assert packages == [
            (
                'pkg:bazel/hello_module@1.2.0',
                ['end2end/MODULE.bazel', 'end2end/MODULE.bazel.lock', 'end2end/BUILD'],
                ['bazel_module', 'bazel_module_lock', 'bazel_build'],
            ),
            ('pkg:bazel/hello_tool', ['end2end/BUILD'], ['bazel_build']),
        ]
        assert len(dependencies) == 6
        assert all(uid == 'pkg:bazel/hello_module@1.2.0' for _, _, uid in dependencies)
        assert resources == ['end2end/MODULE.bazel', 'end2end/MODULE.bazel.lock', 'end2end/BUILD']
