#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import json
from os.path import dirname
from os.path import join

from commoncode.testcase import FileDrivenTesting
from scancode import results_cache


class TestResultsCache(FileDrivenTesting):
    test_data_dir = join(dirname(__file__), 'data')
    test_results_cache = join(test_data_dir, 'results_cache/results')
    test_results_cache_index = "b0e3dd13b9b5980bb1ca7aab89e5490cb136952374489a755947ac004309b035"

    def test_compute_results_cache_index(self):
        test_file_loc = self.get_test_loc('results_cache/package.json')
        results_cache_index = results_cache.compute_results_cache_index(location=test_file_loc, filename='package.json')
        assert results_cache_index == self.test_results_cache_index

    def test_compute_scan_options_fingerprint_is_stable(self):
        options = {'license_text': True, 'license_score': 0}
        same_options_other_order = {'license_score': 0, 'license_text': True}
        assert results_cache.compute_scan_options_fingerprint(options) == results_cache.compute_scan_options_fingerprint(same_options_other_order)

    def test_compute_scan_options_fingerprint_changes_with_options(self):
        without_text = results_cache.compute_scan_options_fingerprint({'license_text': False})
        with_text = results_cache.compute_scan_options_fingerprint({'license_text': True})
        assert without_text != with_text

    def test_compute_results_cache_index_includes_scan_options(self):
        test_file_loc = self.get_test_loc('results_cache/package.json')
        with_text = results_cache.compute_results_cache_index(
            location=test_file_loc,
            filename='package.json',
            scan_options_fingerprint=results_cache.compute_scan_options_fingerprint({'license_text': True}),
        )
        without_text = results_cache.compute_results_cache_index(
            location=test_file_loc,
            filename='package.json',
            scan_options_fingerprint=results_cache.compute_scan_options_fingerprint({'license_text': False}),
        )
        assert with_text != without_text

    def test_compute_results_cache_index_without_scan_options_is_unchanged(self):
        test_file_loc = self.get_test_loc('results_cache/package.json')
        results_cache_index = results_cache.compute_results_cache_index(
            location=test_file_loc,
            filename='package.json',
        )
        assert results_cache_index == self.test_results_cache_index

    def test_get_results_cache_directory_location(self):
        results_cache_directory_location = results_cache.get_results_cache_directory_location(
            results_cache_index=self.test_results_cache_index,
            results_cache_dir=self.test_results_cache,
        )
        expected_results_cache_directory_location = join(
            self.test_results_cache, 'b0/e3/dd13b9b5980bb1ca7aab89e5490cb136952374489a755947ac004309b035'
        )
        assert results_cache_directory_location == expected_results_cache_directory_location

    def test_get_results_cache_file_location(self):
        for plugin_name in ['copyrights', 'emails', 'info', 'licenses', 'packages', 'urls']:
            results_cache_file_location = results_cache.get_results_cache_file_location(
                results_cache_index=self.test_results_cache_index,
                plugin_name=plugin_name,
                results_cache_dir=self.test_results_cache,
            )
            expected_results_cache_file_location = join(
                self.test_results_cache, 'b0/e3/dd13b9b5980bb1ca7aab89e5490cb136952374489a755947ac004309b035', plugin_name
            )
            assert results_cache_file_location == expected_results_cache_file_location

    def test_get_results_cache_data(self):
        for plugin_name in ['copyrights', 'emails', 'info', 'licenses', 'packages', 'urls']:
            results_cache_data = results_cache.get_results_cache_data(
                results_cache_index=self.test_results_cache_index,
                plugin_name=plugin_name,
                results_cache_dir=self.test_results_cache,
            )
            expected_results_cache_file_location = join(
                self.test_results_cache, 'b0/e3/dd13b9b5980bb1ca7aab89e5490cb136952374489a755947ac004309b035', plugin_name
            )
            with open(expected_results_cache_file_location) as f:
                expected_results_cache_data = json.load(f)
            assert results_cache_data == expected_results_cache_data

    def test_update_results_cache_data(self):
        temp_results_cache_directory_location = self.get_temp_dir()
        test_plugin_name = 'test'
        test_data = {
            'name': 'asdf',
            'version': '1.0.0',
        }
        results_cache.update_results_cache_data(
            results_cache_index=self.test_results_cache_index,
            plugin_name=test_plugin_name,
            results=test_data,
            results_cache_dir=temp_results_cache_directory_location,
        )
        results_cache_file_location = join(
            temp_results_cache_directory_location,
            'b0/e3/dd13b9b5980bb1ca7aab89e5490cb136952374489a755947ac004309b035',
            test_plugin_name
        )
        with open(results_cache_file_location) as f:
            results_cache_data = json.load(f)
        assert results_cache_data == test_data

    def test_get_results_cache_data_with_corrupt_cache_file(self):
        import os
        temp_dir = self.get_temp_dir()
        cache_subdir = join(
            temp_dir,
            'b0', 'e3',
            'dd13b9b5980bb1ca7aab89e5490cb136952374489a755947ac004309b035',
        )
        os.makedirs(cache_subdir)
        corrupt_file = join(cache_subdir, 'licenses')
        with open(corrupt_file, 'w') as f:
            f.write('{broken_json')
        result = results_cache.get_results_cache_data(
            results_cache_index=self.test_results_cache_index,
            plugin_name='licenses',
            results_cache_dir=temp_dir,
        )
        assert result == {}
