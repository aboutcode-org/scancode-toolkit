.. _license-exception-resolution:

Resolving license exceptions
============================

A license exception (a license with ``is_exception: yes``) applies to a base license and
is expressed as ``<base_license> WITH <exception>``. When ScanCode detects an exception
license without ``WITH`` (either as a standalone exception with no base license, or joined
with ``AND``) and the exception defines an ordered ``exception_to`` list (where
``exception_to[0]`` is the default base license), ScanCode pairs it with a compatible base
license:

- If the exception is already paired with ``WITH``, it is kept as-is.
- If a single compatible base license from ``exception_to`` is detected in the same
  detection group, ScanCode pairs that base license with the exception into
  ``<base_license> WITH <exception>``.
- If multiple compatible base licenses are detected in the same detection group:

  - If ``exception_to[0]`` is among them, ScanCode pairs ``exception_to[0]`` with the
    exception (leaving the other base licenses unchanged).
  - If ``exception_to[0]`` is not among them, ScanCode does not guess between them and
    replaces the exception with ``<exception_to[0]> WITH <exception>`` (leaving the
    detected base licenses unchanged).

- If no compatible base license is in the same detection group (for example, a standalone
  exception license with no base license, or an exception next to an unrelated license),
  ScanCode checks other detections in the same file:

  - If one compatible base license is found, ScanCode pairs it with the exception as
    ``<base_license> WITH <exception>``.
  - If multiple compatible base licenses are found and ``exception_to[0]`` is among them,
    ScanCode pairs ``exception_to[0]`` with the exception.
  - If no compatible base license is found, or multiple are found without
    ``exception_to[0]``, ScanCode falls back to the default
    ``<exception_to[0]> WITH <exception>``.

.. note::

    **SPDX 2.x limitation for non-official SPDX exceptions:** For license exceptions that
    are not on the official SPDX Exception List (and therefore use a
    ``LicenseRef-scancode-<key>`` SPDX key), ScanCode still outputs the
    ``<base_license> WITH <exception>`` syntax in ``detected_license_expression_spdx`` and
    SPDX outputs (for example,
    ``AGPL-3.0-only WITH LicenseRef-scancode-agpl-generic-additional-terms``). Strictly
    speaking, the SPDX 2.x license expression specification only allows official SPDX
    Exception IDs on the right-hand side of ``WITH`` and proposes using a single
    ``LicenseRef-`` identifier that encompasses both the base license terms and the
    exception clause. ScanCode retains ``WITH`` to preserve the distinction between the
    base license and the exception. As a result, SPDX 2.x validators (such
    as ``pyspdxtools``) may report validation errors for ``WITH LicenseRef-scancode-...``
    expressions (especially when a detection UUID suffix is appended in SPDX outputs).
