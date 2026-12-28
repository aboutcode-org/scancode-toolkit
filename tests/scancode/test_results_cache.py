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

    def test_compute_results_cache_index_varies_with_scan_options(self):
        test_file_loc = self.get_test_loc('results_cache/package.json')
        default_index = results_cache.compute_results_cache_index(
            location=test_file_loc,
            filename='package.json',
        )
        empty_opts_index = results_cache.compute_results_cache_index(
            location=test_file_loc,
            filename='package.json',
            scan_options={},
        )
        with_text_index = results_cache.compute_results_cache_index(
            location=test_file_loc,
            filename='package.json',
            scan_options={'include_text': True},
        )
        with_score_index = results_cache.compute_results_cache_index(
            location=test_file_loc,
            filename='package.json',
            scan_options={'min_score': 80},
        )
        ordered_a = results_cache.compute_results_cache_index(
            location=test_file_loc,
            filename='package.json',
            scan_options={'include_text': True, 'min_score': 80},
        )
        ordered_b = results_cache.compute_results_cache_index(
            location=test_file_loc,
            filename='package.json',
            scan_options={'min_score': 80, 'include_text': True},
        )
        assert default_index == self.test_results_cache_index
        assert empty_opts_index == default_index
        assert with_text_index != default_index
        assert with_score_index != default_index
        assert with_text_index != with_score_index
        assert ordered_a == ordered_b

    def test_get_scanner_cache_options_extracts_non_default_partial_options(self):
        from functools import partial

        def sample_scanner(location, include_text=False, min_score=0, **kwargs):
            return {}

        default_partial = partial(sample_scanner, include_text=False, min_score=0)
        custom_partial = partial(sample_scanner, include_text=True, min_score=0)

        assert results_cache.get_scanner_cache_options(sample_scanner) == {}
        assert results_cache.get_scanner_cache_options(default_partial) == {}
        assert results_cache.get_scanner_cache_options(custom_partial) == {'include_text': True}
        assert results_cache.get_scanner_cache_options(
            custom_partial,
            default_func=default_partial,
        ) == {'include_text': True}
        assert results_cache.get_scanner_cache_options(
            default_partial,
            default_func=default_partial,
        ) == {}

    def test_scan_resource_does_not_reuse_cache_across_different_options(self):
        from functools import partial
        from unittest import mock

        from scancode import Scanner
        from scancode.cli import scan_resource

        temp_cache_dir = self.get_temp_dir()
        test_file_loc = self.get_test_loc('results_cache/package.json')
        calls = []

        def fake_license_scanner(location, include_text=False, **kwargs):
            calls.append(('licenses', include_text))
            match = {'expression': 'mit'}
            if include_text:
                match['matched_text'] = 'MIT'
            return {'license_matches': [match]}

        def fake_copyright_scanner(location, **kwargs):
            calls.append(('copyrights', None))
            return {'copyrights': ['Copyright Example']}

        orig_get = results_cache.get_results_cache_data
        orig_update = results_cache.update_results_cache_data

        def patched_get(results_cache_index, plugin_name, results_cache_dir=temp_cache_dir):
            return orig_get(
                results_cache_index=results_cache_index,
                plugin_name=plugin_name,
                results_cache_dir=temp_cache_dir,
            )

        def patched_update(results_cache_index, plugin_name, results, results_cache_dir=temp_cache_dir):
            return orig_update(
                results_cache_index=results_cache_index,
                plugin_name=plugin_name,
                results=results,
                results_cache_dir=temp_cache_dir,
            )

        with mock.patch.object(results_cache, 'get_results_cache_data', side_effect=patched_get), \
             mock.patch.object(results_cache, 'update_results_cache_data', side_effect=patched_update):
            # 1. Populate cache without include_text
            scanners_without_text = [
                Scanner(name='licenses', function=partial(fake_license_scanner, include_text=False)),
                Scanner(name='copyrights', function=fake_copyright_scanner),
            ]
            _, _, errs1, _, res1, _ = scan_resource(
                (test_file_loc, 'package.json'),
                scanners=scanners_without_text,
                with_threading=False,
                use_cached_results=True,
            )
            assert errs1 == []
            assert 'matched_text' not in res1['license_matches'][0]
            assert calls == [('licenses', False), ('copyrights', None)]

            # 2. Re-scan with include_text=True: licenses must re-run, copyrights stays cached
            scanners_with_text = [
                Scanner(name='licenses', function=partial(fake_license_scanner, include_text=True)),
                Scanner(name='copyrights', function=fake_copyright_scanner),
            ]
            _, _, errs2, _, res2, _ = scan_resource(
                (test_file_loc, 'package.json'),
                scanners=scanners_with_text,
                with_threading=False,
                use_cached_results=True,
            )
            assert errs2 == []
            assert res2['license_matches'][0].get('matched_text') == 'MIT'
            assert res2['copyrights'] == ['Copyright Example']
            assert calls == [('licenses', False), ('copyrights', None), ('licenses', True)]

            # 3. Re-scan again with include_text=True: both hit cache
            _, _, errs3, _, res3, _ = scan_resource(
                (test_file_loc, 'package.json'),
                scanners=scanners_with_text,
                with_threading=False,
                use_cached_results=True,
            )
            assert errs3 == []
            assert res3['license_matches'][0].get('matched_text') == 'MIT'
            assert calls == [('licenses', False), ('copyrights', None), ('licenses', True)]

