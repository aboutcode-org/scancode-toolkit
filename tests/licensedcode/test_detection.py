#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

from unittest import TestCase as TestCaseClass

from license_expression import combine_expressions

from licensedcode.cache import build_licensing
from licensedcode.detection import DetectionRule
from licensedcode.detection import resolve_exception_expression
from licensedcode_test_utils import create_test_license


def _build_test_licenses_db():
    return {
        'gpl-2.0': create_test_license(key='gpl-2.0'),
        'gpl-2.0-plus': create_test_license(key='gpl-2.0-plus'),
        'gpl-3.0': create_test_license(key='gpl-3.0'),
        'gpl-3.0-plus': create_test_license(key='gpl-3.0-plus'),
        'mit': create_test_license(key='mit'),
        'classpath-exception-2.0': create_test_license(
            key='classpath-exception-2.0',
            is_exception=True,
            exception_to=[
                'gpl-2.0-plus',  # default base license
                'gpl-2.0',
                'gpl-3.0',
                'gpl-3.0-plus',
            ],
        ),
        'gcc-exception-3.1': create_test_license(
            key='gcc-exception-3.1',
            is_exception=True,
            exception_to=['gpl-3.0', 'gpl-3.0-plus'],
        ),
        'second-gpl3-exception': create_test_license(
            key='second-gpl3-exception',
            is_exception=True,
            exception_to=['gpl-3.0', 'gpl-3.0-plus'],
        ),
    }


class TestResolveExceptionExpression(TestCaseClass):

    def setUp(self):
        self.licensing = build_licensing(licenses_db=_build_test_licenses_db())

    def _resolve(
        self,
        expression,
        other_detections_base_keys=None,
        allow_fallback=True,
        detection_log=None,
    ):
        return str(resolve_exception_expression(
            expression=expression,
            licensing=self.licensing,
            other_detections_base_keys=other_detections_base_keys,
            allow_fallback=allow_fallback,
            detection_log=detection_log,
        ))

    def test_existing_with_expression_is_preserved(self):
        detection_log = []
        result = self._resolve(
            expression='gpl-3.0 WITH classpath-exception-2.0',
            detection_log=detection_log,
        )
        assert result == 'gpl-3.0 WITH classpath-exception-2.0'
        assert detection_log == []

    def test_and_with_single_compatible_base_pairs_with(self):
        detection_log = []
        result = self._resolve(
            expression='gpl-3.0 AND classpath-exception-2.0',
            detection_log=detection_log,
        )
        assert result == 'gpl-3.0 WITH classpath-exception-2.0'
        assert detection_log == [DetectionRule.EXCEPTION_WITH_DETECTED_BASE_LICENSE.value]

        assert self._resolve('classpath-exception-2.0 AND gpl-3.0') == 'gpl-3.0 WITH classpath-exception-2.0'
        assert self._resolve('mit AND gpl-3.0 AND classpath-exception-2.0') == 'mit AND gpl-3.0 WITH classpath-exception-2.0'

    def test_nested_and_from_combine_expressions_pairs_with(self):
        combined_expression = combine_expressions(
            ['mit AND gpl-3.0', 'gcc-exception-3.1'],
            licensing=self.licensing,
        )
        detection_log = []
        result = self._resolve(
            expression=combined_expression,
            detection_log=detection_log,
        )
        assert result == 'mit AND gpl-3.0 WITH gcc-exception-3.1'
        assert detection_log == [DetectionRule.EXCEPTION_WITH_DETECTED_BASE_LICENSE.value]

    def test_multiple_compatible_bases_uses_default_when_present(self):
        detection_log = []
        result = self._resolve(
            expression='gpl-2.0-plus AND gpl-3.0 AND classpath-exception-2.0',
            detection_log=detection_log,
        )
        assert result == 'gpl-2.0-plus WITH classpath-exception-2.0 AND gpl-3.0'
        assert detection_log == [DetectionRule.EXCEPTION_WITH_DETECTED_BASE_LICENSE.value]

    def test_multiple_compatible_bases_falls_back_when_default_absent(self):
        detection_log = []
        result = self._resolve(
            expression='gpl-2.0 AND gpl-3.0 AND classpath-exception-2.0',
            detection_log=detection_log,
        )
        assert result == 'gpl-2.0 AND gpl-3.0 AND gpl-2.0-plus WITH classpath-exception-2.0'
        assert detection_log == [DetectionRule.EXCEPTION_WITH_DEFAULT_BASE_LICENSE.value]

    def test_other_detection_pairs_with_single_compatible_base(self):
        detection_log = []
        result = self._resolve(
            expression='gcc-exception-3.1',
            other_detections_base_keys=['mit', 'gpl-3.0-plus'],
            detection_log=detection_log,
        )
        assert result == 'gpl-3.0-plus WITH gcc-exception-3.1'
        assert detection_log == [DetectionRule.EXCEPTION_WITH_OTHER_DETECTION_LICENSE.value]

    def test_other_detection_multiple_compatible_bases_uses_default_when_present(self):
        detection_log = []
        result = self._resolve(
            expression='classpath-exception-2.0',
            other_detections_base_keys=['gpl-3.0', 'gpl-2.0-plus'],
            detection_log=detection_log,
        )
        assert result == 'gpl-2.0-plus WITH classpath-exception-2.0'
        assert detection_log == [DetectionRule.EXCEPTION_WITH_OTHER_DETECTION_LICENSE.value]

    def test_other_detection_multiple_compatible_bases_falls_back_when_default_absent(self):
        detection_log = []
        result = self._resolve(
            expression='classpath-exception-2.0',
            other_detections_base_keys=['gpl-2.0', 'gpl-3.0'],
            detection_log=detection_log,
        )
        assert result == 'gpl-2.0-plus WITH classpath-exception-2.0'
        assert detection_log == [DetectionRule.EXCEPTION_WITH_DEFAULT_BASE_LICENSE.value]

    def test_incompatible_and_uses_other_detection(self):
        detection_log = []
        result = self._resolve(
            expression='mit AND gcc-exception-3.1',
            other_detections_base_keys=['gpl-3.0-plus'],
            detection_log=detection_log,
        )
        assert result == 'mit AND gpl-3.0-plus WITH gcc-exception-3.1'
        assert detection_log == [DetectionRule.EXCEPTION_WITH_OTHER_DETECTION_LICENSE.value]

    def test_incompatible_and_falls_back_to_default(self):
        detection_log = []
        result = self._resolve(
            expression='classpath-exception-2.0 AND mit',
            detection_log=detection_log,
        )
        assert result == 'gpl-2.0-plus WITH classpath-exception-2.0 AND mit'
        assert detection_log == [DetectionRule.EXCEPTION_WITH_DEFAULT_BASE_LICENSE.value]

    def test_exception_without_base_falls_back_to_default(self):
        detection_log = []
        result = self._resolve(
            expression='classpath-exception-2.0',
            detection_log=detection_log,
        )
        assert result == 'gpl-2.0-plus WITH classpath-exception-2.0'
        assert detection_log == [DetectionRule.EXCEPTION_WITH_DEFAULT_BASE_LICENSE.value]

    def test_allow_fallback_exception(self):
        detection_log = []
        assert self._resolve('gcc-exception-3.1', allow_fallback=False, detection_log=detection_log) == 'gcc-exception-3.1'
        assert detection_log == []

        assert self._resolve('mit AND gcc-exception-3.1', allow_fallback=False, detection_log=detection_log) == 'mit AND gcc-exception-3.1'
        assert detection_log == []

        # Compatible base license should still pair even when allow_fallback=False
        assert self._resolve('gpl-3.0-plus AND gcc-exception-3.1', allow_fallback=False, detection_log=detection_log) == 'gpl-3.0-plus WITH gcc-exception-3.1'
        assert detection_log == [DetectionRule.EXCEPTION_WITH_DETECTED_BASE_LICENSE.value]

    def test_duplicate_exception_with_existing_compatible_with_is_dropped(self):
        detection_log = []
        result = self._resolve(
            expression='gpl-3.0-plus WITH gcc-exception-3.1 AND gcc-exception-3.1',
            detection_log=detection_log,
        )
        assert result == 'gpl-3.0-plus WITH gcc-exception-3.1'
        assert detection_log == [DetectionRule.EXCEPTION_WITH_DETECTED_BASE_LICENSE.value]

    def test_multiple_exceptions_pair_with_same_base(self):
        result = self._resolve('gpl-3.0 AND gcc-exception-3.1 AND second-gpl3-exception')
        assert result == 'gpl-3.0 WITH gcc-exception-3.1 AND gpl-3.0 WITH second-gpl3-exception'

    def test_or_sub_expressions_resolved(self):
        assert self._resolve('mit OR (gpl-3.0 AND gcc-exception-3.1)') == 'mit OR gpl-3.0 WITH gcc-exception-3.1'
        assert self._resolve('mit OR gcc-exception-3.1') == 'mit OR gpl-3.0 WITH gcc-exception-3.1'
