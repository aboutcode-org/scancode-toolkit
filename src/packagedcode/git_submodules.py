#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#
import collections
import configparser
import hashlib
import re
import struct
from pathlib import Path
from urllib.parse import urlparse

from packageurl import PackageURL
from packageurl.contrib.url2purl import url2purl

from commoncode.filetype import is_file, is_readable
from commoncode.fileutils import as_posixpath, parent_directory
from commoncode.paths import resolve
from packagedcode import models

GIT_SHA_PATTERN = re.compile(r"^[0-9a-fA-F]{40}(?:[0-9a-fA-F]{24})?$")
SSH_GIT_URL_PATTERN = re.compile(r"^(?:[^@/\s]+@)?[^:/\s]+:(?!//)[^\s]+$")

# 1110 (gitlink)
# Spec: https://git-scm.com/docs/gitformat-index
GITLINK_MODE = 0o160000


def load_git_config(path):
    """
    Load Git config file (``.gitmodules`` or ``.git/config``)
    with an ``unquoted`` converter, or return None if unreadable or invalid.
    """
    path_str = str(path)
    if not is_file(path_str) or not is_readable(path_str):
        return None

    config = configparser.ConfigParser(
        interpolation=None,
        strict=False,
        converters={"unquoted": lambda v: v.strip().strip('"').strip("'").strip()},
    )
    try:
        config.read(path_str, encoding="utf-8")
    except (configparser.Error, OSError, UnicodeDecodeError):
        return None
    return config


def _read_text(path):
    """Return stripped UTF-8 text from ``path``, or None if unreadable."""
    path_str = str(path)
    if not is_file(path_str) or not is_readable(path_str):
        return None
    try:
        return Path(path).read_text(encoding="utf-8", errors="ignore").strip()
    except OSError:
        return None


# https://github.com/aboutcode-org/scancode-toolkit/pull/5511
def get_purl_from_git_url(url, version=None):
    """Parse an HTTP(S), SSH, or relative git repo URL into a PackageURL."""
    url = url.strip()

    if url.startswith(("https://", "http://", "git://", "ssh://")):
        parsed = urlparse(url)
        domain = parsed.netloc
        raw_path = parsed.path
        lookup_url = f"https://{domain}{raw_path}" if parsed.scheme in ("git", "ssh") else url

    elif SSH_GIT_URL_PATTERN.fullmatch(url):
        host, raw_path = url.split(":", 1)
        domain = host.rsplit("@", 1)[-1]
        lookup_url = f"https://{domain}/{raw_path.lstrip('/')}"

    else:
        # Relative submodule URLs (e.g., ../FreeRTOS-Kernel.git)
        parts = [p for p in url.removesuffix(".git").split("/") if p and p != ".."]
        if not parts:
            return None

        return PackageURL(
            type="git",
            namespace="/".join(parts[:-1]) or None,
            name=parts[-1],
            version=version,
        )

    clean_path = raw_path.strip("/").removesuffix(".git")
    if not domain or not clean_path:
        return None

    parsed_purl = url2purl(lookup_url)

    if not parsed_purl or parsed_purl.type == "generic":
        parsed_purl = PackageURL(
            type="git",
            namespace=domain,
            name=clean_path,
            version=version,
        )
    elif version and not parsed_purl.version:
        parsed_purl = PackageURL(**{**parsed_purl.to_dict(), "version": version})

    return parsed_purl


def get_head_commit(head_path, dot_git=None):
    """
    Return the commit SHA from a ``HEAD`` file. If ``dot_git`` is given and
    ``HEAD`` points to a loose ref (``ref: refs/...``), resolve that ref file.
    """
    head = _read_text(head_path)
    if not head:
        return None

    if GIT_SHA_PATTERN.fullmatch(head):
        return head

    if not dot_git or not head.startswith("ref:"):
        return None

    raw_ref = head.split(":", 1)[1].strip()
    ref_name = resolve(as_posixpath(raw_ref)) if raw_ref else ""
    if not ref_name or ref_name == ".":
        return None

    sha = _read_text(dot_git / ref_name)
    if sha and GIT_SHA_PATTERN.fullmatch(sha):
        return sha
    return None


def get_repo_remote_url(dot_git):
    """Return the origin (or first) remote URL from ``.git/config``, or None."""
    config = load_git_config(dot_git / "config")
    if config is None:
        return None

    if config.has_option('remote "origin"', "url"):
        return config.getunquoted('remote "origin"', "url") or None

    for section in config.sections():
        if section.startswith("remote "):
            url = config.getunquoted(section, "url", fallback="")
            if url:
                return url
    return None


# https://github.com/benhoyt/pygit/blob/master/pygit.py
IndexEntry = collections.namedtuple(
    "IndexEntry",
    [
        "ctime_s",
        "ctime_n",
        "mtime_s",
        "mtime_n",
        "dev",
        "ino",
        "mode",
        "uid",
        "gid",
        "size",
        "sha1",
        "flags",
        "path",
    ],
)


def read_index(index_path):
    """Read a Git index file (v2/v3) and return a list of IndexEntry objects.
    https://git-scm.com/docs/index-format
    +---------------------------+
    | Signature: DIRC  4-byte   |
    | Version: 2 or 3  4-byte   | -> Header (12-byte)
    | Number of entries 4-byte  |
    +---------------------------+
    | Entry1                    |
    | ...                       |
    +---------------------------+
    | SHA-1 Checksum (20 bytes) |
    +---------------------------+
    """
    path_str = str(index_path)
    if not is_file(path_str) or not is_readable(path_str):
        return []

    try:
        data = Path(index_path).read_bytes()
    except OSError:
        return []

    if len(data) < 32:
        return []

    if hashlib.sha1(data[:-20]).digest() != data[-20:]:
        return []

    # Unpack the 12-byte Git index header:
    # !  : big-endian byte order
    # 4s : fixed-length byte string (4 bytes) for the signature (DIRC)
    # L  : unsigned 32-bit integer (4 bytes) for the index version
    # L  : unsigned 32-bit integer (4 bytes) for the number of entries
    # Total: 12 bytes
    signature, version, num_entries = struct.unpack("!4sLL", data[:12])
    if signature != b"DIRC" or version not in (2, 3):
        return []

    # Extract the index entries and extensions, excluding the 12-byte header
    # and the 20-byte SHA-1 checksum.
    entry_data = data[12:-20]
    entries = []
    i = 0

    for _ in range(num_entries):
        if i + 62 > len(entry_data):
            break

        # Unpack the index entry header using the struct format:
        # !   : big-endian byte order
        # L   : unsigned 32-bit integer (4 bytes), repeated 10 times
        # 20s : fixed-length byte string (20 bytes) for the SHA-1 hash
        # H   : unsigned 16-bit integer (2 bytes) for the entry flags
        # Total: 62 bytes
        fields = struct.unpack("!LLLLLLLLLL20sH", entry_data[i : i + 62])
        flags = fields[-1]

        header_len = 64 if (version == 3 and flags & 0x4000) else 62
        path_start = i + header_len
        path_end = entry_data.find(b"\x00", path_start)  # find the end
        if path_end == -1:
            break

        raw_path = entry_data[path_start:path_end]
        entries.append(IndexEntry(*fields, raw_path.decode("utf-8", errors="ignore")))

        entry_len = ((header_len + len(raw_path) + 8) // 8) * 8
        i += entry_len

    return entries


def get_gitlink_commits(index_location):
    """Return a mapping of submodule path to pinned commit SHA from .git/index."""
    return {
        resolve(as_posixpath(entry.path)): entry.sha1.hex()
        for entry in read_index(index_location)
        if entry.mode == GITLINK_MODE and entry.path
    }


def get_submodule_commit(repo_root, sub_name, sub_path, gitlinks=None):
    """
    Return the pinned commit SHA of a submodule from ``.git/index`` gitlinks,
    ``.git/modules/<name>/HEAD``, or ``<sub_path>/.git/HEAD``, or None if unavailable.
    """
    if gitlinks and sub_path in gitlinks:
        return gitlinks[sub_path]

    candidates = []
    for module_key in (sub_name, sub_path):
        if module_key and module_key != ".":
            head = repo_root / ".git" / "modules" / module_key / "HEAD"
            if head not in candidates:
                candidates.append(head)

    if sub_path and sub_path != ".":
        candidates.append(repo_root / sub_path / ".git" / "HEAD")

    for head_path in candidates:
        sha = get_head_commit(head_path, dot_git=head_path.parent)
        if sha:
            return sha
    return None


class GitSubmodulesHandler(models.DatafileHandler):
    datasource_id = "git_submodules"
    path_patterns = ("*/.gitmodules", ".gitmodules")
    default_package_type = "git"
    description = "Git submodules manifest (.gitmodules)"
    documentation_url = "https://git-scm.com/docs/gitmodules"

    @classmethod
    def parse(cls, location, package_only=False):
        """Yield PackageData from the .gitmodules and sibling .git files."""
        config = load_git_config(location)
        if config is None:
            return

        repo_root = Path(parent_directory(str(location)))
        dot_git = repo_root / ".git"
        repo_url = get_repo_remote_url(dot_git)
        repo_commit = get_head_commit(dot_git / "HEAD", dot_git=dot_git)
        gitlinks = get_gitlink_commits(dot_git / "index")

        dependencies = []
        for section in config.sections():
            if not section.startswith("submodule "):
                continue
            raw_path = config.getunquoted(section, "path", fallback="")
            sub_url = config.getunquoted(section, "url", fallback="")
            sub_branch = config.getunquoted(section, "branch", fallback="")
            if not raw_path or not sub_url:
                continue

            sub_path = resolve(as_posixpath(raw_path))
            if not sub_path or sub_path == ".":
                continue

            raw_name = section[len("submodule ") :].strip().strip('"').strip("'")
            sub_name = resolve(as_posixpath(raw_name)) if raw_name else ""

            commit_sha = get_submodule_commit(repo_root, sub_name, sub_path, gitlinks=gitlinks)
            purl = get_purl_from_git_url(url=sub_url, version=commit_sha)
            dependencies.append(
                models.DependentPackage(
                    purl=purl.to_string(),
                    extracted_requirement=sub_branch,
                    scope="submodule",
                    is_pinned=bool(commit_sha),
                )
            )

        if not dependencies:
            return

        repo_purl = get_purl_from_git_url(url=repo_url, version=repo_commit) if repo_url else None
        package_data = dict(
            datasource_id=cls.datasource_id,
            type=cls.default_package_type,
            dependencies=dependencies,
        )

        if repo_purl:
            package_data.update(
                type=repo_purl.type,
                namespace=repo_purl.namespace,
                name=repo_purl.name,
                version=repo_purl.version,
                qualifiers=repo_purl.qualifiers,
                subpath=repo_purl.subpath,
                vcs_url=f"git+{repo_url}",
            )

        yield models.PackageData.from_data(package_data, package_only=package_only)
