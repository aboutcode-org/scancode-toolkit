#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import os.path

from packagedcode import pixi
from packages_test_utils import PackageTester
from scancode_config import REGEN_TEST_FIXTURES

test_data_dir = os.path.join(os.path.dirname(__file__), 'data')


class TestPixi(PackageTester):
    test_data_dir = test_data_dir

    def test_pixi_toml_is_package_data_file(self):
        test_file = self.get_test_loc('pixi/pixi.toml')
        assert pixi.PixiTomlHandler.is_datafile(test_file)

    def test_pixi_lock_is_package_data_file(self):
        test_file = self.get_test_loc('pixi/pixi.lock')
        assert pixi.PixiLockHandler.is_datafile(test_file)

    def test_parse_pixi_toml(self):
        test_loc = self.get_test_loc('pixi/pixi.toml')
        expected_loc = self.get_test_loc('pixi/pixi.toml-expected.json')
        package_data = pixi.PixiTomlHandler.parse(test_loc)
        self.check_packages_data(
            package_data, expected_loc, regen=REGEN_TEST_FIXTURES
        )

    def test_parse_pixi_lock(self):
        test_loc = self.get_test_loc('pixi/pixi.lock')
        expected_loc = self.get_test_loc('pixi/pixi.lock-expected.json')
        package_data = pixi.PixiLockHandler.parse(test_loc)
        self.check_packages_data(
            package_data, expected_loc, regen=REGEN_TEST_FIXTURES
        )


def test_pinned_version():
    assert pixi.pinned_version('==1.2.3') == ('1.2.3', True)
    assert pixi.pinned_version('==1.2.*') == (None, False)
    assert pixi.pinned_version('>=1.2,<2') == (None, False)
    assert pixi.pinned_version('*') == (None, False)
    assert pixi.pinned_version(None) == (None, False)


def test_parse_conda_url():
    parsed = pixi.parse_conda_url(
        'https://conda.anaconda.org/conda-forge/linux-64/'
        'numpy-1.26.4-py311h_0.conda'
    )
    assert parsed == dict(
        name='numpy',
        version='1.26.4',
        build='py311h_0',
        subdir='linux-64',
        channel='conda-forge',
        channel_url='https://conda.anaconda.org/conda-forge',
    )
    parsed = pixi.parse_conda_url(
        'https://prefix.dev/conda-forge/noarch/'
        'ca-certificates-2024.12.14-hbcca054_0.tar.bz2'
    )
    assert parsed['name'] == 'ca-certificates'
    assert parsed['version'] == '2024.12.14'
    assert parsed['subdir'] == 'noarch'
    assert pixi.parse_conda_url('https://example.com/file.zip') is None
    assert pixi.parse_conda_url(None) is None


def test_parse_authors():
    parties = pixi.parse_authors([
        'Jane Doe <jane@example.com>',
        'John Smith',
        {'name': 'Acme Inc', 'email': 'dev@acme.example'},
    ])
    assert [(p.name, p.email) for p in parties] == [
        ('Jane Doe', 'jane@example.com'),
        ('John Smith', None),
        ('Acme Inc', 'dev@acme.example'),
    ]
