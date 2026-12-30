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
from unittest.mock import MagicMock
from unittest.mock import patch

import pytest

from commoncode import fetch


def _mock_ok_response(content=b"payload"):
    response = MagicMock()
    response.status_code = 200
    response.content = content
    return response


def test_download_url_strips_query_and_fragment():
    with tempfile.TemporaryDirectory() as tmp_dir:
        with (
            patch("commoncode.fetch.requests.get", return_value=_mock_ok_response(b"data")),
            patch("commoncode.fetch.fileutils.get_temp_dir", return_value=tmp_dir),
        ):
            output = fetch.download_url("https://example.com/archive.tar.gz?token=abc#v1")
            assert os.path.basename(output) == "archive.tar.gz"
            assert os.path.dirname(output) == tmp_dir
            with open(output, "rb") as fh:
                assert fh.read() == b"data"


@pytest.mark.parametrize(
    "url,file_name",
    [
        ("https://example.com/pkg/", None),
        ("https://example.com/", None),
        ("https://example.com/a.tar.gz", "../escape.tar.gz"),
        ("https://example.com/a.tar.gz", "sub/file.tar.gz"),
        ("https://example.com/a.tar.gz", "sub\\file.tar.gz"),
        ("https://example.com/a.tar.gz", "/etc/passwd"),
        ("https://example.com/a.tar.gz", "."),
        ("https://example.com/a.tar.gz", ".."),
    ],
)
def test_download_url_rejects_invalid_file_name(url, file_name):
    with patch("commoncode.fetch.requests.get") as mock_get:
        with pytest.raises(ValueError, match="Invalid download file_name"):
            fetch.download_url(url, file_name=file_name)
        mock_get.assert_not_called()