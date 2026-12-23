.. _cli-scancode-license-data:

scancode license data CLI
=========================

Scancode includes the license data for all the licenses in detects
as scancode-licensedb with the license texts and other reference data
like license category, authors, and reference links.

``scancode-license-data`` is a CLI command to provide this license data
in a structured format that is API, and this includes:

- all the license details, without license text, in one JSON/YAML file
- all the individual licenses, with license text, in JSON/YAML files
- locally built HTML page with a searchable table of all licenses
- locally built HTML pages for all individual licenses with its text and details

The data and HTML pages are dumped into a folder specified by the required
CLI option ``--path``.

The licensedb is also hosted at https://scancode-licensedb.aboutcode.org/
(generated from https://github.com/aboutcode-org/scancode-licensedb) and is
updated daily from the latest added licenses from the scancode ``develop`` branch
using the ``scancode-license-data`` CLI option.

Usage: ``scancode-license-data [OPTIONS]``

**Quick Reference**
-------------------

--path DIR      Dump the license data in this directory in the LicenseDB format
                and exit. Creates the directory if it does not exist.
                [required]
-h, --help      Show this message and exit.

----

``--path`` Option:
^^^^^^^^^^^^^^^^^^

The ``--path`` option is mandatory and defines the directory where the
license data will be stored.

Here is an example of dumping license data with the ``--path DIR`` option:

.. code-block:: none

    scancode-license-data --path ~/licenses

    Dumping license data to: /home/user/licenses

Each of the licenses contains four files: '.LICENSE', '.html', '.json', and '.yml'.

The dumped licenses directory looks like this:

.. code-block:: none

    licenses/
    ├── 389-exception.LICENSE
    ├── 389-exception.html
    ├── 389-exception.json
    ├── 389-exception.yml
    ├── 3com-microcode.LICENSE
    ├── 3com-microcode.html
    ├── 3com-microcode.json
    ├── 3com-microcode.yml
    .
    .
    .

In addition, an "index.html" is provided (for example, ``see ~/licenses/index.html``)
to open and browse the static LicenseDB website locally in your browser, just like
the public ScanCode LicenseDB webpage at https://scancode-licensedb.aboutcode.org/
