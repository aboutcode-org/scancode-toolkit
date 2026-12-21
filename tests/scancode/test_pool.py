#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import multiprocessing
from time import sleep

import pytest

from scancode.pool import get_pool
from scancode.pool import ScanCodeTimeoutError


def test_pool_timeout_error_is_a_multiprocessing_timeout_error():
    with get_pool(processes=1) as process_pool:
        results = process_pool.imap_unordered(sleep, [1])
        with pytest.raises(multiprocessing.TimeoutError) as error:
            results.next(timeout=0.1)

    assert isinstance(error.value, ScanCodeTimeoutError)
