#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#


from fnmatch import fnmatchcase
from functools import lru_cache

from commoncode.fileutils import file_name
from commoncode.fileutils import file_base_name

def get_relative_path(root_path, path):
    """
    Return a path relativefrom the posix 'path' relative to a
    base path of `len_base_path` length where the base is a directory if
    `base_is_dir` True or a file otherwise.
    """
    return path[len(root_path):].lstrip('/')


LEGAL_STARTS_ENDS = (
    'copying',
    'copyright',
    'copyrights',

    'copyleft',
    'notice',
    'license',
    'licenses',
    'licence',
    'licences',
    'licensing',
    'licencing',

    'legal',
    'eula',
    'agreement',
    'copyleft',
    'patent',
    'patents',
)

# Additional legacy manifest patterns not covered by DatafileHandler.path_patterns
EXTRA_MANIFEST_PATTERNS = (
    '*/elm-package.json',
    '*/project.clj',
    '*/metadata',
    '*+manifest',
    '*.pod',
    '*.spdx',
    '*/dependencies',
)


@lru_cache(maxsize=1)
def get_manifest_path_patterns():
    """
    Return a tuple of lowercase fnmatch path patterns for package manifest and
    datafile handlers from ``APPLICATION_PACKAGE_DATAFILE_HANDLERS``, plus
    ``EXTRA_MANIFEST_PATTERNS``.
    """
    from packagedcode import APPLICATION_PACKAGE_DATAFILE_HANDLERS

    patterns = set(EXTRA_MANIFEST_PATTERNS)
    extension_aliases = {'yaml': 'yml'}

    for handler in APPLICATION_PACKAGE_DATAFILE_HANDLERS:
        # Skip binary/archive handlers that match on filetypes (e.g. .jar, .exe, .dll, .rpm)
        if handler.filetypes:
            continue
        for pattern in handler.path_patterns:
            pat = pattern.lower()
            patterns.add(pat)
            for extension, extension_alias in extension_aliases.items():
                if extension in pat:
                    patterns.add(pat.replace(extension, extension_alias))

    return tuple(sorted(patterns))


def is_manifest_path(path, patterns=None):
    """
    Return True if ``path`` matches any known manifest path pattern.
    """
    if patterns is None:
        patterns = get_manifest_path_patterns()
    normalized = f"/{path.lower().lstrip('/')}"
    return any(fnmatchcase(normalized, pat) for pat in patterns)

README_STARTS_ENDS = (
    'readme',
)

# Community files are usually files used for FOSS project and community
# maintainence purposes. We want to detect these as in the context of
# licenses as these files don't have interesting license detections, or
# license detection issues are not important to review for these files.
# this is similar to `key` files, which also has a lot of community info
# but there the license declarations are extremely important as they have
# information on the primary (or even secondary) licenses for the package
COMMUNITY_FILES = (
    'CHANGELOG',
    'ROADMAP',
    'CONTRIBUTING',
    'CODE_OF_CONDUCT',
    'AUTHORS',
    'SECURITY',
    'FUNDING',
)


def clean_underscore_dash(filename):
    return filename.replace('_', '').replace('-', '')


def check_is_community_file(filename):
    """
    Return True if the resource is a known community filename,
    return False otherwise.
    """
    community_files_cleaned = [
        clean_underscore_dash(filename.lower())
        for filename in COMMUNITY_FILES
    ]
    name = clean_underscore_dash(filename.lower())
    if any(
        name.startswith(comm_name) or name.endswith(comm_name)
        for comm_name in community_files_cleaned
    ):
        return True

    return False


def check_is_resource_community_file(resource):
    """
    Return True if the `resource` is a community file.
    """
    return check_is_community_file(resource.name) or check_is_community_file(resource.base_name)


def check_is_path_community_file(path):
    """
    Return True if the file at `path` is a community file.
    """
    name = file_name(path, force_posix=True)
    base_name = file_base_name(path, force_posix=True)
    return check_is_community_file(name) or check_is_community_file(base_name)


def check_resource_name_start_and_end(resource, STARTS_ENDS):
    """
    Return True if `resource.name` or `resource.base_name` begins or ends with
    an element of `STARTS_ENDS`.
    """
    name = resource.name.lower()
    base_name = resource.base_name.lower()
    return (
        name.startswith(STARTS_ENDS)
        or name.endswith(STARTS_ENDS)
        or base_name.startswith(STARTS_ENDS)
        or base_name.endswith(STARTS_ENDS)
    )


def set_classification_flags(resource,
    _LEGAL=LEGAL_STARTS_ENDS,
    _MANIF=None,
    _README=README_STARTS_ENDS,
):
    """
    Set classification flags on the `resource` Resource.
    """
    resource.is_legal = is_legal = check_resource_name_start_and_end(resource, _LEGAL)
    resource.is_readme = is_readme = check_resource_name_start_and_end(resource, _README)
    resource.is_community = check_is_resource_community_file(resource)
    # FIXME: this will never be picked up as this is NOT available in a pre-scan plugin
    has_package_data = bool(getattr(resource, 'package_data', False))
    resource.is_manifest = is_manifest = is_manifest_path(resource.path, _MANIF) or has_package_data
    resource.is_key_file = (resource.is_top_level and (is_readme or is_legal or is_manifest))
    return resource
