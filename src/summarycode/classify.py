#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#


import re
from fnmatch import translate as fnmatch_translate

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

_MANIFEST_ENDS = {
    '.about': 'ABOUT file',
    '/bower.json': 'bower',
    '.podspec': 'cocoapod',
    '/composer.json': 'composer',
    '/description': 'cran',
    '/elm-package.json': 'elm',
    '/+compact_manifest': 'freebsd',
    '+manifest': 'freebsd',
    '.gemspec': 'gem',
    '/metadata': 'gem',
    # the extracted metadata of a gem archive
    '/metadata.gz-extract': 'gem',
    '/build.gradle': 'gradle',
    '/project.clj': 'clojure',
    '.pom': 'maven',
    '/pom.xml': 'maven',

    '.cabal': 'haskell',
    '/haxelib.json': 'haxe',
    '/package.json': 'npm',
    '.nuspec': 'nuget',
    '.pod': 'perl',
    '/meta.yml': 'perl',
    '/dist.ini': 'perl',

    '/pipfile': 'pypi',
    '/setup.cfg': 'pypi',
    '/setup.py': 'pypi',
    '/PKG-INFO': 'pypi',
    '/pyproject.toml': 'pypi',
    '.spec': 'rpm',
    '/cargo.toml': 'rust',
    '.spdx': 'spdx',
    '/dependencies': 'generic',

    # note that these two cannot be top-level for now
    'debian/copyright': 'deb',
    'meta-inf/manifest.mf': 'maven',

    # TODO: Maven also has sometimes a pom under META-INF/
    # 'META-INF/manifest.mf': 'JAR and OSGI',

}

MANIFEST_ENDS = tuple(_MANIFEST_ENDS)

# Cache of the compiled package manifest path patterns, built lazily on
# first use by get_manifest_path_patterns().
_MANIFEST_PATH_PATTERNS = None

# File extensions of binary package archives, installers and disk images.
# Files with these extensions are package archives, not package manifests,
# so patterns matching them are excluded from the manifest path patterns
# below (see _is_archive_pattern()).
ARCHIVE_EXTENSIONS = frozenset([
    '.aar', '.apk', '.cab', '.com', '.crx', '.deb', '.dll', '.dmg', '.ear',
    '.egg', '.exe', '.gem', '.img', '.ipa', '.iso', '.jar', '.mar', '.msi',
    '.mui', '.mum', '.mun', '.mvl', '.nupkg', '.ocx', '.rpm', '.sar',
    '.shar', '.sparseimage', '.sys', '.tar.bz2', '.tar.gz', '.tar.xz',
    '.tgz', '.tlb', '.udf', '.vip', '.war', '.whl', '.winmd', '.xpi',
    '.zip', '.src.rpm', '.srpm', '.debian.tar.gz', '.debian.tar.xz',
    '.orig.tar.gz', '.orig.tar.xz',
])


def _is_archive_pattern(pattern):
    """
    Return True if the fnmatch ``pattern`` matches a binary package
    archive, installer or disk image (such as a .whl, .jar, .apk, .deb
    or .exe file). Such files are package archives, not package manifests.
    """
    basename = pattern.rsplit('/', 1)[-1].lower().rstrip('*_')
    return any(basename.endswith(ext) for ext in ARCHIVE_EXTENSIONS)


def _is_legal_pattern(pattern):
    """
    Return True if the fnmatch ``pattern`` matches a legal notice file
    (such as a COPYRIGHT, COPYING or LICENSE file) rather than a package
    manifest. Such files are classified as legal files, not manifests:
    for example the Debian copyright handlers match any file named
    ``copyright`` (``*/copyright``, ``*_copyright``), which would wrongly
    flag a plain COPYRIGHT file as a manifest.
    """
    basename = pattern.rsplit('/', 1)[-1].lower().lstrip('*?')
    return any(
        basename == legal or basename.endswith(legal)
        for legal in LEGAL_STARTS_ENDS
    )


def get_manifest_path_patterns():
    """
    Return a tuple of compiled regexes built from the ``path_patterns`` of
    all the DataFileHandler classes registered as application package
    handlers in ``packagedcode``.

    The hardcoded ``_MANIFEST_ENDS`` list above is a small and outdated
    subset of the package manifests ScanCode can detect: new package
    formats (such as go.mod, Cargo.lock, conanfile.py or pubspec.yaml)
    are missing from it. Deriving the patterns from the handlers keeps
    this list up to date automatically when a new handler is added.
    Patterns matching binary package archives are excluded: an archive
    is not a manifest. Patterns matching legal notice files (such as a
    COPYRIGHT file) are excluded as well: a legal file is not a manifest.
    See https://github.com/aboutcode-org/scancode-toolkit/issues/4225
    """
    global _MANIFEST_PATH_PATTERNS
    if _MANIFEST_PATH_PATTERNS is None:
        # Imported here rather than at module level to avoid a circular
        # import: packagedcode.licensing imports helpers from this module.
        from packagedcode import APPLICATION_PACKAGE_DATAFILE_HANDLERS

        patterns = {
            pattern.lower()
            for handler in APPLICATION_PACKAGE_DATAFILE_HANDLERS
            for pattern in handler.path_patterns
            if not _is_archive_pattern(pattern)
            and not _is_legal_pattern(pattern)
        }
        _MANIFEST_PATH_PATTERNS = tuple(
            re.compile(fnmatch_translate(pattern))
            for pattern in sorted(patterns)
        )
    return _MANIFEST_PATH_PATTERNS


def is_manifest_path(path):
    """
    Return True if the ``path`` matches the path pattern of a known package
    manifest, lockfile or other package datafile, as detected by a
    packagedcode DataFileHandler.
    """
    path = path.lower()
    return any(
        regex.match(path) for regex in get_manifest_path_patterns()
    )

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
    _MANIF=MANIFEST_ENDS,
    _README=README_STARTS_ENDS,
):
    """
    Set classification flags on the `resource` Resource.
    """
    path = resource.path.lower()

    resource.is_legal = is_legal = check_resource_name_start_and_end(resource, _LEGAL)
    resource.is_readme = is_readme = check_resource_name_start_and_end(resource, _README)
    resource.is_community = check_is_resource_community_file(resource)
    # FIXME: this will never be picked up as this is NOT available in a pre-scan plugin
    has_package_data = bool(getattr(resource, 'package_data', False))
    resource.is_manifest = is_manifest = (
        path.endswith(_MANIF) or has_package_data or is_manifest_path(path)
    )
    resource.is_key_file = (resource.is_top_level and (is_readme or is_legal or is_manifest))
    return resource
