#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import posixpath
import sys
import os
import logging
import typing
import uuid
from enum import Enum
from hashlib import sha1

import attr
from collections import defaultdict
from license_expression import combine_expressions
from license_expression import Licensing

from commoncode.resource import clean_path
from commoncode.text import python_safe_name
from commoncode.fileutils import as_posixpath
from licensedcode.cache import build_spdx_license_expression
from licensedcode.cache import get_cache
from licensedcode.cache import get_index
from licensedcode.cache import get_licensing
from licensedcode.match import LicenseMatch
from licensedcode.match import set_matched_lines
from licensedcode.match_notice import is_notice_file
from licensedcode.match_notice import MATCH_NOTICE
from licensedcode.models import compute_relevance
from licensedcode.models import Rule
from licensedcode.models import UnDetectedRule
from licensedcode.query import LINES_THRESHOLD
from licensedcode.query import Query
from licensedcode.spans import Span
from licensedcode.tokenize import query_tokenizer

from summarycode.classify import check_is_path_community_file

"""
LicenseDetection data structure and processing.

A LicenseDetection combines one or more matches together using various rules and
heuristics.
"""

TRACE = os.environ.get('SCANCODE_DEBUG_LICENSE_DETECTION', False)
TRACE_REFERENCE = os.environ.get('SCANCODE_DEBUG_PLUGIN_LICENSE_REFERENCE', False)

TRACE_ANALYSIS = False
TRACE_IS_FUNCTIONS = False


def logger_debug(*args):
    pass


logger = logging.getLogger(__name__)

if (
    TRACE
    or TRACE_ANALYSIS
    or TRACE_REFERENCE
    or TRACE_IS_FUNCTIONS
):

    logging.basicConfig(stream=sys.stdout)
    logger.setLevel(logging.DEBUG)

    def logger_debug(*args):
        return logger.debug(' '.join(isinstance(a, str) and a or repr(a) for a in args))


MATCHER_UNDETECTED = '5-undetected'
MATCHER_UNDETECTED_ORDER = 4

# All values of match_coverage less than this value then they are not considered
# as perfect detections
IMPERFECT_MATCH_COVERAGE_THR = 100

# Values of match_coverage less than this are reported as `license_clues` matches
CLUES_MATCH_COVERAGE_THR = 60

# Low Relevance threshold
LOW_RELEVANCE_THRESHOLD = 70

# False positives to spurious and gibberish texts are found usually later in the file
# and matched to relatively short rules
# Threshold Value of start line after which a match to likely be a false positive
FALSE_POSITIVE_START_LINE_THRESHOLD = 1000

# Threshold Value of rule length below which a match to likely be a false positive
FALSE_POSITIVE_RULE_LENGTH_THRESHOLD = 3


class DetectionCategory(Enum):
    """
    These are the primary types of Detections which a group of license
    matches are classified into.
    """
    PERFECT_DETECTION = 'perfect-detection'
    UNKNOWN_INTRO_BEFORE_DETECTION = 'unknown-intro-before-detection'
    UNKNOWN_FILE_REFERENCE_LOCAL = 'unknown-file-reference-local'
    UNKNOWN_REFERENCE_IN_FILE_TO_PACKAGE = 'unknown-reference-in-file-to-package'
    UNKNOWN_REFERENCE_IN_FILE_TO_NONEXISTENT_PACKAGE = 'unknown-reference-in-file-to-nonexistent-package'
    PACKAGE_UNKNOWN_FILE_REFERENCE_LOCAL = 'package-unknown-file-reference-local'
    PACKAGE_ADD_FROM_SIBLING_FILE = 'from-package-sibling-file'
    PACKAGE_ADD_FROM_FILE = 'from-package-file'
    EXTRA_WORDS = 'extra-words'
    UNKNOWN_MATCH = 'unknown-match'
    LICENSE_CLUES = 'license-clues'
    LOW_QUALITY_MATCH_FRAGMENTS = 'low-quality-matches'
    IMPERFECT_COVERAGE = 'imperfect-match-coverage'
    FALSE_POSITVE = 'possible-false-positive'
    UNDETECTED_LICENSE = 'undetected-license'
    LOW_RELEVANCE = 'low-relevance'
    APACHE_SECTION_4_NOTICE = 'apache-section-4-notice'


class DetectionRule(Enum):
    """
    These are secondary types of Detections/Heuristics which are applied to the
    group of LicenseMatch objects to create a LicenseDetection object and it's
    effective `license_expression`.

    These are logged in LicenseDetection.detection_log for verbosity.
    """
    UNKNOWN_MATCH = 'unknown-match'
    EXTRA_WORDS = 'extra-words'
    LICENSE_CLUES = 'license-clues'
    LOW_QUALITY_MATCH_FRAGMENTS = 'low-quality-matches'
    IMPERFECT_COVERAGE = 'imperfect-match-coverage'
    FALSE_POSITIVE = 'possible-false-positive'
    NOT_LICENSE_CLUES = 'not-license-clues-as-more-detections-present'
    UNKNOWN_REFERENCE_TO_LOCAL_FILE = 'unknown-reference-to-local-file'
    UNKNOWN_INTRO_FOLLOWED_BY_MATCH = 'unknown-intro-followed-by-match'
    UNKNOWN_REFERENCE_IN_FILE_TO_PACKAGE = 'unknown-reference-in-file-to-package'
    UNKNOWN_REFERENCE_IN_FILE_TO_NONEXISTENT_PACKAGE = 'unknown-reference-in-file-to-nonexistent-package'
    CONTAINED_SAME_LICENSE = 'contained-with-same-license'
    UNVERSIONED_FOLLOWED_BY_VERSIONED = 'un-versioned-followed-by-versioned'
    UNDETECTED_LICENSE = 'undetected-license'
    PACKAGE_UNKNOWN_REFERENCE_TO_LOCAL_FILE = 'package-unknown-reference-to-local-file'
    PACKAGE_ADD_FROM_SIBLING_FILE = 'from-package-sibling-file'
    PACKAGE_ADD_FROM_FILE = 'from-package-file'
    APACHE_SECTION_4_NOTICE = 'apache-section-4-notice'


@attr.s
class FileRegion:
    """
    A file has one or more file-regions, which are separate regions of the file
    containing some license information (separated by code/text/others in between),
    and identified by a start line and an end line.
    """
    path = attr.ib(type=str)
    start_line = attr.ib(type=int)
    end_line = attr.ib(type=int)

    def to_dict(self):
        return attr.asdict(self, dict_factory=dict)


@attr.s(slots=True, eq=False, order=False)
class LicenseDetection:
    """
    A LicenseDetection combines one or more LicenseMatch using multiple rules
    and heuristics. For instance, a "license intro" match followed by a proper
    match may be combined in a single detection for the matched license
    expression.
    """

    license_expression = attr.ib(
        default=None,
        metadata=dict(
            help='A license expression string using the SPDX license expression'
            ' syntax and ScanCode license keys, the effective license expression'
            ' for this license detection.')
    )

    license_expression_spdx = attr.ib(
        default=None,
        metadata=dict(
            help='SPDX license expression string with SPDX ids.')
    )

    matches = attr.ib(
        default=attr.Factory(list),
        metadata=dict(
            help='List of license matches combined in this detection.'
        )
    )

    detection_log = attr.ib(
        repr=False,
        default=attr.Factory(list),
        metadata=dict(
            help='A list of detection DetectionRule explaining how '
            'this detection was created.'
        )
    )

    identifier = attr.ib(
        default=None,
        metadata=dict(
            help='An identifier unique for a license detection, containing the license '
            'expression and a UUID crafted from the match contents.')
    )

    # Only used in unique detection calculation and referencing
    file_region = attr.ib(
        default=attr.Factory(dict),
        metadata=dict(
            help='File path and start end lines to locate the detection.'
        )
    )

    @classmethod
    def from_matches(
        cls,
        matches,
        analysis=None,
        post_scan=False,
        package_license=False,
    ):
        """
        Return a LicenseDetection created out of `matches` list of
        LicenseMatch objects.

        If `analysis` is , `matches` are not analyzed again for
        license_expression creation.

        If `post_scan` is True, this function is called outside
        the main license detection step.
        """
        if TRACE:
            logger_debug(f"LicenseDetection: from_matches: matches: {matches}")

        if not matches:
            return

        if analysis is None:
            analysis = analyze_detection(
                license_matches=matches,
                package_license=package_license
            )

        detection_log, license_expression = get_detected_license_expression(
            analysis=analysis,
            license_matches=matches,
            post_scan=post_scan,
        )

        if license_expression == None:
            return cls(
                matches=matches,
                detection_log=detection_log,
            )

        detection = cls(
            matches=matches,
            license_expression=str(license_expression),
            detection_log=detection_log,
        )
        detection.identifier = detection.identifier_with_expression
        detection.license_expression_spdx = detection.spdx_license_expression()
        return detection

    def spdx_license_expression(self):
        return str(build_spdx_license_expression(
            license_expression=self.license_expression,
            licensing=get_licensing(),
        ))

    def __eq__(self, other):
        return (
            isinstance(other, LicenseDetection)
            and self.matches == other.matches
        )

    @property
    def query(self):
        # A LicenseDetection will always be created with matches
        assert self.matches
        # All the matches in a file or in a LicenseDetection point to the
        # same query
        return self.matches[0].query

    @property
    def qspans(self):
        return [match.qspan for match in self.matches]

    def get_file_region(self, path):
        """
        This is an identifier for a license detection, based on it's underlying
        license matches.
        """
        start_line, end_line = self.get_start_end_line()
        return FileRegion(
            path=path,
            start_line=start_line,
            end_line=end_line,
        )

    @property
    def _identifier(self):
        """
        Return an unique identifier for a license detection, based on it's
        underlying license matches with the tokenized matched_text.
        """
        data = []
        for match in self.matches:

            matched_text = match.matched_text
            if isinstance(matched_text, typing.Callable):
                matched_text = matched_text()
                if matched_text is None:
                    matched_text = ''
            if not isinstance(matched_text, str):
                matched_text = repr(matched_text)

            tokenized_matched_text = tuple(query_tokenizer(matched_text))

            identifier = (
                match.rule.identifier,
                match.score(),
                tokenized_matched_text,
            )
            data.append(identifier)

        # Return a uuid generated from the contents of the matches
        return get_uuid_on_content(content=data)

    @property
    def identifier_with_expression(self):
        """
        Return an identifer for a license detection with the license expression
        and an UUID created from the detection contents.
        """
        id_safe_expression = python_safe_name(s=str(self.license_expression))
        return "{}-{}".format(id_safe_expression, self._identifier)

    @property
    def is_unknown(self):
        """
        Return True if there are unknown license keys in the license expression
        for this detection, return False otherwise. By design these are licenses with "unknown" in
        their key.
        """
        return 'unknown' in self.license_expression

    def get_start_end_line(self):
        """
        Return start and end line for a license detection issue, from the
        license match(es).
        """
        if isinstance(self.matches[0], dict):
            start_line = min([match['start_line'] for match in self.matches])
            end_line = max([match['end_line'] for match in self.matches])
        else:
            start_line = min([match.start_line for match in self.matches])
            end_line = max([match.end_line for match in self.matches])
        return start_line, end_line

    def rules_length(self):
        """
        Return the length of the combined matched rules as the number
        of all rule tokens.
        Because of the possible overlap this may be inaccurate.
        """
        return sum(m.self.rule.length for m in self.matches)

    def coverage(self):
        """
        Return the score for this detection as a rounded float between 0 and 100.

        This is an indication of the how much this detection covers the rules of
        the underlying match.

        This is computed as the sum of the underlying matches coverage weighted
        by the length of a match to the overall detection length.
        """
        length = self.length
        weighted_coverages = (m.coverage() * (m.len() / length) for m in self.matches)
        return  min([round(sum(weighted_coverages), 2), 100])

    def relevance(self):
        """
        Return the ``relevance`` of this detection. The relevance
        is a float between 0 and 100 where 100 means highly relevant and 0 means
        not relevant at all.

        This is computed as the relevance of the sum of the underlying matches
        rule length.
        """
        return compute_relevance(self.rules_length())

    def score(self):
        """
        Return the score for this detection as a rounded float between 0 and 100.

        The score is an indication of the confidence of the detection.

        This is computed as the sum of the underlying matches score weighted
        by the length of a match to the overall detection length.
        """
        length = self.length
        weighted_scores = (m.score() * (m.len() / length) for m in self.matches)
        return min([round(sum(weighted_scores), 2), 100])

    def append(
        self,
        match,
        reason=None,
        combine_license=False,
        override_license=False,
    ):
        """
        Append the ``match`` LicenseMatch to this detection and update it
        accordingly. Append the ``reason`` to the detection_log.

        If ``combine_license`` is True the license_expression of the ``match``
        is combined with the detection license_expression. Do not combine
        otherwise.

        If ``override_license`` is True, the license_expression of the ``match``
        replaces the the detection license_expression. Do not override license
        otherwise.

        ``combine_license`` and ``override_license`` are ignored for the first
        match appended to this detection: license is taken as is in this case.
        """
        if not isinstance(match, LicenseMatch):
            raise TypeError(f'Not a LicenseMatch: {match!r}')
        assert not (combine_license and override_license), (
            'combine_license and override_license are mutually exclusive'
        )

        if not self.matches:
            # first match is always an ovveride
            combine_license = False
            override_license = True

        self.matches.append(match)
        self.length += match.length
        if reason:
            self.detection_log.append(reason)

        licensing = get_licensing()
        if combine_license:
            license_expression = combine_expressions(
                [self.license_expression, match.license_expression],
                unique=True,
                licensing=licensing,
            )
            self.license_expression = str(license_expression)

        elif override_license:
            # Use the match expression
            license_expression = licensing.parse(match.license_expression)
            self.license_expression = str(license_expression)

    def percentage_license_text_of_file(self, qspans):
        """
        Return the percentage of license text in the file where the
        license was detected, from a list of `qspans`.

        Here qspans is a list of all individual qspans corresponding
        to the LicenseDetections for the file.
        """

        matched_tokens_length = len(Span().union(*qspans))
        query_tokens_length = self.query.tokens_length(with_unknown=True)
        if not query_tokens_length:
            return 0
        return round((matched_tokens_length / query_tokens_length) * 100, 2)

    def to_dict(
        self,
        include_text=False,
        license_text_diagnostics=False,
        license_diagnostics=False,
        whole_lines=True,
    ):
        """
        Return a mapping for LicenseDetection objects.
        """

        def dict_fields(attr, value):
            if attr.name == 'file_region':
                return False

            if attr.name == 'detection_log' and not license_diagnostics:
                return False

            return True

        data_matches = []

        for match in self.matches:
            data_matches.append(
                match.to_dict(
                    include_text=include_text,
                    license_text_diagnostics=license_text_diagnostics,
                    whole_lines=whole_lines,
                )
            )

        detection = attr.asdict(self, filter=dict_fields, dict_factory=dict)
        detection["matches"] = data_matches

        return detection


def get_uuid_on_content(content):
    """
    Return an UUID based on the contents of a list, which should be
    a list of hashable elements.
    """
    identifier_string = repr(tuple(content))
    md_hash = sha1(identifier_string.encode('utf-8'))
    return str(uuid.UUID(hex=md_hash.hexdigest()[:32]))


@attr.s
class LicenseDetectionFromResult(LicenseDetection):
    """
    A LicenseDetection object that is created and rehydrated from a
    LicenseDetection mapping. The LicenseMatch objects in the
    `matches` will be LicenseMatchFromResult objects too, as these are
    created from data mappings and don't have the input text/spans
    available.
    """

    @classmethod
    def from_license_detection_mapping(
        cls,
        license_detection_mapping,
        file_path,
    ):
        """
        Return a LicenseDetectionFromResult objects created from a LicenseDetection
        mapping `license_detection_mapping`.
        """
        matches = LicenseMatchFromResult.from_dicts(
            license_match_mappings=license_detection_mapping["matches"]
        )

        detection = cls(
            license_expression=license_detection_mapping["license_expression"],
            license_expression_spdx=license_detection_mapping["license_expression_spdx"],
            detection_log=license_detection_mapping.get("detection_log", []) or None,
            identifier=license_detection_mapping["identifier"],
            matches=matches,
            file_region=None,
        )
        detection.file_region = detection.get_file_region(path=file_path)
        return detection


def detections_from_license_detection_mappings(
    license_detection_mappings,
    file_path,
):
    """
    Return a list of LicenseDetectionFromResult objects created from a
    list of LicenseDetection mappings: `license_detection_mappings`.
    """
    license_detections = []

    for license_detection_mapping in license_detection_mappings:
        license_detections.append(
            LicenseDetectionFromResult.from_license_detection_mapping(
                license_detection_mapping=license_detection_mapping,
                file_path=file_path,
            )
        )

    return license_detections


def get_new_identifier_from_detections(initial_detection, detections_added, license_expression):
    """
    Return a new UUID based on two sets of detections: `initial_detection` is
    the detection being modified with a list of detections (from another file region)
    `detections_added`.
    """
    identifiers = [
        detection_mapping["identifier"]
        for detection_mapping in detections_added
    ]
    identifiers.append(initial_detection["identifier"])
    uuid = get_uuid_on_content(content=sorted(identifiers))
    expression = python_safe_name(s=str(license_expression))
    return f"{expression}-{uuid}"


@attr.s
class LicenseMatchFromResult(LicenseMatch):
    """
    A LicenseMatch object recreated from a LicenseMatch data mapping.
    """
    match_score = attr.ib(
        default=None,
        metadata=dict(
            help='License Detection Score')
    )

    matched_length = attr.ib(
        default=None,
        metadata=dict(
            help='License match length')
    )

    match_coverage = attr.ib(
        default=None,
        metadata=dict(
            help='License match coverage')
    )

    text = attr.ib(
        default=None,
        metadata=dict(
            help='Text which was matched')
    )

    matched_text_diagnostics = attr.ib(
        default=None,
        metadata=dict(
            help='Text which was matched, with extra diagnostics information.')
    )

    def score(self):
        return self.match_score

    def len(self):
        return self.matched_length

    def coverage(self):
        return self.match_coverage

    def matched_text(self, whole_lines=False, highlight=True):
        return self.text

    @property
    def identifier(self):
        return self.rule.identifier

    @classmethod
    def from_dict(cls, license_match_mapping):
        """
        Return a LicenseMatchFromResult object from a ``license_match_mapping``
        LicenseMatch data mappping.
        """
        rule = Rule.from_match_data(license_match_mapping)
        matched_text = license_match_mapping.get("matched_text") or None
        matched_text_diagnostics = license_match_mapping.get("matched_text_diagnostics") or None

        return cls(
            from_file=license_match_mapping["from_file"],
            start_line=license_match_mapping["start_line"],
            end_line=license_match_mapping["end_line"],
            match_score=license_match_mapping["score"],
            matched_length=license_match_mapping["matched_length"],
            match_coverage=license_match_mapping["match_coverage"],
            matcher=license_match_mapping["matcher"],
            text=matched_text,
            matched_text_diagnostics=matched_text_diagnostics,
            rule=rule,
            qspan=None,
            ispan=None,
        )

    @classmethod
    def from_dicts(cls, license_match_mappings):
        """
        Return a LicenseMatchFromResult object from a ``license_match_mapping`s`
        list of LicenseMatch data mapppings.
        """
        return [LicenseMatchFromResult.from_dict(lmm) for lmm in license_match_mappings]

    def to_dict(
        self,
        include_text=False,
        license_text_diagnostics=False,
        whole_lines=True,
        rule_details=False,
    ):
        """
        Return a "result" scan data built from a LicenseMatch object.
        """
        result = {}

        result['license_expression'] = self.rule.license_expression
        result['license_expression_spdx'] = self.rule.spdx_license_expression()
        result['from_file'] = self.from_file
        result['start_line'] = self.start_line
        result['end_line'] = self.end_line
        if rule_details:
            result.update(self.rule.get_flags_mapping())
        result['matcher'] = self.matcher
        result['score'] = self.score()
        result['matched_length'] = self.len()
        if rule_details:
            result["rule_length"] = self.rule.length
        result['match_coverage'] = self.coverage()
        result['rule_relevance'] = self.rule.relevance
        result['rule_identifier'] = self.rule.identifier
        result['rule_url'] = self.rule.rule_url
        if rule_details:
            result["rule_notes"] = self.rule.notes
            result["referenced_filenames"] = self.rule.referenced_filenames
        if (include_text or self.matcher == MATCH_NOTICE) and self.text:
            result['matched_text'] = self.text
        if license_text_diagnostics and self.matched_text_diagnostics:
            result['matched_text_diagnostics'] = self.matched_text_diagnostics
        if rule_details:
            result["rule_text"] = self.rule.text

        return result


def populate_matches_with_path(matches, path):
    """
    Given `matches` list of LicenseMatch objects, populate the `from_file`
    attribute in them with `path` which is the path for the origin file for
    that license match.
    """
    for match in matches:
        # Here if we have the `from_file` attribute populated already,
        # they are from other files, and if it's empty, they are from
        # the original resource, so we populate the files with the resource
        # path for the original resource of their origin
        if not match["from_file"]:
            match["from_file"] = path


def collect_license_detections(codebase, include_license_clues=True):
    """
    Return a list of LicenseDetectionFromResult object rehydrated from
    LicenseDetection mappings, from resources and packages in a ``codebase``.

    As a side effect, this also corrects `declared_license_expression` in packages
    according to their license detections. This is required because package fields
    are populated in package plugin, which runs before the license plugin, and thus
    the license plugin step where unknown references to other files are dereferenced
    does not show up automatically in package attributes.

    Also populate from_file attributes with resource paths for matches which have
    origin in the same file.
    """
    has_packages = hasattr(codebase.root, 'package_data')
    has_licenses = hasattr(codebase.root, 'license_detections')

    all_license_detections = []

    for resource in codebase.walk():

        resource_license_detections = []
        if has_licenses:
            license_detections = getattr(resource, 'license_detections', []) or []
            for detection in license_detections:
                populate_matches_with_path(matches=detection["matches"], path=resource.path)
            license_clues = getattr(resource, 'license_clues', []) or []
            populate_matches_with_path(matches=license_clues, path=resource.path)
            codebase.save_resource(resource)

            if license_detections:
                license_detection_objects = detections_from_license_detection_mappings(
                    license_detection_mappings=license_detections,
                    file_path=resource.path,
                )
                resource_license_detections.extend(license_detection_objects)

            if include_license_clues and license_clues:
                license_matches = LicenseMatchFromResult.from_dicts(
                    license_match_mappings=license_clues,
                )

                for group_of_matches in group_matches(license_matches=license_matches):
                    detection = LicenseDetection.from_matches(matches=group_of_matches)
                    detection.file_region = detection.get_file_region(path=resource.path)
                    resource_license_detections.append(detection)

            all_license_detections.extend(resource_license_detections)

        if TRACE:
            logger_debug(
                f'license detections collected at path {resource.path}:',
                f'resource_license_detections: {resource_license_detections}\n',
                f'all_license_detections: {all_license_detections}',
            )

        if has_packages:
            package_data = getattr(resource, 'package_data', []) or []

            package_license_detection_mappings = []
            modified = False
            for package in package_data:

                package_license_detections = package["license_detections"]
                if package_license_detections:
                    for detection in package_license_detections:
                        populate_matches_with_path(matches=detection["matches"], path=resource.path)
                        modified = True
                    package_license_detection_mappings.extend(package_license_detections)
                    detection_is_same, license_expression = verify_package_license_expression(
                        license_detection_mappings=package_license_detections,
                        license_expression=package["declared_license_expression"]
                    )
                    if not detection_is_same:
                        package["declared_license_expression"] = license_expression
                        package["declared_license_expression_spdx"] = str(build_spdx_license_expression(
                            license_expression=license_expression,
                            licensing=get_licensing(),
                        ))
                        modified = True

                other_license_detections = package["other_license_detections"]
                if other_license_detections:
                    package_license_detection_mappings.extend(other_license_detections)
                    detection_is_same, license_expression = verify_package_license_expression(
                        license_detection_mappings=other_license_detections,
                        license_expression=package["other_license_expression"]
                    )
                    if not detection_is_same:
                        package["other_license_expression"] = license_expression
                        package["other_license_expression_spdx"] = str(build_spdx_license_expression(
                            license_expression=license_expression,
                            licensing=get_licensing(),
                        ))
                        modified = True

            if modified:
                codebase.save_resource(resource)

            if package_license_detection_mappings:
                package_license_detection_objects = detections_from_license_detection_mappings(
                    license_detection_mappings=package_license_detection_mappings,
                    file_path=resource.path,
                )
                all_license_detections.extend(package_license_detection_objects)

    if has_packages and has_licenses:
        for package in getattr(codebase.attributes, 'packages', []):
            license_expression_package = package["declared_license_expression"]
            if not license_expression_package:
                continue

            resource_paths = package["datafile_paths"]
            if len(resource_paths) == 1:
                resource_path = resource_paths[0]
            else:
                # TODO: implement the correct consistency check
                # based on which datafile path the license came from
                resource_path = resource_paths[0]
            direct_resource = codebase.get_resource(path=resource_path)
            resource = direct_resource or _resolve_codebase_path(path=resource_path, codebase=codebase)
            resource_packages = getattr(resource, 'package_data', None)
            if not resource_packages:
                continue

            if len(resource_packages) == 1:
                resource_package = resource_packages[0]
            elif direct_resource is None or any(
                m.get("matcher") == MATCH_NOTICE
                for rp in resource_packages
                for d in (rp.get("license_detections") or [])
                for m in (d.get("matches") or [])
            ):
                package_datasource_ids = set(package.get("datasource_ids") or [])
                package_purl = package.get("purl")
                matching_resource_packages = [
                    rp for rp in resource_packages
                    if (
                        (not package_datasource_ids or rp.get("datasource_id") in package_datasource_ids)
                        and (not package_purl or rp.get("purl") == package_purl)
                    )
                ]
                if len(matching_resource_packages) != 1:
                    continue
                resource_package = matching_resource_packages[0]
            else:
                continue

            if (
                direct_resource is not None
                and len(resource_packages) == 1
                and license_expression_package != resource_package["declared_license_expression"]
            ):
                package["license_detections"] = resource_package["license_detections"]
                package["declared_license_expression"] = resource_package["declared_license_expression"]
                package["declared_license_expression_spdx"] = resource_package["declared_license_expression_spdx"]
            elif (
                license_expression_package == resource_package["declared_license_expression"]
                and package["license_detections"] != resource_package["license_detections"]
            ):
                package["license_detections"] = resource_package["license_detections"]

    return all_license_detections


def verify_package_license_expression(license_detection_mappings, license_expression):
    """
    Returns a tuple of two files: `detection_is_same` and `license_expression` depending
    on whether the `license_expression` is same as the license_expression computed from
    `license_detection_mappings`:
    1. If they are the same, we return True and None for the `license_expression`
    2. If they are not the same, we return False, and the computed `license_expression`
    """
    license_expressions_from_detections = [
            detection["license_expression"]
            for detection in license_detection_mappings
        ]

    license_expression_from_detections = str(combine_expressions(
        expressions=license_expressions_from_detections,
        relation='AND',
        unique=True,
        licensing=get_licensing(),
    ))

    if not license_expression_from_detections == license_expression:
        return False, license_expression_from_detections
    else:
        return True, None


@attr.s
class UniqueDetection:
    """
    An unique License Detection.
    """
    identifier = attr.ib(default=None)
    license_expression = attr.ib(default=None)
    license_expression_spdx = attr.ib(default=None)
    detection_count = attr.ib(default=None)
    matches = attr.ib(default=attr.Factory(list))
    detection_log = attr.ib(default=attr.Factory(list))
    file_regions = attr.ib(factory=list)

    @property
    def is_unknown(self):
        """
        Return True if there are unknown license keys in the license expression
        for this detection, return False otherwise. By design these are licenses with "unknown" in
        their key.
        """
        return 'unknown' in self.license_expression

    @classmethod
    def get_unique_detections(cls, license_detections):
        """
        Return all unique UniqueDetection from a ``license_detections`` list of
        LicenseDetection.
        """
        licensing = get_licensing()
        detections_by_id = get_detections_by_id(license_detections)
        unique_license_detections = []

        for all_detections in detections_by_id.values():
            file_regions = [
                detection.file_region
                for detection in all_detections
            ]
            detection = next(iter(all_detections))
            detection_log = []
            if hasattr(detection, "detection_log"):
                if detection.detection_log:
                    detection_log.extend(detection.detection_log)

            if not detection.license_expression:
                detection.license_expression = str(combine_expressions(
                    expressions=[
                        match.rule.license_expression
                        for match in detection.matches
                    ],
                    licensing=licensing ,
                ))
                detection.license_expression_spdx = detection.spdx_license_expression()
                detection.identifier = detection.identifier_with_expression

            unique_license_detections.append(
                cls(
                    identifier=detection.identifier,
                    license_expression=detection.license_expression,
                    license_expression_spdx=detection.license_expression_spdx,
                    detection_log=detection_log or [],
                    matches=detection.matches,
                    detection_count=len(file_regions),
                    file_regions=file_regions,
                )
            )

        return unique_license_detections

    def to_dict(self,
        include_text=False,
        license_text_diagnostics=False,
        license_diagnostics=False,
    ):

        def dict_fields(attr, value):

            if attr.name == 'file_regions':
                return False

            if attr.name == 'matches':
                return False

            if attr.name == 'detection_log' and not license_diagnostics:
                return False

            return True

        detection_mapping = attr.asdict(self, filter=dict_fields)
        detection_mapping["reference_matches"] = [
            match.to_dict(
                include_text=include_text,
                license_text_diagnostics=license_text_diagnostics,
            )
            for match in self.matches
        ]
        return detection_mapping

    def get_license_detection_object(self):
        return LicenseDetection(
            license_expression=self.license_expression,
            license_expression_spdx=self.license_expression_spdx,
            detection_log=self.detection_log,
            matches=self.matches,
            identifier=self.identifier,
            file_region=None,
        )


def sort_unique_detections(license_detections):
    """
    Return a sorted list of UniqueDetection mappings from a unsorted list of the same.
    These are sorted in alphabetical order of the license_expression (and same license
    expressions are sorted by their detection_count in descending order, and then by their
    UUID).
    """

    def by_expression_count(detection):
        return detection["license_expression"], -detection["detection_count"], detection["identifier"]

    return sorted(license_detections, key=by_expression_count)


def get_detections_by_id(license_detections):
    """
    Get a dict(hashmap) where each item is: {detection.identifier: all_detections} where
    `all_detections` is all detections in `license_detections` whose detection.identifier
    is the same.
    """
    detections_by_id = defaultdict(list)
    for detection in license_detections:
        detections_by_id[detection.identifier].append(detection)

    return detections_by_id


def get_identifiers(license_detections):
    """
    Return identifiers for all ``license detections``.
    """
    identifiers = (
        detection.identifier
        for detection in license_detections
    )
    return identifiers


def get_detections_from_mappings(detection_mappings):
    """
    Return a list of LicenseDetection objects from a list of
    ``detection_mappings``.
    """
    license_detections = []

    for mapping in detection_mappings:
        license_detections.append(LicenseDetection(**mapping))

    return license_detections


def is_undetected_license_matches(license_matches):
    """
    Return True if there is only one LicenseMatch in ``license_matches``
    and it is of the `undetected` type.
    """
    if len(license_matches) != 1:
        return False

    if license_matches[0].matcher == MATCHER_UNDETECTED:
        return True


def is_correct_detection_non_unknown(license_matches):
    """
    Return True if all the matches in ``license_matches`` List of LicenseMatch
    are correct/perfect license detections and also there aren't any unknowns.
    """
    return (
        is_correct_detection(license_matches)
        and not has_unknown_matches(license_matches)
        and not has_extra_words(license_matches)
    )  


def is_correct_detection(license_matches):
    """
    Return True if all the matches in ``license_matches`` List of LicenseMatch
    are perfect license detections (optionally combined with MATCH_NOTICE, never
    standalone MATCH_NOTICE).
    """
    matchers = [license_match.matcher for license_match in license_matches]
    is_match_coverage_perfect = [
        license_match.coverage() == 100
        for license_match in license_matches
    ]

    return (
        any(matcher in ("1-hash", "1-spdx-id", "2-aho") for matcher in matchers)
        and all(matcher in ("1-hash", "1-spdx-id", "2-aho", MATCH_NOTICE) for matcher in matchers)
        and all(is_match_coverage_perfect)
    )


def is_match_coverage_less_than_threshold(license_matches, threshold, any_matches=True):
    """
    Return True if any of the matches in ``license_matches`` List of LicenseMatch
    has a `match_coverage` value below the threshold (a value between 0-100).

    If `any_matches` is False, return True if none of the matches in `license_matches`

    """
    if not any_matches:
        return not any(
            license_match.coverage() > threshold
            for license_match in license_matches
        )

    return any(
        license_match.coverage() < threshold
        for license_match in license_matches
    )


def calculate_query_coverage_coefficient(license_match):
    """
    Calculates and returns an integer `query_coverage_coefficient` value
    for a LicenseMatch, which is an indicator of extra words being present
    as follows:

    1. If this value is 0, i.e. `score`==`match_coverage`*`rule_relevance`, then
       there are no extra words in that license match.
    2. If this value is a positive number, i.e. `score`!=`match_coverage`*`rule_Relevance`,
       then there are extra words in that match.
    """
    score_coverage_relevance = (
        license_match.coverage() * license_match.rule.relevance
    ) / 100

    return score_coverage_relevance - license_match.score()


def has_extra_words(license_matches):
    """
    Return True if any of the matches in ``license_matches`` List of LicenseMatch
    has extra words.

    Having extra words means contains a perfect match with a license/rule, but there
    are some extra words in addition to the matched text.
    """
    match_query_coverage_diff_values = (
        calculate_query_coverage_coefficient(license_match)
        for license_match in license_matches
    )
    return any(
        match_query_coverage_diff_value > 0
        for match_query_coverage_diff_value in match_query_coverage_diff_values
    )


def has_low_rule_relevance(license_matches):
    """
    Return True if all on the matches in ``license_matches`` List of LicenseMatch
    objects has a match with low score because of low rule relevance.
    """
    return all(
        license_match.rule.relevance < LOW_RELEVANCE_THRESHOLD
        for license_match in license_matches
    )


def is_false_positive(license_matches, package_license=False):
    """
    Return True if all of the matches in ``license_matches`` List of LicenseMatch
    are false positives.

    False Positive occurs when other text/code is falsely matched to a license rule,
    """
    if package_license:
        return False

    # FIXME: actually run copyright detection here?
    copyright_words = ["copyright", "(c)"]
    has_copyrights = all(
        any(
            word in license_match.matched_text().lower()
            for word in copyright_words
        )
        for license_match in license_matches 
    )
    has_full_relevance = all(
        license_match.rule.relevance == 100
        for license_match in license_matches
    )
    if has_copyrights or has_full_relevance:
        return False

    has_low_relevance = all(
        license_match.rule.relevance < 60
        for license_match in license_matches
    )

    start_line_region = min(
        license_match.start_line for license_match in license_matches
    )
    match_rule_length_values = [
        license_match.rule.length for license_match in license_matches
    ]

    all_match_rule_length_one = all(
        match_rule_length == 1
        for match_rule_length in match_rule_length_values
    )
    bare_rules = ['gpl_bare', 'freeware_bare', 'public-domain_bare']
    is_bare_rule = all(
        any([
            bare_rule in license_match.rule.identifier
            for bare_rule in bare_rules
        ])
        for license_match in license_matches
    )

    is_gpl = all(
        'gpl' in license_match.rule.identifier
        for license_match in license_matches
    )

    matches_is_license_tag_flags = all(
        license_match.rule.is_license_tag for license_match in license_matches
    )

    is_single_match = len(license_matches) == 1

    if is_single_match and is_bare_rule and has_low_relevance:
        return True

    if is_gpl and all_match_rule_length_one:
        return True

    if has_low_relevance and start_line_region > FALSE_POSITIVE_START_LINE_THRESHOLD and any(
        match_rule_length_value <= FALSE_POSITIVE_RULE_LENGTH_THRESHOLD
        for match_rule_length_value in match_rule_length_values
    ):
        return True

    if matches_is_license_tag_flags and all_match_rule_length_one:
        return True

    return False


def has_unknown_matches(license_matches):
    """
    Return True if any of the matches in ``license_matches`` List of LicenseMatch
    has an `unknown` rule identifier.
    """
    return any(match.rule.has_unknown for match in license_matches)


def is_unknown_intro(license_match):
    """
    Return True if the LicenseMatch is unknown and can be considered
    as a license intro to other license matches.
    I.e. this is not an unknown when followed by other proper matches.
    """
    return (
        license_match.rule.has_unknown and
        (
            license_match.rule.is_license_intro or license_match.rule.is_license_clue or
            license_match.rule.license_expression == 'free-unknown'
        )
    )


def has_correct_license_clue_matches(license_matches):
    """
    Return True if all the matches in ``license_matches`` List of LicenseMatch
    has True for the `is_license_clue` rule attribute.
    """
    return is_correct_detection(license_matches) and all(
        match.rule.is_license_clue for match in license_matches
    )


def is_low_quality_matches(license_matches):
    """
    Return True if the license_matches are not part of a correct
    license detection and are mere license clues.
    """
    return not is_correct_detection(license_matches) and (
        is_match_coverage_less_than_threshold(
            license_matches=license_matches,
            threshold=CLUES_MATCH_COVERAGE_THR,
            any_matches=False,
        )
    )


def has_unknown_intro_before_detection(license_matches):
    """
    Given a list of LicenseMatch objects, return True if there
    exists a license intro and it is followed by license matches
    which are proper license detections.

    A common source of false positive license detections in unstructured files
    are license introduction statements that are immediately followed by a
    license notice. In these cases, the license introduction can be discarded as
    this is for the license match that follows it.
    """
    if len(license_matches) == 1:
        return False

    if all([
        is_unknown_intro(match) for match in license_matches
    ]):
        return False

    has_unknown_intro = False
    has_unknown_intro_before_detection = False

    for match in license_matches:
        if is_unknown_intro(match):
            has_unknown_intro = True
            continue

        if has_unknown_intro:
            if not is_match_coverage_less_than_threshold(
                [match], IMPERFECT_MATCH_COVERAGE_THR
            ) and not has_unknown_matches([match]):
                has_unknown_intro_before_detection = True
                return has_unknown_intro_before_detection

    if has_unknown_intro:
        filtered_matches = filter_license_intros(license_matches)
        if license_matches != filtered_matches:
            if is_match_coverage_less_than_threshold(
                license_matches=filtered_matches,
                threshold=IMPERFECT_MATCH_COVERAGE_THR,
                any_matches=False,
            ):
                has_unknown_intro_before_detection = True

    return has_unknown_intro_before_detection


def filter_license_intros(license_match_objects):
    """
    Return a filtered ``license_matches`` list of LicenseMatch objects removing
    spurious matches to license introduction statements (e.g.
    `is_license_intro` Rules.)
    """
    filtered_matches = [match for match in license_match_objects if not is_license_intro(match)]
    if not filtered_matches:
        return license_match_objects
    else:
        return filtered_matches


def is_license_intro(license_match):
    """
    Return True if `license_match` LicenseMatch object is matched completely to
    a unknown license intro present as a Rule.
    """
    from licensedcode.match_aho import MATCH_AHO_EXACT

    return (
        (
            license_match.rule.is_license_intro or license_match.rule.is_license_clue or
            license_match.rule.license_expression == 'free-unknown'
        )
        and (
            license_match.matcher == MATCH_AHO_EXACT
            or license_match.coverage() == 100
        )
    )


def is_license_reference_local_file(license_match):
    """
    Return True if `license_match` LicenseMatch mapping has a non-empty
    `referenced_filename`, i.e. contains a license reference to a local file,
    otherwise return False.
    """
    return bool(license_match.rule.referenced_filenames)


def filter_license_references(license_match_objects):
    """
    Return a filtered ``license_matches`` list of LicenseMatch objects removing
    matches which had references to local files with licenses.
    """
    filtered_matches = [match for match in license_match_objects if not is_license_reference_local_file(match)]
    if TRACE:
        logger_debug(f"detection: filter_license_references: license_matches: {license_match_objects}: filtered_matches: {filtered_matches}")

    if not filtered_matches:
        return license_match_objects
    else:
        return filtered_matches


def filter_license_intros_and_references(license_match_objects):
    """
    Return a filtered ``license_matches`` list of LicenseMatch objects removing
    matches which had references to local files with licenses and spurious matches
    to license introduction statements.
    """
    filtered_license_match_objects = filter_license_intros(license_match_objects)
    return filter_license_references(filtered_license_match_objects)


def has_references_to_local_files(license_matches):
    """
    Return True if any of the matched Rule for the ``license_matches`` has a
    non empty `referenced_filenames`, otherwise return False.
    """
    return not has_extra_words(license_matches) and any(
        bool(match.rule.referenced_filenames)
        for match in license_matches
    )


def use_referenced_license_expression(referenced_license_expression, license_detection, licensing=Licensing()):
    """
    Return True if the ``license_detection`` LicenseDetection should include
    the matches represented by the ``referenced_license_expression`` string.
    Return False otherwise.

    Used when we have a ``license_detection`` with a match to a license rule like
    "See license in COPYING" and where the ``referenced_license_expression`` is the
    expression found in the "COPYING" file, which is the combined expression from
    all license detections found in "COPYING" (or multiple referenced files).

    Reference: https://github.com/nexB/scancode-toolkit/issues/3547
    """
    # TODO: Also determing if referenced matches could be added but
    # resulting license expression should not be modified.

    if referenced_license_expression is None or not license_detection:
        return False

    # We should always include referenced license matches to resolve an unknown
    # license reference
    if license_detection.is_unknown:
        return True

    # We should always include referenced license matches when the license
    # expression from the referenced license matches match the license
    # expression for the detection
    if referenced_license_expression == license_detection.license_expression:
        return True

    license_keys = set(
        licensing.license_keys(expression=license_detection.license_expression)
    )
    referenced_license_keys = set(
        licensing.license_keys(expression=referenced_license_expression)
    )
    same_expression = referenced_license_expression == license_detection.license_expression
    same_license_keys = license_keys == referenced_license_keys

    # If we have the same license keys but not the same license expression then
    # the reference could merely be pointing to notices, combining which produces
    # a different expression, and the original detection is correct
    if same_license_keys and not same_expression:
        return False

    # If all the license keys of the referenced license expression already
    # present in the actual license expression
    # note that this preserves AND/OR expressions in the original license
    if referenced_license_keys.issubset(license_keys):
        return False

    # when there are many license keys in an expression, and there are no
    # unknown or other cases, we cannot safely conclude that we should
    # follow the license in the referenced filenames. This is likely
    # a case where we have larger notices and several combined expressions,
    if len(referenced_license_keys) > 5:
        return False

    return True


def get_detected_license_expression(
    analysis,
    license_matches=None,
    license_match_mappings=None,
    post_scan=False,
):
    """
    Return a tuple of (detection_log, combined_expression) by combining a `matches` list of
    LicenseMatch objects according to the `analysis` string.

    If `post_scan` is True, this function is being called from outside the main
    license detection.
    """
    if not license_match_mappings and not license_matches:
        raise Exception(f"Either license_match_mappings or license_matches must be provided")

    if license_match_mappings:
        license_matches = LicenseMatchFromResult.from_dicts(license_match_mappings)

    if TRACE or TRACE_ANALYSIS:
        logger_debug(
            f'license_matches {license_matches}',
            f'package_license {analysis}',
            f'post_scan: {post_scan}',
        )

    matches_for_expression = None
    combined_expression = None
    detection_log = []

    if analysis == DetectionCategory.FALSE_POSITVE.value:
        if TRACE_ANALYSIS:
            logger_debug(f'analysis {DetectionRule.FALSE_POSITIVE.value}')
        detection_log.append(DetectionRule.FALSE_POSITIVE.value)
        return detection_log, combined_expression

    elif analysis == DetectionCategory.UNDETECTED_LICENSE.value:
        if TRACE_ANALYSIS:
            logger_debug(f'analysis {DetectionCategory.UNDETECTED_LICENSE.value}')
        matches_for_expression = license_matches
        detection_log.append(DetectionRule.UNDETECTED_LICENSE.value)

    elif analysis == DetectionCategory.UNKNOWN_INTRO_BEFORE_DETECTION.value:
        if TRACE_ANALYSIS:
            logger_debug(f'analysis {DetectionCategory.UNKNOWN_INTRO_BEFORE_DETECTION.value}')
        matches_for_expression = filter_license_intros(license_matches)
        detection_log.append(DetectionRule.UNKNOWN_INTRO_FOLLOWED_BY_MATCH.value)

    elif post_scan:
        if analysis == DetectionCategory.UNKNOWN_REFERENCE_IN_FILE_TO_PACKAGE.value:
            if TRACE_ANALYSIS:
                logger_debug(f'analysis {DetectionCategory.UNKNOWN_REFERENCE_IN_FILE_TO_PACKAGE.value}')
            matches_for_expression = filter_license_intros_and_references(license_matches)
            detection_log.append(DetectionRule.UNKNOWN_REFERENCE_IN_FILE_TO_PACKAGE.value)

        elif analysis == DetectionCategory.UNKNOWN_REFERENCE_IN_FILE_TO_NONEXISTENT_PACKAGE.value:
            if TRACE_ANALYSIS:
                logger_debug(f'analysis {DetectionCategory.UNKNOWN_REFERENCE_IN_FILE_TO_NONEXISTENT_PACKAGE.value}')
            matches_for_expression = filter_license_intros_and_references(license_matches)
            detection_log.append(DetectionRule.UNKNOWN_REFERENCE_IN_FILE_TO_NONEXISTENT_PACKAGE.value)

        elif analysis == DetectionCategory.UNKNOWN_FILE_REFERENCE_LOCAL.value:
            if TRACE_ANALYSIS:
                logger_debug(f'analysis {DetectionCategory.UNKNOWN_FILE_REFERENCE_LOCAL.value}')
            matches_for_expression = filter_license_intros_and_references(license_matches)
            detection_log.append(DetectionRule.UNKNOWN_REFERENCE_TO_LOCAL_FILE.value)

        elif analysis == DetectionCategory.PACKAGE_UNKNOWN_FILE_REFERENCE_LOCAL.value:
            if TRACE_ANALYSIS:
                logger_debug(f'analysis {DetectionCategory.PACKAGE_UNKNOWN_FILE_REFERENCE_LOCAL.value}')
            matches_for_expression = filter_license_intros_and_references(license_matches)
            detection_log.append(DetectionRule.PACKAGE_UNKNOWN_REFERENCE_TO_LOCAL_FILE.value)

        elif analysis == DetectionCategory.PACKAGE_ADD_FROM_SIBLING_FILE.value:
            if TRACE_ANALYSIS:
                logger_debug(f'analysis {DetectionCategory.PACKAGE_ADD_FROM_SIBLING_FILE.value}')
            matches_for_expression = filter_license_intros_and_references(license_matches)
            detection_log.append(DetectionRule.PACKAGE_ADD_FROM_SIBLING_FILE.value)

        elif analysis == DetectionCategory.PACKAGE_ADD_FROM_FILE.value:
            if TRACE_ANALYSIS:
                logger_debug(f'analysis {DetectionCategory.PACKAGE_ADD_FROM_FILE.value}')
            matches_for_expression = filter_license_intros_and_references(license_matches)
            detection_log.append(DetectionRule.PACKAGE_ADD_FROM_FILE.value)

    elif analysis == DetectionCategory.UNKNOWN_MATCH.value:
        if TRACE_ANALYSIS:
            logger_debug(f'analysis {DetectionCategory.UNKNOWN_MATCH.value}')
        matches_for_expression = license_matches
        detection_log.append(DetectionRule.UNKNOWN_MATCH.value)

    elif analysis == DetectionCategory.LICENSE_CLUES.value:
        if TRACE_ANALYSIS:
            logger_debug(f'analysis {DetectionCategory.LICENSE_CLUES.value}')
        detection_log.append(DetectionRule.LICENSE_CLUES.value)
        return detection_log, combined_expression

    elif analysis == DetectionCategory.LOW_QUALITY_MATCH_FRAGMENTS.value:
        if TRACE_ANALYSIS:
            logger_debug(f'analysis {DetectionCategory.LICENSE_CLUES.value}')
        # TODO: we are temporarily returning these as license clues, and not
        # in detections but ideally we should return synthetic unknowns for these
        detection_log.append(DetectionRule.LOW_QUALITY_MATCH_FRAGMENTS.value)
        return detection_log, combined_expression
    
    elif analysis == DetectionCategory.EXTRA_WORDS.value:
        if TRACE_ANALYSIS:
            logger_debug(f'analysis {DetectionCategory.EXTRA_WORDS.value}')
        # TODO: Fix score if extra words allowed in rules
        matches_for_expression = license_matches
        detection_log.append(DetectionRule.EXTRA_WORDS.value)

    elif analysis == DetectionCategory.IMPERFECT_COVERAGE.value:
        if TRACE_ANALYSIS:
            logger_debug(f'analysis {DetectionCategory.IMPERFECT_COVERAGE.value}')
        matches_for_expression = license_matches
        detection_log.append(DetectionRule.IMPERFECT_COVERAGE.value)

    else:
        if TRACE_ANALYSIS:
            logger_debug(f'analysis not-combined')
        matches_for_expression = license_matches

    if TRACE:
        logger_debug(f'matches_for_expression: {matches_for_expression}', f'detection_log: {detection_log}')

    combined_expression = combine_expressions(
        expressions=[match.rule.license_expression for match in matches_for_expression],
        licensing=get_licensing(),
    )

    if TRACE or TRACE_ANALYSIS:
        logger_debug(f'combined_expression {combined_expression}')

    return detection_log, str(combined_expression)


def get_unknown_license_detection(query_string):
    """
    Given a `query_string`, create a LicenseDetection object with
    undetected matches from it.
    """
    undetected_matches = get_undetected_matches(query_string)
    return LicenseDetection.from_matches(undetected_matches)


def get_undetected_matches(query_string):
    """
    Return a list of LicenseMatch (with a single match) created for an unknown
    license match with the ``query_string``.

    Return an empty list if both name and text are empty.
    """
    if not query_string:
        return []

    query_string = f'license {query_string}'
    # FIXME: track lines
    expression_str = 'unknown'

    idx = get_index()
    query = Query(query_string=query_string, idx=idx)

    query_run = query.whole_query_run()

    match_len = len(query_run)
    match_start = query_run.start
    matched_tokens = query_run.tokens

    qspan = Span(range(match_start, query_run.end + 1))
    ispan = Span(range(0, match_len))
    len_legalese = idx.len_legalese
    hispan = Span(p for p, t in enumerate(matched_tokens) if t < len_legalese)

    undetected_rule = UnDetectedRule(
        license_expression=expression_str,
        text=query_string,
        length=match_len,
    )

    match = LicenseMatch(
        rule=undetected_rule,
        qspan=qspan,
        ispan=ispan,
        hispan=hispan,
        query_run_start=match_start,
        matcher=MATCHER_UNDETECTED,
        matcher_order=MATCHER_UNDETECTED_ORDER,
        query=query_run.query,
    )

    matches = [match]
    set_matched_lines(matches, query.line_by_pos)
    return matches


def get_matches_from_detection_mappings(license_detections):
    """
    Return a ``license_matches`` list of LicenseMatch mappings from a
    `license_detections` list of LicenseDetection mappings.
    """
    license_matches = []
    if not license_detections:
        return license_matches

    for detection in license_detections:
        license_matches.extend(detection["matches"])

    return license_matches


def get_license_keys_from_detections(license_detections, licensing=Licensing()):
    """
    Return a list of unique license key strings from a ``license_detections``
    list of LicenseDetection mappings.
    """
    license_keys = set()

    matches = get_matches_from_detection_mappings(license_detections)
    for match in matches:
        license_keys.update(
            licensing.license_keys(
                expression=match.get('license_expression'),
                unique=True
            )
        )
    return list(license_keys)


def can_ignore_ambiguous_detection(license_detection):
    """
    Return True if the license_detection is not an ambigious detection
    which needs to be reviewed. A few cases are:
    1. All the locations of the license detection are community files
    """
    all_file_paths = [
        file_region.path
        for file_region in license_detection.file_regions
    ]
    if all(
        check_is_path_community_file(file_path)
        for file_path in all_file_paths
    ):
        return True

    return False


def get_ambiguous_license_detections_by_type(unique_license_detections):
    """
    Return a list of ambiguous unique license detections which needs review
    and would be todo items for the reviewer from a list of
    `unique_license_detections`.
    """

    ambi_license_detections = {}

    for detection in unique_license_detections:

        if not detection.license_expression:
            ambi_license_detections[DetectionCategory.LOW_QUALITY_MATCH_FRAGMENTS.value] = detection

        elif can_ignore_ambiguous_detection(detection):
            continue

        elif is_undetected_license_matches(license_matches=detection.matches):
            ambi_license_detections[DetectionCategory.UNDETECTED_LICENSE.value] = detection

        elif (
            has_correct_license_clue_matches(license_matches=detection.matches) and
            has_unknown_matches(license_matches=detection.matches)
        ):
            ambi_license_detections[DetectionCategory.LICENSE_CLUES.value] = detection

        elif detection.is_unknown:
            ambi_license_detections[DetectionCategory.UNKNOWN_MATCH.value] = detection

        elif is_match_coverage_less_than_threshold(
            license_matches=detection.matches,
            threshold=IMPERFECT_MATCH_COVERAGE_THR,
        ):
            ambi_license_detections[DetectionCategory.IMPERFECT_COVERAGE.value] = detection

        elif has_extra_words(license_matches=detection.matches):
            ambi_license_detections[DetectionCategory.EXTRA_WORDS.value] = detection

        elif has_low_rule_relevance(license_matches=detection.matches):
            ambi_license_detections[DetectionCategory.LOW_RELEVANCE.value] = detection

    return ambi_license_detections


def analyze_detection(license_matches, package_license=False):
    """
    Analyse a list of LicenseMatch objects, and determine if the license detection
    is correct or it is wrong/partially-correct/false-positive/has extra words or
    some other detection case.
    """
    if TRACE:
        logger_debug(f'license_matches {license_matches}', f'package_license {package_license}')

    if is_undetected_license_matches(license_matches=license_matches):
        return DetectionCategory.UNDETECTED_LICENSE.value

    elif has_unknown_intro_before_detection(license_matches=license_matches):
        return DetectionCategory.UNKNOWN_INTRO_BEFORE_DETECTION.value

    elif has_references_to_local_files(license_matches=license_matches):
        return DetectionCategory.UNKNOWN_FILE_REFERENCE_LOCAL.value

    # Case where the match is a false positive
    # In package license detection this is turned off
    elif not package_license and is_false_positive(
        license_matches=license_matches,
        package_license=package_license,
    ):
        return DetectionCategory.FALSE_POSITVE.value

    elif not package_license and has_correct_license_clue_matches(
        license_matches=license_matches
    ):
        return DetectionCategory.LICENSE_CLUES.value

    # Case where all matches have `matcher` as `1-hash` or `1-spdx-id`
    elif is_correct_detection_non_unknown(license_matches=license_matches):
        return DetectionCategory.PERFECT_DETECTION.value

    # Case where even though the matches have perfect coverage, they have
    # matches with `unknown` rule identifiers
    elif has_unknown_matches(license_matches=license_matches):
        return DetectionCategory.UNKNOWN_MATCH.value

    elif not package_license and is_low_quality_matches(license_matches=license_matches):
        return DetectionCategory.LOW_QUALITY_MATCH_FRAGMENTS.value

    # Case where at least one of the matches have `match_coverage`
    # below IMPERFECT_MATCH_COVERAGE_THR
    elif is_match_coverage_less_than_threshold(
        license_matches=license_matches,
        threshold=IMPERFECT_MATCH_COVERAGE_THR,
    ):
        return DetectionCategory.IMPERFECT_COVERAGE.value

    # Case where at least one of the match have extra words
    elif has_extra_words(license_matches=license_matches):
        return DetectionCategory.EXTRA_WORDS.value

    # Cases where Match Coverage is a perfect 100 for all matches
    else:
        return DetectionCategory.PERFECT_DETECTION.value


def group_matches(license_matches, lines_threshold=LINES_THRESHOLD):
    """
    Given a list of ``license_matches`` LicenseMatch objects, yield lists of
    grouped matches together where each group is less than `lines_threshold`
    apart, while also considering presence of license intros.
    """
    group_of_license_matches = []

    for license_match in license_matches:
        # If this is the first match or the start of another group after yielding
        # the contents of the previous group
        if not group_of_license_matches:
            group_of_license_matches.append(license_match)
            continue

        previous_match = group_of_license_matches[-1]
        is_in_group_by_threshold = license_match.start_line <= previous_match.end_line + lines_threshold

        # If the previous match is an intro, we should keep this match in the group
        # This is regardless of line number difference being more than threshold
        if previous_match.rule.is_license_intro:
            group_of_license_matches.append(license_match)

        # If the current match is an intro, we should create a new group
        # This is regardless of line number difference being less than threshold
        elif license_match.rule.is_license_intro:
            yield group_of_license_matches
            group_of_license_matches = [license_match]

        # If the current match is a license clue, we send this as a
        # seperate group
        elif license_match.rule.is_license_clue:
            yield group_of_license_matches
            yield [license_match]
            group_of_license_matches = []

        # If none of previous or current match has license intro then we look at line numbers
        # If line number difference is within threshold, we keep the current match in the group
        elif is_in_group_by_threshold:
            group_of_license_matches.append(license_match)

        # If line number difference is outside threshold, we make a new group
        else:
            yield group_of_license_matches
            group_of_license_matches = [license_match]

    # If not an empty group, this is the last group
    if group_of_license_matches:
        yield group_of_license_matches


def get_referenced_filenames(license_matches):
    """
    Return a list of unique referenced filenames found in the rules of a list of
    ``license_matches``
    """
    unique_filenames = []
    for license_match in license_matches:
        for filename in license_match.rule.referenced_filenames:
            if filename not in unique_filenames:
                unique_filenames.append(filename)

    return unique_filenames


def has_resolved_referenced_file(license_matches):
    """
    Return True if a list of ``license_matches`` has matches from both the original
    files and the referenced files. This would mean that the license reference is
    resolved successfully.
    """
    match_origin_files = list(set([
        license_match.from_file
        for license_match in license_matches
    ]))
    if len(match_origin_files) >= 2:
        return True
    else:
        return False


def find_referenced_resource_from_package(referenced_filename, resource, codebase, **kwargs):
    """
    Return a Resource matching the ``referenced_filename`` path or filename
    given a ``resource`` in ``codebase``.

    To find the `referenced_filename` the sibling files are searched beside all the
    package manifest paths, for all the packages which the resource is a part of,
    to resolve references to files in package ecosystem specific locations.

    Return None if the ``referenced_filename`` cannot be found in the same
    directory as the base ``resource``, or at the codebase ``root``.

    ``referenced_filename`` is the path or filename referenced in a
    LicenseMatch detected at ``resource``,
    """
    codebase_packages = codebase.attributes.packages
    if not (resource and codebase_packages):
        return

    datafile_paths_by_package_uid = {}
    for package in codebase_packages:
        package_uid = package.get("package_uid")
        datafile_paths = package.get("datafile_paths")
        if package_uid and datafile_paths:
            datafile_paths_by_package_uid[package_uid] = datafile_paths

    root_path = codebase.root.path

    for package_uid in resource.for_packages:
        if not package_uid in datafile_paths_by_package_uid:
            continue

        datafile_paths = datafile_paths_by_package_uid.get(package_uid)
        for path in datafile_paths:
            # support strip_root and normal cases
            if not as_posixpath(path).startswith(f"{as_posixpath(root_path)}/"):
                datafile_path = posixpath.join(root_path, path)
            else:
                datafile_path = path
            datafile_resource = codebase.get_resource(path=datafile_path)
            if not datafile_resource or not datafile_resource.parent_path():
                continue

            parent_path = datafile_resource.parent_path()
            referenced_path = posixpath.join(parent_path, referenced_filename)
            referenced_resource = codebase.get_resource(path=referenced_path)
            if referenced_resource:
                return referenced_resource


def find_referenced_resource(referenced_filename, resource, codebase, **kwargs):
    """
    Return a Resource matching the ``referenced_filename`` path or filename
    given a ``resource`` in ``codebase``.

    To find the `referenced_filename` the sibling files of the `resource`
    and files at the `codebase` root are searched.

    Return None if the ``referenced_filename`` cannot be found in the same
    directory as the base ``resource``, or at the codebase ``root``.

    ``referenced_filename`` is the path or filename referenced in a
    LicenseMatch detected at ``resource``,
    """
    if not resource:
        return

    parent_path = resource.parent_path()
    if not parent_path:
        return

    # this can be a path or a plain name
    referenced_filename = clean_path(referenced_filename)
    path = posixpath.join(parent_path, referenced_filename)
    resource = codebase.get_resource(path=path)
    if resource:
        return resource

    # Also look at codebase root for referenced file
    root_path = codebase.root.path
    path = posixpath.join(root_path, referenced_filename)
    resource = codebase.get_resource(path=path)
    if resource:
        return resource


def update_expressions_from_license_detections(resource, codebase):
    """
    Set the `detected_license_expression` and `detected_license_expression_spdx`
    for a `resource` from the individual license_expressions of it's detections.

    This needs to be executed after license detections in a resource are modified,
    for example when detections are updated with license matches from a resolved
    reference to a file.
    """
    license_expressions = [
        detection["license_expression"]
        for detection in resource.license_detections
    ]
    detected_license_expression = combine_expressions(
        expressions=license_expressions,
        relation='AND',
        unique=True,
        licensing=get_cache().licensing)
    if detected_license_expression is not None:
        detected_license_expression = str(detected_license_expression)

    resource.detected_license_expression = detected_license_expression

    detected_license_expression_spdx = build_spdx_license_expression(
        license_expression=resource.detected_license_expression,
        licensing=get_cache().licensing)

    if detected_license_expression_spdx is not None:
        detected_license_expression_spdx = str(detected_license_expression_spdx)

    resource.detected_license_expression_spdx = detected_license_expression_spdx

    codebase.save_resource(resource)
    return resource


def update_detection_from_referenced_files(
    referenced_filenames,
    license_detection_mapping,
    resource,
    codebase,
    analysis,
    find_referenced_resource_func,
):
    """
    Return True if the `license_detection_mapping` was updated with resolved
    license references to other `referenced_filenames`, or return False otherwise.
    """
    license_detection = LicenseDetectionFromResult.from_license_detection_mapping(
        license_detection_mapping=license_detection_mapping,
        file_path=resource.path,
    )
    license_match_mappings = license_detection_mapping["matches"]

    referenced_detections = []
    referenced_resources = []
    for referenced_filename in referenced_filenames:
        referenced_resource = find_referenced_resource_func(
            referenced_filename=referenced_filename,
            resource=resource,
            codebase=codebase,
        )

        if referenced_resource and referenced_resource.license_detections:
            referenced_detections.extend(
                referenced_resource.license_detections
            )
            referenced_resources.append(referenced_resource)

            # For LicenseMatches with different resources as origin, add the
            # resource path to these matches as origin info
            for detection in referenced_resource.license_detections:
                populate_matches_with_path(
                    matches=detection["matches"],
                    path=referenced_resource.path
                )

    if not referenced_detections:
        return False

    referenced_license_expression = str(combine_expressions(
        expressions=[
            detection["license_expression"]
            for detection in referenced_detections
        ],
        relation='AND',
        licensing=get_cache().licensing,
    ))
    if TRACE_REFERENCE:
        logger_debug(
            f'update_detection_from_referenced_files: referenced_license_expression: {referenced_license_expression}',
        )

    if not use_referenced_license_expression(
        referenced_license_expression=referenced_license_expression,
        license_detection=license_detection,
    ):
        if TRACE_REFERENCE and referenced_resources:
            paths = [
                resource.path
                for resource in referenced_resources
            ]
            logger_debug(
                f'use_referenced_license_expression: False for '
                f'resources: {paths} and '
                f'referenced_license_expression: {referenced_license_expression}',
                f'license_detection.expression: {license_detection.license_expression}',
            )
        return False

    if TRACE_REFERENCE and referenced_resources:
        paths = [
            resource.path
            for resource in referenced_resources
        ]
        logger_debug(
            f'use_referenced_license_expression: True for '
            f'resources: {paths} and '
            f'referenced_license_expression: {referenced_license_expression}',
            f'license_detection.expression: {license_detection.license_expression}',
        )

    matches_to_extend = get_matches_from_detection_mappings(
        license_detections=referenced_detections,
    )
    license_match_mappings.extend(matches_to_extend)

    detection_log, license_expression = get_detected_license_expression(
        license_match_mappings=license_match_mappings,
        analysis=analysis,
        post_scan=True,
    )

    license_expression_spdx = build_spdx_license_expression(
        license_expression=str(license_expression),
        licensing=get_cache().licensing,
    )
    if license_expression is not None:
        license_expression = str(license_expression)
    if license_expression_spdx is not None:
        license_expression_spdx = str(license_expression_spdx)
    license_detection_mapping["license_expression"] = license_expression
    license_detection_mapping["license_expression_spdx"] = license_expression_spdx
    license_detection_mapping["detection_log"] = detection_log
    license_detection_mapping["identifier"] = get_new_identifier_from_detections(
        initial_detection=license_detection_mapping,
        detections_added=referenced_detections,
        license_expression=license_expression,
    )
    return True


def process_detections(detections, licensing=Licensing()):
    """
    Yield LicenseDetection objects given a list of LicenseDetection objects
    after postprocessing for the following:

    1. Include license clues as detections if there are other proper detections
       with the same license keys.
    """
    if len(detections) == 1:
        yield detections[0]
    else:
        detected_license_keys = set()

        for detection in detections:
            if detection.license_expression != None:
                detected_license_keys.update(
                    licensing.license_keys(expression=detection.license_expression)
                )

        for detection in detections:
            if detection.license_expression == None:
                if has_correct_license_clue_matches(detection.matches):
                    yield detection
                    continue

                license_expression = str(combine_expressions(
                    expressions=[
                        match.rule.license_expression
                        for match in detection.matches
                    ],
                    unique=True,
                    licensing=licensing,
                ))
                license_keys = licensing.license_keys(expression=license_expression)

                if all(
                    key in detected_license_keys
                    for key in license_keys
                ):
                    detection.license_expression = license_expression
                    detection.license_expression_spdx = detection.spdx_license_expression()
                    detection.detection_log.append(DetectionRule.NOT_LICENSE_CLUES.value)
                    detection.identifier = detection.identifier_with_expression

            yield detection


def detect_licenses(
    index=None,
    location=None,
    query_string=None,
    analysis=None,
    post_scan=False,
    package_license=False,
    unknown_licenses=False,
    min_score=0,
    deadline=sys.maxsize,
    as_expression=False,
    **kwargs
):
    """
    Yield LicenseDetection objects for licenses detected in the file at
    `location` or from the `query_string`.

    The `analysis` string, if not None, is one of the DetectionCategory values,
    which effects how the license matches are merged into a LicenseDetection.

    If this function is called outside the main license detection, `post_scan`
    is `True`, otherwise `False`.

    If this function is called within the package license detection,
    `package_license` is `True`, to enable package license specific heuristics.
    """
    if location and query_string:
        raise Exception("Only one of location or query_string should be provided")

    if not location and not query_string:
        return

    from licensedcode import cache
    if not index:
        index = cache.get_index()
    licensing = cache.get_licensing()

    license_matches = index.match(
        location=location,
        query_string=query_string,
        min_score=min_score,
        deadline=deadline,
        as_expression=as_expression,
        unknown_licenses=unknown_licenses,
        **kwargs,
    )

    if not license_matches:
        return

    if TRACE:
        logger_debug(f"detection: detect_licenses: location: {location}: query_string: {query_string}")

    notice_matches = [m for m in license_matches if m.matcher == MATCH_NOTICE]
    regular_matches = [m for m in license_matches if m.matcher != MATCH_NOTICE]

    detections = []
    for group_of_matches in group_matches(license_matches=regular_matches):
        detections.append(
            LicenseDetection.from_matches(
                matches=group_of_matches,
                analysis=analysis,
                post_scan=post_scan,
                package_license=package_license,
            )
        )

    if detections:
        yield from process_detections(detections=detections, licensing=licensing)

    for notice_match in notice_matches:
        yield LicenseDetection(matches=[notice_match], license_expression=None)


def has_apache_2_0_license(license_expression, licensing=None):
    """
    Return True if ``license_expression`` contains the ``apache-2.0`` license key.
    """
    if not license_expression:
        return False
    if not licensing:
        licensing = get_licensing()
    return 'apache-2.0' in licensing.license_keys(expression=license_expression)


def get_notice_match_from_resource(notice_resource):
    """
    Return a copy of the MATCH_NOTICE LicenseMatch mapping from
    ``notice_resource`` if present, with ``from_file`` populated, or None.
    """
    if not notice_resource or not notice_resource.is_file:
        return None

    for match in getattr(notice_resource, 'license_clues', []) or []:
        if match.get('matcher') == MATCH_NOTICE:
            notice_match = dict(match)
            if not notice_match.get('from_file'):
                notice_match['from_file'] = notice_resource.path
            return notice_match

    return None


def _notice_priority_key(resource):
    name_lower = resource.name.lower()
    priority = {'notice': 0, 'notice.txt': 1, 'notice.md': 2}.get(name_lower, 3)
    return (priority, name_lower, resource.name)


def _find_notice_child_in_dir(dir_resource, codebase, required_packages=None):
    """
    Return the highest-priority compatible NOTICE child resource inside
    ``dir_resource``, or None.
    """
    if not dir_resource or dir_resource.is_file:
        return None

    candidates = []
    for child in dir_resource.children(codebase):
        if not child.is_file or not is_notice_file(child.name):
            continue
        if not get_notice_match_from_resource(child):
            continue

        child_packages = set(getattr(child, 'for_packages', []) or [])
        if required_packages is not None:
            if child_packages and not (required_packages & child_packages):
                continue
        else:
            if child_packages:
                continue

        candidates.append(child)

    if not candidates:
        return None

    candidates.sort(key=_notice_priority_key)
    return candidates[0]


def _resolve_codebase_path(path, codebase):
    """
    Resolve ``path`` (handling both full codebase paths and ``--strip-root``
    relative paths) to a Resource in ``codebase``, or None if not found.
    """
    if not path:
        return None
    resource = codebase.get_resource(path=path)
    if resource:
        return resource
    root_path = as_posixpath(codebase.root.path)
    posix_path = as_posixpath(path)
    if not posix_path.startswith(f'{root_path}/') and posix_path != root_path:
        return codebase.get_resource(path=posixpath.join(root_path, posix_path))
    return None


def _get_package_manifest_dirs_by_uid(package_uids, codebase):
    """
    Return a mapping of ``{package_uid: set_of_manifest_dir_paths}`` for
    packages in ``codebase.attributes.packages`` matching ``package_uids``.
    """
    codebase_packages = getattr(codebase.attributes, 'packages', []) or []
    if not package_uids or not codebase_packages:
        return {}

    dirs_by_uid = defaultdict(set)
    for package in codebase_packages:
        uid = package.get('package_uid')
        if uid not in package_uids:
            continue
        for path in package.get('datafile_paths') or []:
            datafile_resource = _resolve_codebase_path(path=path, codebase=codebase)
            if datafile_resource and datafile_resource.parent_path():
                dirs_by_uid[uid].add(datafile_resource.parent_path())

    return dirs_by_uid


def _resolve_package_uid_for_package_data(pkg_data, resource, codebase):
    """
    Return the matching top-level ``package_uid`` for a ``pkg_data`` mapping on
    ``resource``, or None if it cannot be uniquely identified.
    """
    resource_packages = set(getattr(resource, 'for_packages', []) or [])
    if not resource_packages:
        return None
    if len(resource_packages) == 1 and len(getattr(resource, 'package_data', []) or []) == 1:
        return next(iter(resource_packages))

    codebase_packages = getattr(codebase.attributes, 'packages', []) or []
    dsid = pkg_data.get('datasource_id')
    purl = pkg_data.get('purl')
    res_posix = as_posixpath(resource.path)

    matches = []
    for package in codebase_packages:
        uid = package.get('package_uid')
        if uid not in resource_packages:
            continue
        if dsid and dsid not in (package.get('datasource_ids') or []):
            continue
        if purl and package.get('purl') != purl:
            continue
        datafile_resources = [
            _resolve_codebase_path(path=dfp, codebase=codebase)
            for dfp in (package.get('datafile_paths') or [])
        ]
        if any(df and as_posixpath(df.path) == res_posix for df in datafile_resources):
            matches.append(uid)

    if len(matches) == 1:
        return matches[0]
    return None


def _get_effective_notice_scope(resource, codebase, package_uid=None):
    """
    Determine the innermost package scope for ``resource`` to prevent nested
    subpackages from inheriting a parent package's NOTICE file.

    Return ``(effective_packages, effective_manifest_dirs, boundary_dir_path)``
    where ``effective_packages`` is None for unpackaged resources.
    """
    if package_uid:
        effective_packages = {package_uid}
        dirs_by_uid = _get_package_manifest_dirs_by_uid(
            package_uids=effective_packages,
            codebase=codebase,
        )
        effective_manifest_dirs = dirs_by_uid.get(package_uid, set())
        boundary_dir_path = None
        for ancestor in reversed(resource.ancestors(codebase)[:-1]):
            if ancestor.path in effective_manifest_dirs:
                boundary_dir_path = ancestor.path
                break
        return effective_packages, effective_manifest_dirs, boundary_dir_path

    resource_packages = set(getattr(resource, 'for_packages', []) or [])
    if not resource_packages:
        return None, set(), None

    dirs_by_uid = _get_package_manifest_dirs_by_uid(
        package_uids=resource_packages,
        codebase=codebase,
    )
    if not dirs_by_uid:
        return resource_packages, set(), None

    for ancestor in reversed(resource.ancestors(codebase)[:-1]):
        boundary_uids = {
            uid for uid, dirs in dirs_by_uid.items()
            if ancestor.path in dirs
        }
        if boundary_uids:
            effective_manifest_dirs = set().union(*(dirs_by_uid[uid] for uid in boundary_uids))
            return boundary_uids, effective_manifest_dirs, ancestor.path

    all_manifest_dirs = set().union(*dirs_by_uid.values())
    return resource_packages, all_manifest_dirs, None


def find_notice_resource(resource, codebase, package_uid=None):
    """
    Return the NOTICE Resource associated with ``resource`` within its
    directory or innermost package scope, or None if no compatible NOTICE exists.
    """
    if not resource or not resource.is_file:
        return None

    if is_notice_file(resource.name) and get_notice_match_from_resource(resource):
        if package_uid:
            child_packages = set(getattr(resource, 'for_packages', []) or [])
            if not child_packages or package_uid in child_packages:
                return resource
        else:
            return resource

    effective_packages, effective_manifest_dirs, boundary_dir_path = _get_effective_notice_scope(
        resource=resource,
        codebase=codebase,
        package_uid=package_uid,
    )

    if effective_packages is not None:
        if boundary_dir_path is not None:
            for ancestor in reversed(resource.ancestors(codebase)[:-1]):
                notice_res = _find_notice_child_in_dir(
                    dir_resource=ancestor,
                    codebase=codebase,
                    required_packages=effective_packages,
                )
                if notice_res:
                    return notice_res
                if ancestor.path == boundary_dir_path:
                    break
        else:
            notice_res = _find_notice_child_in_dir(
                dir_resource=resource.parent(codebase),
                codebase=codebase,
                required_packages=effective_packages,
            )
            if notice_res:
                return notice_res

        for pkg_dir_path in sorted(effective_manifest_dirs):
            pkg_dir = codebase.get_resource(path=pkg_dir_path)
            notice_res = _find_notice_child_in_dir(
                dir_resource=pkg_dir,
                codebase=codebase,
                required_packages=effective_packages,
            )
            if notice_res:
                return notice_res

        return None

    for ancestor in reversed(resource.ancestors(codebase)[:-1]):
        notice_res = _find_notice_child_in_dir(
            dir_resource=ancestor,
            codebase=codebase,
            required_packages=None,
        )
        if notice_res:
            return notice_res

    return None


def combine_apache_detection_with_notice(detection_mapping, notice_match, licensing=None):
    """
    Combine ``notice_match`` (from a NOTICE file) into ``detection_mapping`` if it
    is an Apache-2.0 detection that does not already include a MATCH_NOTICE match.
    Return True if ``detection_mapping`` was modified, False otherwise.
    """
    if not detection_mapping or not notice_match:
        return False

    license_expression = detection_mapping.get('license_expression')
    if not has_apache_2_0_license(license_expression, licensing=licensing):
        return False

    matches = detection_mapping.get('matches')
    if matches is None:
        return False
    if any(m.get('matcher') == MATCH_NOTICE for m in matches):
        return False

    combined_notice_match = dict(notice_match)
    combined_notice_match['license_expression'] = 'apache-2.0'
    combined_notice_match['license_expression_spdx'] = 'Apache-2.0'

    matches.append(combined_notice_match)

    if 'detection_log' in detection_mapping:
        if DetectionRule.APACHE_SECTION_4_NOTICE.value not in detection_mapping['detection_log']:
            detection_mapping['detection_log'].append(DetectionRule.APACHE_SECTION_4_NOTICE.value)

    detection_mapping['identifier'] = get_new_identifier_from_detections(
        initial_detection=detection_mapping,
        detections_added=[{'identifier': combined_notice_match['rule_identifier']}],
        license_expression=license_expression,
    )
    return True


def add_apache_notice_matches_to_detections(resource, codebase):
    """
    Combine Apache-2.0 license detections on ``resource`` (and its ``package_data``)
    with the associated NOTICE file match in scope, if any.
    Return the updated ``resource`` if modified, or None otherwise.
    """
    if not resource.is_file:
        return

    license_detections = getattr(resource, 'license_detections', []) or []
    package_data = getattr(resource, 'package_data', []) or []
    if not license_detections and not package_data:
        return

    licensing = get_licensing()
    modified = False
    if any(
        has_apache_2_0_license(d.get('license_expression'), licensing=licensing)
        for d in license_detections
    ):
        notice_resource = find_notice_resource(resource=resource, codebase=codebase)
        notice_match = get_notice_match_from_resource(notice_resource)
        if notice_match:
            for detection_mapping in license_detections:
                if combine_apache_detection_with_notice(
                    detection_mapping=detection_mapping,
                    notice_match=notice_match,
                    licensing=licensing,
                ):
                    modified = True

    package_modified = False
    for pkg in package_data:
        pkg_detections = pkg.get('license_detections') or []
        if not any(
            has_apache_2_0_license(d.get('license_expression'), licensing=licensing)
            for d in pkg_detections
        ):
            continue
        pkg_uid = _resolve_package_uid_for_package_data(
            pkg_data=pkg,
            resource=resource,
            codebase=codebase,
        )
        pkg_notice_resource = find_notice_resource(
            resource=resource,
            codebase=codebase,
            package_uid=pkg_uid,
        )
        pkg_notice_match = get_notice_match_from_resource(pkg_notice_resource)
        if not pkg_notice_match:
            continue
        for detection_mapping in pkg_detections:
            if combine_apache_detection_with_notice(
                detection_mapping=detection_mapping,
                notice_match=pkg_notice_match,
                licensing=licensing,
            ):
                package_modified = True

    if modified:
        return update_expressions_from_license_detections(
            resource=resource,
            codebase=codebase,
        )
    elif package_modified:
        codebase.save_resource(resource)
        return resource


def remove_uncombined_notice_clues(codebase):
    """
    Remove temporary MATCH_NOTICE matches from resource.license_clues across ``codebase``.
    """
    for resource in codebase.walk():
        if not resource.is_file:
            continue
        license_clues = getattr(resource, 'license_clues', None)
        if not license_clues:
            continue
        filtered_clues = [
            clue for clue in license_clues
            if clue.get('matcher') != MATCH_NOTICE
        ]
        if len(filtered_clues) != len(license_clues):
            resource.license_clues = filtered_clues
            codebase.save_resource(resource)
