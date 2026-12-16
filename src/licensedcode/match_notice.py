#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

from commoncode.fileutils import file_name

from licensedcode.models import NoticeRule
from licensedcode.spans import Span
from licensedcode.tokenize import query_lines

"""
Matching strategy for NOTICE files (Apache License 2.0 Section 4 attribution notices).
"""

MATCH_NOTICE = '7-notice'
MATCH_NOTICE_ORDER = 7

NOTICE_FILENAMES = frozenset([
    'notice',
    'notice.txt',
    'notice.md',
])


def is_notice_file(location):
    """
    Return True if ``location`` points to a file named NOTICE, NOTICE.txt, or
    NOTICE.md (case-insensitively).
    """
    if not location:
        return False
    return file_name(location).lower() in NOTICE_FILENAMES


def match_notice(idx, qry):
    """
    Return a LicenseMatch covering the complete text of a NOTICE file for
    ``qry``, or None if ``qry.location`` is not a NOTICE file or has no text.
    """
    if not is_notice_file(qry.location):
        return

    lines = list(
        query_lines(
            location=qry.location,
            query_string=qry.query_string,
            strip=False,
            start_line=qry.start_line,
        )
    )
    while lines and not lines[-1][1].strip():
        lines.pop()
    if not lines:
        return

    text = ''.join(line for _, line in lines).rstrip()
    if not text:
        return

    start_line = lines[0][0]
    end_line = lines[-1][0]

    tokens = qry.tokens
    if tokens:
        match_len = len(tokens)
        qspan = Span(0, match_len - 1)
        ispan = Span(0, match_len - 1)
        len_legalese = idx.len_legalese
        hispan = Span(pos for pos, tok in enumerate(tokens) if tok < len_legalese)
    else:
        match_len = 1
        qspan = Span(0, 0)
        ispan = Span(0, 0)
        hispan = Span()

    rule = NoticeRule(
        license_expression=None,
        text=text,
        length=match_len,
    )

    from licensedcode.match import LicenseMatch

    return LicenseMatch(
        rule=rule,
        qspan=qspan,
        ispan=ispan,
        hispan=hispan,
        query_run_start=0,
        matcher=MATCH_NOTICE,
        matcher_order=MATCH_NOTICE_ORDER,
        start_line=start_line,
        end_line=end_line,
        query=qry,
    )
