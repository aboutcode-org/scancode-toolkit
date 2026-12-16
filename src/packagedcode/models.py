#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import logging
import os
import uuid
import sys

from fnmatch import fnmatchcase

import attr
import saneyaml

from commoncode import filetype
from commoncode.fileutils import as_posixpath
from commoncode.datautils import choices
from commoncode.datautils import Boolean
from commoncode.datautils import Date
from commoncode.datautils import Integer
from commoncode.datautils import List
from commoncode.datautils import Mapping
from commoncode.datautils import String
from commoncode.resource import Resource
from license_expression import combine_expressions
from license_expression import Licensing
from packageurl import normalize_qualifiers
from packageurl import PackageURL

try:
    from typecode import contenttype
except ImportError:
    contenttype = None

try:
    from packagedcode import licensing
except ImportError:
    licensing = None

# FIXME: what if licensing is not importable?
from packagedcode.licensing import get_declared_license_expression_spdx

"""
This module contain data models for package and dependencies, abstracting and
normalizing the small differences that exist across different package types
(aka. ecosystems), manifest file formats and tools.

A package is a unit of code that is provisioned and installable. More commonly a
package is stored in an archive and found in a package repository, though it can
be as simple as a single file such as a script or may be stored in a VCS
repository such as git.

A package contains:

 - package information and metadata in some "manifest" file,
 - a payload such as code, documentation, or data.


Structured package information come in three primary kinds:

- "metadata" such as a name, version or description,

- "dependencies" on other packages either potential with version requirements or
  resolved and locked with concrete versions), and

- "build" and packaging scripts and instructions.

Package types combine these in one or more manifest or script that we
collectively call datafiles. For instance a Maven POM XML file contains combined
metadata, dependencies and build instructions in an XML file while a pip
requirements.txt file contains only dependencies.

These package "data" files come in many different shapes:

- Manifest files proper such as a Maven POM, NPM package.json and several others.
- Dependency lockfiles such as pip requirements.txt or Go go.sum.
- Build scripts such as Makefile.
- Various structured or semi-structured metadata files in JSON, YAML or plain text
- Property files that supplement manifests such as a pom.properties
- Structured data headers or sections in binaries such as in an ELF, LKM or
  Windows PE; or the header of an RPM archive.
- Code tags or conventional variables such JavaDoc tags or Python __copyright__
  magic variables and variable in Yocto/Bitbake.
- In JSON datafiles (or similar) fetched from registry or package repository APIs.

We handle package information at two levels:

- First, we parse manifests or lockfiles in a common package data model.

- Second, we assemble lists of top-level Package and Dependency by aggregating
  the data from one or more parsed package datafiles.

The key models defined here are:

- PackageData: a class holding package data as parsed from a package datafile
  such as a manifest or lockfile.

- Package: a class for a top level package instance  with a UUID.
- Dependency: class used for a top level dependency instance with a UUID

- DatafileHandler: a base class for datafile handlers. Each handler can parse()
  manifest file format in PackageData and can optionally assemble() packages and
  dependencies. When implementing a new package type and manifest file format,
  subclass DatafileHandler and implement the parse() and assemble() methods for
  this package datafile format and package type. Then register this class in
  ``packagedcode.APPLICATION_PACKAGE_DATAFILE_HANDLERS`` if this is an
  application package or ``packagedcode.SYSTEM_PACKAGE_DATAFILE_HANDLERS`` if
  this is a system package.


Beyond these we have a few secondary models:

- ModelMixin: the base mixin for all models with generic creation and
  serialization to a dict methods.

- Party, DependentPackage, FileReference: lists of these objects used in PackageData

- IdentifiablePackageData: a base class for a Package-like class with a Package URL.
"""

TRACE = os.environ.get('SCANCODE_DEBUG_PACKAGE', False)
TRACE_UPDATE = os.environ.get('SCANCODE_DEBUG_PACKAGE_ASSEMBLY', False)


def logger_debug(*args):
    pass


logger = logging.getLogger(__name__)

if TRACE or TRACE_UPDATE:
    logging.basicConfig(stream=sys.stdout)
    logger.setLevel(logging.DEBUG)

    def logger_debug(*args):
        return logger.debug(
            ' '.join(isinstance(a, str) and a or repr(a) for a in args)
        )


class ModelMixin:
    """
    Base mixin for all package models.
    """

    def to_dict(self, **kwargs):
        """
        Return a mapping of primitive Python types.
        """
        return attr.asdict(self)

    def to_tuple(self, **kwargs):
        """
        Return a hashable tuple of primitive Python types.
        """
        return to_tuple(self.to_dict(**kwargs))

    @classmethod
    def from_dict(cls, mapping):
        """
        Return an object built from ``kwargs`` mapping. Always ignore unknown
        attributes provided in ``kwargs`` that do not exist as declared attributes
        in the ``cls`` class.
        """
        known_attr = attr.fields_dict(cls)
        kwargs = {k: v for k, v in mapping.items() if k in known_attr}
        return cls(**kwargs)


def to_tuple(collection):
    """
    Return a tuple of basic Python values by recursively converting a mapping
    and all its sub-mappings.
    For example::
    >>> to_tuple({7: [1,2,3], 9: {1: [2,6,8]}})
    ((7, (1, 2, 3)), (9, ((1, (2, 6, 8)),)))
    """
    if isinstance(collection, dict):
        collection = tuple(collection.items())
    assert isinstance(collection, (tuple, list))
    results = []
    for item in collection:
        if isinstance(item, (list, tuple, dict)):
            results.append(to_tuple(item))
        else:
            results.append(item)
    return tuple(results)


party_person = 'person'
# often loosely defined
party_project = 'project'
# more formally defined
party_org = 'organization'
PARTY_TYPES = (
    None,
    party_person,
    party_project,
    party_org,
)


@attr.attributes(slots=True)
class Party(ModelMixin):
    """
    A party is a person, project or organization related to a package.
    """

    type = String(
        repr=True,
        validator=choices(PARTY_TYPES),
        label='party type',
        help='the type of this party: One of: '
            +', '.join(p for p in PARTY_TYPES if p))

    role = String(
        repr=True,
        label='party role',
        help='A role for this party. Something such as author, '
             'maintainer, contributor, owner, packager, distributor, '
             'vendor, developer, owner, etc.')

    name = String(
        repr=True,
        label='name',
        help='Name of this party.')

    email = String(
        repr=True,
        label='email',
        help='Email for this party.')

    url = String(
        repr=True,
        label='url',
        help='URL to a primary web page for this party.')


@attr.attributes(slots=True)
class IdentifiablePackageData(ModelMixin):
    """
    Identifiable package data object using purl as identifying attribute as
    specified here https://github.com/package-url/purl-spec.
    This base class is used for all package-like objects be they a manifest
    or an actual package instance.
    """
    type = String(
        repr=True,
        label='package type',
        help='A short code to identify what is the type of this '
             'package. For instance gem for a Rubygem, docker for container, '
             'pypi for Python Wheel or Egg, maven for a Maven Jar, '
             'deb for a Debian package, etc.')

    namespace = String(
        repr=True,
        label='package namespace',
        help='Namespace for this package.')

    name = String(
        repr=True,
        label='package name',
        help='Name of the package.')

    version = String(
        repr=True,
        label='package version',
        help='Version of the package as a string.')

    qualifiers = Mapping(
        default=None,
        value_type=str,
        converter=lambda v: normalize_qualifiers(v, encode=False),
        label='package qualifiers',
        help='Mapping of key=value pairs qualifiers for this package')

    subpath = String(
        label='extra package subpath',
        help='Subpath inside a package and relative to the root '
             'of this package')

    @property
    def purl(self):
        """
        Return a compact Package URL string or None.
        """
        if self.name:
            return PackageURL(
                type=self.type,
                namespace=self.namespace,
                name=self.name,
                version=self.version,
                qualifiers=self.qualifiers,
                subpath=self.subpath,
            ).to_string()

    def set_purl(self, package_url):
        """
        Update this object with the ``package_url`` purl string or PackageURL if
        there is no pre-existing value for a given purl attribute.
        """
        if not package_url:
            return

        if not isinstance(package_url, PackageURL):
            package_url = PackageURL.from_string(package_url)

        for key, value in package_url.to_dict().items():
            self_val = getattr(self, key)
            if not self_val and value:
                setattr(self, key, value)

    def to_dict(self, **kwargs):
        mapping = super().to_dict(**kwargs)
        mapping['purl'] = self.purl

        if self.qualifiers:
            mapping['qualifiers'] = normalize_qualifiers(
                qualifiers=self.qualifiers,
                encode=False,
            )

        return mapping


@attr.attributes(slots=True)
class DependentPackage(ModelMixin):
    """
    An identifiable dependent package package object.
    """

    purl = String(
        repr=True,
        label='Dependent package URL',
        help='A compact purl package URL. Typically when there is an '
             'unresolved requirement, there is no version. '
             'If the dependency is resolved, the version should be added to '
             'the purl')

    extracted_requirement = String(
        repr=True,
        label='extracted version requirement',
        help='String for the original version requirements and constraints. '
             'Package-type specific and as found originally in a datafile.')

    # ToDo: add `vers` support. See https://github.com/nexB/univers/blob/main/src/univers/version_range.py

    scope = String(
        repr=True,
        label='dependency scope',
        help='The scope of this dependency, such as runtime, install, etc. '
        'This is package-type specific and is the original scope string.')

    is_runtime = Boolean(
        default=True,
        label='is runtime flag',
        help='True if this dependency is a runtime dependency.')

    is_optional = Boolean(
        default=False,
        label='is optional flag',
        help='True if this dependency is an optional dependency')

    is_pinned = Boolean(
        default=False,
        label='is pinned flag',
        help='True if this dependency version requirement has '
             'been pinned and this dependency points to an '
             'exact version.')

    is_direct = Boolean(
        default=True,
        label='is direct flag',
        help='True if this is a direct, first-level dependency, '
             'defined in the manifest of a package. False if this '
             'is an indirect, transitive dependency resolved from '
             'first level dependencies.'
    )

    resolved_package = Mapping(
        label='resolved package data',
        help='A mapping of resolved package data for this dependent package, '
             'either from the datafile or collected from another source. Some '
             'lockfiles for Composer or Cargo contain extra dependency data.'
         )

    extra_data = Mapping(
        label='extra data',
        help='A mapping of arbitrary extra data.',
    )


@attr.attributes(slots=True)
class Dependency(DependentPackage):
    """
    Top-level dependency instance from parsed package data collected from data
    files such as a package manifest or lockfile.
    """
    dependency_uid = String(
        label='Dependency unique id',
        help='A unique identifier for this dependency instance.'
             'Consists of the dependency purl with a UUID qualifier.'
    )

    # TODO: should we also repeat the purl here: this may be redundant but this
    # would help avoid lookups
    for_package_uid = String(
        label='A Package unique id',
        help='The unique id of the package instance to which this dependency '
             'file belongs. This is the purl with a uuid qualifier.'
    )

    datafile_path = String(
        label='Path to datafile.',
        help='A POSIX path string to the package datafile that describes this '
        'dependency.'
    )

    datasource_id = String(
        label='datasource id',
        help='Datasource identifier for the source of these package data.'
    )

    def __attrs_post_init__(self, *args, **kwargs):
        if not self.dependency_uid:
            self.dependency_uid = build_package_uid(self.purl)

    @classmethod
    def from_dependent_package(
        cls,
        dependent_package,
        datafile_path,
        datasource_id,
        package_uid=None,
    ):
        """
        Return a Dependency from a ``dependent_package`` DependentPackage object
        or mapping.
        """
        if isinstance(dependent_package, DependentPackage):
            dependent_package = dependent_package.to_dict()
        else:
            # make a copy
            dependent_package = dict(dependent_package)

        dependent_package['datafile_path'] = datafile_path
        dependent_package['datasource_id'] = datasource_id
        dependent_package['for_package_uid'] = package_uid

        return cls.from_dict(dependent_package)

    @classmethod
    def from_dependent_packages(
        cls,
        dependent_packages,
        datafile_path,
        datasource_id,
        package_uid=None,
    ):
        """
        Yield Dependency objects from a ``dependent_packages`` list of
        DependentPackage object or mappings found in the ``datafile_path`` with
        ``datasource_id`` for the ``package_uid``.
        """
        dependent_packages = dependent_packages or []
        for dependent_package in dependent_packages:
            if dependent_package.purl:
                yield Dependency.from_dependent_package(
                    dependent_package=dependent_package,
                    datafile_path=datafile_path,
                    datasource_id=datasource_id,
                    package_uid=package_uid,
                )
            else:
                if TRACE:
                    logger_debug(f' Dependency.from_dependent_packages: dependent_package (does not have purl): {dependent_package}')
                pass


@attr.attributes(slots=True)
class FileReference(ModelMixin):
    """
    A reference to a file in a files listing from a manifest or data file.
    """
    path = String(
        label='Path of this file.',
        help='The file or directory POSIX path. The actual root for this path '
             'is specific to a datafile format. For instance it is the rootfs '
             'root for Linux system packages.',
        repr=True,
    )

    size = Integer(
        label='file size',
        help='size of the file in bytes',
        repr=False,
    )

    sha1 = String(
        label='SHA1 checksum',
        help='SHA1 checksum for this file in hexadecimal',
        repr=False,
    )

    md5 = String(
        label='MD5 checksum',
        help='MD5 checksum for this file in hexadecimal',
        repr=False,
    )

    sha256 = String(
        label='SHA256 checksum',
        help='SHA256 checksum for this file in hexadecimal',
        repr=False,
    )

    sha512 = String(
        label='SHA512 checksum',
        help='SHA512 checksum for this file in hexadecimal',
        repr=False,
    )

    extra_data = Mapping(
        label='extra data',
        help='A mapping of arbitrary extra file reference data.',
    )

    def update(self, other):
        """
        Update this reference with an other file reference only for non-empty
        values.
        """
        for name, value in other.to_dict().items():
            if not value:
                continue
            current = getattr(self, name, None)
            if not current:
                setattr(self, name, value)
        return self


@attr.attributes(slots=True)
class PackageData(IdentifiablePackageData):
    """
    The data of a given package type. This is the core model to store normalized
    package data parsed from package datafiles (such as a manifest) or stored in
    a top-level package.
    """

    primary_language = String(
        label='Primary programming language',
        help='Primary programming language',)

    description = String(
        label='Description',
        help='Description for this package. '
             'By convention the first should be a summary when available.')

    release_date = Date(
        label='release date',
        help='Release date of the package')

    parties = List(
        item_type=Party,
        label='parties',
        help='A list of parties such as a person, project or organization.')

    keywords = List(
        item_type=str,
        label='keywords',
        help='A list of keywords.')

    homepage_url = String(
        label='homepage URL',
        help='URL to the homepage for this package.')

    download_url = String(
        label='Download URL',
        help='A direct download URL.')
    
    size = Integer(
        default=None,
        label='download size',
        help='size of the package download in bytes')

    sha1 = String(
        label='SHA1 checksum',
        help='SHA1 checksum for this package download in hexadecimal')

    md5 = String(
        label='MD5 checksum',
        help='MD5 checksum for this package download in hexadecimal')

    sha256 = String(
        label='SHA256 checksum',
        help='SHA256 checksum for this package download in hexadecimal')

    sha512 = String(
        label='SHA512 checksum',
        help='SHA512 checksum for this package download in hexadecimal')

    bug_tracking_url = String(
        label='bug tracking URL',
        help='URL to the issue or bug tracker for this package')

    code_view_url = String(
        label='code view URL',
        help='a URL where the code can be browsed online')

    vcs_url = String(
        help='a URL to the VCS repository in the SPDX form of: '
             'https://github.com/nexb/scancode-toolkit.git@405aaa4b3 '
              'See SPDX specification "Package Download Location" '
              'at https://spdx.org/spdx-specification-21-web-version#h.49x2ik5 ')

    copyright = String(
        label='Copyright',
        help='Copyright statements for this package. Typically one per line.')

    holder = String(
        label='Holder',
        help='Holders for this package. Typically one per line.'
    )

    declared_license_expression = String(
        label='license expression',
        help='The license expression for this package typically derived '
             'from its extracted_license_statement or from some other type-specific '
             'routine or convention.')

    declared_license_expression_spdx = String(
        label='SPDX license expression',
        help='The SPDX license expression for this package converted '
             'from its declared_license_expression.')

    license_detections = List(
        item_type=dict,
        label='List of LicenseDetections',
        help='A list of LicenseDetection mappings typically derived '
             'from its extracted_license_statement or from some other type-specific '
             'routine or convention.'
    )

    other_license_expression = String(
        label='other license expression',
        help='The license expression for this package which is different from the '
             'declared_license_expression, (i.e. not the primary license) '
             'routine or convention.')

    other_license_expression_spdx = String(
        label='other SPDX license expression',
        help='The other SPDX license expression for this package converted '
             'from its other_license_expression.')

    other_license_detections = List(
        item_type=dict,
        label='List of other LicenseDetections',
        help='A list of LicenseDetection mappings which is different from the '
             'declared_license_expression, (i.e. not the primary license) '
             'These are detections for the detection for the license expressions '
             'in other_license_expression. '
    )

    extracted_license_statement = String(
        label='extracted license statement',
        help='The license statement mention, tag or text as found in a '
             'package manifest and extracted. This can be a string, a list or dict of '
             'strings possibly nested, as found originally in the manifest.')

    notice_text = String(
        label='notice text',
        help='A notice text for this package.')

    source_packages = List(
        item_type=str,
        label='List of related source code package purls',
        help='A list of related  source code Package URLs (aka. "purl") for '
             'this package. For instance an SRPM is the "source package" for a '
             'binary RPM.'
     )

    file_references = List(
        item_type=FileReference,
        label='referenced files',
        help='List of file paths and details for files referenced in a package '
             'manifest. These may not actually exist on the filesystem. '
             'The exact semantics and base of these paths is specific to a '
             'package type or datafile format.'
    )

    is_private = Boolean(
        default=False,
        label='is private flag',
        help='True if this is a private package, either not meant to be '
             'published on a repository, and/or a local package without a '
             'name and version used primarily to track dependencies and '
             'other information, and build this package, for instance with '
             'JavaScript and PHP applications.'
    )

    is_virtual = Boolean(
        default=False,
        label='is virtual flag',
        help='True if this package is created only from a manifest or lockfile, '
             'and not from its actual packaged code. The files of this package '
             'are not present in the codebase.'
    )

    extra_data = Mapping(
        label='extra data',
        help='A mapping of arbitrary extra package data.',
    )

    dependencies = List(
        item_type=DependentPackage,
        label='dependencies',
        help='A list of DependentPackage for this package.'
    )

    repository_homepage_url = String(
        label='package repository homepage URL.',
        help='URL to the page for this package in its package repository. '
             'This is typically different from the package homepage URL proper.'
     )

    repository_download_url = String(
        label='package repository download URL.',
        help='download URL to download the actual archive of code of this '
             'package in its package repository. '
             'This may be different from the actual download URL.'
     )

    api_data_url = String(
        label='package repository API URL.',
        help='API URL to obtain structured data for this package such as the '
             'URL to a JSON or XML api its package repository.'
     )

    datasource_id = String(
        label='datasource id',
        help='Datasource identifier for the source of these package data.',
        repr=True,
    )

    @classmethod
    def from_data(cls, package_data, package_only=False):
        """
        Return PackageData object created out of the package metadata
        present in `package_data` mapping. Also populate license and
        copyright holder fields by computing them from extracted license
        statement and extracted copyright.

        Skip the license/copyright detection step if `package_only` is True.
        """
        if "purl" in package_data:
            package_data.pop("purl")

        package_data = cls(**package_data)

        if not package_only:
            package_data.populate_license_fields()
            package_data.populate_holder_field()
        else:
            package_data.normalize_extracted_license_statement()

        return package_data

    @property
    def can_assemble(self):
        from packagedcode import HANDLER_BY_DATASOURCE_ID
        handler = HANDLER_BY_DATASOURCE_ID.get(self.datasource_id)
        if issubclass(handler, NonAssemblableDatafileHandler):
            return False

        return True

    def normalize_extracted_license_statement(self):
        """
        Normalizes the extracted license statement to a readable
        YAML string if it was a pythonic object.
        """
        if (
            self.extracted_license_statement and
            not isinstance(self.extracted_license_statement, str)
        ):
            if isinstance(self.extracted_license_statement, dict):
                self.extracted_license_statement = saneyaml.dump(
                    dict(self.extracted_license_statement.items())
                )
            else:
                self.extracted_license_statement = saneyaml.dump(
                    self.extracted_license_statement
                )

    def populate_holder_field(self):
        if not self.copyright:
            return

        from cluecode.copyrights import CopyrightDetector

        numbered_lines = list(enumerate(self.copyright.split("\n"), start=1))
        detector = CopyrightDetector()
        holders = list(
            detector.detect(
                numbered_lines,
                include_copyrights=False,
                include_holders=True,
                include_authors=False,
            )
        )
        # If no holder detected, prefix each copyright statement with `Copyright`
        if not holders:
            numbered_lines = [
                (count, f"Copyright {value}") for count, value in numbered_lines
            ]
            holders = list(
                detector.detect(
                    numbered_lines,
                    include_copyrights=False,
                    include_holders=True,
                    include_authors=False,
                )
            )
        # If still no holder, then populate holder with copyright field
        self.holder = (
            "\n".join([holder_detection.holder for holder_detection in holders])
            or self.copyright
        )

    def populate_license_fields(self):
        """
        Run license detection on extracted_license_statement for a PackageData
        object, and add the declared_license_expression (and the spdx expression)
        and corresponding LicenseDetection data.
        """
        if not self.declared_license_expression and self.extracted_license_statement:

            self.license_detections, self.declared_license_expression = \
                self.get_license_detections_and_expression()

            self.declared_license_expression_spdx = get_declared_license_expression_spdx(
                declared_license_expression=self.declared_license_expression
            )

            if TRACE:
                logger_debug(
                    f"PackageData: populate_license_fields:"
                    f"extracted_license_statement: {self.extracted_license_statement}"
                    f"declared_license_expression: {self.declared_license_expression}"
                    f"license_detections: {self.license_detections}"
                )

        self.normalize_extracted_license_statement()

    def update_purl_fields(self, package_data, replace=False):

        if not self.type == package_data.type:
            return

        purl_fields = [
            "name",
            "namespace",
            "version",
            "qualifiers"
        ]

        for purl_field in purl_fields:
            value = getattr(self, purl_field)
            # We will not update only when replace is False and value is non-empty
            if not replace and value:
                continue

            setattr(self, purl_field, getattr(package_data, purl_field))

    def to_dict(self, with_details=True, **kwargs):
        mapping = super().to_dict(with_details=with_details, **kwargs)
        if not with_details:
            # these are not used in the Package subclass
            mapping.pop('file_references', None)
            mapping.pop('dependencies', None)
            mapping.pop('datasource_id', None)

        return mapping

    @classmethod
    def from_dict(cls, mapping):
        """
        Return an instance of PackageData built from a ``mapping`` native Python
        data. Known attributes that store a list of objects are also
        "rehydrated" (such as models.Party).

        Unknown attributes provided in ``mapping`` that do not exist as fields
        in the class are kept as items in the extra_data mapping. An Exception
        is raised if an "unknown attribute" name already exists as an extra_data
        name.
        """
        # TODO: consider using a proper library for this such as cattrs,
        # marshmallow, etc. or use the field type that we declare.

        # Each of these are lists of class instances tracked here, which are stored
        # as a list of mappings in scanc_data

        # these are computed attributes serialized on a package
        # that should not be recreated when de-serializing
        computed_attributes = set(['purl', ])

        fields_by_name = attr.fields_dict(cls)

        extra_data = mapping.get('extra_data', {}) or {}
        package_data = {}

        list_fields_by_item = {
            'parties': Party,
            'dependencies': DependentPackage,
            'file_references': FileReference,
        }

        for name, value in mapping.items():
            if not value:
                continue

            if name in computed_attributes:
                continue

            field = fields_by_name.get(name)
            if not field:
                # keep unknown fields as extra data
                if name not in extra_data:
                    extra_data[name] = value
                    continue
                else:
                    raise Exception(
                        f'Invalid package "scan_data" with duplicated name: {name!r}={value!r} '
                        f'present both as attribute AND as extra_data: {name!r}={extra_data[name]!r}'
                    )

            # re-hydrate lists of typed objects
            list_item_type = is_list_field = list_fields_by_item.get(name)

            if is_list_field:
                items = list(_rehydrate_list(cls=list_item_type, values=value))
                package_data[name] = items
            else:
                # this is a plain, non-nested field
                package_data[name] = value

        return super().from_dict(package_data)

    def get_license_detections_and_expression(self):
        """
        Return a list of LicenseDetection and a license expression string
        given a ``extracted_license_statement``.

        Called only when using the default assemble() implementation.
        Subclass can override as needed.
        """
        from packagedcode.licensing import get_license_detections_and_expression

        if not self.extracted_license_statement:
            return [], None

        if self.datasource_id:
            default_relation_license = get_default_relation_license(
                datasource_id=self.datasource_id,
            )
        else:
            default_relation_license = 'AND'

        return get_license_detections_and_expression(
            extracted_license_statement=self.extracted_license_statement,
            default_relation_license=default_relation_license,
            datasource_id=self.datasource_id,
        )


def get_default_relation_license(datasource_id):
    from packagedcode import HANDLER_BY_DATASOURCE_ID
    handler = HANDLER_BY_DATASOURCE_ID.get(datasource_id, None)
    if not handler:
        return 'AND'

    return handler.default_relation_license


def _rehydrate_list(cls, values):
    """
    Yield ``cls`` objects built from a ``values`` list of mappings.
    """
    # Since we have a list_item_type, value must be a list of mappings:
    # we transform it in a list of objects.
    base_msg = 'Invalid package "scan_data "with unknown data structure.'
    if not isinstance(values, list) and not all(isinstance(v, dict) for v in values):
        raise Exception(
            f'{base_msg}. Expected the value to be a list of dicts and not: '
            f'{type(values)!r} for class: {cls!r}'
        )

    for val in values:
        yield cls.from_dict(val)


def add_to_package(package_uid, resource, codebase):
    """
    Append `package_uid` to `resource.for_packages`, if the attribute exists and
    `package_uid` is not already in `resource.for_packages`.
    """
    if (
        hasattr(resource, 'for_packages')
        and isinstance(resource.for_packages, list)
        and package_uid
    ):
        if package_uid in resource.for_packages:
            return
        resource.for_packages.append(package_uid)
        resource.save(codebase)


class DatafileHandler:
    """
    A base handler class to handle any package manifest, lockfile, package database
    and related data files. Each subclass handles a package datafile format to parse
    datafiles and assemble Package and Dependencies from these:

    - parses a datafile format and yields package data.
    - assembles this datafile package data in top-level packages and dependencies
    - assigns package files to their package
    """

    # A string to uniquely identify the datasource of this parser. Every parser
    # must fill this with a unique and descriptive string if (unique ignoring
    # case). Must be a valid Python identifier: must start with an ASCII letter,
    # can only contain ASCII letters, digits and underscore. Must be lowercase
    datasource_id = None

    # style of package data processed by this handler, either app for application package like npm,
    # sys for system packages like rpm, or info for informational data file that provides hints but
    # is not a package manifest, like with a README file
    # possible values are app, sys and info
    datasource_type = 'app'

    # tuple of operating systems where getting package data using this DatafileHandler is supported.
    # If None or empty, all platforms are supported, possible values are win, mac, linux, freebsd
    supported_oses = None

    # Sequence of known fnmatch-style case-insensitive glob patterns (e.g., Unix
    # shell style patterns) that apply on the whole POSIX path for package
    # datafiles recognized and parsed by this parser. See fnmatch.fnmatch().
    # *       matches everything
    # ?       matches any single character
    # Used by the default is_datafile() method. If not using this, a subclass
    # must override is_datafile()
    path_patterns = tuple()

    # Sequence of file types fragments: one of these must be contained in the
    # resource filetype
    filetypes = tuple()

    # Informational: Default package type for this parser. Some parsers may
    # yield more than one package type
    default_package_type = None

    # Informational: Default primary language for this parser.
    default_primary_language = None

    # If the handler is for a lockfile that contains locked/pinned, pre-resolved dependencies
    is_lockfile = False

    # Informational: Description of this parser
    description = None

    # Informational: URL that documents this file format
    documentation_url = None

    # Default license expression relation between the license detected in an
    # `extracted_license_statement` for this data file.
    # This may vary for each data file based on conventions and specifications.
    default_relation_license = None

    @classmethod
    def is_datafile(cls, location, filetypes=tuple(), _bare_filename=False):
        """
        Return True if the file at ``location`` is likely a package data file
        that this parser can handle. This implementation is based on:

        - matching the ``location`` as a whole with any one of the
          ``path_patterns`` sequence of patterns defined as a class attributes.
          The path patterns are for POSIX paths.

        - if defined, ensuring that the filetype of the file at ``location``
          contains any of the type listed in the ``filetypes`` class attribute.

        - ``_bare_filename`` is for testing using a bare path that does not
        point to real files.
        Subclasses can override to implement more complex data file recognition.
        """
        if filetype.is_file(location) or _bare_filename:
            loc = as_posixpath(location)

            # Some extension strings are used interchangebly
            extension_aliases = {"yaml": "yml"}
            path_patterns = list(cls.path_patterns)
            for pattern in cls.path_patterns:
                for extension, extension_alias in extension_aliases.items():
                    new_pattern = pattern.replace(extension, extension_alias)
                    path_patterns.append(new_pattern)

            if any(fnmatchcase(loc, pat) for pat in path_patterns):
                filetypes = filetypes or cls.filetypes
                if not filetypes:
                    return True
                # we check for contenttype IFF this is available
                if contenttype:
                    T = contenttype.get_type(location)
                    actual_type = T.filetype_file.lower()
                    return any(ft in actual_type for ft in filetypes)

    @classmethod
    def parse(cls, location, package_only=False):
        """
        Yield one or more PackageData objects given a package data file at
        ``location``.

        Subclasses must implement and are responsible for returning proper
        computed license fields and list of resources and files.

        If `package_only`, skip the license/copyright detection on extracted
        license/copyright data.
        """
        raise NotImplementedError

    @classmethod
    def assemble(cls, package_data, resource, codebase, package_adder=add_to_package):
        """
        Given a ``package_data`` PackageData found in the ``resource`` datafile
        of the ``codebase``, assemble package their files and dependencies
        from one or more datafiles.

        Update ``codebase`` Resources with the package they are for, using the
        function ``package_adder`` to associate Resources to the Package they
        are part of.

        Yield items that can be of these types:

        - a Package to add to top-level packages with its list of Files.
        - Resources that have been handled --such as this datafiles-- that should
          not be further processed,
        - a Dependency to add to top-level dependencies

        Package items must be yielded before Dependency or Resource items. This
        is to ensure that a Package is created before we associate a Resource or
        Dependency to a Package. This is particulary important in the case where
        we are calling the `assemble()` method outside of the scancode-toolkit
        context.

        The approach is to find and process all the neighboring related datafiles
         to this datafile at once.

        The default implementation handles this datafile only:

        - It does not include other related datafiles and manifests.
        - It considers only this datafile as a package file
        - It returns only this datafile resource as having been processed

        Subclasses should override to implement more complex cases where
        multiple datafiles are combined and some files can be ignored.
        """
        datafile_path = resource.path
        # do we have enough to create a package?
        if package_data.purl:
            package = Package.from_package_data(
                package_data=package_data,
                datafile_path=datafile_path,
            )
            package_uid = package.package_uid

            package.populate_license_fields()

            yield package

            cls.assign_package_to_resources(
                package=package,
                resource=resource,
                codebase=codebase,
                package_adder=package_adder,
            )
        else:
            # we have no package, so deps are not for a specific package uid
            package_uid = None

        # in all cases yield possible dependencies
        dependent_packages = package_data.dependencies
        if dependent_packages:
            yield from Dependency.from_dependent_packages(
                dependent_packages=dependent_packages,
                datafile_path=datafile_path,
                datasource_id=package_data.datasource_id,
                package_uid=package_uid,
            )
        # we yield this as we do not want this further processed
        yield resource

    @classmethod
    def assign_package_to_resources(cls, package, resource, codebase, package_adder=add_to_package):
        """
        Set the "for_packages" attributes to ``package`` given a
        starting ``resource`` in the ``codebase``.

        This default implementation  assigns the package to the whole
        ``resource`` tree. Since ``resource`` is a file by default, this means
        that only the datafile ``resource`` is assigned to the ``package`` by
        default.

        Called only when using the default assemble() implementation.
        Subclass can override as needed to assign a package to its files.
        """
        # NOTE: we do not attach files to the Package level. Instead we
        # update `for_packages` of a codebase resource.
        package_uid = package.package_uid
        if resource.path.endswith("-extract"):
            archive_resource = resource.extracted_from(codebase)
            if archive_resource:
                package_adder(package_uid, archive_resource, codebase)

        if resource and package_uid:
            package_adder(package_uid, resource, codebase)
            for res in resource.walk(codebase):
                package_adder(package_uid, res, codebase)

    @classmethod
    def assign_package_to_parent_tree(cls, package, resource, codebase, package_adder=add_to_package):
        """
        Set the "for_packages" attributes to ``package``  for the whole
        resource tree of the parent of a ``resource`` object in the
        ``codebase``. If codebase doesn't have a parent, just set the
        attribute for that resource only.

        This is a convenience method that subclasses can reuse when overriding
        `assign_package_to_resources()`
        """
        if resource.has_parent():
            parent = resource.parent(codebase)
            cls.assign_package_to_resources(package, parent, codebase, package_adder)
        else:
            cls.assign_package_to_resources(package, resource, codebase, package_adder)

    @classmethod
    def assemble_from_many(
        cls,
        pkgdata_resources,
        codebase,
        package_adder=add_to_package,
        relaxed_purl_comparision=False,
        parent_resource=None,
    ):
        """
        Yield Package, Resources or Dependency given a ``pkgdata_resources``
        list of tuple (PackageData, Resource) in ``codebase``.

        Create a Package from the first package_data item. Update this package
        with other items. Assign to this Package the file tree from the parent
        of the first resource item.

        Because of this, set the order of ``pkgdata_resources``  items carefully.

        This is a convenience method that subclasses can reuse when overriding
        `assemble()`

        Like in ``DatafileHandler.assemble()``, Package items must be yielded
        before Dependency or Resource items. This is to ensure that a Package is
        created before we associate a Resource or Dependency to a Package. This
        is particulary important in the case where we are calling the
        ``assemble()`` method outside of the scancode-toolkit context, as
        ``assemble()`` can call ``assemble_from_many()``.

        NOTE: ATTENTION!: this may not work well for datafile that yield
        multiple PackageData for unrelated Packages
        """
        package = None
        package_uid = None
        base_resource = None
        if parent_resource:
            base_resource = parent_resource

        # process each package in sequence. The first item creates a package and
        # thereafter we create new packages to update the old packages
        # We are saving the Packages, Dependencies, and Resources in lists until
        # after we go through `pkgdata_resources` for all Package data, then we
        # yield Packages, then Dependencies, then Resources.
        dependencies = []
        resources = []
        resources_from_package = []
        packages_by_purl = {}

        for package_data, resource in pkgdata_resources:
            if not base_resource:
                base_resource = resource

            compatible_package = get_compatible_package(
                package_data=package_data,
                packages_by_purl=packages_by_purl,
                relaxed_purl_comparision=True,
            )
            if package_data.purl and not compatible_package:
                package = Package.from_package_data(
                    package_data=package_data,
                    datafile_path=resource.path,
                )
                package_uid = package.package_uid
                packages_by_purl[package.purl] = package

            elif compatible_package:
                package = compatible_package
                package.update(
                    package_data=package_data,
                    datafile_path=resource.path,
                    relaxed_purl_comparision=relaxed_purl_comparision,
                )
                package_uid = package.package_uid

            if package_uid:
                resources_from_package.append((package_uid, resource,))

            # in all cases yield possible dependencies
            dependent_packages = package_data.dependencies
            if dependent_packages:
                p_deps = Dependency.from_dependent_packages(
                    dependent_packages=dependent_packages,
                    datafile_path=resource.path,
                    datasource_id=package_data.datasource_id,
                    package_uid=package_uid,
                )
                dependencies.extend(list(p_deps))

            # we yield this as we do not want this further processed
            resources.append(resource)

        # Yield Packages, Dependencies, and Resources
        for package in packages_by_purl.values():
            package.populate_license_fields()
            yield package
        yield from dependencies

        # Associate Package to Resources and yield them
        for resource in resources:
            package_adder(package_uid, resource, codebase)
            yield resource

        for package_uid, resource in resources_from_package:
            package_adder(package_uid, resource, codebase)
            yield resource

        # the whole parent subtree of the base_resource is for this package
        if package_uid:
            for res in base_resource.walk(codebase):
                package_adder(package_uid, res, codebase)
                yield res
            if parent_resource:
                package_adder(package_uid, parent_resource, codebase)
                yield parent_resource

    @classmethod
    def assemble_from_many_datafiles(
        cls,
        datafile_name_patterns,
        directory,
        codebase,
        package_adder=add_to_package,
    ):
        """
        Assemble Package and Dependency from package data of the datafiles found
        in multiple ``datafile_name_patterns`` name patterns (case- sensitive)
        found in the ``directory`` Resource.

        Create a Package from the first package data item. Update this package
        with other items. Assign to this Package the file tree from the parent
        of the first resource item.

        Because of this, set the order of ``datafile_name_patterns`` items carefully.

        This is a convenience method that subclasses can reuse when overriding
        `assemble()`

        NOTE: ATTENTION!: this will not work well for datafile that yields
        multiple PackageData for unrelated Packages.
        """
        if TRACE:
            logger_debug(f'assemble_from_many_datafiles: datafile_name_patterns: {datafile_name_patterns!r}')

        if not codebase.has_single_resource:
            siblings = list(directory.children(codebase))
        else:
            if directory:
                siblings = [directory]
            else:
                siblings = []

        pkgdata_resources = []

        # we iterate on datafile_name_patterns because their order matters
        for datafile_name_pattern in datafile_name_patterns:
            for sibling in siblings:
                if fnmatchcase(sibling.name, datafile_name_pattern):
                    for package_data in sibling.package_data:
                        package_data = PackageData.from_dict(package_data)
                        pkgdata_resources.append((package_data, sibling,))

        if pkgdata_resources:
            if TRACE:
                logger_debug(f' assemble_from_many_datafiles: pkgdata_resources: {pkgdata_resources!r}')
            yield from cls.assemble_from_many(
                pkgdata_resources=pkgdata_resources,
                codebase=codebase,
                package_adder=package_adder,
            )

    @classmethod
    def assemble_from_many_datafiles_in_directory(
        cls,
        datafile_name_patterns,
        directory,
        codebase,
        package_adder=add_to_package,
        relaxed_purl_comparision=False,
        parent_resource=None,
    ):
        """
        Assemble Package and Dependency from package data of the datafiles found
        in multiple ``datafile_name_patterns`` name patterns (case- sensitive)
        found in the ``directory`` Resource among it's children and descendants.

        Create a Package from the first package data item. Update this package
        with other items. Assign to this Package the file tree from the parent
        of the first resource item.

        Because of this, set the order of ``datafile_name_patterns`` items carefully.

        This is a convenience method that subclasses can reuse when overriding
        `assemble()`

        NOTE: ATTENTION!: this will not work well for datafile that yields
        multiple PackageData for unrelated Packages.
        """
        if TRACE:
            logger_debug(f'assemble_from_many_datafiles: directory: {directory} datafile_name_patterns: {datafile_name_patterns!r}')

        if not codebase.has_single_resource:
            resources = [
                resource
                for resource in directory.walk(codebase)
                if resource.is_file
            ]
        else:
            if resources:
                resources = [directory]
            else:
                resources = []

        pkgdata_resources = []

        # we iterate on datafile_name_patterns because their order matters
        for datafile_name_pattern in datafile_name_patterns:
            for resource in resources:
                if fnmatchcase(resource.path, datafile_name_pattern):
                    for package_data in resource.package_data:
                        package_data = PackageData.from_dict(package_data)
                        pkgdata_resources.append((package_data, resource,))

        if pkgdata_resources:
            if TRACE:
                logger_debug(f' assemble_from_many_datafiles: pkgdata_resources: {pkgdata_resources!r}')
            yield from cls.assemble_from_many(
                pkgdata_resources=pkgdata_resources,
                codebase=codebase,
                package_adder=package_adder,
                relaxed_purl_comparision=relaxed_purl_comparision,
                parent_resource=parent_resource,
            )

    @classmethod
    def create_default_package_data(cls, **kwargs):
        """
        Return an empty PackageData using default values and the provided kwargs.
        """
        return PackageData(
            datasource_id=cls.datasource_id,
            type=cls.default_package_type,
            primary_language=cls.default_primary_language,
            **kwargs,
        )

    @classmethod
    def populate_license_fields(cls, package_data):
        """
        Run license detection on extracted_license_statement for a PackageData
        object, and add the declared_license_expression (and the spdx expression)
        and corresponding LicenseDetection data.
        """
        if not package_data.declared_license_expression and package_data.extracted_license_statement:

            package_data.license_detections, package_data.declared_license_expression = \
                cls.get_license_detections_and_expression(package_data)

            package_data.declared_license_expression_spdx = get_declared_license_expression_spdx(
                declared_license_expression=package_data.declared_license_expression
            )

            if TRACE:
                logger_debug(
                    f"DatafileHandler: populate_license_fields:"
                    f"extracted_license_statement: {package_data.extracted_license_statement}"
                    f"declared_license_expression: {package_data.declared_license_expression}"
                    f"license_detections: {package_data.license_detections}"
                )

        if package_data.extracted_license_statement and not isinstance(package_data.extracted_license_statement, str):
            package_data.extracted_license_statement = repr(package_data.extracted_license_statement)

    @classmethod
    def get_top_level_resources(cls, manifest_resource, codebase):
        """
        Yield Resources that are considered top-level for a Package type.

        The default implementation yields the manifest resource itself
        (which is authoritative package-level metadata and should always
        participate in top-level classification) and sibling files that
        are likely legal or readme files, using the same classification
        heuristics as set_classification_flags().

        Subclasses can override for ecosystem-specific layouts (e.g.,
        Maven META-INF structures).
        """
        from summarycode.classify import check_resource_name_start_and_end
        from summarycode.classify import LEGAL_STARTS_ENDS
        from summarycode.classify import README_STARTS_ENDS

        yield manifest_resource
        if manifest_resource.has_parent():
            parent = manifest_resource.parent(codebase)
            if parent:
                for sibling in parent.children(codebase):
                    if not sibling.is_file:
                        continue
                    if sibling.path == manifest_resource.path:
                        continue
                    if check_resource_name_start_and_end(sibling, LEGAL_STARTS_ENDS):
                        yield sibling
                    elif check_resource_name_start_and_end(sibling, README_STARTS_ENDS):
                        yield sibling

    @classmethod
    def validate(cls):
        """
        Validate this class.
        Raise ImproperlyConfiguredDatafileHandler exception on errors.
        """

        did = cls.datasource_id
        if not did:
            raise ImproperlyConfiguredDatafileHandler(
                f'The handler {cls!r} has an empty datasource_id {did!r}.')

        DATASOURCE_TYPES = 'app', 'sys', 'info',
        dfs = cls.datasource_type
        if dfs not in DATASOURCE_TYPES:
            raise ImproperlyConfiguredDatafileHandler(
                f'The handler {did!r} : {cls!r} has an invalid '
                f'datasource_type: {dfs!r}: must be one of {DATASOURCE_TYPES!r}.'
            )

        oses = 'linux', 'win', 'max', 'freebsd',
        soses = cls.supported_oses
        if soses and not all(s in oses for s in soses):
            raise ImproperlyConfiguredDatafileHandler(
                f'The handler {cls.datasource_id!r} : {cls!r} has invalid '
                f'supported_oses: {soses!r}: must be empty or among {oses!r}'
            )


class ImproperlyConfiguredDatafileHandler(Exception):
    """ScanCode Package Datafile Handler is not properly configured"""
    pass


class NonAssemblableDatafileHandler(DatafileHandler):
    """
    A handler with a default implementation of an assemble method doing nothing, e.g.,
    it will not alone trigger the creation of a top-level Package.
    """

    @classmethod
    def assemble(cls, package_data, resource, codebase, package_adder):
        return []


def build_package_uid(purl):
    """
    Return a purl string with a UUID qualifier given a ``purl`` string .
    """
    purl = PackageURL.from_string(purl)
    purl.qualifiers['uuid'] = str(uuid.uuid4())
    return str(purl)


def build_purl(mapping):
    """
    Return a PackageURL from a ``mapping`` or None if essential type and name
    fields are missing.
    """
    ptype = mapping.get('type')
    name = mapping.get('name')
    if not ptype or not name:
        return

    namespace = mapping.get('namespace')
    version = mapping.get('version')
    qualifiers = mapping.get('qualifiers') or {}
    subpath = mapping.get('subpath')
    return PackageURL(
        type=ptype,
        namespace=namespace,
        name=name,
        version=version,
        qualifiers=qualifiers,
        subpath=subpath,
    )


@attr.attributes(slots=True)
class Package(PackageData):
    """
    Top-level package instance assembled from parsed package data collected
    from one or more data files such as manifests or lockfiles.
    """

    package_uid = String(
        label='Package unique id',
        help='A unique identifier for this package instance.'
             'Consists of the package purl with a UUID qualifier.'
    )

    datafile_paths = List(
        item_type=str,
        label='List of datafile paths',
        help='List of datafile paths used to create this package.'
    )

    datasource_ids = List(
        item_type=str,
        label='datasource ids',
        help='List of the datasource ids used to create this package.'
    )

    def __attrs_post_init__(self, *args, **kwargs):
        if not self.purl:
            self.purl = self.set_purl()
        if not self.package_uid:
            self.package_uid = build_package_uid(self.purl)

    def to_dict(self):
        return super().to_dict(with_details=False)

    def to_package_data(self):
        mapping = super().to_dict(with_details=True)
        mapping.pop('package_uid', None)
        mapping.pop('datafile_paths', None)
        mapping.pop('datasource_ids', None)
        return PackageData.from_dict(mapping)

    @classmethod
    def from_package_data(cls, package_data, datafile_path=None, package_only=False):
        """
        Return a Package from a ``package_data`` PackageData object
        or mapping. Or None.
        """
        if isinstance(package_data, PackageData):
            package_data_mapping = package_data.to_dict()
            dsid = package_data.datasource_id
        elif isinstance(package_data, dict):
            # make a copy
            package_data_mapping = dict(package_data.items())
            dsid = package_data['datasource_id']
        elif package_data:
            raise Exception(f'Invalid type: {package_data!r}', package_data)

        package_data_mapping['datasource_ids'] = [dsid]

        if datafile_path:
            package_data_mapping['datafile_paths'] = [datafile_path]
            license_detections = package_data_mapping.get('license_detections', [])
            for detection in license_detections:
                for license_match in detection['matches']:
                    if not license_match['from_file']:
                        license_match['from_file'] = datafile_path

        package = cls.from_dict(package_data_mapping)

        if not package.package_uid:
            package.package_uid = build_package_uid(package.purl)

        if not package_only:
            package.populate_license_fields()
            package.populate_holder_field()

        return package

    @classmethod
    def from_dict(cls, mapping):
        """
        Return an instance of Package built from a ``mapping`` of native Python
        data, typically a PackageData-like ``mapping``. Return None if there are
        not enough data to form a PackageURL from this data.

        See PackageData.from_dict() for other details.
        """
        if build_purl(mapping):
            return super().from_dict(mapping)

    def is_compatible(self, package_data, include_qualifiers=True):
        """
        Return True if the ``package_data`` PackageData is compatible with
        this Package, e.g. it is about the same package.
        """
        return (
            self.type == package_data.type
            and self.namespace == package_data.namespace
            and self.name == package_data.name
            and self.version == package_data.version
            and (include_qualifiers and self.qualifiers == package_data.qualifiers)
            and self.subpath == package_data.subpath
            and self.primary_language == package_data.primary_language
        )

    def update(
        self,
        package_data,
        datafile_path,
        check_compatible=True,
        replace=False,
        include_version=True,
        include_qualifiers=False,
        include_subpath=False,
        relaxed_purl_comparision=False,
        default_relation='AND',
        licensing=Licensing(),
    ):
        """
        Update this Package with data from the ``package_data`` PackageData.

        If a field does not have a value and the ``package_data`` field has a
        value, set this package field to the ``package_data`` field value.

        If there is a value on both side, update the value according to the
        ``replace`` flag.

        If ``replace`` is True, replace a value with the ``package_data`` value.
        Otherwise existing, non-empty values are left unchanged.

        List of values are merged, keeping the original order and avoiding duplicates.

        Return True if update is successful.

        Return False if there is a type, name or version mismatch between this
        package and the provided ``package_data``
        """
        if not package_data:
            return

        if isinstance(package_data, dict):
            package_data = PackageData.from_dict(package_data)

        if check_compatible and not is_compatible(
            purl1=self,
            purl2=package_data,
            include_version=include_version,
            include_qualifiers=include_qualifiers,
            include_subpath=include_subpath,
            relaxed_purl_comparision=relaxed_purl_comparision,
            pname_match=does_pname_match(self, package_data),
        ):
            if TRACE_UPDATE:
                logger_debug(f'update: skipping: {self.purl} is not compatible with: {package_data.purl}')
            return False

        # always append these new items
        self.datasource_ids.append(package_data.datasource_id)
        self.datafile_paths.append(datafile_path)

        existing = self.to_package_data().to_dict()
        new_package_data = package_data.to_dict()

        # update for these means combining lists of items from both sides
        list_fields = set([
            'parties',
            'dependencies',
            'file_references',
        ])

        license_modified = False
        for name, value in existing.items():
            new_value = new_package_data.get(name)
            if not new_value:
                if TRACE_UPDATE: logger_debug(f'  No new value: {name!r}: skipping')
                continue

            if TRACE_UPDATE:
                logger_debug(f'update: {name!r}={value!r} with new_value: {new_value!r}')

            if not value:
                if TRACE_UPDATE: logger_debug('  set existing value to new')
                setattr(self, name, new_value)
                continue

            if replace:
                if TRACE_UPDATE: logger_debug('  replace existing value to new')
                setattr(self, name, new_value)
                continue

            # here we do not replace... but we still merge lists/mappings
            if name == 'extra_data':
                value.update(new_value)

            if 'license_detections' in name:
                license_modified = True
                license_keys = licensing.license_keys(
                    expression=new_package_data.get("declared_license_expression"),
                    unique=True,
                )
                if name == 'license_detections' and len(license_keys) > 1:
                    setattr(self, 'other_license_detections', new_value)
                else:
                    merged = value + new_value
                    setattr(self, name, merged)

            if name in list_fields:
                if TRACE_UPDATE: logger_debug('  merge lists of values')
                merged = merge_sequences(list1=value, list2=new_value)
                setattr(self, name, merged)

            elif TRACE_UPDATE and value != new_value:
                if TRACE_UPDATE: logger_debug('  skipping update: no replace')

        if license_modified:
            self.refresh_license_expressions(default_relation=default_relation)

        return True

    def refresh_license_expressions(self, default_relation='AND'):
        if self.license_detections:
            self.declared_license_expression = str(combine_expressions(
                    expressions=[
                        detection["license_expression"]
                        for detection in self.license_detections
                    ],
                    relation=default_relation,
            ))
            self.declared_license_expression_spdx = get_declared_license_expression_spdx(
                declared_license_expression=self.declared_license_expression,
            )

        if self.other_license_detections:
            self.other_license_expression = str(combine_expressions(
                expressions=[
                    detection["license_expression"]
                    for detection in self.other_license_detections
                ],
                relation=default_relation,
            ))
            self.other_license_expression_spdx = get_declared_license_expression_spdx(
                declared_license_expression=self.other_license_expression,
            )

    def get_packages_files(self, codebase):
        """
        Yield all the Resource of this package found in codebase.
        """
        package_uid = self.package_uid
        if package_uid:
            for resource in codebase.walk():
                if package_uid in resource.for_packages:
                    yield resource


# In certain cases package manifests should be assembled even if
# the PURLs are slightly different
compatible_types = {
    "maven": "jar",
    "jar": "maven",
}


def is_compatible(
    purl1,
    purl2,
    include_version=True,
    include_qualifiers=True,
    include_subpath=True,
    relaxed_purl_comparision=False,
    pname_match=False,
):
    """
    Return True if the ``purl1`` PackageURL-like object is compatible with
    the ``purl2`` PackageURL-like object, e.g. it is about the same package.
    PackageData objects are PackageURL-like.

    For example::
    >>> p1 = PackageURL.from_string('pkg:deb/libncurses5@6.1-1ubuntu1.18.04?arch=arm64')
    >>> p2 = PackageURL.from_string('pkg:deb/libncurses5@6.1-1ubuntu1.18.04')
    >>> p3 = PackageURL.from_string('pkg:deb/libssl')
    >>> p4 = PackageURL.from_string('pkg:deb/libncurses5')
    >>> p5 = PackageURL.from_string('pkg:deb/libncurses5@6.1-1ubuntu1.18.04?arch=arm64#/sbin')
    >>> is_compatible(p1, p2)
    False
    >>> is_compatible(p1, p2, include_qualifiers=False)
    True
    >>> is_compatible(p1, p4)
    False
    >>> is_compatible(p1, p4, include_version=False, include_qualifiers=False)
    True
    >>> is_compatible(p3, p4)
    False
    >>> is_compatible(p1, p5)
    False
    >>> is_compatible(p1, p5, include_subpath=False)
    True
    """
    is_compatible_purl = (
        purl1.type == purl2.type
        and purl1.namespace == purl2.namespace
        and purl1.name == purl2.name
    )
    if relaxed_purl_comparision:
        is_compatible_type = (
            purl1.type in compatible_types
            and purl2.type == compatible_types.get(purl1.type)
        )
        is_compatible = (
            is_compatible_purl or (is_compatible_type and pname_match) or
            (is_compatible_type and purl1.type != purl2.type and purl1.namespace == purl2.namespace)
        )
    else:
        is_compatible = is_compatible_purl

    if include_version:
        is_compatible = is_compatible and (purl1.version == purl2.version)

    if include_qualifiers:
        is_compatible = is_compatible and (purl1.qualifiers == purl2.qualifiers)

    if include_subpath:
        is_compatible = is_compatible and (purl1.subpath == purl2.subpath)

    return is_compatible


def get_compatible_package(
    package_data,
    packages_by_purl,
    include_version=True,
    include_qualifiers=True,
    include_subpath=True,
    relaxed_purl_comparision=False,
):
    if not package_data.purl:
        return

    for purl_to_compare, package in packages_by_purl.items():
        if is_compatible(
            purl1=PackageURL.from_string(purl_to_compare),
            purl2=PackageURL.from_string(package_data.purl),
            include_version=include_version,
            include_qualifiers=include_qualifiers,
            include_subpath=include_subpath,
            relaxed_purl_comparision=relaxed_purl_comparision,
            pname_match=does_pname_match(package, package_data),
        ):
            return package


def does_pname_match(package1, package2):
    pname1 = package1.extra_data.get("pname")
    pname2 = package2.extra_data.get("pname")
    if pname1 and pname2 and pname1 == pname2:
        return True

    return False

@attr.attributes(slots=True)
class PackageWithResources(Package):
    """
    A Package with Resources.
    """

    resources = List(
        item_type=Resource,
        label='List of Resources',
        help='List of Resources for this package.',
    )

    def to_dict(self):
        package_data = super().to_dict()
        package_data['resources'] = [resource.to_dict() for resource in self.resources]
        return package_data


def get_files_for_packages(codebase):
    """
    Yield tuple of (Resource, package_uid) for all resources in codebase that are
    for a package.
    """
    for resource in codebase.walk():
        for package_uid in resource.for_packages:
            yield resource, package_uid


def merge_sequences(list1, list2, **kwargs):
    """
    Return a new list of model objects merging the lists ``list1`` and
    ``list2`` keeping the original ``list1`` order and discarding
    duplicates.
    """
    list1 = list1 or []
    list2 = list2 or []
    merged = []
    existing = set()
    for item in list1 + list2:
        try:
            if hasattr(item, 'to_tuple'):
                key = item.to_tuple(**kwargs)
            else:
                key = to_tuple(kwargs)

        except Exception as e:
            raise Exception(f'Failed to merge sequences: {item}', f'kwargs: {kwargs}') from e

        if not key in existing:
            merged.append(item)
            existing.add(key)
    return merged
