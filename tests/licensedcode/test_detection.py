#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

from types import SimpleNamespace

import pytest

from licensedcode.detection import is_false_positive


def test_is_false_positive_with_mixed_relevance_gpl_matches():
    matches = [
        SimpleNamespace(
            rule=SimpleNamespace(
                identifier=identifier,
                relevance=relevance,
                length=1,
                is_license_tag=False,
            ),
            start_line=1,
            matched_text=lambda: "GPL",
        )
        for identifier, relevance in [
            ("gpl-2.0_bare_single_word.RULE", 100),
            ("lgpl_bare_single_word.RULE", 60),
        ]
    ]

    assert is_false_positive(matches) is True



def test_is_false_positive_returns_false_for_fully_relevant_gpl_match():
    match = SimpleNamespace(
        rule=SimpleNamespace(
            identifier="gpl-2.0_bare_single_word.RULE",
            relevance=100,
            length=1,
            is_license_tag=False,
        ),
        start_line=1,
        matched_text=lambda: "GPL",
    )

    assert is_false_positive([match]) is False


@pytest.mark.parametrize("marker", ["Copyright", "(c)"])
def test_is_false_positive_returns_false_for_match_with_copyright(marker):
    match = SimpleNamespace(
        rule=SimpleNamespace(
            identifier="gpl-2.0_bare_single_word.RULE",
            relevance=60,
            length=1,
            is_license_tag=False,
        ),
        start_line=1,
        matched_text=lambda: f"{marker} 2026 Example. GPL",
    )
    assert is_false_positive([match]) is False

    match_without_copyright = SimpleNamespace(
        rule=match.rule,
        start_line=2,
        matched_text=lambda: "GPL",
    )
    assert is_false_positive([match, match_without_copyright]) is True

def test_is_false_positive_returns_false_for_package_license():
    match = SimpleNamespace(
        rule=SimpleNamespace(
            identifier="gpl-2.0_bare_single_word.RULE",
            relevance=60,
            length=1,
            is_license_tag=False,
        ),
        start_line=1,
        matched_text=lambda: "GPL",
    )
    matches = [match]

    assert is_false_positive(matches) is True
    assert is_false_positive(matches, package_license=True) is False

def test_is_false_positive_for_single_bare_match_below_relevance_threshold():
    match = SimpleNamespace(
        rule=SimpleNamespace(
            identifier="freeware_bare.RULE",
            relevance=59,
            length=1,
            is_license_tag=False,
        ),
        start_line=1,
        matched_text=lambda: "freeware",
    )

    assert is_false_positive([match]) is True

    match.rule.relevance = 60
    assert is_false_positive([match]) is False

def test_is_false_positive_for_short_low_relevance_match_late_in_file():
    matches = [
        SimpleNamespace(
            rule=SimpleNamespace(
                identifier="mit_notice.RULE",
                relevance=59,
                length=length,
                is_license_tag=False,
            ),
            start_line=1001,
            matched_text=lambda: "MIT notice",
        )
        for length in (3, 4)
    ]

    assert is_false_positive(matches) is True

    matches[0].start_line = 1000
    assert is_false_positive(matches) is False

    matches[0].start_line = 1001
    matches[0].rule.length = 4
    assert is_false_positive(matches) is False


def test_is_false_positive_for_one_word_license_tag():
    match = SimpleNamespace(
        rule=SimpleNamespace(
            identifier="mit_tag.RULE",
            relevance=60,
            length=1,
            is_license_tag=True,
        ),
        start_line=1,
        matched_text=lambda: "MIT",
    )

    assert is_false_positive([match]) is True

    match.rule.length = 2
    assert is_false_positive([match]) is False