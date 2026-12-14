#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import os
import random
from unittest import mock

from commoncode.testcase import FileBasedTesting
from intbitset import intbitset

from licensedcode import cache
from licensedcode import match_set
from licensedcode.query import Query

TEST_DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')


def get_sample_test_files(step=50):
    """
    Return a deterministic sample of the license detection test files. PDFs
    are left out: their text extraction is tested elsewhere.
    """
    datadriven = os.path.join(TEST_DATA_DIR, 'datadriven')
    files = []
    for subdir in ('lic1', 'lic2', 'lic3', 'lic4'):
        base = os.path.join(datadriven, subdir)
        for name in sorted(os.listdir(base)):
            if not name.endswith(('.yml', '.pdf')):
                files.append(os.path.join(base, name))
    return files[::step]


def get_query_runs(location, idx):
    """
    Yield the query runs of the file at `location` that approximate matching
    would process.
    """
    query = Query(location=location, idx=idx)
    for query_run in query.query_runs:
        if query_run.is_matchable(include_low=False):
            yield query_run


def all_matchable_rids(qset, idx, matchable_rids):
    """
    Return every rule id of `matchable_rids` in increasing order: what
    compute_candidates() iterated over before rules were pre-selected.
    """
    return intbitset(sorted(matchable_rids))


class TestMatchSet(FileBasedTesting):
    test_data_dir = TEST_DATA_DIR

    def test_high_tids_set_subset_is_the_legalese_subset(self):
        rnd = random.Random(42)
        for _ in range(500):
            tids = rnd.sample(range(50000), rnd.randint(0, 300))
            len_legalese = rnd.randint(0, 6000)
            expected = intbitset([tid for tid in tids if tid < len_legalese])
            result = match_set.high_tids_set_subset(intbitset(tids), len_legalese)
            assert result == expected

    def test_get_rids_sharing_legalese_returns_exactly_the_rules_sharing_a_legalese_token(self):
        idx = cache.get_index()
        matchable_rids = idx.approx_matchable_rids
        for location in get_sample_test_files():
            for query_run in get_query_runs(location, idx):
                qset, _ = match_set.build_set_and_mset(query_run.matchable_tokens())
                qhigh = match_set.high_tids_set_subset(qset, idx.len_legalese)
                expected = intbitset([
                    rid for rid in sorted(matchable_rids)
                    if idx.sets_by_rid[rid] and idx.sets_by_rid[rid] & qhigh
                ])
                result = match_set.get_rids_sharing_legalese(qset, idx, matchable_rids)
                assert result == expected, location

    def test_compute_candidates_is_unchanged_by_the_legalese_preselection(self):
        # compute_candidates() only compares the query with the rules that share
        # a legalese token with it. The rules it skips are rejected anyway by
        # compare_token_sets(): check that the candidates, scores and order are
        # the same as when comparing the query with every matchable rule.
        idx = cache.get_index()
        matchable_rids = idx.approx_matchable_rids
        checked = 0
        for location in get_sample_test_files():
            for query_run in get_query_runs(location, idx):
                for kwargs in (
                    dict(top=10, high_resemblance=True),
                    dict(top=50, high_resemblance=False),
                ):
                    result = match_set.compute_candidates(
                        query_run=query_run,
                        idx=idx,
                        matchable_rids=matchable_rids,
                        **kwargs,
                    )
                    with mock.patch.object(match_set, 'get_rids_sharing_legalese', all_matchable_rids):
                        expected = match_set.compute_candidates(
                            query_run=query_run,
                            idx=idx,
                            matchable_rids=matchable_rids,
                            **kwargs,
                        )
                    assert result == expected, location
                    checked += 1
        assert checked > 0
