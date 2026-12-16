#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import os

from commoncode.testcase import FileDrivenTesting

from licensedcode.plugin_license import find_referenced_resource
from scancode.cli_test_utils import check_json_scan
from scancode.cli_test_utils import run_scan_click
from scancode_config import REGEN_TEST_FIXTURES

test_env = FileDrivenTesting()
test_env.test_data_dir = os.path.join(os.path.dirname(__file__), 'data')


def test_complicated_license_text_from_ffmpeg():
    test_dir = test_env.get_test_loc('plugin_license/scan/ffmpeg-LICENSE.md')
    result_file = test_env.get_temp_file('json')
    args = [
        '--license',
        '--license-text',
        '--license-text-diagnostics',
        '--license-diagnostics',
        '--strip-root',
        '--verbose',
        '--json', result_file,
        test_dir,
    ]
    run_scan_click(args)
    test_loc = test_env.get_test_loc('plugin_license/scan/ffmpeg-license.expected.json')
    check_json_scan(test_loc, result_file, regen=REGEN_TEST_FIXTURES)


def test_license_match_free_unknown_license_intro():
    test_dir = test_env.get_test_loc('plugin_license/unknown_intro/scan-free-unknown-intro/')
    result_file = test_env.get_temp_file('json')
    args = [
        '--license',
        '--license-text',
        '--license-text-diagnostics',
        '--license-diagnostics',
        '--strip-root',
        '--verbose',
        '--json', result_file,
        test_dir,
    ]
    run_scan_click(args)
    test_loc = test_env.get_test_loc('plugin_license/unknown_intro/scan-free-unknown-intro.expected.json')
    check_json_scan(test_loc, result_file, regen=True)



def test_license_match_unknown_license_intro_with_imperfect_matches():
    test_dir = test_env.get_test_loc('plugin_license/unknown_intro/scan-unknown-intro-with-imperfect-matches/')
    result_file = test_env.get_temp_file('json')
    args = [
        '--license',
        '--license-text',
        '--license-text-diagnostics',
        '--license-diagnostics',
        '--strip-root',
        '--verbose',
        '--json', result_file,
        test_dir,
    ]
    run_scan_click(args)
    test_loc = test_env.get_test_loc('plugin_license/unknown_intro/scan-unknown-intro-with-imperfect-matches.expected.json')
    check_json_scan(test_loc, result_file, regen=REGEN_TEST_FIXTURES)


def test_license_match_unknown_license_intro_with_dual_license():
    test_dir = test_env.get_test_loc('plugin_license/unknown_intro/scan-unknown-intro-dual-license/')
    result_file = test_env.get_temp_file('json')
    args = [
        '--license',
        '--license-text',
        '--license-text-diagnostics',
        '--license-diagnostics',
        '--strip-root',
        '--verbose',
        '--json', result_file,
        test_dir,
    ]
    run_scan_click(args)
    test_loc = test_env.get_test_loc('plugin_license/unknown_intro/scan-unknown-intro-dual-license.expected.json')
    check_json_scan(test_loc, result_file, regen=REGEN_TEST_FIXTURES)


def test_license_match_unknown_clues_is_not_in_expression():
    test_dir = test_env.get_test_loc('plugin_license/clues/woodstox/')
    result_file = test_env.get_temp_file('json')
    args = [
        '--license',
        '--license-text',
        '--license-text-diagnostics',
        '--license-diagnostics',
        '--license-references',
        '--strip-root',
        '--verbose',
        '--json', result_file,
        test_dir,
    ]
    run_scan_click(args)
    test_loc = test_env.get_test_loc('plugin_license/clues/woodstox.expected.json')
    check_json_scan(test_loc, result_file, regen=REGEN_TEST_FIXTURES)


def test_license_match_extra_words_3_seq():
    test_dir = test_env.get_test_loc('plugin_license/extra-words/scan-extra-words-3-seq-license/')
    result_file = test_env.get_temp_file('json')
    args = [
        '--license',
        '--license-text',
        '--license-text-diagnostics',
        '--license-diagnostics',
        '--strip-root',
        '--verbose',
        '--json', result_file,
        test_dir,
    ]
    run_scan_click(args)
    test_loc = test_env.get_test_loc('plugin_license/extra-words/scan-extra-words-3-seq-license.expected.json')
    check_json_scan(test_loc, result_file, regen=REGEN_TEST_FIXTURES)


def test_license_match_extra_words_2_aho():
    test_dir = test_env.get_test_loc('plugin_license/extra-words/scan-extra-words-2-aho-license/')
    result_file = test_env.get_temp_file('json')
    args = [
        '--license',
        '--license-text',
        '--license-text-diagnostics',
        '--license-diagnostics',
        '--strip-root',
        '--verbose',
        '--json', result_file,
        test_dir,
    ]
    run_scan_click(args)
    test_loc = test_env.get_test_loc('plugin_license/extra-words/scan-extra-words-2-aho-license.expected.json')
    check_json_scan(test_loc, result_file, regen=REGEN_TEST_FIXTURES)


def test_license_match_unknown_license_intro_eclipse_foundation():
    test_dir = test_env.get_test_loc('plugin_license/unknown_intro/scan-unknown-intro-eclipse-foundation/')
    result_file = test_env.get_temp_file('json')
    args = [
        '--license',
        '--license-text',
        '--license-text-diagnostics',
        '--license-diagnostics',
        '--strip-root',
        '--verbose',
        '--json', result_file,
        test_dir,
    ]
    run_scan_click(args)
    test_loc = test_env.get_test_loc('plugin_license/unknown_intro/scan-unknown-intro-eclipse-foundation.expected.json')
    check_json_scan(test_loc, result_file, regen=REGEN_TEST_FIXTURES)


def test_license_match_unknown_license_intro_eclipse_foundation_tycho():
    test_dir = test_env.get_test_loc('plugin_license/unknown_intro/scan-unknown-intro-eclipse-foundation-tycho/')
    result_file = test_env.get_temp_file('json')
    args = [
        '--license',
        '--license-text',
        '--license-text-diagnostics',
        '--license-diagnostics',
        '--strip-root',
        '--verbose',
        '--json', result_file,
        test_dir,
    ]
    run_scan_click(args)
    test_loc = test_env.get_test_loc('plugin_license/unknown_intro/scan-unknown-intro-eclipse-foundation-tycho.expected.json')
    check_json_scan(test_loc, result_file, regen=REGEN_TEST_FIXTURES)


def test_license_match_unknown_license_intro_with_long_gaps_between():
    test_dir = test_env.get_test_loc('plugin_license/unknown_intro/scan-unknown-intro-long-gaps-between/')
    result_file = test_env.get_temp_file('json')
    args = [
        '--license',
        '--license-text',
        '--license-text-diagnostics',
        '--license-diagnostics',
        '--strip-root',
        '--verbose',
        '--json', result_file,
        test_dir,
    ]
    run_scan_click(args)
    test_loc = test_env.get_test_loc('plugin_license/unknown_intro/scan-unknown-intro-long-gaps-between.expected.json')
    check_json_scan(test_loc, result_file, regen=REGEN_TEST_FIXTURES)


def test_license_match_unknown_license_with_license_ref_to_key_file_at_root():
    test_dir = test_env.get_test_loc('plugin_license/license_reference/scan/unknown-ref-to-key-file-root')
    result_file = test_env.get_temp_file('json')
    args = [
        '--license',
        '--license-text',
        '--license-text-diagnostics',
        '--license-diagnostics',
        '--strip-root',
        '--verbose',
        '--json', result_file,
        test_dir,
    ]
    run_scan_click(args)
    test_loc = test_env.get_test_loc('plugin_license/license_reference/unknown-ref-to-key-file-root.expected.json')
    check_json_scan(test_loc, result_file, regen=REGEN_TEST_FIXTURES)


def test_license_match_unknown_license_with_license_reference():
    test_dir = test_env.get_test_loc('plugin_license/license_reference/scan/scan-ref')
    result_file = test_env.get_temp_file('json')
    args = [
        '--license',
        '--license-text',
        '--license-text-diagnostics',
        '--license-diagnostics',
        '--strip-root',
        '--verbose',
        '--json', result_file,
        test_dir,
    ]
    run_scan_click(args)
    test_loc = test_env.get_test_loc('plugin_license/license_reference/scan-ref.expected.json')
    check_json_scan(test_loc, result_file, regen=REGEN_TEST_FIXTURES)


def test_license_detection_with_ignorable_reference_different_expression():
    test_dir = test_env.get_test_loc('plugin_license/ignored_reference/or_and_problem/')
    result_file = test_env.get_temp_file('json')
    args = [
        '--license',
        '--license-text',
        '--license-text-diagnostics',
        '--license-diagnostics',
        '--strip-root',
        '--verbose',
        '--json', result_file,
        test_dir,
    ]
    run_scan_click(args)
    test_loc = test_env.get_test_loc('plugin_license/ignored_reference/or_and_problem.expected.json')
    check_json_scan(test_loc, result_file, regen=REGEN_TEST_FIXTURES)


def test_license_match_unknown_license_without_license_reference():
    test_dir = test_env.get_test_loc('plugin_license/license_reference/scan/license-ref-see-copying')
    result_file = test_env.get_temp_file('json')
    args = [
        '--license',
        '--license-text',
        '--license-text-diagnostics',
        '--license-diagnostics',
        '--strip-root',
        '--verbose',
        '--json', result_file,
        test_dir,
    ]
    run_scan_click(args)
    test_loc = test_env.get_test_loc('plugin_license/license_reference/license-ref-see-copying.expected.json')
    check_json_scan(test_loc, result_file, regen=REGEN_TEST_FIXTURES)


def test_license_match_referenced_filename():
    test_dir = test_env.get_test_loc('plugin_license/license_reference/scan/scan-without-ref')
    result_file = test_env.get_temp_file('json')
    args = [
        '--license',
        '--license-text',
        '--license-text-diagnostics',
        '--license-diagnostics',
        '--strip-root',
        '--verbose',
        '--json', result_file,
        test_dir,
    ]
    run_scan_click(args)
    test_loc = test_env.get_test_loc('plugin_license/license_reference/scan-wref.expected.json')
    check_json_scan(test_loc, result_file, regen=REGEN_TEST_FIXTURES)


def test_license_match_referenced_filename_unknown_ref():
    test_dir = test_env.get_test_loc('plugin_license/license_reference/scan/scan-unknown-reference-copyright')
    result_file = test_env.get_temp_file('json')
    args = [
        '--license',
        '--license-text',
        '--license-text-diagnostics',
        '--license-diagnostics',
        '--strip-root',
        '--verbose',
        '--json', result_file,
        test_dir,
    ]
    run_scan_click(args)
    test_loc = test_env.get_test_loc('plugin_license/license_reference/scan-unknown-reference-copyright.expected.json')
    check_json_scan(test_loc, result_file, regen=REGEN_TEST_FIXTURES)


def test_license_match_referenced_filename_generic():
    test_dir = test_env.get_test_loc('plugin_license/license_reference/scan/cairo-1.18.4/')
    result_file = test_env.get_temp_file('json')
    args = [
        '--license',
        '--license-text',
        '--license-text-diagnostics',
        '--license-diagnostics',
        '--strip-root',
        '--verbose',
        '--json', result_file,
        test_dir,
    ]
    run_scan_click(args)
    test_loc = test_env.get_test_loc('plugin_license/license_reference/scan-unknown-reference-generic.expected.json')
    check_json_scan(test_loc, result_file, regen=REGEN_TEST_FIXTURES)


def test_find_referenced_resource():
    # Setup: Create a new scan to use for a virtual codebase
    test_dir = test_env.get_test_loc('plugin_license/license_reference/scan/scan-ref')
    scan_loc = test_env.get_temp_file('json')
    args = [
        '--license',
        '--license-text',
        '--license-text-diagnostics',
        '--license-diagnostics',
        '--json', scan_loc,
        test_dir,
    ]
    run_scan_click(args)

    # test proper
    from commoncode.resource import VirtualCodebase
    codebase = VirtualCodebase(scan_loc)
    resource = codebase.get_resource(path='scan-ref/license-notice.txt')
    result = find_referenced_resource(referenced_filename='LICENSE', resource=resource, codebase=codebase)
    assert result.path == 'scan-ref/LICENSE'


def test_find_referenced_resource_does_not_find_based_file_name_suffix():
    # Setup: Create a new scan to use for a virtual codebase. This directory has
    # two test file with the same name suffix which is also a referenced
    # filename
    test_dir = test_env.get_test_loc('plugin_license/license_reference/scan/scan-ref-dupe-name-suffix')
    scan_loc = test_env.get_temp_file('json')
    args = ['--license', '--license-text', '--license-text-diagnostics', test_dir, '--json', scan_loc]
    run_scan_click(args)

    # test proper
    from commoncode.resource import VirtualCodebase
    codebase = VirtualCodebase(scan_loc)
    resource = codebase.get_resource(path='scan-ref-dupe-name-suffix/license-notice.txt')
    result = find_referenced_resource(referenced_filename='LICENSE', resource=resource, codebase=codebase)
    assert result.path == 'scan-ref-dupe-name-suffix/LICENSE'


def test_match_reference_license():
    # Setup: Create a new scan to use for a virtual codebase
    test_dir = test_env.get_test_loc('plugin_license/license_reference/scan/scan-ref')
    result_file = test_env.get_temp_file('json')
    args = [
        '--license',
        '--license-text',
        '--license-text-diagnostics',
        '--license-diagnostics',
        '--json', result_file,
        test_dir,
    ]
    run_scan_click(args)

    # test proper
    from commoncode.resource import VirtualCodebase
    codebase = VirtualCodebase(result_file)
    resource = codebase.get_resource(path='scan-ref/license-notice.txt')
    assert len(resource.license_detections[0]["matches"]) == 1

    expected_loc = test_env.get_test_loc(
        'plugin_license/license_reference/scan/scan-ref.expected.json',
        must_exist=False,
    )
    check_json_scan(expected_loc, result_file, regen=REGEN_TEST_FIXTURES)


def _write_file(base_dir, rel_path, content):
    full_path = os.path.join(base_dir, rel_path)
    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    with open(full_path, 'w', encoding='utf-8') as f:
        f.write(content)
    return full_path


def _load_scan_json(json_path):
    import json

    with open(json_path, encoding='utf-8') as f:
        return json.load(f)


def test_apache_2_0_with_notice_combines_detection_and_preserves_full_text():
    test_dir = test_env.get_temp_dir('apache_notice')
    notice_text = (
        'Apache Foo Example\n'
        'Copyright 2024 Example Foundation\n\n'
        'This product includes software developed at\n'
        'The Example Foundation (https://example.org/).\n\n'
        'ThirdPartyComponent AttributionLine123\n'
        'This product also includes code under the MIT License.'
    )
    _write_file(test_dir, 'LICENSE', 'Licensed under the Apache License, Version 2.0.\n')
    _write_file(test_dir, 'main.py', '# SPDX-License-Identifier: Apache-2.0\n')
    _write_file(test_dir, 'NOTICE', notice_text + '\n')

    result_file = test_env.get_temp_file('json')
    run_scan_click([
        '--license',
        '--license-diagnostics',
        '--json', result_file,
        test_dir,
    ])
    scan = _load_scan_json(result_file)

    from licensedcode.detection import DetectionCategory
    from licensedcode.match_notice import MATCH_NOTICE

    files_by_name = {os.path.basename(f['path']): f for f in scan['files']}
    for fname in ('LICENSE', 'main.py'):
        file_entry = files_by_name[fname]
        assert file_entry['detected_license_expression'] == 'apache-2.0'
        assert len(file_entry['license_detections']) == 1
        combined_det = file_entry['license_detections'][0]
        assert combined_det['license_expression'] == 'apache-2.0'
        assert DetectionCategory.APACHE_SECTION_4_NOTICE.value in combined_det['detection_log']

        notice_matches = [m for m in combined_det['matches'] if m['matcher'] == MATCH_NOTICE]
        non_notice_matches = [m for m in combined_det['matches'] if m['matcher'] != MATCH_NOTICE]
        assert len(notice_matches) == 1
        assert notice_matches[0]['from_file'].endswith('/NOTICE')
        assert notice_matches[0]['matched_text'] == notice_text
        assert all('matched_text' not in m for m in non_notice_matches)

    notice_file = files_by_name['NOTICE']
    # Normal license detection inside NOTICE (e.g. MIT) is preserved, and no
    # temporary MATCH_NOTICE clue remains.
    assert 'mit' in (notice_file['detected_license_expression'] or '')
    assert not any(c['matcher'] == MATCH_NOTICE for c in notice_file['license_clues'])


def test_apache_2_0_with_notice_txt_and_notice_md_variants():
    from licensedcode.match_notice import MATCH_NOTICE

    for filename in ('NOTICE.txt', 'notice.md'):
        test_dir = test_env.get_temp_dir('apache_notice_variant')
        notice_text = f'Attribution text for {filename}\nCustom Notice Line 42'
        _write_file(test_dir, 'main.py', '# SPDX-License-Identifier: Apache-2.0\n')
        _write_file(test_dir, filename, notice_text)

        result_file = test_env.get_temp_file('json')
        run_scan_click(['--license', '--json', result_file, test_dir])
        scan = _load_scan_json(result_file)

        files_by_name = {os.path.basename(f['path']): f for f in scan['files']}
        det = files_by_name['main.py']['license_detections'][0]
        assert det['license_expression'] == 'apache-2.0'
        notice_matches = [m for m in det['matches'] if m['matcher'] == MATCH_NOTICE]
        assert len(notice_matches) == 1
        assert notice_matches[0]['from_file'].endswith(f'/{filename}')
        assert notice_matches[0]['matched_text'] == notice_text


def test_apache_2_0_with_notice_package_and_directory_scoping():
    from licensedcode.match_notice import MATCH_NOTICE

    test_dir = test_env.get_temp_dir('apache_notice_scoping')
    _write_file(test_dir, 'pkg_a/package.json', '{"name": "pkg-a", "version": "1.0.0", "license": "Apache-2.0"}\n')
    _write_file(test_dir, 'pkg_a/LICENSE', 'Licensed under the Apache License, Version 2.0.\n')
    _write_file(test_dir, 'pkg_a/NOTICE', 'Package A Notice Text')

    _write_file(test_dir, 'pkg_b/package.json', '{"name": "pkg-b", "version": "1.0.0", "license": "Apache-2.0"}\n')
    _write_file(test_dir, 'pkg_b/LICENSE', 'Licensed under the Apache License, Version 2.0.\n')
    _write_file(test_dir, 'pkg_b/NOTICE', 'Package B Notice Text')

    _write_file(test_dir, 'pkg_c/package.json', '{"name": "pkg-c", "version": "1.0.0", "license": "Apache-2.0"}\n')
    _write_file(test_dir, 'pkg_c/LICENSE', 'Licensed under the Apache License, Version 2.0.\n')

    _write_file(test_dir, 'unpackaged/LICENSE', 'Licensed under the Apache License, Version 2.0.\n')

    result_file = test_env.get_temp_file('json')
    run_scan_click(['--license', '--package', '--json', result_file, test_dir])
    scan = _load_scan_json(result_file)

    files_by_rel = {
        f['path'].split('/', 1)[1]: f
        for f in scan['files']
        if '/' in f['path']
    }

    pkg_a_notice_matches = [
        m for m in files_by_rel['pkg_a/LICENSE']['license_detections'][0]['matches']
        if m['matcher'] == MATCH_NOTICE
    ]
    assert len(pkg_a_notice_matches) == 1
    assert pkg_a_notice_matches[0]['matched_text'] == 'Package A Notice Text'
    assert pkg_a_notice_matches[0]['from_file'].endswith('pkg_a/NOTICE')

    pkg_b_notice_matches = [
        m for m in files_by_rel['pkg_b/LICENSE']['license_detections'][0]['matches']
        if m['matcher'] == MATCH_NOTICE
    ]
    assert len(pkg_b_notice_matches) == 1
    assert pkg_b_notice_matches[0]['matched_text'] == 'Package B Notice Text'
    assert pkg_b_notice_matches[0]['from_file'].endswith('pkg_b/NOTICE')

    for unnotified in ('pkg_c/LICENSE', 'unpackaged/LICENSE'):
        matches = [
            m for m in files_by_rel[unnotified]['license_detections'][0]['matches']
            if m['matcher'] == MATCH_NOTICE
        ]
        assert matches == []

    packages_by_name = {p['name']: p for p in scan['packages']}
    assert any(
        m['matcher'] == MATCH_NOTICE and m['matched_text'] == 'Package A Notice Text'
        for d in packages_by_name['pkg-a']['license_detections']
        for m in d['matches']
    )
    assert any(
        m['matcher'] == MATCH_NOTICE and m['matched_text'] == 'Package B Notice Text'
        for d in packages_by_name['pkg-b']['license_detections']
        for m in d['matches']
    )
    assert not any(
        m['matcher'] == MATCH_NOTICE
        for d in packages_by_name['pkg-c']['license_detections']
        for m in d['matches']
    )


def test_apache_2_0_with_nested_subpackage_boundary():
    from commoncode.resource import VirtualCodebase
    from licensedcode.detection import find_notice_resource
    from licensedcode.match_notice import MATCH_NOTICE

    test_dir = test_env.get_temp_dir('apache_notice_nested_boundary')
    _write_file(
        test_dir,
        'pom.xml',
        '<?xml version="1.0"?><project><modelVersion>4.0.0</modelVersion>'
        '<groupId>org.example</groupId><artifactId>root-pkg</artifactId><version>1.0.0</version>'
        '<licenses><license><name>Apache License, Version 2.0</name></license></licenses>'
        '</project>\n',
    )
    _write_file(test_dir, 'LICENSE', 'Licensed under the Apache License, Version 2.0.\n')
    _write_file(test_dir, 'src/app.py', '# SPDX-License-Identifier: Apache-2.0\n')
    _write_file(test_dir, 'NOTICE', 'Root Package Notice Text')

    # Nested subpackage without its own NOTICE must NOT inherit root/NOTICE.
    _write_file(test_dir, 'packages/subpkg/package.json', '{"name": "sub-pkg", "version": "1.0.0", "license": "Apache-2.0"}\n')
    _write_file(test_dir, 'packages/subpkg/LICENSE', 'Licensed under the Apache License, Version 2.0.\n')
    _write_file(test_dir, 'packages/subpkg/index.js', '// SPDX-License-Identifier: Apache-2.0\n')

    result_file = test_env.get_temp_file('json')
    run_scan_click(['--license', '--package', '--json', result_file, test_dir])
    scan = _load_scan_json(result_file)

    files_by_rel = {
        f['path'].split('/', 1)[1]: f
        for f in scan['files']
        if '/' in f['path']
    }

    for root_file in ('LICENSE', 'src/app.py'):
        root_notice = [
            m for m in files_by_rel[root_file]['license_detections'][0]['matches']
            if m['matcher'] == MATCH_NOTICE
        ]
        assert len(root_notice) == 1
        assert root_notice[0]['matched_text'] == 'Root Package Notice Text'

    for sub_file in ('packages/subpkg/LICENSE', 'packages/subpkg/index.js'):
        sub_notice = [
            m for m in files_by_rel[sub_file]['license_detections'][0]['matches']
            if m['matcher'] == MATCH_NOTICE
        ]
        assert sub_notice == []

    packages_by_name = {p['name']: p for p in scan['packages']}
    assert any(
        m['matcher'] == MATCH_NOTICE and m['matched_text'] == 'Root Package Notice Text'
        for d in packages_by_name['root-pkg']['license_detections']
        for m in d['matches']
    )
    assert not any(
        m['matcher'] == MATCH_NOTICE
        for d in packages_by_name['sub-pkg']['license_detections']
        for m in d['matches']
    )

    # Even when a nested subpackage resource inherits BOTH parent and child
    # package UIDs in for_packages, the innermost manifest boundary stops upward lookup.
    cb = VirtualCodebase(result_file)
    root_uid = packages_by_name['root-pkg']['package_uid']
    sub_uid = packages_by_name['sub-pkg']['package_uid']
    notice_res = cb.get_resource(path=f'{cb.root.name}/NOTICE')
    notice_res.for_packages = [root_uid]
    notice_res.license_clues = [{'matcher': MATCH_NOTICE, 'matched_text': 'Root Package Notice Text'}]
    cb.save_resource(notice_res)

    sub_lic_res = cb.get_resource(path=f'{cb.root.name}/packages/subpkg/LICENSE')
    sub_lic_res.for_packages = [root_uid, sub_uid]
    cb.save_resource(sub_lic_res)

    root_lic_res = cb.get_resource(path=f'{cb.root.name}/src/app.py')
    root_lic_res.for_packages = [root_uid]
    cb.save_resource(root_lic_res)

    assert find_notice_resource(resource=sub_lic_res, codebase=cb) is None
    assert find_notice_resource(resource=root_lic_res, codebase=cb).path == notice_res.path


def test_apache_2_0_shared_parent_directory_multiple_packages():
    from commoncode.resource import VirtualCodebase
    from licensedcode.detection import add_apache_notice_matches_to_detections
    from licensedcode.match_notice import MATCH_NOTICE

    test_dir = test_env.get_temp_dir('apache_notice_shared_dir')
    _write_file(
        test_dir,
        'pom.xml',
        '<?xml version="1.0"?><project><modelVersion>4.0.0</modelVersion>'
        '<groupId>org.example</groupId><artifactId>maven-shared</artifactId><version>1.0.0</version>'
        '<licenses><license><name>Apache License, Version 2.0</name></license></licenses>'
        '</project>\n',
    )
    _write_file(
        test_dir,
        'pyproject.toml',
        '[project]\nname = "py-shared"\nversion = "1.0.0"\nlicense = {text = "Apache-2.0"}\n',
    )
    _write_file(test_dir, 'NOTICE', 'Shared Dir Notice Text')

    result_file = test_env.get_temp_file('json')
    run_scan_click(['--license', '--package', '--json', result_file, test_dir])
    scan = _load_scan_json(result_file)

    packages_by_name = {p['name']: p for p in scan['packages']}
    maven_matches = [
        m for d in packages_by_name['maven-shared']['license_detections']
        for m in d['matches'] if m['matcher'] == MATCH_NOTICE
    ]
    py_matches = [
        m for d in packages_by_name['py-shared']['license_detections']
        for m in d['matches'] if m['matcher'] == MATCH_NOTICE
    ]
    # Unowned sibling NOTICE in the shared directory attaches cleanly to both
    # co-located Apache-2.0 packages without overwriting either package.
    assert len(maven_matches) == 1
    assert maven_matches[0]['matched_text'] == 'Shared Dir Notice Text'
    assert len(py_matches) == 1
    assert py_matches[0]['matched_text'] == 'Shared Dir Notice Text'

    # When NOTICE is explicitly owned by py-shared only, maven-shared must not pick it up.
    cb = VirtualCodebase(result_file)
    mvn_uid = packages_by_name['maven-shared']['package_uid']
    py_uid = packages_by_name['py-shared']['package_uid']
    notice_res = cb.get_resource(path=f'{cb.root.name}/NOTICE')
    notice_res.for_packages = [py_uid]
    notice_res.license_clues = [{
        'license_expression': None,
        'license_expression_spdx': None,
        'from_file': notice_res.path,
        'start_line': 1,
        'end_line': 1,
        'matcher': MATCH_NOTICE,
        'score': 100.0,
        'matched_length': 4,
        'match_coverage': 100.0,
        'rule_relevance': 100,
        'rule_identifier': 'license-detection-notice-dummy',
        'rule_url': None,
        'matched_text': 'Shared Dir Notice Text',
    }]
    cb.save_resource(notice_res)

    mvn_res = cb.get_resource(path=f'{cb.root.name}/pom.xml')
    mvn_res.for_packages = [mvn_uid]
    mvn_res.license_detections = []
    mvn_res.package_data = [{
        'datasource_id': 'maven_pom',
        'license_detections': [{'identifier': 'apache_2_0-mvn', 'license_expression': 'apache-2.0', 'matches': [], 'detection_log': []}],
    }]
    cb.save_resource(mvn_res)
    add_apache_notice_matches_to_detections(mvn_res, cb)
    assert not mvn_res.package_data[0]['license_detections'][0]['matches']

    py_res = cb.get_resource(path=f'{cb.root.name}/pyproject.toml')
    py_res.for_packages = [py_uid]
    py_res.license_detections = []
    py_res.package_data = [{
        'datasource_id': 'pypi_pyproject_toml',
        'license_detections': [{'identifier': 'apache_2_0-py', 'license_expression': 'apache-2.0', 'matches': [], 'detection_log': []}],
    }]
    cb.save_resource(py_res)
    add_apache_notice_matches_to_detections(py_res, cb)
    assert len(py_res.package_data[0]['license_detections'][0]['matches']) == 1


def test_notice_without_apache_2_0_removes_uncombined_clues():
    from licensedcode.match_notice import MATCH_NOTICE

    test_dir = test_env.get_temp_dir('mit_with_notice')
    _write_file(test_dir, 'LICENSE', 'Permission is hereby granted, free of charge, under the MIT License.\n')
    _write_file(test_dir, 'NOTICE', 'Copyright 2024 Example Corp\nAttribution statement only.\n')

    result_file = test_env.get_temp_file('json')
    run_scan_click(['--license', '--json', result_file, test_dir])
    scan = _load_scan_json(result_file)

    files_by_name = {os.path.basename(f['path']): f for f in scan['files']}
    notice_file = files_by_name['NOTICE']
    assert 'apache-2.0' not in (notice_file['detected_license_expression'] or '')
    assert not any(c['matcher'] == MATCH_NOTICE for c in notice_file['license_clues'])
    assert not any(
        m['matcher'] == MATCH_NOTICE
        for d in notice_file['license_detections']
        for m in d['matches']
    )

    standalone_dir = test_env.get_temp_dir('standalone_notice')
    standalone_notice = _write_file(
        standalone_dir,
        'NOTICE',
        'Standalone Attribution 2024\nThird-party attribution statement only.\n',
    )
    standalone_result = test_env.get_temp_file('json')
    run_scan_click(['--license', '--json', standalone_result, standalone_notice])
    standalone_scan = _load_scan_json(standalone_result)

    f = standalone_scan['files'][0]
    assert f['detected_license_expression'] is None
    assert f['license_detections'] == []
    assert not any(c['matcher'] == MATCH_NOTICE for c in f['license_clues'])


def test_apache_rule_referencing_notice_avoids_duplicate_match():
    from licensedcode.match_notice import MATCH_NOTICE

    test_dir = test_env.get_temp_dir('apache_ref_notice')
    _write_file(
        test_dir,
        'LICENSE',
        'Licensed under the Apache License, Version 2.0.\nPlease see the NOTICE file.\n',
    )
    _write_file(test_dir, 'NOTICE', 'Referenced Notice Text\nCopyright 2024 Example Corp.')

    result_file = test_env.get_temp_file('json')
    run_scan_click(['--license', '--json', result_file, test_dir])
    scan = _load_scan_json(result_file)

    files_by_name = {os.path.basename(f['path']): f for f in scan['files']}
    det = files_by_name['LICENSE']['license_detections'][0]
    notice_file_matches = [
        m for m in det['matches']
        if (m.get('from_file') or '').endswith('/NOTICE')
    ]
    assert len(notice_file_matches) == 1
    assert not any(
        c['matcher'] == MATCH_NOTICE
        for c in files_by_name['NOTICE']['license_clues']
    )


def test_apache_notice_compatibility_with_license_references_todo_strip_root_and_virtual_codebase():
    from commoncode.resource import VirtualCodebase
    from licensedcode.match_notice import MATCH_NOTICE

    test_dir = test_env.get_temp_dir('apache_notice_compat')
    _write_file(test_dir, 'package.json', '{"name": "compat-pkg", "version": "1.0.0", "license": "Apache-2.0"}\n')
    _write_file(test_dir, 'LICENSE', 'Licensed under the Apache License, Version 2.0.\n')
    _write_file(test_dir, 'NOTICE', 'Compat Notice Full Text\nLine 2 attribution')

    result_file = test_env.get_temp_file('json')
    run_scan_click([
        '--license',
        '--license-references',
        '--license-diagnostics',
        '--todo',
        '--package',
        '--strip-root',
        '--json', result_file,
        test_dir,
    ])
    scan = _load_scan_json(result_file)

    assert 'license_references' in scan and len(scan['license_references']) >= 1
    assert 'license_detections' in scan and len(scan['license_detections']) >= 1
    assert 'todo' in scan
    assert any(
        m['matcher'] == MATCH_NOTICE
        and m['matched_text'] == 'Compat Notice Full Text\nLine 2 attribution'
        and m['from_file'].endswith('NOTICE')
        for d in scan['license_detections']
        for m in d['reference_matches']
    )
    assert any(
        m['matcher'] == MATCH_NOTICE and m['from_file'].endswith('NOTICE')
        for d in scan['packages'][0]['license_detections']
        for m in d['matches']
    )

    codebase = VirtualCodebase(result_file)
    license_res = next(r for r in codebase.walk() if r.name == 'LICENSE')
    notice_res = next(r for r in codebase.walk() if r.name == 'NOTICE')
    assert license_res.license_detections[0]['license_expression'] == 'apache-2.0'
    assert any(
        m['matcher'] == MATCH_NOTICE
        for m in license_res.license_detections[0]['matches']
    )
    assert not any(c['matcher'] == MATCH_NOTICE for c in notice_res.license_clues)
