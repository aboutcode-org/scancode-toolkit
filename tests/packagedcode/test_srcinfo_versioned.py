#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import os.path

from packagedcode import srcinfo
from packages_test_utils import PackageTester

test_data_dir = os.path.join(os.path.dirname(__file__), "data")


class TestSrcinfoVersionedDependencies(PackageTester):
    test_data_dir = test_data_dir

    def test_version_constraint_is_kept_out_of_the_purl(self):
        test_file = self.get_test_loc("srcinfo/versioned-dependencies.SRCINFO")
        package = list(srcinfo.ArchSrcinfoHandler.parse(test_file))[0]

        dependencies = {
            (dependency.scope, dependency.purl, dependency.extracted_requirement)
            for dependency in package.dependencies
        }
        assert dependencies == {
            ("dependencies", "pkg:alpm/glibc", ">=2.28"),
            ("dependencies", "pkg:alpm/bash", "bash"),
            ("dependencies", "pkg:alpm/libfoo", "=1.2"),
            ("build", "pkg:alpm/cmake", ">=3.20"),
            ("optional", "pkg:alpm/python", "python"),
        }
