#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

from functools import partial
import hashlib
import inspect
import json
import os

from commoncode.fileutils import create_dir
from commoncode.hash import binary_chunks
from commoncode.hash import hasher_from_chunks
from scancode_config import results_cache_dir


"""
This module provides functions for the storage, retrieval, and organization of
cached ScanCode scanner results.

The cache is stored in the ScanCode .cache directory. Depending on the setup,
this could either be in the .cache directory in the user's home folder for a
particular ScanCode version (in the case of running a ScanCode release) or in
the .cache directory in the ScanCode directory (in the case of running a
ScanCode git checkout).

In the .cache directory, the scanner results for a given Resource is stored in a
directory whose path is created from the sha256 hexdigest of the Resource's
content, its filename, and any non-default scanner options. Inside the results
directory are JSON files with the name of scanners (license, copyright, etc.)
and inside are the cached results.

When the --use-cached-results option is enabled in the ScanCode CLI, during scan
time for a given Resource, we iterate through the active scanners and see if we
have cached results for those already. If we do, we update our results with the
cached data. If not, we add those scanners to a list of scanners to be run.
After scanning, the cache is updated.
"""


def serialize_scan_options(scan_options):
    """
    Return a deterministic JSON string representing `scan_options`.
    """
    return json.dumps(scan_options, sort_keys=True, separators=(',', ':'), default=str)


def get_scanner_cache_options(scanner_func, default_func=None):
    """
    Return a mapping of non-default options bound to `scanner_func`.

    When `scanner_func` is a ``functools.partial``, compare its bound keyword
    and positional arguments against `default_func` (when provided as a
    ``partial``) or against the default parameter values in the wrapped
    callable's signature. Return an empty dict when no options differ from the
    defaults so default-option scans keep the base cache key.
    """
    if not isinstance(scanner_func, partial):
        return {}

    default_kwargs = {}
    default_args = ()
    if isinstance(default_func, partial):
        default_kwargs = default_func.keywords or {}
        default_args = default_func.args
    else:
        try:
            sig = inspect.signature(scanner_func.func)
            default_kwargs = {
                name: param.default
                for name, param in sig.parameters.items()
                if param.default is not inspect.Parameter.empty
            }
        except (TypeError, ValueError):
            default_kwargs = {}

    options = {}
    for key, value in (scanner_func.keywords or {}).items():
        if key not in default_kwargs or value != default_kwargs[key]:
            options[key] = value

    if scanner_func.args and scanner_func.args != default_args:
        options['__args__'] = list(scanner_func.args)

    return options


def scope_results_cache_index(results_cache_index, scan_options=None):
    """
    Return `results_cache_index` scoped to `scan_options` when non-empty, or
    return `results_cache_index` unchanged when `scan_options` is empty.
    """
    if not scan_options:
        return results_cache_index
    payload = f'{results_cache_index}\x00{serialize_scan_options(scan_options)}'
    return hashlib.sha256(payload.encode('utf-8')).hexdigest()


def compute_results_cache_index(location, filename, scan_options=None):
    """
    Compute results_cache_index value for a Resource at `location`, optionally
    scoped to `scan_options`.
    """
    chunks = binary_chunks(location=location)
    sha256_hasher = hasher_from_chunks(chunks=chunks, name='sha256')
    sha256_hasher.update(filename.encode('utf-8', 'surrogateescape'))
    base_index = sha256_hasher.hexdigest()
    return scope_results_cache_index(base_index, scan_options=scan_options)


def get_results_cache_directory_location(results_cache_index, results_cache_dir=results_cache_dir):
    """
    Return the location of the directory containing the cache files for a given
    `results_cache_index` hexstring.

    A example of a `results_cache_index` string is
    "b0e3dd13b9b5980bb1ca7aab89e5490cb136952374489a755947ac004309b035"

    This string is split into three parts containing:
    - the first and second character ("b0")
    - the third and fourth character ("e3")
    - the remaining characters
      ("dd13b9b5980bb1ca7aab89e5490cb136952374489a755947ac004309b035").

    The resulting results_cache_directory_location would be:
    "b0/e3/dd13b9b5980bb1ca7aab89e5490cb136952374489a755947ac004309b035".

    In the cache directory, there would be a series of nested directories
    following the structure and naming above, where the last directory contains
    the results of the scanners run on a resource keyed by
    `results_cache_index`.

    The directories are organized like this to avoid having too many files in a
    single directory when the cache grows larger.
    """
    # Split the hash into two subdirectories using the first two prefix pairs
    prefix1 = results_cache_index[:2]
    prefix2 = results_cache_index[2:4]
    directory_name = results_cache_index[4:]
    return os.path.join(results_cache_dir, prefix1, prefix2, directory_name)


def get_results_cache_file_location(results_cache_index, plugin_name, results_cache_dir=results_cache_dir):
    """
    Return the location of the file containing the cached results of the scanner
    `plugin_name` for a resource keyed by `results_cache_index` hexstring.
    """
    results_cache_directory_location = get_results_cache_directory_location(
        results_cache_index=results_cache_index,
        results_cache_dir=results_cache_dir
    )
    return os.path.join(results_cache_directory_location, plugin_name)


def get_results_cache_data(results_cache_index, plugin_name, results_cache_dir=results_cache_dir):
    """
    Return a mapping containing the results of scan plugin, `plugin_name`, for a
    resource keyed by `resource_cache_index` hexstring. If the cache file does
    not exist, an empty mapping is returned.
    """
    results_cache_file_location = get_results_cache_file_location(
        results_cache_index=results_cache_index,
        plugin_name=plugin_name,
        results_cache_dir=results_cache_dir,
    )
    if os.path.exists(results_cache_file_location):
        try:
            with open(results_cache_file_location) as f:
                return json.load(f)
        except json.JSONDecodeError:
            return {}
    else:
        return {}


def update_results_cache_data(results_cache_index, plugin_name, results, results_cache_dir=results_cache_dir):
    """
    Update the results cache with the `results` of the scanner `plugin_name`
    for the resource keyed by `results_cache_index`.
    """
    results_cache_directory_location = get_results_cache_directory_location(
        results_cache_index=results_cache_index,
        results_cache_dir=results_cache_dir,
    )
    if not os.path.exists(results_cache_directory_location):
        create_dir(results_cache_directory_location)
    results_cache_file_location = os.path.join(results_cache_directory_location, plugin_name)
    with open(results_cache_file_location, 'w') as f:
        json.dump(results, f)
