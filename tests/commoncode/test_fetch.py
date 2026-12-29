#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

from unittest import TestCase
from unittest import mock

from commoncode.fetch import ping_url


class TestPingUrl(TestCase):

    def test_ping_url_returns_true_when_url_is_reachable(self):
        url = "https://example.com"
        with mock.patch("urllib.request.urlopen") as mock_urlopen:
            assert ping_url(url) is True
        mock_urlopen.assert_called_once_with(url)

    def test_ping_url_returns_false_when_url_is_not_reachable(self):
        url = "https://example.com"
        with mock.patch("urllib.request.urlopen") as mock_urlopen:
            mock_urlopen.side_effect = OSError("unreachable")
            assert ping_url(url) is False
        mock_urlopen.assert_called_once_with(url)
