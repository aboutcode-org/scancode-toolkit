#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import fnmatch
import io
import os
import pickle
import re
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest import mock

import pytest

from packagedcode import cache
from commoncode.fileutils import as_posixpath
from commoncode.system import py314

from packages_test_utils import PackageTester


TEST_DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')


class TestMultiregexPatterns(PackageTester):
    test_data_dir = TEST_DATA_DIR

    def test_build_mappings_and_multiregex_patterns_works(self):
        from packagedcode.about import AboutFileHandler

        multiregexes = cache.build_mappings_and_multiregex_patterns(
            datafile_handlers=[AboutFileHandler],
        )
        if py314:
            about_regex_pattern = '(?s:.*\\.ABOUT)\\z'
        else:
            about_regex_pattern = '(?s:.*\\.ABOUT)\\Z'
        assert multiregexes.patterns == [(about_regex_pattern, ['.about'])]
        assert multiregexes.handler_by_regex == {about_regex_pattern: ['about_file']}

    def test_build_package_cache_works(self):
        from packagedcode.about import AboutFileHandler
        from packagedcode.bower import BowerJsonHandler

        package_cache_dir = self.get_test_loc('cache/')
        package_cache = cache.PkgManifestPatternsCache.load_or_build(
            packagedcode_cache_dir=package_cache_dir,
            application_package_datafile_handlers=[AboutFileHandler],
            system_package_datafile_handlers=[BowerJsonHandler],
            force=True,
        )
        test_path = "scancode-toolkit.ABOUT"

        assert not package_cache.system_package_matcher.match(test_path)
        assert package_cache.application_package_matcher.match(test_path)
        
        regex, _match = package_cache.all_package_matcher.match(test_path).pop()
        assert package_cache.handler_by_regex.get(regex.pattern).pop() == AboutFileHandler.datasource_id

    def test_empty_file_scan_works(self):

        test_file = self.get_test_loc('cache/.gitignore')
        package_path = as_posixpath(test_file)
        package_matcher = cache.get_cache()

        assert not package_matcher.all_package_matcher.match(package_path)

    def test_get_prematchers_from_glob_pattern(self):

        from packagedcode.pypi import PyprojectTomlHandler

        prematchers = cache.get_prematchers_from_glob_pattern(PyprojectTomlHandler.path_patterns[0])
        assert "pyproject.toml" in prematchers


class UncompilablePattern:
    """
    Pickle as a regex that cannot be compiled, like the patterns of a cache
    built by a Python version that supports regex syntax this one does not.
    """

    def __reduce__(self):
        return re.compile, ('(?s:.*\\.ABOUT)\\q',)


class TestPackageCacheFile(PackageTester):
    test_data_dir = TEST_DATA_DIR

    def load_or_build(self, packagedcode_cache_dir, force=False, application_handlers=None):
        from packagedcode.about import AboutFileHandler
        from packagedcode.bower import BowerJsonHandler

        return cache.PkgManifestPatternsCache.load_or_build(
            packagedcode_cache_dir=packagedcode_cache_dir,
            scancode_cache_dir=self.get_temp_dir(),
            application_package_datafile_handlers=application_handlers or [AboutFileHandler],
            system_package_datafile_handlers=[BowerJsonHandler],
            force=force,
        )

    def check_cache_works(self, package_cache):
        from packagedcode.about import AboutFileHandler

        matches = package_cache.all_package_matcher.match('scancode-toolkit.ABOUT')
        regex, _match = matches.pop()
        assert package_cache.handler_by_regex[regex.pattern] == [AboutFileHandler.datasource_id]

    def test_load_or_build_ignores_cache_files_of_other_python_versions(self):
        package_cache_dir = self.get_temp_dir()
        index_dir = os.path.join(package_cache_dir, cache.PACKAGE_INDEX_DIR)
        os.makedirs(index_dir)
        # "index_cache" is the name used by all Python versions in ScanCode 33.0.0
        other_cache_files = ['index_cache', 'index_cache-py99-0123456789abcdef']
        for other_cache_file in other_cache_files:
            with open(os.path.join(index_dir, other_cache_file), 'wb') as out:
                pickle.dump(UncompilablePattern(), out)
        with open(os.path.join(index_dir, 'index_cache'), 'rb') as inp:
            legacy_cache = inp.read()

        stdout = io.StringIO()
        with redirect_stdout(stdout):
            package_cache = self.load_or_build(package_cache_dir)

        assert stdout.getvalue() == ''
        self.check_cache_works(package_cache)
        new_cache_files = set(os.listdir(index_dir)) - set(other_cache_files)
        assert len(new_cache_files) == 1
        with open(os.path.join(index_dir, 'index_cache'), 'rb') as inp:
            assert inp.read() == legacy_cache

    def test_load_or_build_loads_saved_cache_without_rebuilding(self):
        package_cache_dir = self.get_temp_dir()
        self.load_or_build(package_cache_dir)

        with mock.patch.object(cache, 'build_mappings_and_multiregex_patterns') as build:
            package_cache = self.load_or_build(package_cache_dir)

        build.assert_not_called()
        self.check_cache_works(package_cache)

    def test_load_or_build_rebuilds_cache_when_handlers_change(self):
        from packagedcode.about import AboutFileHandler
        from packagedcode.npm import NpmPackageJsonHandler

        package_cache_dir = self.get_temp_dir()
        self.load_or_build(package_cache_dir, application_handlers=[AboutFileHandler])

        package_cache = self.load_or_build(
            package_cache_dir,
            application_handlers=[AboutFileHandler, NpmPackageJsonHandler],
        )

        self.check_cache_works(package_cache)
        regex, _match = package_cache.all_package_matcher.match('foo/package.json').pop()
        npm_datasource_id = NpmPackageJsonHandler.datasource_id
        assert package_cache.handler_by_regex[regex.pattern] == [npm_datasource_id]

    def test_load_or_build_does_not_load_cache_saved_with_another_format_version(self):
        package_cache_dir = self.get_temp_dir()
        format_version = cache.PACKAGE_INDEX_FORMAT_VERSION
        with mock.patch.object(cache, 'PACKAGE_INDEX_FORMAT_VERSION', format_version - 1):
            self.load_or_build(package_cache_dir)

        build = mock.Mock(wraps=cache.build_mappings_and_multiregex_patterns)
        with mock.patch.object(cache, 'build_mappings_and_multiregex_patterns', build):
            package_cache = self.load_or_build(package_cache_dir)

        assert build.called
        self.check_cache_works(package_cache)
        index_dir = os.path.join(package_cache_dir, cache.PACKAGE_INDEX_DIR)
        assert len(os.listdir(index_dir)) == 2

    def test_load_or_build_does_not_load_cache_saved_by_another_python_version(self):
        package_cache_dir = self.get_temp_dir()
        other_python = SimpleNamespace(version_info=SimpleNamespace(major=3, minor=99))
        with mock.patch.object(cache, 'sys', other_python):
            self.load_or_build(package_cache_dir)

        build = mock.Mock(wraps=cache.build_mappings_and_multiregex_patterns)
        with mock.patch.object(cache, 'build_mappings_and_multiregex_patterns', build):
            package_cache = self.load_or_build(package_cache_dir)

        assert build.called
        self.check_cache_works(package_cache)
        index_dir = os.path.join(package_cache_dir, cache.PACKAGE_INDEX_DIR)
        assert len(os.listdir(index_dir)) == 2

    def test_load_or_build_returns_cache_that_cannot_be_saved(self):
        package_cache_dir = self.get_temp_dir()
        error = PermissionError(13, 'Permission denied')

        with mock.patch.object(cache.PkgManifestPatternsCache, 'dump', side_effect=error):
            package_cache = self.load_or_build(package_cache_dir)

        self.check_cache_works(package_cache)

    def test_load_or_build_removes_partially_saved_cache_file(self):
        package_cache_dir = self.get_temp_dir()

        def dump_partially(package_cache, cache_file):
            with open(cache_file, 'wb') as out:
                out.write(b'partial')
            raise OSError(28, 'No space left on device')

        with mock.patch.object(cache.PkgManifestPatternsCache, 'dump', dump_partially):
            package_cache = self.load_or_build(package_cache_dir)

        self.check_cache_works(package_cache)
        index_dir = os.path.join(package_cache_dir, cache.PACKAGE_INDEX_DIR)
        assert os.listdir(index_dir) == []

    def test_load_or_build_returns_cache_if_unsaved_cache_file_cannot_be_removed(self):
        package_cache_dir = self.get_temp_dir()

        def dump_and_leave_undeletable_path(package_cache, cache_file):
            # os.remove() fails on a directory, like on a file in a read-only directory
            os.makedirs(cache_file)
            raise PermissionError(13, 'Permission denied')

        with mock.patch.object(
            cache.PkgManifestPatternsCache, 'dump', dump_and_leave_undeletable_path
        ):
            package_cache = self.load_or_build(package_cache_dir)

        self.check_cache_works(package_cache)

    def test_load_or_build_with_force_fails_if_cache_cannot_be_saved(self):
        package_cache_dir = self.get_temp_dir()
        error = PermissionError(13, 'Permission denied')

        with mock.patch.object(cache.PkgManifestPatternsCache, 'dump', side_effect=error):
            with pytest.raises(PermissionError):
                self.load_or_build(package_cache_dir, force=True)
