Test fixtures for the Bazel module (Bzlmod) MODULE.bazel and MODULE.bazel.lock
datafile handlers. See https://bazel.build/external/module and
https://bazel.build/external/lockfile

- basic/MODULE.bazel: based on
  https://github.com/bazelbuild/bazel-skylib/blob/main/MODULE.bazel
  with extra override and include directives.

- lock-modern/MODULE.bazel.lock: trimmed subset of the "registryFileHashes" of
  https://github.com/google/allocation-instrumenter/blob/master/MODULE.bazel.lock
  (lockFileVersion 28) with added entries for an "internal_lib" module from a
  custom https://registry.example.com/bazel registry.

- lock-legacy/MODULE.bazel.lock: trimmed subset of the "moduleDepGraph" of
  https://github.com/bazelbuild/bazel/blob/7.1.1/MODULE.bazel.lock
  (lockFileVersion 6)

- lock-legacy-v1/MODULE.bazel.lock: trimmed subset of the "moduleDepGraph" of
  https://github.com/caseyduquettesc/rules_python_pytest/blob/331e0e511130cf4859b7589a479db6c553974abf/MODULE.bazel.lock
  (lockFileVersion 1, with "--"-prefixed string attributes)

- end2end/: a minimal module with MODULE.bazel, MODULE.bazel.lock, BUILD and a
  nested subdir/BUILD. Lockfile hashes are from the allocation-instrumenter
  lockfile.

- allocation-instrumenter/: MODULE.bazel and BUILD from
  https://github.com/google/allocation-instrumenter and a trimmed subset of its
  MODULE.bazel.lock
