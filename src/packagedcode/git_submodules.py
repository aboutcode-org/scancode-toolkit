#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import configparser
import posixpath
import re
from urllib.parse import urlparse

from commoncode.filetype import is_file
from commoncode.filetype import is_readable
from commoncode.fileutils import as_posixpath
from packageurl import PackageURL
from packageurl.contrib.url2purl import url2purl

from packagedcode import models

SSH_GIT_URL_PATTERN = re.compile(r"^(?:[^@/\s]+@)?[^:/\s]+:(?!//)[^\s]+$")


def load_gitmodules(path):
    """
    Load a .gitmodules file with an unquoted converter.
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


class GitSubmodulesHandler(models.DatafileHandler):
    datasource_id = "git_submodules"
    path_patterns = ("*.gitmodules",)
    default_package_type = "git"
    description = "Git submodules manifest (.gitmodules)"
    documentation_url = "https://git-scm.com/docs/gitmodules"

    @classmethod
    def parse(cls, location, package_only=False):
        """Yield PackageData parsed from a .gitmodules file."""
        config = load_gitmodules(location)
        if config is None:
            return

        dependencies = []
        for section in config.sections():
            if not section.strip().lower().startswith("submodule "):
                continue

            raw_path = config.getunquoted(section, "path", fallback="")
            sub_url = config.getunquoted(section, "url", fallback="")
            sub_branch = config.getunquoted(section, "branch", fallback="") or None
            if not raw_path or not sub_url:
                continue

            sub_path = posixpath.normpath(as_posixpath(raw_path)).strip("/")
            if not sub_path or sub_path in (".", "..") or sub_path.startswith("../"):
                continue

            purl = get_purl_from_git_url(url=sub_url, version=sub_branch)
            if not purl:
                continue

            dependencies.append(
                models.DependentPackage(
                    purl=purl.to_string(),
                    extracted_requirement=sub_branch,
                    scope="submodule",
                )
            )

        if not dependencies:
            return

        package_data = dict(
            datasource_id=cls.datasource_id,
            type=cls.default_package_type,
            dependencies=dependencies,
        )

        yield models.PackageData.from_data(package_data, package_only=package_only)
