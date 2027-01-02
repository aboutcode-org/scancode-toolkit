#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import io
import os
import posixpath
import re
from urllib import parse

from packageurl import PackageURL

from packagedcode import models

"""
Handle Carthage Cartfile and Cartfile.resolved dependency files for macOS/iOS.
See https://github.com/Carthage/Carthage/blob/master/Documentation/Artifacts.md#cartfile
"""

# Matches:
#   github "Alamofire/Alamofire" ~> 5.0
#   github "Alamofire/Alamofire" "5.9.1"
#   git "https://enterprise.example.com/org/repo.git" "main"
#   binary "https://sparkle-project.org/Carthage/Sparkle.json" "2.6.4"
_CARTFILE_LINE_RE = re.compile(
    r'^(?P<origin>github|git|binary)\s+"(?P<spec>[^"]+)"(?:\s+(?P<req>.+))?$'
)

_EXACT_VERSION_RE = re.compile(r'^==\s*"?(?P<version>[^"\s]+)"?$')


def _strip_comment(line):
    """
    Strip trailing ``# ...`` comments while preserving ``#`` inside double quotes.
    """
    in_quotes = False
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_quotes:
            escaped = True
        elif ch == '"':
            in_quotes = not in_quotes
        elif ch == "#" and not in_quotes:
            return line[:idx]
    return line


def _clean_requirement(raw_req):
    """
    Normalize a Carthage version/reference requirement string.
    """
    if not raw_req:
        return None
    req = raw_req.strip()
    if len(req) >= 2 and req[0] == '"' and req[-1] == '"':
        return req[1:-1].strip() or None
    return req or None


def _split_owner_repo(path):
    """
    Split a repository path into ``(namespace, name)`` stripping any trailing ``.git``.
    """
    cleaned = path.strip("/")
    if cleaned.endswith(".git"):
        cleaned = cleaned[:-4]
    parts = [p for p in cleaned.split("/") if p]
    if len(parts) >= 2:
        return "/".join(parts[:-1]), parts[-1]
    if len(parts) == 1:
        return None, parts[0]
    return None, None


def _build_dependency_purl(origin, spec, version=None):
    """
    Build a ``PackageURL`` for a Carthage ``github``, ``git``, or ``binary`` entry.
    """
    if origin == "github":
        if "://" in spec:
            parsed = parse.urlparse(spec)
            namespace, name = _split_owner_repo(parsed.path)
            if not name:
                return None
            if parsed.hostname and parsed.hostname.lower() == "github.com":
                return PackageURL(
                    type="github",
                    namespace=namespace,
                    name=name,
                    version=version,
                )
            return PackageURL(
                type="generic",
                namespace=namespace,
                name=name,
                version=version,
                qualifiers={"vcs_url": spec},
            )
        namespace, name = _split_owner_repo(spec)
        if not name:
            return None
        return PackageURL(
            type="github",
            namespace=namespace,
            name=name,
            version=version,
        )

    if origin == "git":
        if "://" in spec:
            parsed = parse.urlparse(spec)
            namespace, name = _split_owner_repo(parsed.path)
            if not name:
                return None
            if parsed.hostname and parsed.hostname.lower() == "github.com":
                return PackageURL(
                    type="github",
                    namespace=namespace,
                    name=name,
                    version=version,
                )
            return PackageURL(
                type="generic",
                namespace=namespace,
                name=name,
                version=version,
                qualifiers={"vcs_url": spec},
            )
        # Handle SCP-style SSH URLs such as git@github.com:owner/repo.git
        if ":" in spec and "@" in spec.split(":", 1)[0]:
            host_part, path_part = spec.split(":", 1)
            host = host_part.split("@", 1)[1].lower()
            namespace, name = _split_owner_repo(path_part)
            if not name:
                return None
            if host == "github.com":
                return PackageURL(
                    type="github",
                    namespace=namespace,
                    name=name,
                    version=version,
                )
            return PackageURL(
                type="generic",
                namespace=namespace,
                name=name,
                version=version,
                qualifiers={"vcs_url": spec},
            )
        namespace, name = _split_owner_repo(spec)
        if not name:
            return None
        return PackageURL(
            type="generic",
            namespace=namespace,
            name=name,
            version=version,
            qualifiers={"vcs_url": spec},
        )

    if origin == "binary":
        parsed = parse.urlparse(spec)
        filename = posixpath.basename(parsed.path or spec)
        name, ext = os.path.splitext(filename)
        if ext.lower() != ".json":
            name = filename
        if not name:
            return None
        return PackageURL(
            type="generic",
            name=name,
            version=version,
            qualifiers={"download_url": spec},
        )

    return None


def parse_cartfile(text, resolved=False):
    """
    Parse Carthage ``Cartfile`` or ``Cartfile.resolved`` text into a list of
    ``DependentPackage`` objects.
    """
    dependencies = []
    for raw_line in text.splitlines():
        line = _strip_comment(raw_line).strip()
        if not line:
            continue
        match = _CARTFILE_LINE_RE.match(line)
        if not match:
            continue

        origin = match.group("origin")
        spec = match.group("spec").strip()
        raw_req = match.group("req")
        extracted_requirement = _clean_requirement(raw_req)

        if resolved:
            version = extracted_requirement
            is_pinned = bool(version)
        else:
            exact_match = _EXACT_VERSION_RE.match(raw_req.strip()) if raw_req else None
            if exact_match:
                version = exact_match.group("version")
                is_pinned = True
            else:
                version = None
                is_pinned = False

        purl = _build_dependency_purl(origin=origin, spec=spec, version=version)
        if not purl:
            continue

        dependencies.append(
            models.DependentPackage(
                purl=purl.to_string(),
                extracted_requirement=extracted_requirement,
                scope="dependencies",
                is_runtime=True,
                is_optional=False,
                is_pinned=is_pinned,
            )
        )
    return dependencies


class CartfileHandler(models.DatafileHandler):
    datasource_id = "carthage_cartfile"
    path_patterns = ("*/Cartfile",)
    default_package_type = "carthage"
    default_primary_language = "Swift"
    description = "Carthage Cartfile"
    documentation_url = (
        "https://github.com/Carthage/Carthage/blob/master/Documentation/Artifacts.md#cartfile"
    )

    @classmethod
    def parse(cls, location, package_only=False):
        with io.open(location, encoding="utf-8") as loc:
            text = loc.read()

        dependencies = parse_cartfile(text, resolved=False)
        package_data = dict(
            datasource_id=cls.datasource_id,
            type=cls.default_package_type,
            primary_language=cls.default_primary_language,
            dependencies=dependencies,
        )
        yield models.PackageData.from_data(package_data, package_only)


class CartfileResolvedHandler(models.DatafileHandler):
    datasource_id = "carthage_cartfile_resolved"
    path_patterns = ("*/Cartfile.resolved",)
    default_package_type = "carthage"
    default_primary_language = "Swift"
    description = "Carthage Cartfile.resolved"
    documentation_url = (
        "https://github.com/Carthage/Carthage/blob/master/Documentation/Artifacts.md#cartfileresolved"
    )

    @classmethod
    def parse(cls, location, package_only=False):
        with io.open(location, encoding="utf-8") as loc:
            text = loc.read()

        dependencies = parse_cartfile(text, resolved=True)
        package_data = dict(
            datasource_id=cls.datasource_id,
            type=cls.default_package_type,
            primary_language=cls.default_primary_language,
            dependencies=dependencies,
        )
        yield models.PackageData.from_data(package_data, package_only)
