#!/usr/bin/env python
#
# Copyright (c) nexB Inc. and others. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
#
"""
Run Bandit with a fix for its SARIF formatter. Takes the same arguments as the
"bandit" command.

When an issue is on a line inside a larger expression (such as a string in a
long set), Bandit 1.9.4 takes the code snippet from the line of the issue, but
looks it up using the first line of the expression. This reports the wrong line
or fails with:

    Unable to output report using 'sarif' formatter: list index out of range

See https://github.com/PyCQA/bandit/issues/1311
Once this is fixed in a Bandit release, delete this script and call "bandit".
"""

import linecache

from bandit.cli.main import main
from bandit.formatters import sarif

bandit_create_result = sarif.create_result


def create_result(issue, rules, rule_indices):
    """
    Return a SARIF result for a Bandit ``issue``, located at the line of the issue.
    """
    if issue.linerange and issue.linerange[0] != issue.lineno:
        # The columns may be those of the larger expression: use the whole line.
        line = linecache.getline(issue.fname, issue.lineno).rstrip()
        issue.linerange = [issue.lineno]
        issue.col_offset = 0
        issue.end_col_offset = len(line)
    return bandit_create_result(issue, rules, rule_indices)


sarif.create_result = create_result


if __name__ == "__main__":
    main()
