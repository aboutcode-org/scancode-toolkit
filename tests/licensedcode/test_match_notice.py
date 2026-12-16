#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import os

from commoncode.testcase import FileBasedTesting
from licensedcode.detection import LicenseMatchFromResult
from licensedcode.detection import is_correct_detection
from licensedcode.index import LicenseIndex
from licensedcode.match import LicenseMatch
from licensedcode.models import SpdxRule
from licensedcode.match_notice import MATCH_NOTICE
from licensedcode.match_notice import MATCH_NOTICE_ORDER
from licensedcode.match_notice import is_notice_file
from licensedcode.match_notice import match_notice
from licensedcode.models import NOTICE_RULE_IDENTIFIER_PREFIX
from licensedcode.models import NoticeRule
from licensedcode.models import Rule
from licensedcode.models import get_all_spdx_key_tokens
from licensedcode.models import get_license_tokens
from licensedcode.models import get_rules
from licensedcode.models import load_licenses
from licensedcode.query import build_query
from licensedcode.spans import Span
from scancode.api import get_licenses


TEST_DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')


def _build_mini_index(testcase):
    rule_dir = testcase.get_test_loc('match_unknown/index_mini/rules/')
    license_dir = testcase.get_test_loc('match_unknown/index_mini/licenses/')
    licenses_db = load_licenses(license_dir)
    rules = list(get_rules(licenses_db=licenses_db, rules_data_dir=rule_dir))
    spdx_tokens = set(get_all_spdx_key_tokens(licenses_db))
    license_tokens = set(get_license_tokens())
    return LicenseIndex(
        rules=rules,
        _spdx_tokens=spdx_tokens,
        _license_tokens=license_tokens,
    )


class TestMatchNotice(FileBasedTesting):
    test_data_dir = TEST_DATA_DIR

    def test_is_notice_file(self):
        assert is_notice_file('/foo/bar/NOTICE')
        assert is_notice_file('/foo/bar/notice')
        assert is_notice_file('/foo/bar/Notice')
        assert is_notice_file('/foo/bar/NOTICE.txt')
        assert is_notice_file('/foo/bar/Notice.TXT')
        assert is_notice_file('/foo/bar/notice.md')
        assert is_notice_file('/foo/bar/NOTICE.MD')
        assert is_notice_file('NOTICE')

        assert not is_notice_file('/foo/bar/NOTICE.rst')
        assert not is_notice_file('/foo/bar/MY_NOTICE')
        assert not is_notice_file('/foo/bar/NOTICE_1')
        assert not is_notice_file('/foo/bar/README.md')
        assert not is_notice_file('')
        assert not is_notice_file(None)

    def test_match_notice_full_text_and_trailing_unknown_tokens(self):
        idx = _build_mini_index(self)
        test_dir = self.get_temp_dir()
        notice_file = os.path.join(test_dir, 'NOTICE')
        notice_text = (
            'Example Project\n'
            'Copyright 2024 Example Corp\n'
            '\n'
            'This product includes software developed at\n'
            'Example Org (https://example.org/).\n'
            'CompletelyCustomAttributionTokenZzz 12345'
        )
        with open(notice_file, 'w', encoding='utf-8') as f:
            f.write(notice_text + '\n\n')

        qry = build_query(location=notice_file, idx=idx)
        match = match_notice(idx=idx, qry=qry)

        assert match is not None
        assert match.matcher == MATCH_NOTICE
        assert match.matcher_order == MATCH_NOTICE_ORDER
        assert isinstance(match.rule, NoticeRule)
        assert match.rule.license_expression is None
        assert match.rule.is_license_notice is True
        assert match.score() == 100.0
        assert match.matched_text() == notice_text
        assert match.start_line == 1
        assert match.end_line == 6

        match_dict = match.to_dict(include_text=False)
        assert match_dict['matcher'] == MATCH_NOTICE
        assert match_dict['matched_text'] == notice_text
        assert match_dict['license_expression'] is None

    def test_match_notice_unknown_only_and_empty_file(self):
        idx = _build_mini_index(self)
        test_dir = self.get_temp_dir()

        unknown_only = os.path.join(test_dir, 'NOTICE.txt')
        with open(unknown_only, 'w', encoding='utf-8') as f:
            f.write('XyzzyFoobar123\nAbcdef987\n')

        qry = build_query(location=unknown_only, idx=idx)
        match = match_notice(idx=idx, qry=qry)
        assert match is not None
        assert match.matched_text() == 'XyzzyFoobar123\nAbcdef987'
        assert match.len() == 1

        empty_notice = os.path.join(test_dir, 'NOTICE.md')
        with open(empty_notice, 'w', encoding='utf-8') as f:
            f.write('   \n\t\n')

        empty_qry = build_query(location=empty_notice, idx=idx)
        assert match_notice(idx=idx, qry=empty_qry) is None

        zero_byte_notice = os.path.join(test_dir, 'notice')
        with open(zero_byte_notice, 'w', encoding='utf-8') as f:
            f.write('')

        zero_byte_qry = build_query(location=zero_byte_notice, idx=idx)
        assert match_notice(idx=idx, qry=zero_byte_qry) is None

        empty_result = get_licenses(zero_byte_notice, include_text=False)
        assert empty_result['detected_license_expression'] is None
        assert empty_result['license_detections'] == []
        assert empty_result['license_clues'] == []
        assert empty_result['percentage_of_license_text'] == 0

    def test_notice_rule_identifier_invariant_and_roundtrip(self):
        text = 'Copyright 2024 Example Corp'
        clue_rule = NoticeRule(license_expression=None, text=text, length=4)
        combined_rule = NoticeRule(license_expression='apache-2.0', text=text, length=4)

        assert clue_rule.identifier.startswith(NOTICE_RULE_IDENTIFIER_PREFIX)
        assert clue_rule.identifier == combined_rule.identifier
        assert clue_rule.spdx_license_expression() is None
        assert str(combined_rule.spdx_license_expression()) == 'Apache-2.0'

        test_dir = self.get_temp_dir()
        notice_file = os.path.join(test_dir, 'NOTICE')
        with open(notice_file, 'w', encoding='utf-8') as f:
            f.write(text + '\n')

        idx = _build_mini_index(self)
        qry = build_query(location=notice_file, idx=idx)
        match = match_notice(idx=idx, qry=qry)
        combined_match = LicenseMatch(
            rule=combined_rule,
            qspan=match.qspan,
            ispan=match.ispan,
            hispan=match.hispan,
            query_run_start=match.query_run_start,
            matcher=match.matcher,
            matcher_order=match.matcher_order,
            start_line=match.start_line,
            end_line=match.end_line,
            query=qry,
        )

        serialized = combined_match.to_dict(include_text=False)
        deserialized_rule = Rule.from_match_data(serialized)
        assert isinstance(deserialized_rule, NoticeRule)
        assert deserialized_rule.identifier == combined_rule.identifier
        assert deserialized_rule.license_expression == 'apache-2.0'

        clue_serialized = match.to_dict(include_text=False)
        clue_deserialized_rule = Rule.from_match_data(clue_serialized)
        assert isinstance(clue_deserialized_rule, NoticeRule)
        assert clue_deserialized_rule.identifier == clue_rule.identifier
        assert clue_deserialized_rule.license_expression is None

        reconstructed = LicenseMatchFromResult.from_dict(serialized)
        reserialized = reconstructed.to_dict(include_text=False)
        assert reserialized['matched_text'] == text
        assert reserialized['matcher'] == MATCH_NOTICE
        assert reserialized['license_expression'] == 'apache-2.0'

    def test_index_match_notice_variants_and_non_notice(self):
        idx = _build_mini_index(self)
        test_dir = self.get_temp_dir()
        sample_text = 'Example Notice\nUnrecognized Attribution Token Zzz'

        for name in ('NOTICE', 'notice', 'NOTICE.txt', 'Notice.TXT', 'notice.md', 'NOTICE.MD'):
            variant_dir = self.get_temp_dir()
            path = os.path.join(variant_dir, name)
            with open(path, 'w', encoding='utf-8') as f:
                f.write(sample_text + '\n')
            matches = idx.match(location=path)
            notice_matches = [m for m in matches if m.matcher == MATCH_NOTICE]
            assert len(notice_matches) == 1
            assert notice_matches[0].rule.license_expression is None
            assert notice_matches[0].matched_text() == sample_text

        other_path = os.path.join(test_dir, 'README.md')
        with open(other_path, 'w', encoding='utf-8') as f:
            f.write(sample_text + '\n')
        assert not [m for m in idx.match(location=other_path) if m.matcher == MATCH_NOTICE]

    def test_get_licenses_preserves_normal_detection_on_notice_file(self):
        test_dir = self.get_temp_dir()
        notice_file = os.path.join(test_dir, 'NOTICE')
        notice_text = (
            'This product includes software under the MIT License.\n'
            'Attribution Foo Bar Baz.'
        )
        with open(notice_file, 'w', encoding='utf-8') as f:
            f.write(notice_text + '\n')

        result = get_licenses(notice_file, include_text=False)
        assert result['detected_license_expression'] == 'mit'
        assert len(result['license_detections']) == 1
        assert result['license_detections'][0]['license_expression'] == 'mit'
        assert 'matched_text' not in result['license_detections'][0]['matches'][0]
        assert 0 < result['percentage_of_license_text'] < 100
        # Phase 1: MATCH_NOTICE emits a clue with license_expression=None and full text.
        notice_clues = [c for c in result['license_clues'] if c['matcher'] == MATCH_NOTICE]
        assert len(notice_clues) == 1
        assert notice_clues[0]['license_expression'] is None
        assert notice_clues[0]['matched_text'] == notice_text

        # Non-NOTICE files still obey include_text=False and get no MATCH_NOTICE clue.
        regular_file = os.path.join(test_dir, 'LICENSE')
        with open(regular_file, 'w', encoding='utf-8') as f:
            f.write('Licensed under the MIT License.\n')
        regular_result = get_licenses(regular_file, include_text=False)
        assert regular_result['detected_license_expression'] == 'mit'
        assert 'matched_text' not in regular_result['license_detections'][0]['matches'][0]
        assert not any(c['matcher'] == MATCH_NOTICE for c in regular_result['license_clues'])

    def test_get_licenses_notice_alone_does_not_create_apache_detection(self):
        test_dir = self.get_temp_dir()
        notice_file = os.path.join(test_dir, 'notice.txt')
        notice_text = (
            'Third-Party Software Notices\n'
            'Copyright 2024 Example Corp.\n'
            'Custom Attribution Text Only.'
        )
        with open(notice_file, 'w', encoding='utf-8') as f:
            f.write(notice_text + '\n')

        result = get_licenses(notice_file, include_text=False)
        assert result['detected_license_expression'] is None
        assert result['license_detections'] == []
        assert result['percentage_of_license_text'] == 0
        notice_clues = [c for c in result['license_clues'] if c['matcher'] == MATCH_NOTICE]
        assert len(notice_clues) == 1
        assert notice_clues[0]['license_expression'] is None
        assert notice_clues[0]['matched_text'] == notice_text

    def test_get_licenses_notice_with_recognized_apache_license_text(self):
        test_dir = self.get_temp_dir()
        notice_file = os.path.join(test_dir, 'NOTICE')
        notice_text = (
            'Example Product\n'
            'Copyright 2024 Example Corp.\n'
            '\n'
            'Licensed under the Apache License, Version 2.0.\n'
            'Custom Unrecognized Attribution Line 987.'
        )
        with open(notice_file, 'w', encoding='utf-8') as f:
            f.write(notice_text + '\n')

        result = get_licenses(notice_file, include_text=False)
        assert result['detected_license_expression'] == 'apache-2.0'
        assert len(result['license_detections']) == 1
        assert result['license_detections'][0]['license_expression'] == 'apache-2.0'
        assert not any(
            m['matcher'] == MATCH_NOTICE
            for m in result['license_detections'][0]['matches']
        )
        assert 'matched_text' not in result['license_detections'][0]['matches'][0]
        assert 0 < result['percentage_of_license_text'] < 100

        notice_clues = [c for c in result['license_clues'] if c['matcher'] == MATCH_NOTICE]
        assert len(notice_clues) == 1
        assert notice_clues[0]['license_expression'] is None
        assert notice_clues[0]['matched_text'] == notice_text

    def test_get_licenses_multiple_detections_in_notice_and_regular_file(self):
        test_dir = self.get_temp_dir()
        multi_text = (
            '# SPDX-License-Identifier: MIT\n'
            + '\n' * 12
            + '# SPDX-License-Identifier: BSD-3-Clause\n'
            + 'Custom Unrecognized Attribution Suffix.'
        )

        notice_file = os.path.join(test_dir, 'NOTICE.md')
        with open(notice_file, 'w', encoding='utf-8') as f:
            f.write(multi_text + '\n')

        regular_file = os.path.join(test_dir, 'THIRD_PARTY.txt')
        with open(regular_file, 'w', encoding='utf-8') as f:
            f.write(multi_text + '\n')

        notice_result = get_licenses(notice_file, include_text=False)
        regular_result = get_licenses(regular_file, include_text=False)

        assert notice_result['detected_license_expression'] == regular_result['detected_license_expression']
        assert notice_result['detected_license_expression'] == 'mit AND bsd-new'
        assert len(notice_result['license_detections']) == 2
        assert len(regular_result['license_detections']) == 2
        assert notice_result['percentage_of_license_text'] == regular_result['percentage_of_license_text']
        assert 0 < notice_result['percentage_of_license_text'] < 100

        notice_clues = [c for c in notice_result['license_clues'] if c['matcher'] == MATCH_NOTICE]
        assert len(notice_clues) == 1
        assert notice_clues[0]['matched_text'] == multi_text
        assert not any(c['matcher'] == MATCH_NOTICE for c in regular_result['license_clues'])

    def test_is_correct_detection_notice_rules(self):
        idx = _build_mini_index(self)
        test_dir = self.get_temp_dir()
        notice_file = os.path.join(test_dir, 'NOTICE')
        with open(notice_file, 'w', encoding='utf-8') as f:
            f.write('Example attribution text\n')

        qry = build_query(location=notice_file, idx=idx)
        notice_match = match_notice(idx=idx, qry=qry)
        assert not is_correct_detection([notice_match])

        spdx_rule = SpdxRule(
            license_expression='apache-2.0',
            text='SPDX-License-Identifier: Apache-2.0',
            length=4,
        )
        spdx_match = LicenseMatch(
            rule=spdx_rule,
            qspan=Span(0, 3),
            ispan=Span(0, 3),
            hispan=Span(0, 3),
            matcher='1-spdx-id',
            query=qry,
        )
        assert is_correct_detection([spdx_match, notice_match])
