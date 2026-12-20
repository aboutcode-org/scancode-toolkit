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
from unittest.mock import patch

from click._termui_impl import ProgressBar

from commoncode import cliutils
from commoncode.cliutils import DebuggedProgressBar
from commoncode.cliutils import EnhancedProgressBar
from commoncode.cliutils import ProgressLogger
from commoncode.cliutils import progressmanager
from commoncode.testcase import FileDrivenTesting


class TestProgressBar(FileDrivenTesting):
    test_data_dir = os.path.join(os.path.dirname(__file__), "data")

    def test_progressmanager_works(self):
        iterable = range(10)
        with progressmanager(iterable) as it:
            for _ in it:
                pass

    def test_progressmanager_verbose(self):
        iterable = range(10)
        with progressmanager(iterable, verbose=True) as it:
            for _ in it:
                pass

    def test_progress_classes_inherit_directly_from_progressbar(self):
        assert not hasattr(cliutils, "CompatProgressBar")
        assert DebuggedProgressBar.__bases__ == (ProgressBar,)
        assert ProgressLogger.__bases__ == (ProgressBar,)
        assert issubclass(EnhancedProgressBar, DebuggedProgressBar)
        assert not hasattr(DebuggedProgressBar([]), "is_hidden")
        assert not hasattr(ProgressLogger([]), "is_hidden")

    def test_progressmanager_renders_progress_when_visible(self):
        output = io.StringIO()
        with patch("click._termui_impl.isatty", return_value=True):
            with progressmanager(range(3), file=output) as it:
                assert isinstance(it, EnhancedProgressBar)
                assert it.hidden is False
                items = list(it)
        assert items == [0, 1, 2]
        assert output.getvalue()

    def test_progressmanager_hidden_suppresses_output(self):
        output = io.StringIO()
        with patch("click._termui_impl.isatty", return_value=True):
            bar = progressmanager(range(3), file=output)
            bar.hidden = True
            with bar as it:
                items = list(it)
        assert items == [0, 1, 2]
        assert output.getvalue() == ""

    def test_progresslogger_outputs_dots_and_item_show_func(self):
        dots_output = io.StringIO()
        with patch("click._termui_impl.isatty", return_value=True):
            with progressmanager(range(3), file=dots_output, verbose=True) as it:
                assert isinstance(it, ProgressLogger)
                assert it.hidden is False
                items = list(it)
        assert items == [0, 1, 2]
        assert dots_output.getvalue().count(".") >= 3

        item_output = io.StringIO()
        show_item = lambda item: f"item:{item}\n" if item is not None else ""
        with patch("click._termui_impl.isatty", return_value=True):
            with progressmanager(
                range(2),
                file=item_output,
                item_show_func=show_item,
                verbose=True,
            ) as it:
                items = list(it)
        assert items == [0, 1]
        assert "item:0\n" in item_output.getvalue()
        assert "item:1\n" in item_output.getvalue()
