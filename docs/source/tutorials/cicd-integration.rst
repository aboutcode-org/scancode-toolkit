.. _cicd-integration:

**Integrating ScanCode in CI/CD**
==================================

This tutorial shows how to run ScanCode Toolkit in a CI/CD pipeline (using GitHub Actions),
apply a license policy with ``--license-policy``, extract files that violate the policy
into a separate JSON file, and fail the build when violations are found.

See also :ref:`license-policy-plugin` for full details on defining license policies.


1. Define a License Policy File
-------------------------------

Create a ``policy.yml`` file in your repository root listing approved and restricted licenses:

.. code-block:: yaml

    license_policies:
    -   license_key: gpl-3.0
        label: Restricted License
        color_code: '#FFcc33'
        icon: icon-warning-sign
    -   license_key: apache-2.0
        label: Approved License
        color_code: '#008000'
        icon: icon-ok-circle


2. Add a Script to Check Policy Violations
------------------------------------------

Create a ``check_policy.py`` script to parse the JSON output from ScanCode, extract any
files whose ``license_policy`` label is not ``Approved License``, save them to
``violations.json`` (which can then be forwarded to a central logging tool), and exit
with status code ``1`` to fail the build:

.. code-block:: python

    import json
    import sys


    def check_license_policy(scan_json_path: str) -> None:
        with open(scan_json_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        violations = []
        for file_entry in data.get("files", []):
            if file_entry.get("type") != "file":
                continue
            for policy in file_entry.get("license_policy", []):
                if policy.get("label") != "Approved License":
                    violations.append({
                        "path": file_entry["path"],
                        "license_key": policy["license_key"],
                        "label": policy["label"],
                    })

        if violations:
            print("License policy violations found:")
            for v in violations:
                print(f" - {v['path']} ({v['license_key']}: {v['label']})")
            with open("violations.json", "w", encoding="utf-8") as out:
                json.dump(violations, out, indent=2)
            sys.exit(1)

        print("All files comply with the license policy.")


    if __name__ == "__main__":
        check_license_policy("scancode-output.json")


3. Configure the CI/CD Workflow (GitHub Actions)
------------------------------------------------

Create ``.github/workflows/scancode.yml`` to run ScanCode on every push and pull request:

.. code-block:: yaml

    name: ScanCode License Policy Check

    on: [push, pull_request]

    jobs:
      license-scan:
        runs-on: ubuntu-latest
        steps:
          - uses: actions/checkout@v4

          - name: Set up Python
            uses: actions/setup-python@v5
            with:
              python-version: "3.11"

          - name: Install ScanCode Toolkit
            run: pip install scancode-toolkit

          - name: Run ScanCode with license policy
            run: scancode -clipeu --license-policy policy.yml --json-pp scancode-output.json .

          - name: Check for policy violations
            run: python check_policy.py
