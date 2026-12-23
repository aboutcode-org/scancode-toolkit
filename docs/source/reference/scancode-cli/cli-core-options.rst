.. _cli-core-options:

`Core` options
==============

Quick reference
---------------

.. include::  /rst-snippets/cli-core-options.rst
   :start-line: 3

----

.. _cli-ignore-option:

``--ignore <pattern>``
----------------------

    In a scan, all files inside the directory specified as an input argument is scanned. But if
    there are some files which you don't want to scan, the ``--ignore`` option can be used to do
    the same.

    **Example**

    .. code-block:: shell

        scancode --ignore "*.java" samples samples.json

    Here, ScanCode ignores files ending with `.java`, and continues with other files as usual.

    More information on :ref:`glob-pattern-matching`.

----

.. _cli-processes-option:

``-n, --processes INT``
-----------------------

    This option sets the number of parallel processes used to scan files. ScanCode is mostly
    CPU-bound and benefits from using multiple CPU cores, though setting ``--processes`` higher
    than the number of available CPU cores typically provides no additional speedup.

    Important values for ``-n, --processes``:

    - **(number of CPUs) - 1** - Default (or ``1`` on a single-CPU machine)
    - **0** - Disable multiprocessing (useful for debugging)
    - **-1** - Disable both multiprocessing and multithreading (useful for debugging)

    .. note::

        For local machines running additional applications like browsers, IDEs,
        or chat tools, it's recommended to allocate (number of CPUs) minus 2,
        or fewer, based on current CPU usage for optimal stability.

    **Example**

    .. code-block:: shell

        scancode -clpieu -n 4 --json-pp sample.json samples

----

.. _cli-config-option:

``--config-file <path>``
------------------------

    Location of the configuration file containing path patterns to ignore.

    **Example**

    .. code-block:: shell

        scancode --config-file scancode-config.yaml samples samples.json

    .. code-block:: yaml

        ignored_patterns:
        - '*.java'
        - '*/licenses/*'

    ScanCode will then ignore files ending with `.java` and the `licenses` directory,
    and continue with other files as usual.

----

.. _cli-quiet-verbose-options:

Comparing progress message options
----------------------------------

    **Default progress message**

    By default a rolling progress bar and scanned file count is shown.

    .. code-block:: none

        Scanning files for: infos, licenses, copyrights, packages, emails, urls with 1 process(es)...
        Building license detection index...Done.
        Scanning files...
        [####################] 43
        Scanning done.
        Scan statistics: 43 files scanned in 33s.
        Scan options:    infos, licenses, copyrights, packages, emails, urls with 1 process(es).
        Scanning speed:  1.4 files per sec.
        Scanning time:   30s.
        Indexing time:   2s.
        Saving results.

    **Progress message with --verbose**

    When ``--verbose`` is enabled, progress messages for individual files are shown.

    .. code-block:: none

        Scanning files for: infos, licenses, copyrights, packages, emails, urls with 1 process(es)...
        Building license detection index...Done.
        Scanning files...
        Scanned: screenshot.png
        Scanned: README
        ...
        Scanned: zlib/dotzlib/ChecksumImpl.cs
        Scanned: zlib/dotzlib/readme.txt
        Scanned: zlib/gcc_gvmat64/gvmat64.S
        Scanned: zlib/ada/zlib.ads
        Scanned: zlib/infback9/infback9.c
        Scanned: zlib/infback9/infback9.h
        Scanned: arch/zlib.tar.gz
        Scanning done.
        Scan statistics: 43 files scanned in 29s.
        Scan options:    infos, licenses, copyrights, packages, emails, urls with 1 process(es).
        Scanning speed:  1.58 files per sec.
        Scanning time:   27s.
        Indexing time:   2s.
        Saving results.

    **With the ``--quiet`` option enabled**, nothing is printed on the command line.

----

.. _cli-timeout-option:

``--timeout``
-------------

    This option sets scan timeout for **each file** (and not the entire scan). If some file scan
    exceeds the specified timeout, that file isn't scanned anymore and the next file scanning
    starts. This helps avoiding very large/long files, and saves time.

    Also the number (timeout in seconds) to be followed by this option can be a
    floating point number, i.e. 1.5467.

----

.. _cli-from-json-option:

``--from-json``
---------------

    If you want to input scan results from a ``.json`` file and run a scan with some other
    options/output formats, without accessing or re-scanning the original source files, you can
    do so using the ``--from-json`` option.

    **Example**

    .. code-block:: shell

        scancode --from-json sample.json --json-pp sample_2.json --classify

    This inputs the scan results from ``sample.json``, runs the post-scan plugin ``--classify`` and
    outputs the results for this scan to ``sample_2.json``.

    You can also convert the input ``.json`` file to another output format
    without using any scan option.

    For instance:

    .. code-block:: shell

        scancode --from-json sample.json --yaml sample.yml

    The above command takes ``sample.json`` as input and generates a file in ``.yml`` format.

    .. note::

        File scan options (such as ``--license`` or ``--info``) cannot be used with ``--from-json``
        because they require access to source files. Output format, output filter, pre-scan
        (``--facet``), and post-scan options that operate on the loaded scan data (such as
        ``--classify``, ``--summary``, or ``--todo``) can be used, provided any required options or
        scan data they depend on are available.

----

.. _cli-max-in-memory-option:

``--max-in-memory INT``
-----------------------

    During a scan, as individual files are scanned, the scan details for those files are kept on
    memory till the scan is completed. Then after the scan is completed, they are written in the
    specified output format.

    Now, if the scan involves a very large number of files, they might not fit in the memory during
    the scan. For this reason, disk-caching can be used for some/all of the files.

    Some important INTEGER values of the ``--max-in-memory INTEGER`` option:

    - **0**     - Unlimited ,emory, store all the file/directory scan results on memory
    - **-1**    - Use only disk-caching, store all the file/directory scan results on disk
    - **10000** - Default, store 10,000 file/directory scan results on memory and the rest on disk

    **Example**

    .. code-block:: shell

        scancode -clieu --json-pp sample.json samples --max-in-memory -1

----

.. _cli-max-depth-option:

``--max_depth INT``
-------------------

    Normally, the scan takes place upto the maximum level of nesting of directories possible. But
    using the ``--max-depth`` option, you can specify the maximum level of directories to scan,
    including and below the root location. This can reduce the time taken for the scan when deeper
    directories are not relevant.

    Note that the ``--max-depth`` option will be ignored if you are scanning from a JSON file using
    the ``--from-json`` option. In that case, the original depth is used.

    **Example**

    .. code-block:: shell

        scancode -clieu --json-pp results.json samples --max-depth 3

    This would scan the file ``samples/levelone/leveltwo/file`` but ignore
    ``samples/levelone/leveltwo/levelthree/file``

----

.. _cli-use-cached-results-option:

``--use-cached-results``
------------------------

    When enabled, during scan time for a given Resource, we iterate through the
    active scanners and see if we have cached results for those already. If we
    do, we update our results with the cached data. If not, we add those
    scanners to a list of scanners to be run. After scanning, the cache is
    updated.

    **Example**

    .. code-block:: shell

        scancode -clipeu --use-cached-results samples samples.json

    On the first run, the cache will be created for the scanned Resources in
    `samples`. Subsequent runs on `samples` will return cached results.

    When run as a stand-alone release, the results cache is tied to specific
    ScanCode toolkit versions. When run in development mode, the cache is stored
    in the `scancode-toolkit/.cache` directory.

----

.. _glob-pattern-matching:

Glob Pattern Matching
---------------------

    All the pre-scan options use pattern matching, so the basics of Glob Pattern Matching is
    discussed briefly below.

    Glob pattern matching is useful for matching a group of files, by using patterns in their
    names. Then using these patterns, files are grouped and treated differently as required.

    Here are some rules from the `Linux Manual <http://man7.org/linux/man-pages/man7/glob.7.html>`_
    on glob patterns. Refer the same for more detailed information.

    A string is a wildcard pattern if it contains one of the characters '?', '*' or '['.  Globbing
    is the operation that expands a wildcard pattern into the list of pathnames matching the
    pattern. Matching is defined by:

    - A '?' (not between brackets) matches any single character.

    - A '*' (not between brackets) matches any string, including the empty string.

    - An expression "[...]" where the first character after the leading '[' is not an '!' matches a
      single character, namely any of the characters enclosed by the brackets.

    - There is one special convention: two characters separated by '-' denote a range.

    - An expression "[!...]" matches a single character, namely any character that is not matched
      by the expression obtained by removing the first '!' from it.

    - A '/' in a pathname cannot be matched by a '?' or '*' wildcard, or by a range like "[.-0]".

    Note that wildcard patterns are not regular expressions, although they are a bit similar.

    For more information on glob pattern matching refer these resources:

        - `Linux Manual <http://man7.org/linux/man-pages/man7/glob.7.html>`_
        - `Wildcard Match Documentation <https://facelessuser.github.io/wcmatch/glob/>`_.

    You can also import these Python Libraries to practice UNIX style pattern matching:

    - `fnmatch <https://docs.python.org/2/library/fnmatch.html>`_ for File Name matching
    - `glob <https://docs.python.org/2/library/glob.html#module-glob>`_ for File Path matching

