# Test fixture from https://github.com/google/allocation-instrumenter/blob/master/BUILD

load("@bazel_skylib//:bzl_library.bzl", "bzl_library")
load("//tools:maven.bzl", "pom_file")
load(":builddefs.bzl", "java_agent_binary")

exports_files(
    ["builddefs.bzl"],
)

java_agent_binary(
    srcs = [],
    deploy_jar_name = "allocationinstrumenteragent_deploy.jar",
    extra_runtime_deps = [
        "//src/main/java/com/google/monitoring/runtime/instrumentation:guava_import",
    ],
    library_name = "allocationinstrumenter",
    premain_class = "com.google.monitoring.runtime.instrumentation.AllocationInstrumenter",
    deps = [
        "//src/main/java/com/google/monitoring/runtime/instrumentation:allocation_instrumenter",
        "//src/main/java/com/google/monitoring/runtime/instrumentation:sampler",
        "//src/main/java/com/google/monitoring/runtime/instrumentation:staticclasswriter",
    ],
)

pom_file(
    name = "pom",
    targets = [":allocationinstrumenter"],
)

# Since some Java applications use different versions of ASM, we
# use JarJar to rename the ASM classes to something else, to avoid conflicts.
#
# Note that Flogger injection classes must not be renamed, because some injection strategies need
# the classes in the agent library to share information with the runtime library. This is safe
# however because none of the Flogger library itself is in the agent JAR, only the injection
# classes. We specify the entire "flogger" package as "non shaded" to mitigate the risk that the
# agent package (which is the only thing we actually care about) is ever renamed, as this would
# otherwise break log site injection in a very hard to understand way. Sadly there's no ability to
# add comments to the rules.txt files explaining this there.
filegroup(
    name = "jarjar_rules",
    srcs = ["rules.txt"],
)

filegroup(
    name = "bootstrap",
    srcs = ["//src/main/java/com/google/monitoring/runtime/instrumentation:Bootstrap.java.in"],
)

bzl_library(
    name = "builddefs_bzl",
    srcs = ["builddefs.bzl"],
    deps = [
        "@rules_java//java:core_rules",
        "@rules_java//java:java_single_jar",
    ],
)
