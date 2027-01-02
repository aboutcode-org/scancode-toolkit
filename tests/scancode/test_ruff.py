#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT_DIR = Path(__file__).resolve().parents[2]
PYPROJECT_TOML = ROOT_DIR / 'pyproject.toml'

# High-signal correctness rules that currently pass with 0 violations on src/ and tests/.
# Existing docstring issues (D rules, 184 hits), duplicate dict keys (F601, tracked in #5405),
# and etc/ (1 pre-existing F821 in etc/scripts/licenses/synclic.py:1152) are intentionally
# excluded here so CI starts green and catches new regressions immediately.
RUFF_SELECT = 'E9,F63,F7,F82,F632,F634,B015,B016,B025,B031,B035,PLE1206'
RUFF_EXCLUDE = 'src/licensedcode/_vendor,**/data/**,**/tests/*/data/**'


def find_ruff_executable():
    """Return the path to the ruff executable, or None if unavailable."""
    found = shutil.which('ruff')
    if found:
        return found

    exe_name = 'ruff.exe' if os.name == 'nt' else 'ruff'
    sibling = Path(sys.executable).parent / exe_name
    if sibling.is_file():
        return str(sibling)

    return None


def run_ruff_check(ruff_exe, target_paths):
    """Run ``ruff check`` against ``target_paths`` using the repo config."""
    cmd = [
        ruff_exe,
        'check',
        '--config',
        str(PYPROJECT_TOML),
        '--select',
        RUFF_SELECT,
        '--exclude',
        RUFF_EXCLUDE,
        *[str(p) for p in target_paths],
    ]
    return subprocess.run(cmd, cwd=ROOT_DIR, capture_output=True, text=True)


class TestRuff(unittest.TestCase):
    """Run Ruff correctness checks across ScanCode source and tests."""

    def _require_ruff(self):
        ruff_exe = find_ruff_executable()
        if not ruff_exe:
            if os.environ.get('SCANCODE_REQUIRE_RUFF') == '1':
                self.fail('ruff executable not found while SCANCODE_REQUIRE_RUFF=1')
            self.skipTest('ruff is not installed')
        return ruff_exe

    def test_ruff_check_passes(self):
        ruff_exe = self._require_ruff()
        result = run_ruff_check(ruff_exe, [ROOT_DIR / 'src', ROOT_DIR / 'tests'])
        output = '\n'.join(part for part in (result.stdout, result.stderr) if part).strip()
        self.assertEqual(result.returncode, 0, msg=f'ruff check failed:\n{output}')

    def test_ruff_check_reports_undefined_name(self):
        ruff_exe = self._require_ruff()
        with tempfile.TemporaryDirectory() as tmpdir:
            bad_file = Path(tmpdir) / 'bad_sample.py'
            bad_file.write_text('value = undefined_name\n', encoding='utf-8')
            result = run_ruff_check(ruff_exe, [bad_file])
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('F821', result.stdout)
