# Test fixture for the assembly of a Bazel module with its MODULE.bazel,
# MODULE.bazel.lock and BUILD files. The "hello_module" target has the same
# name as the module and is merged with the module package. The "hello_tool"
# target is reported as its own package.
# See https://bazel.build/concepts/build-files

load("@rules_cc//cc:defs.bzl", "cc_binary", "cc_library")

cc_library(
    name = "hello_module",
    srcs = ["src/hello.cc"],
    licenses = ["LICENSE"],
)

cc_binary(
    name = "hello_tool",
    srcs = ["src/main.cc"],
    deps = [":hello_module"],
)
