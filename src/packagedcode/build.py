#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import ast
import base64
import binascii
import json
import logging
import os
import re
from collections import defaultdict

from commoncode import fileutils
from packageurl import PackageURL

from licensedcode.cache import build_spdx_license_expression
from licensedcode.cache import get_cache
from licensedcode.tokenize import query_tokenizer
from licensedcode.detection import detect_licenses
from licensedcode.detection import get_unknown_license_detection
from packagedcode import models
from packagedcode.licensing import get_mapping_and_expression_from_detections

"""
Detect as Packages common build tools and environment such as Make, Autotools,
Buck, Bazel, Pants, etc.
"""

TRACE = os.environ.get('SCANCODE_DEBUG_PACKAGE', False)


def logger_debug(*args):
    pass


logger = logging.getLogger(__name__)

if TRACE:
    import sys
    logging.basicConfig(stream=sys.stdout)
    logger.setLevel(logging.DEBUG)

    def logger_debug(*args):
        return logger.debug(
            ' '.join(isinstance(a, str) and a or repr(a) for a in args)
        )


class AutotoolsConfigureHandler(models.NonAssemblableDatafileHandler):
    datasource_id = 'autotools_configure'
    path_patterns = ('*/configure', '*/configure.ac',)
    default_package_type = 'autotools'
    description = 'Autotools configure script'
    documentation_url = 'https://www.gnu.org/software/automake/'

    @classmethod
    def parse(cls, location, package_only=False):
        # we use the parent directory as a package name
        name = fileutils.file_name(fileutils.parent_directory(location))
        # we could use checksums as version in the future
        version = None

        # there is an optional array of license file names in targets that we could use
        # declared_license = None

        # there are dependencies we could use
        # dependencies = []

        package_data = dict(
            datasource_id=cls.datasource_id,
            type=cls.default_package_type,
            name=name,
            version=version,
        )
        yield models.PackageData.from_data(package_data, package_only)



def check_rule_name_ending(rule_name, starlark_rule_types=('binary', 'library')):
    """
    Return True if `rule_name` ends with a rule type from `starlark_rule_types`
    Return False otherwise
    """
    for rule_type in starlark_rule_types:
        if rule_name.endswith(rule_type):
            return True
    return False


class BaseStarlarkManifestHandler(models.DatafileHandler):
    """
    Common base class for Bazel and Buck that both use the Starlark syntax.
    """

    @classmethod
    def assemble(cls, package_data, resource, codebase, package_adder):
        """
        Given a ``package_data`` PackageData found in the ``resource`` datafile
        of the ``codebase``, assemble and yield a Package with its files and
        dependencies from one or more datafiles.
        """
        yield from cls.assemble_package(
            package_data=package_data,
            resource=resource,
            codebase=codebase,
            package_adder=package_adder,
        )

        # we yield this as we do not want this further processed
        yield resource

    @classmethod
    def assemble_package(cls, package_data, resource, codebase, package_adder):
        """
        Yield a Package built from the ``package_data`` PackageData found in the
        ``resource`` datafile of the ``codebase`` if there is enough data to
        create a Package. Resolve its declared licenses and assign it to its
        files.
        """
        # do we have enough to create a package?
        if not package_data.purl:
            return

        package = models.Package.from_package_data(
            package_data=package_data,
            datafile_path=resource.path,
            package_only=True,
        )

        if TRACE:
            logger_debug(f"BaseStarlarkManifestHandler.assemble: package_data: {package_data.to_dict()}")

        package.license_detections, package.declared_license_expression = \
            get_license_detections_and_expression(
                package=package_data,
                resource=resource,
                codebase=codebase,
            )
        if package.declared_license_expression:
            package.declared_license_expression_spdx = str(build_spdx_license_expression(
                license_expression=package.declared_license_expression,
                licensing=get_cache().licensing,
            ))

        cls.assign_package_to_resources(
            package=package,
            resource=resource,
            codebase=codebase,
            package_adder=package_adder
        )

        yield package

    @classmethod
    def parse(cls, location, package_only=False):
        # Thanks to Starlark being a Python dialect, we can use `ast` to parse it
        with open(location, 'rb') as f:
            tree = ast.parse(f.read())

        build_rules = defaultdict(list)
        for statement in tree.body:
            # We only care about function calls or assignments to functions whose
            # names ends with one of the strings in `rule_types`
            if (
                isinstance(statement, ast.Expr)
                or isinstance(statement, ast.Call)
                or isinstance(statement, ast.Assign)
                and isinstance(statement.value, ast.Call)
                and isinstance(statement.value.func, ast.Name)
            ):
                rule_name = statement.value.func.id
                # Ensure that we are only creating packages from the proper
                # build rules
                if not check_rule_name_ending(rule_name):
                    continue
                # Process the rule arguments
                args = {}
                for kw in statement.value.keywords:
                    arg_name = kw.arg
                    if isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                        args[arg_name] = kw.value.value

                    if isinstance(kw.value, ast.List):
                        # We collect the elements of a list if the element is
                        # not a function call
                        args[arg_name] = [
                            elt.value for elt in kw.value.elts
                            if not isinstance(elt, ast.Call)
                        ]
                if args:
                    build_rules[rule_name].append(args)

        if build_rules:
            for rule_name, rule_instances_args in build_rules.items():
                for args in rule_instances_args:
                    name = args.get('name')

                    # FIXME: we could still return partial package data
                    if not name:
                        continue

                    license_files = args.get('licenses')

                    if TRACE:
                        logger_debug(f"build: parse: license_files: {license_files}")

                    package_data = dict(
                        datasource_id=cls.datasource_id,
                        type=cls.default_package_type,
                        name=name,
                        extracted_license_statement=license_files,
                    )
                    # `package_only` is True as we do the license detection
                    # on assembly
                    yield models.PackageData.from_data(
                        package_data=package_data,
                        package_only=True,
                    )

        else:
            # If we don't find anything in the pkgdata file, we yield a Package
            # with the parent directory as the name
            package_data = dict(
                datasource_id=cls.datasource_id,
                type=cls.default_package_type,
                name=fileutils.file_name(fileutils.parent_directory(location))
            )
            yield models.PackageData.from_data(package_data, package_only)

    @classmethod
    def assign_package_to_resources(cls, package, resource, codebase, package_adder, skip_name=None):
        package_uid = package.package_uid
        if not package_uid:
            return
        parent = resource.parent(codebase)
        for res in walk_build(resource=parent, codebase=codebase, skip_name=skip_name):
            package_adder(package_uid, res, codebase)


def walk_build(resource, codebase, skip_name):
    """
    Walk the ``codebase`` starting at ``resource`` and stop when ``skip_name``
    is found in a subdirectory. The idea is to avoid walking recursively sub-
    directories that contain a build script such as a Bazel or BUCK file as they
    define their own file tree.
    """
    for child in resource.children(codebase):
        yield child
        if not child.is_dir:
            continue
        if not any(r.name == skip_name for r in child.children(codebase)):
            for subchild in walk_build(child, codebase, skip_name=skip_name):
                yield subchild


def get_license_detections_and_expression(package, resource, codebase):
    """
    Return a normalized license expression string detected from a list of
    declared license items.
    """
    license_detections = []

    declared_licenses = package.extracted_license_statement
    if not declared_licenses:
        return license_detections, None

    if not isinstance(declared_licenses, str):
        declared_licenses = repr(declared_licenses)

    declared_licenses = list(query_tokenizer(declared_licenses))
    declared_licenses = set(declared_licenses)

    if TRACE:
        logger_debug(
            f"build: get_license_detections_and_expression:"
            f"declared_licenses: {declared_licenses}"
        )
        logger_debug(
            f"build: get_license_detections_and_expression:"
            f"type(declared_licenses): {type(declared_licenses)}"
        )

    parent = resource.parent(codebase)
    # FIXME: we should be able to get the path relatively to the ABOUT file resource
    for child in parent.children(codebase):
        if child.name.lower() in declared_licenses:
            detections = detect_licenses(location=child.location)
            if TRACE:
                logger_debug(
                    f"build: get_license_detections_and_expression:"
                    f"detections: {detections}"
                )

            if not detections:
                license_detections.append(
                    get_unknown_license_detection(declared_licenses)
                )
            else:
                license_detections.extend(detections)

    return get_mapping_and_expression_from_detections(
        license_detections=license_detections
    )


class BazelBuildHandler(BaseStarlarkManifestHandler):
    datasource_id = 'bazel_build'
    path_patterns = ('*/BUILD',)
    default_package_type = 'bazel'
    description = 'Bazel BUILD'
    documentation_url = 'https://bazel.build/'

    @classmethod
    def assemble(cls, package_data, resource, codebase, package_adder):
        """
        Assemble a BUILD file as usual, unless it lives next to a Bazel module
        datafile (``MODULE.bazel`` or ``MODULE.bazel.lock``): in that case the
        whole directory is assembled at once by the Bazel module handlers so
        that the result does not depend on the order in which these datafiles
        are visited.
        """
        if not codebase.has_single_resource and resource.has_parent():
            directory = resource.parent(codebase)
            if get_bazel_module_datafiles(directory, codebase):
                # Nothing to do here: the BUILD file is assembled, together
                # with its sibling module datafiles, by the Bazel module
                # handlers and is reported as processed by them.
                return

        yield from super().assemble(
            package_data=package_data,
            resource=resource,
            codebase=codebase,
            package_adder=package_adder,
        )

    @classmethod
    def assign_package_to_resources(cls, package, resource, codebase, package_adder, skip_name='BUILD'):
        return super().assign_package_to_resources(
            package=package,
            resource=resource,
            codebase=codebase,
            package_adder=package_adder,
            skip_name=skip_name,
        )


# Bazel modules (aka. Bzlmod)
#
# A Bazel module is declared in a ``MODULE.bazel`` file at the root of a Bazel
# workspace and its resolved dependency graph is locked in a sibling
# ``MODULE.bazel.lock`` file.
#
# See https://bazel.build/external/module and https://bazel.build/external/lockfile
# These are reported using the ``bazel`` Package URL type, see
# https://github.com/package-url/purl-spec/pull/317

# The default registry used by Bazel to resolve modules
BAZEL_CENTRAL_REGISTRY_URL = 'https://bcr.bazel.build'

# The web UI of the Bazel Central Registry
BAZEL_CENTRAL_REGISTRY_UI_URL = 'https://registry.bazel.build/modules'

# The MODULE.bazel directives that override how a module is resolved
BAZEL_MODULE_OVERRIDE_DIRECTIVES = (
    'single_version_override',
    'multiple_version_override',
    'git_override',
    'archive_override',
    'local_path_override',
)

# The MODULE.bazel directives with a ``registry`` argument for the overridden module
BAZEL_MODULE_REGISTRY_OVERRIDE_DIRECTIVES = (
    'single_version_override',
    'multiple_version_override',
)

# Modules that are built in Bazel itself and listed in the legacy lockfile
# module graph of every module
BAZEL_BUILTIN_MODULES = (
    'bazel_tools',
    'local_config_platform',
)

BAZEL_MODULE_FILENAME = 'MODULE.bazel'
BAZEL_MODULE_LOCK_FILENAME = 'MODULE.bazel.lock'
BAZEL_BUILD_FILENAME = 'BUILD'

# A registry file URL in a MODULE.bazel.lock "registryFileHashes" mapping such
# as https://bcr.bazel.build/modules/rules_cc/0.0.9/source.json
# The registry URL can contain a path, therefore we match greedily up to the
# last "/modules/" path segment.
get_registry_module_file_url = re.compile(
    r'^(?P<registry>.+)/modules/(?P<name>[^/]+)/(?P<version>[^/]+)/'
    r'(?P<filename>source\.json|MODULE\.bazel)$'
).match


def normalize_registry_url(registry):
    """
    Return a normalized ``registry`` URL string or None.
    """
    if registry and isinstance(registry, str):
        return registry.strip().rstrip('/') or None


def is_default_registry(registry):
    """
    Return True if the ``registry`` URL is the default Bazel Central Registry
    or is not specified.
    """
    registry = normalize_registry_url(registry)
    return not registry or registry == BAZEL_CENTRAL_REGISTRY_URL


def get_bazel_qualifiers(registry=None):
    """
    Return a mapping of ``bazel`` PURL qualifiers given a ``registry`` URL. The
    ``repository_url`` qualifier is only used for a non-default registry.
    """
    if is_default_registry(registry):
        return {}
    return {'repository_url': normalize_registry_url(registry)}


def get_bazel_repository_homepage_url(name, version=None, registry=None):
    """
    Return the Bazel Central Registry web page URL for a module ``name`` and
    optional ``version`` or None if there is no name or if the module comes from
    a non-default ``registry``.
    """
    if not name or not is_default_registry(registry):
        return
    if version:
        return f'{BAZEL_CENTRAL_REGISTRY_UI_URL}/{name}/{version}'
    return f'{BAZEL_CENTRAL_REGISTRY_UI_URL}/{name}'


def get_literal_value(node):
    """
    Return the Python value of a literal Starlark ``node`` AST node or None if
    this is not a literal value (such as a variable or a function call).
    """
    try:
        return ast.literal_eval(node)
    except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
        return


def get_starlark_function_calls(tree):
    """
    Yield tuples of (function name, [positional args], {keyword args}) for each
    top-level function call statement in a Starlark ``tree`` AST. Arguments
    that are not literal values are returned as None.

    Both plain calls such as ``bazel_dep(...)`` and assigned calls such as
    ``ext = use_extension(...)`` are considered. Method calls such as
    ``ext.tag(...)`` are ignored.
    """
    for statement in tree.body:
        if not isinstance(statement, (ast.Expr, ast.Assign)):
            continue
        call = statement.value
        if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name)):
            continue
        args = [get_literal_value(arg) for arg in call.args]
        kwargs = {
            kw.arg: get_literal_value(kw.value)
            for kw in call.keywords
            # ``**kwargs`` have no name
            if kw.arg
        }
        yield call.func.id, args, kwargs


def get_bazel_module_override(directive, kwargs):
    """
    Return a mapping of override details for a module override ``directive``
    (such as a ``git_override``) given its ``kwargs`` mapping of arguments.
    """
    override = dict(override_type=directive)
    for arg_name, value in kwargs.items():
        if arg_name == 'module_name' or value is None:
            continue
        override[arg_name] = value
    return override


def get_override_registry(override):
    """
    Return the registry URL of an ``override`` mapping or None.
    """
    if override and override['override_type'] in BAZEL_MODULE_REGISTRY_OVERRIDE_DIRECTIVES:
        return normalize_registry_url(override.get('registry'))


def get_bazel_dep_dependency(bazel_dep, override=None):
    """
    Return a DependentPackage for a ``bazel_dep`` mapping of ``bazel_dep()``
    arguments and an optional ``override`` mapping of override details for this
    dependency module, or None.

    Bazel resolves ``bazel_dep`` versions with Minimal Version Selection (MVS):
    a ``bazel_dep`` version is a minimum version and is not pinned unless a
    ``single_version_override`` pins an exact version.
    """
    name = bazel_dep.get('name')
    if not name or not isinstance(name, str):
        return

    requirement = bazel_dep.get('version') or None
    version = requirement
    is_pinned = False

    extra_data = {}
    for arg_name in ('repo_name', 'max_compatibility_level'):
        value = bazel_dep.get(arg_name)
        if value is not None:
            extra_data[arg_name] = value

    if override:
        extra_data.update(override)
        pinned_version = override['override_type'] == 'single_version_override' and override.get('version')
        if pinned_version:
            version = pinned_version
            is_pinned = True

    is_dev = bool(bazel_dep.get('dev_dependency'))

    purl = PackageURL(
        type=BazelModuleHandler.default_package_type,
        name=name,
        version=version,
        qualifiers=get_bazel_qualifiers(get_override_registry(override)),
    ).to_string()

    return models.DependentPackage(
        purl=purl,
        extracted_requirement=requirement,
        scope='dev_dependencies' if is_dev else 'dependencies',
        is_runtime=not is_dev,
        is_optional=is_dev,
        is_pinned=is_pinned,
        is_direct=True,
        extra_data=extra_data,
    )


def get_bazel_module_dependencies(bazel_deps, overrides):
    """
    Return a tuple of ([list of DependentPackage], [list of unused override
    mappings]) given a ``bazel_deps`` list of ``bazel_dep()`` arguments mappings
    and an ``overrides`` mapping of {module name: override details}.

    Unused overrides are for transitive modules that are not direct
    dependencies.
    """
    dependencies = []
    used_overrides = set()
    for bazel_dep in bazel_deps:
        name = bazel_dep.get('name')
        override = overrides.get(name)
        dependency = get_bazel_dep_dependency(bazel_dep=bazel_dep, override=override)
        if not dependency:
            continue
        dependencies.append(dependency)
        if override:
            used_overrides.add(name)

    unused_overrides = [
        dict(module_name=name, **override)
        for name, override in overrides.items()
        if name not in used_overrides
    ]
    return dependencies, unused_overrides


class BaseBazelModuleHandler(models.DatafileHandler):
    """
    Common base class for Bazel module datafiles.
    """

    @classmethod
    def assemble(cls, package_data, resource, codebase, package_adder):
        """
        Assemble the ``MODULE.bazel``, ``MODULE.bazel.lock`` and ``BUILD``
        datafiles found in the directory of ``resource`` together.
        """
        if codebase.has_single_resource or not resource.has_parent():
            yield from super().assemble(
                package_data=package_data,
                resource=resource,
                codebase=codebase,
                package_adder=package_adder,
            )
            return

        yield from assemble_bazel_module_directory(
            directory=resource.parent(codebase),
            codebase=codebase,
            package_adder=package_adder,
        )


class BazelModuleHandler(BaseBazelModuleHandler):
    datasource_id = 'bazel_module'
    path_patterns = ('*/MODULE.bazel',)
    default_package_type = 'bazel'
    description = 'Bazel MODULE.bazel module manifest'
    documentation_url = 'https://bazel.build/external/module'

    @classmethod
    def parse(cls, location, package_only=False):
        """
        Yield one PackageData from a ``MODULE.bazel`` file at ``location``.

        A root ``MODULE.bazel`` may not have a ``module()`` directive and may
        only declare dependencies: the PackageData has no name in this case.
        """
        # Starlark is a Python dialect and can be parsed safely as an AST
        with open(location, 'rb') as f:
            tree = ast.parse(f.read())

        module_args = {}
        bazel_deps = []
        overrides = {}
        includes = []

        for directive, args, kwargs in get_starlark_function_calls(tree):
            if directive == 'module':
                module_args = kwargs

            elif directive == 'bazel_dep':
                bazel_deps.append(kwargs)

            elif directive in BAZEL_MODULE_OVERRIDE_DIRECTIVES:
                module_name = kwargs.get('module_name')
                if module_name and isinstance(module_name, str):
                    overrides[module_name] = get_bazel_module_override(directive, kwargs)

            elif directive == 'include':
                includes.extend(arg for arg in args if arg and isinstance(arg, str))

            # Other directives such as use_extension, use_repo or
            # register_toolchains are not relevant for package detection.

        name = module_args.get('name') or None
        version = module_args.get('version') or None

        extra_data = {}
        for arg_name in ('compatibility_level', 'repo_name', 'bazel_compatibility'):
            value = module_args.get(arg_name)
            if value is not None:
                extra_data[arg_name] = value

        dependencies, transitive_overrides = get_bazel_module_dependencies(
            bazel_deps=bazel_deps,
            overrides=overrides,
        )
        if transitive_overrides:
            extra_data['overrides'] = transitive_overrides
        if includes:
            extra_data['includes'] = includes

        package_data = dict(
            datasource_id=cls.datasource_id,
            type=cls.default_package_type,
            name=name,
            version=version,
            repository_homepage_url=get_bazel_repository_homepage_url(name, version),
            dependencies=[dep.to_dict() for dep in dependencies],
            extra_data=extra_data,
        )
        yield models.PackageData.from_data(package_data, package_only)


def get_sha256_from_integrity(integrity):
    """
    Return a hex-encoded SHA256 string from a ``sha256-<base64>`` Subresource
    Integrity ``integrity`` string or None.
    """
    if not integrity or not isinstance(integrity, str):
        return
    algo, _, digest = integrity.partition('-')
    if algo != 'sha256' or not digest:
        return
    try:
        return base64.b64decode(digest, validate=True).hex()
    except (binascii.Error, ValueError):
        return


def decode_repo_spec_attribute(value):
    """
    Return a decoded legacy MODULE.bazel.lock repoSpec attribute ``value``.

    Early lockfile versions (such as created by Bazel 6.x) prefix literal string
    attribute values with "--" as in "--https://example.com/foo.tar.gz".
    """
    if isinstance(value, str):
        return value[2:] if value.startswith('--') else value
    if isinstance(value, list):
        return [decode_repo_spec_attribute(v) for v in value]
    if isinstance(value, dict):
        return {
            decode_repo_spec_attribute(k): decode_repo_spec_attribute(v)
            for k, v in value.items()
        }
    return value


def get_repo_spec_data(repo_spec):
    """
    Return a mapping of PackageData fields from a legacy MODULE.bazel.lock
    ``repo_spec`` "repoSpec" mapping that describes how to fetch a module.
    """
    if not repo_spec or not isinstance(repo_spec, dict):
        return {}

    attributes = decode_repo_spec_attribute(repo_spec.get('attributes') or {})
    package_fields = {}
    extra_data = {}

    repo_rule = repo_spec.get('ruleClassName') or repo_spec.get('repoRuleId')
    if repo_rule:
        extra_data['repo_rule'] = repo_rule

    urls = attributes.get('urls') or []
    if isinstance(urls, str):
        urls = [urls]
    url = attributes.get('url')
    if url and isinstance(url, str) and url not in urls:
        urls = [url] + list(urls)
    if urls:
        package_fields['download_url'] = urls[0]

    remote = attributes.get('remote')
    if remote:
        package_fields['vcs_url'] = remote

    integrity = attributes.get('integrity')
    sha256 = attributes.get('sha256') or get_sha256_from_integrity(integrity)
    if sha256 and urls:
        package_fields['sha256'] = sha256

    for attribute in ('integrity', 'strip_prefix', 'commit', 'tag', 'branch', 'path'):
        value = attributes.get(attribute)
        if value:
            extra_data[attribute] = value

    if extra_data:
        package_fields['extra_data'] = extra_data
    return package_fields


class BazelModuleLockHandler(BaseBazelModuleHandler):
    datasource_id = 'bazel_module_lock'
    path_patterns = ('*/MODULE.bazel.lock',)
    default_package_type = 'bazel'
    is_lockfile = True
    description = 'Bazel MODULE.bazel.lock dependencies lockfile'
    documentation_url = 'https://bazel.build/external/lockfile'

    @classmethod
    def parse(cls, location, package_only=False):
        """
        Yield one PackageData from a ``MODULE.bazel.lock`` file at ``location``.

        Two lockfile formats are supported:

        - the modern format (lockFileVersion 11 and up, Bazel 7.2+) with a
          "registryFileHashes" mapping of registry file URLs to their hashes.
          This format does not contain the name of the root module.

        - the legacy format (lockFileVersion 6 and below, Bazel 6.x to 7.1)
          with a "moduleDepGraph" mapping of the full resolved module graph.
        """
        with open(location, encoding='utf-8') as f:
            lock_data = json.load(f)

        extra_data = {}
        lock_file_version = lock_data.get('lockFileVersion')
        if lock_file_version is not None:
            extra_data['lock_file_version'] = lock_file_version

        name = None
        version = None
        dependencies = []

        registry_file_hashes = lock_data.get('registryFileHashes')
        if registry_file_hashes and isinstance(registry_file_hashes, dict):
            dependencies.extend(cls.get_registry_file_hashes_dependencies(
                registry_file_hashes=registry_file_hashes,
                package_only=package_only,
            ))

        module_dep_graph = lock_data.get('moduleDepGraph')
        if module_dep_graph and isinstance(module_dep_graph, dict):
            root_module = module_dep_graph.get('<root>') or {}
            name = root_module.get('name') or None
            version = root_module.get('version') or None
            dependencies.extend(cls.get_module_dep_graph_dependencies(
                module_dep_graph=module_dep_graph,
                package_only=package_only,
            ))

        package_data = dict(
            datasource_id=cls.datasource_id,
            type=cls.default_package_type,
            name=name,
            version=version,
            repository_homepage_url=get_bazel_repository_homepage_url(name, version),
            dependencies=[dep.to_dict() for dep in dependencies],
            extra_data=extra_data,
        )
        yield models.PackageData.from_data(package_data, package_only)

    @classmethod
    def get_resolved_dependency(cls, resolved_package_mapping, is_direct=False, package_only=False):
        """
        Return a DependentPackage given a ``resolved_package_mapping`` mapping
        of PackageData fields for a resolved module. The dependency is pinned
        if the resolved module has a version (modules overridden with a
        non-registry override such as a ``local_path_override`` may not have a
        version in a legacy lockfile).
        """
        resolved_package_mapping = dict(
            datasource_id=cls.datasource_id,
            type=cls.default_package_type,
            is_virtual=True,
            **resolved_package_mapping,
        )
        resolved_package = models.PackageData.from_data(resolved_package_mapping, package_only)
        return models.DependentPackage(
            purl=resolved_package.purl,
            extracted_requirement=resolved_package.version,
            scope='dependencies',
            is_runtime=True,
            is_optional=False,
            is_pinned=bool(resolved_package.version),
            is_direct=is_direct,
            resolved_package=resolved_package.to_dict(),
        )

    @classmethod
    def get_registry_file_hashes_dependencies(cls, registry_file_hashes, package_only=False):
        """
        Yield DependentPackage from a modern MODULE.bazel.lock
        ``registry_file_hashes`` "registryFileHashes" mapping of
        {registry file URL: sha256}.

        The ``MODULE.bazel`` file of every module version considered during
        version resolution is listed, but the ``source.json`` file is listed
        only for each selected version, therefore we report only these.
        """
        # {(registry, name, version): {filename: (url, sha256)}}
        registry_files_by_module = defaultdict(dict)
        for url, sha256 in registry_file_hashes.items():
            match = get_registry_module_file_url(url)
            # some hashes are "not found" for files missing in a registry
            if not match or not sha256 or sha256 == 'not found':
                continue
            key = match.group('registry'), match.group('name'), match.group('version')
            registry_files_by_module[key][match.group('filename')] = url, sha256

        selected_modules = sorted(
            (name, version, registry, files)
            for (registry, name, version), files in registry_files_by_module.items()
            if 'source.json' in files
        )

        for name, version, registry, files in selected_modules:
            source_json_url, source_json_sha256 = files['source.json']
            extra_data = dict(source_json_sha256=source_json_sha256)
            if 'MODULE.bazel' in files:
                _url, module_bazel_sha256 = files['MODULE.bazel']
                extra_data['module_bazel_sha256'] = module_bazel_sha256

            yield cls.get_resolved_dependency(
                resolved_package_mapping=dict(
                    name=name,
                    version=version,
                    qualifiers=get_bazel_qualifiers(registry),
                    api_data_url=source_json_url,
                    repository_homepage_url=get_bazel_repository_homepage_url(
                        name=name,
                        version=version,
                        registry=registry,
                    ),
                    extra_data=extra_data,
                ),
                package_only=package_only,
            )

    @classmethod
    def get_module_dep_graph_dependencies(cls, module_dep_graph, package_only=False):
        """
        Yield DependentPackage from a legacy MODULE.bazel.lock
        ``module_dep_graph`` "moduleDepGraph" mapping of {module key: module}
        """
        root_module = module_dep_graph.get('<root>') or {}
        direct_dep_keys = set((root_module.get('deps') or {}).values())

        for key, module in sorted(module_dep_graph.items()):
            if key == '<root>' or not isinstance(module, dict):
                continue
            name = module.get('name')
            if not name:
                continue
            # These modules are built in Bazel itself and are not fetched
            if name in BAZEL_BUILTIN_MODULES and not module.get('repoSpec'):
                continue

            resolved_package_mapping = dict(
                name=name,
                version=module.get('version') or None,
            )
            resolved_package_mapping.update(get_repo_spec_data(module.get('repoSpec')))

            yield cls.get_resolved_dependency(
                resolved_package_mapping=resolved_package_mapping,
                is_direct=key in direct_dep_keys,
                package_only=package_only,
            )


def get_bazel_module_datafiles(directory, codebase):
    """
    Return a mapping of {file name: (Resource, [list of PackageData])} for the
    Bazel module datafiles with package data found in a ``directory`` Resource.
    """
    datasource_ids_by_filename = {
        BAZEL_MODULE_FILENAME: BazelModuleHandler.datasource_id,
        BAZEL_MODULE_LOCK_FILENAME: BazelModuleLockHandler.datasource_id,
    }
    datafiles = {}
    for child in directory.children(codebase):
        datasource_id = datasource_ids_by_filename.get(child.name)
        if not datasource_id or not child.is_file:
            continue
        package_datas = [
            models.PackageData.from_dict(package_data)
            for package_data in child.package_data
            if package_data.get('datasource_id') == datasource_id
        ]
        if package_datas:
            datafiles[child.name] = child, package_datas
    return datafiles


def get_bazel_build_datafile(directory, codebase):
    """
    Return a tuple of (Resource, [list of PackageData]) for a Bazel BUILD
    datafile with package data found in a ``directory`` Resource or None.
    """
    for child in directory.children(codebase):
        if child.name != BAZEL_BUILD_FILENAME or not child.is_file:
            continue
        package_datas = [
            models.PackageData.from_dict(package_data)
            for package_data in child.package_data
            if package_data.get('datasource_id') == BazelBuildHandler.datasource_id
        ]
        if package_datas:
            return child, package_datas


def add_datafile_to_package(package, datafile_path, datasource_id):
    """
    Add a ``datafile_path`` and its ``datasource_id`` to a ``package``.
    """
    if datafile_path not in package.datafile_paths:
        package.datafile_paths.append(datafile_path)
    if datasource_id not in package.datasource_ids:
        package.datasource_ids.append(datasource_id)


def merge_build_package_data(package, build_package_data, build_resource, codebase):
    """
    Merge a ``build_package_data`` BUILD PackageData found in the
    ``build_resource`` of the ``codebase`` into a module ``package``, including
    its declared licenses.
    """
    add_datafile_to_package(
        package=package,
        datafile_path=build_resource.path,
        datasource_id=build_package_data.datasource_id,
    )

    if package.declared_license_expression:
        return

    license_detections, declared_license_expression = get_license_detections_and_expression(
        package=build_package_data,
        resource=build_resource,
        codebase=codebase,
    )
    if not declared_license_expression:
        return

    package.extracted_license_statement = build_package_data.extracted_license_statement
    package.license_detections = license_detections
    package.declared_license_expression = declared_license_expression
    package.declared_license_expression_spdx = str(build_spdx_license_expression(
        license_expression=declared_license_expression,
        licensing=get_cache().licensing,
    ))


def is_build_package_data_for_module(build_package_data, package):
    """
    Return True if a ``build_package_data`` BUILD PackageData is about the same
    module as the module ``package``.
    """
    return bool(
        package
        and build_package_data.type == package.type
        and not build_package_data.namespace
        and build_package_data.name == package.name
    )


def assemble_bazel_module_directory(directory, codebase, package_adder):
    """
    Yield a Bazel module Package, Dependency and Resource items from the
    ``MODULE.bazel``, ``MODULE.bazel.lock`` and ``BUILD`` datafiles found
    together in a ``directory`` Resource of the ``codebase``.

    The module ``MODULE.bazel`` and its ``MODULE.bazel.lock`` are combined into
    a single Package when the module has a name. A ``BUILD`` target with the
    same name as the module is merged in this Package. Other ``BUILD`` targets
    are reported as their own Package.

    When the module has no name, the dependencies are not for any package.
    """
    module_datafiles = get_bazel_module_datafiles(directory, codebase)
    build_datafile = get_bazel_build_datafile(directory, codebase)

    # these are ordered: MODULE.bazel is the authoritative source for the
    # module identity, then the legacy lockfile root module
    datafiles = [
        module_datafiles[filename]
        for filename in (BAZEL_MODULE_FILENAME, BAZEL_MODULE_LOCK_FILENAME)
        if filename in module_datafiles
    ]

    package = None
    for resource, package_datas in datafiles:
        for package_data in package_datas:
            if package_data.purl:
                package = models.Package.from_package_data(
                    package_data=package_data,
                    datafile_path=resource.path,
                )
                break
        if package:
            break

    if package:
        for resource, package_datas in datafiles:
            for package_data in package_datas:
                add_datafile_to_package(
                    package=package,
                    datafile_path=resource.path,
                    datasource_id=package_data.datasource_id,
                )
                for key, value in package_data.extra_data.items():
                    package.extra_data.setdefault(key, value)

    package_uid = package and package.package_uid or None
    if package_uid:
        # The module package is for all the files of the module tree, but
        # nested modules with their own MODULE.bazel are skipped. We do not
        # report these resources as processed such that nested BUILD datafiles
        # are still assembled on their own.
        for resource in walk_build(resource=directory, codebase=codebase, skip_name=BAZEL_MODULE_FILENAME):
            package_adder(package_uid, resource, codebase)

    packages = []
    if package:
        packages.append(package)

    if build_datafile:
        build_resource, build_package_datas = build_datafile
        for build_package_data in build_package_datas:
            if is_build_package_data_for_module(build_package_data, package):
                merge_build_package_data(
                    package=package,
                    build_package_data=build_package_data,
                    build_resource=build_resource,
                    codebase=codebase,
                )
            else:
                packages.extend(BazelBuildHandler.assemble_package(
                    package_data=build_package_data,
                    resource=build_resource,
                    codebase=codebase,
                    package_adder=package_adder,
                ))

    yield from packages

    for resource, package_datas in datafiles:
        for package_data in package_datas:
            if package_data.dependencies:
                yield from models.Dependency.from_dependent_packages(
                    dependent_packages=package_data.dependencies,
                    datafile_path=resource.path,
                    datasource_id=package_data.datasource_id,
                    package_uid=package_uid,
                )

    for resource, _package_datas in datafiles:
        yield resource
    if build_datafile:
        build_resource, _build_package_datas = build_datafile
        yield build_resource


class BuckPackageHandler(BaseStarlarkManifestHandler):
    datasource_id = 'buck_file'
    path_patterns = ('*/BUCK',)
    default_package_type = 'buck'
    description = 'Buck file'
    documentation_url = 'https://buck.build/'

    @classmethod
    def assign_package_to_resources(cls, package, resource, codebase, package_adder, skip_name='BUCK'):
        return super().assign_package_to_resources(
            package=package,
            resource=resource,
            codebase=codebase,
            package_adder=package_adder,
            skip_name=skip_name,
        )


class BuckMetadataBzlHandler(BaseStarlarkManifestHandler):
    datasource_id = 'buck_metadata'
    path_patterns = ('*/METADATA.bzl',)
    default_package_type = 'buck'
    description = 'Buck metadata file'
    documentation_url = 'https://buck.build/'

    @classmethod
    def parse(cls, location, package_only=True):

        with open(location, 'rb') as f:
            tree = ast.parse(f.read())

        metadata_fields = {}
        for statement in tree.body:
            if not (hasattr(statement, 'targets') and isinstance(statement, ast.Assign)):
                continue

            # We are looking for a dictionary assigned to the variable `METADATA`
            for target in statement.targets:
                if not (target.id == 'METADATA' and isinstance(statement.value, ast.Dict)):
                    continue
                # Once we find the dictionary assignment, get and store its contents
                statement_keys = statement.value.keys
                statement_values = statement.value.values
                for statement_k, statement_v in zip(statement_keys, statement_values):
                    if isinstance(statement_k, ast.Constant) and isinstance(statement_k.value, str):
                        key_name = statement_k.value
                    # The list values in a `METADATA.bzl` file seem to only contain strings
                    if isinstance(statement_v, ast.List):
                        value = []
                        for e in statement_v.elts:
                            if not (isinstance(e, ast.Constant) and isinstance(e.value, str)):
                                continue
                            value.append(e.value)
                    if isinstance(statement_v, ast.Constant):
                        value = statement_v.value
                    metadata_fields[key_name] = value

        parties = []
        maintainers = metadata_fields.get('maintainers', []) or []
        for maintainer in maintainers:
            parties.append(
                models.Party(
                    type=models.party_org,
                    name=maintainer,
                    role='maintainer',
                )
            )

        # TODO: Create function that determines package type from download URL,
        # then create a package of that package type from the metadata info
        
        if 'upstream_type' in metadata_fields:
            package_type = metadata_fields['upstream_type']
        elif 'package_type' in metadata_fields:
            package_type = metadata_fields['package_type']
        else:
            package_type = cls.default_package_type

        if 'licenses' in metadata_fields:
            extracted_license_statement = metadata_fields['licenses']
        else:
            extracted_license_statement = metadata_fields.get('license_expression')

        if 'upstream_address' in metadata_fields:
            homepage_url = metadata_fields['upstream_address']
        else:
            homepage_url = metadata_fields.get('homepage_url')
        

        extra_data = {}
        if 'vcs_commit_hash' in metadata_fields:
            extra_data['vcs_commit_hash'] = metadata_fields['vcs_commit_hash']
        if 'upstream_hash' in metadata_fields:
            extra_data['upstream_hash'] = metadata_fields['upstream_hash']

        package_data = dict(
            datasource_id=cls.datasource_id,
            type=package_type,
            name=metadata_fields.get('name'),
            version=metadata_fields.get('version'),
            extracted_license_statement=extracted_license_statement,
            parties=parties,
            homepage_url=homepage_url,
            download_url=metadata_fields.get('download_url'),
            vcs_url=metadata_fields.get('vcs_url'),
            sha1=metadata_fields.get('download_archive_sha1'),
            extra_data=extra_data
        )
        if 'package_url' in metadata_fields:
            package_data.update(PackageURL.from_string(metadata_fields['package_url']).to_dict())
        
        yield models.PackageData.from_data(package_data, package_only=True)


    @classmethod
    def assign_package_to_resources(cls, package, resource, codebase, package_adder):
        models.DatafileHandler.assign_package_to_parent_tree(
            package_=package,
            resource=resource,
            codebase=codebase,
            package_adder=package_adder,
        )
