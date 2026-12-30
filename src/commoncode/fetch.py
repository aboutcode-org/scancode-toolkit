#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import logging
import os
import posixpath
from urllib.parse import urlparse

import requests
from requests.exceptions import ConnectionError
from requests.exceptions import InvalidSchema

from commoncode import fileutils

logger = logging.getLogger(__name__)
# import sys
# logging.basicConfig(level=logging.DEBUG, stream=sys.stdout)
# logger.setLevel(logging.DEBUG)


def download_url(url, file_name=None, verify=True, timeout=10):
    """
    Fetch `url` and return the temporary location where the fetched content was
    saved. Use `file_name` if provided or create a new `file_name` base on the last
    url segment. If `verify` is True, SSL certification is performed. Otherwise, no
    verification is done but a warning will be printed.
    `timeout` is the timeout in seconds.
    """
    requests_args = dict(timeout=timeout, verify=verify)
    if not file_name:
        parsed_path = urlparse(url).path
        file_name = posixpath.basename(parsed_path)
    if (
        not file_name
        or file_name in (".", "..")
        or os.path.basename(file_name) != file_name
        or "/" in file_name
        or "\\" in file_name
    ):
        raise ValueError("Invalid download file_name: %(file_name)r" % locals())

    try:
        response = requests.get(url, **requests_args)
    except (ConnectionError, InvalidSchema) as e:
        logger.error("download_url: Download failed for %(url)r" % locals())
        raise

    status = response.status_code
    if status != 200:
        msg = "download_url: Download failed for %(url)r with %(status)r" % locals()
        logger.error(msg)
        raise Exception(msg)

    tmp_dir = fileutils.get_temp_dir(prefix="fetch-")
    output_file = os.path.join(tmp_dir, file_name)
    if os.path.dirname(os.path.abspath(output_file)) != os.path.abspath(tmp_dir):
        raise ValueError("Invalid download file_name: %(file_name)r" % locals())
    with open(output_file, "wb") as out:
        out.write(response.content)

    return output_file


def ping_url(url):
    """
    Return True is `url` is reachable.
    """
    try:
        from urlib.request import urlopen
    except ImportError:
        from urllib2 import urlopen

    # FIXME: if there is no 200 HTTP status, then the ULR may not be reachable.
    try:
        urlopen(url)
    except Exception:
        return False
    else:
        return True