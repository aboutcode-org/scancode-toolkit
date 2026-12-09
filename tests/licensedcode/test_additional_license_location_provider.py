#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import importlib
import sys
import textwrap

import pytest

from licensedcode import additional_license_location_provider as provider

GROUP = provider.entrypoint


@pytest.fixture
def install_plugin(tmp_path, monkeypatch):
    """
    Return a function that creates a fake installed distribution on sys.path.
    It takes a distribution name, the source of a plugin module and a list of
    "name = {module}:Class" entry point lines for the location provider group.
    """
    monkeypatch.syspath_prepend(str(tmp_path))
    created = []

    def install(dist_name, module_source, lines):
        module_name = dist_name + "_mod"
        (tmp_path / (module_name + ".py")).write_text(textwrap.dedent(module_source))
        dist_info = tmp_path / (dist_name + "-1.0.dist-info")
        dist_info.mkdir()
        (dist_info / "METADATA").write_text(
            f"Metadata-Version: 2.1\nName: {dist_name}\nVersion: 1.0\n"
        )
        entries = "\n".join(lines).format(module=module_name)
        (dist_info / "entry_points.txt").write_text(f"[{GROUP}]\n{entries}\n")
        created.append(module_name)

    yield install
    for module_name in created:
        sys.modules.pop(module_name, None)
    importlib.invalidate_caches()


def new_manager():
    return provider.AdditionalLicensePluginManager(
        project_name=provider.project_name,
        entrypoint=GROUP,
        plugin_base_class=provider.AdditionalLicenseLocationProviderPlugin,
    )


def test_setup_returns_no_plugins_when_none_are_installed():
    assert list(new_manager().setup()) == []


def test_setup_loads_plugins_and_sets_their_name(install_plugin):
    install_plugin(
        "licenses_plugin",
        """
        from licensedcode.additional_license_location_provider import (
            AdditionalLicenseLocationProviderPlugin,
        )

        class Extra(AdditionalLicenseLocationProviderPlugin):
            def get_locations(self):
                return {"extra": "/tmp"}
        """,
        ["extra_licenses = {module}:Extra"],
    )
    manager = new_manager()
    classes = list(manager.setup())
    assert [c.name for c in classes] == ["extra_licenses"]
    assert list(manager.plugin_classes) == ["extra_licenses"]
    assert manager.initialized


def test_setup_keeps_the_first_plugin_registered_for_a_name(install_plugin):
    source = """
        from licensedcode.additional_license_location_provider import (
            AdditionalLicenseLocationProviderPlugin,
        )

        class Extra(AdditionalLicenseLocationProviderPlugin):
            pass
        """
    install_plugin("licenses_plugin_a", source, ["same = {module}:Extra"])
    install_plugin("licenses_plugin_b", source, ["same = {module}:Extra"])
    assert [c.name for c in new_manager().setup()] == ["same"]


def test_setup_rejects_a_plugin_that_does_not_extend_the_base_class(install_plugin):
    install_plugin(
        "licenses_plugin_bad", "class NotAPlugin:\n    pass\n", ["bad = {module}:NotAPlugin"]
    )
    with pytest.raises(Exception, match="must extend"):
        new_manager().setup()


def test_get_location_returns_locations_from_an_installed_plugin(
    install_plugin, tmp_path, monkeypatch
):
    install_plugin(
        "licenses_plugin_loc",
        f"""
        from licensedcode.additional_license_location_provider import (
            AdditionalLicenseLocationProviderPlugin,
        )

        class Extra(AdditionalLicenseLocationProviderPlugin):
            def get_locations(self):
                return {{"extra_licenses": {str(tmp_path)!r}}}
        """,
        ["extra = {module}:Extra"],
    )
    monkeypatch.setattr(provider.additional_license_location_provider_plugins, "initialized", False)
    assert provider.get_location("extra_licenses", _cached_locations={}) == str(tmp_path)
    assert provider.get_location("missing_key", _cached_locations={"a": "b"}) is None
