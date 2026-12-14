#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#
import os
import sys
import uuid
from datetime import datetime
from io import BytesIO
from io import StringIO


from license_expression import Licensing
from commoncode.cliutils import OUTPUT_GROUP
from commoncode.cliutils import PluggableCommandLineOption
from commoncode.fileutils import file_name
from commoncode.fileutils import parent_directory
from commoncode.text import python_safe_name
from spdx_tools.spdx.formats import FileFormat
from spdx_tools.spdx.model import SpdxNoAssertion
from spdx_tools.spdx.model import Version
from spdx_tools.spdx.model import CreationInfo
from spdx_tools.spdx.model import Actor
from spdx_tools.spdx.model import ActorType
from spdx_tools.spdx.model import Document
from spdx_tools.spdx.model import Package
from spdx_tools.spdx.model import File
from spdx_tools.spdx.model import Checksum
from spdx_tools.spdx.model import ChecksumAlgorithm
from spdx_tools.spdx.model import ExtractedLicensingInfo
from spdx_tools.spdx.model import SpdxNone
from spdx_tools.spdx.model import Relationship
from spdx_tools.spdx.model import RelationshipType
from spdx_tools.spdx.spdx_element_utils import calculate_package_verification_code
from spdx_tools.spdx.writer.json.json_writer import write_document_to_stream as write_json
from spdx_tools.spdx.writer.rdf.rdf_writer import write_document_to_stream as write_rdf
from spdx_tools.spdx.writer.tagvalue.tagvalue_writer import write_document_to_stream as write_tagvalue
from spdx_tools.spdx.writer.xml.xml_writer import write_document_to_stream as write_xml
from spdx_tools.spdx.writer.yaml.yaml_writer import write_document_to_stream as write_yaml

from formattedcode import FileOptionType
from licensedcode.detection import get_matches_from_detection_mappings
from plugincode.output import output_impl
from plugincode.output import OutputPlugin
import scancode_config

SPDX_WRITERS = {
    FileFormat.TAG_VALUE: (write_tagvalue, StringIO),
    FileFormat.RDF_XML: (write_rdf, BytesIO),
    FileFormat.JSON: (write_json, StringIO),
    FileFormat.XML: (write_xml, StringIO),
    FileFormat.YAML: (write_yaml, StringIO),
}

# Tracing flags
TRACE = False
TRACE_DEEP = False


def logger_debug(*args):
    pass


if TRACE or TRACE_DEEP:
    import logging

    logger = logging.getLogger(__name__)
    logging.basicConfig(stream=sys.stdout)
    logger.setLevel(logging.DEBUG)

    def logger_debug(*args):
        return logger.debug(
            ' '.join(isinstance(a, str) and a or repr(a) for a in args)
        )

"""
Output plugins to write scan results in SPDX format.
"""

@output_impl
class SpdxTvOutput(OutputPlugin):

    options = [
        PluggableCommandLineOption(('--spdx-tv',),
            type=FileOptionType(mode='w', encoding='utf-8', lazy=True),
            metavar='FILE',
            default=None,
            help='Write scan output as SPDX Tag/Value to FILE.',
            help_group=OUTPUT_GROUP,
            sort_order=70,
        )
    ]

    def is_enabled(self, spdx_tv, **kwargs):
        return spdx_tv

    def process_codebase(self, codebase, spdx_tv, **kwargs):
        _process_codebase(
            spdx_plugin=self,
            codebase=codebase,
            input_path=kwargs.get('input', ''),
            output_file=spdx_tv,
            output_format=FileFormat.TAG_VALUE,
            **kwargs
        )


@output_impl
class SpdxRdfOutput(OutputPlugin):

    options = [
        PluggableCommandLineOption(('--spdx-rdf',),
            type=FileOptionType(mode='w', encoding='utf-8', lazy=True),
            metavar='FILE',
            default=None,
            help='Write scan output as SPDX RDF to FILE.',
            help_group=OUTPUT_GROUP,
            sort_order=70,
        )
    ]

    def is_enabled(self, spdx_rdf, **kwargs):
        return spdx_rdf

    def process_codebase(self, codebase, spdx_rdf, **kwargs):
        _process_codebase(
            spdx_plugin=self,
            codebase=codebase,
            input_path=kwargs.get('input', ''),
            output_file=spdx_rdf,
            output_format=FileFormat.RDF_XML,
            **kwargs
        )


@output_impl
class SpdxJsonOutput(OutputPlugin):

    options = [
        PluggableCommandLineOption(('--spdx-json',),
            type=FileOptionType(mode='w', encoding='utf-8', lazy=True),
            metavar='FILE',
            default=None,
            help='Write scan output as SPDX JSON to FILE.',
            help_group=OUTPUT_GROUP,
            sort_order=70,
        )
    ]

    def is_enabled(self, spdx_json, **kwargs):
        return spdx_json

    def process_codebase(self, codebase, spdx_json, **kwargs):
        _process_codebase(
            spdx_plugin=self,
            codebase=codebase,
            input_path=kwargs.get('input', ''),
            output_file=spdx_json,
            output_format=FileFormat.JSON,
            **kwargs
        )


@output_impl
class SpdxXmlOutput(OutputPlugin):

    options = [
        PluggableCommandLineOption(('--spdx-xml',),
            type=FileOptionType(mode='w', encoding='utf-8', lazy=True),
            metavar='FILE',
            default=None,
            help='Write scan output as SPDX XML to FILE.',
            help_group=OUTPUT_GROUP,
            sort_order=70,
        )
    ]

    def is_enabled(self, spdx_xml, **kwargs):
        return spdx_xml

    def process_codebase(self, codebase, spdx_xml, **kwargs):
        _process_codebase(
            spdx_plugin=self,
            codebase=codebase,
            input_path=kwargs.get('input', ''),
            output_file=spdx_xml,
            output_format=FileFormat.XML,
            **kwargs
        )


@output_impl
class SpdxYamlOutput(OutputPlugin):

    options = [
        PluggableCommandLineOption(('--spdx-yaml',),
            type=FileOptionType(mode='w', encoding='utf-8', lazy=True),
            metavar='FILE',
            default=None,
            help='Write scan output as SPDX YAML to FILE.',
            help_group=OUTPUT_GROUP,
            sort_order=70,
        )
    ]

    def is_enabled(self, spdx_yaml, **kwargs):
        return spdx_yaml

    def process_codebase(self, codebase, spdx_yaml, **kwargs):
        _process_codebase(
            spdx_plugin=self,
            codebase=codebase,
            input_path=kwargs.get('input', ''),
            output_file=spdx_yaml,
            output_format=FileFormat.YAML,
            **kwargs
        )


def _process_codebase(
    spdx_plugin,
    codebase,
    input_path,
    output_file,
    output_format=FileFormat.TAG_VALUE,
    **kwargs,
):
    check_sha1(codebase)
    files = spdx_plugin.get_files(codebase, **kwargs)
    header = codebase.get_or_create_current_header()
    tool_name = header.tool_name
    tool_version = header.tool_version
    notice = header.notice
    package_name = build_package_name(input_path)

    write_spdx(
        codebase=codebase,
        output_file=output_file,
        files=files,
        tool_name=tool_name,
        tool_version=tool_version,
        notice=notice,
        package_name=package_name,
        output_format=output_format,
    )


def build_package_name(input_path):
    """
    Return a package name built from an ``input_path`` path.

    """
    if input_path:
        absinput = absinput = os.path.abspath(input_path)
        if  os.path.isfile(absinput):
            input_path = parent_directory(absinput)
        return python_safe_name(file_name(input_path))

    return 'scancode-toolkit-analyzed-package'


def check_sha1(codebase):
    has_sha1 = hasattr(codebase.root, 'sha1')
    if not has_sha1:
        import click

        click.secho(
            'WARNING: Files are missing a SHA1 attribute. '
            'Incomplete SPDX document created.',
            err=True,
            fg='red',
        )


def write_spdx(
    codebase,
    output_file,
    files,
    tool_name,
    tool_version,
    notice,
    package_name='',
    download_location=SpdxNoAssertion(),
    output_format=FileFormat.TAG_VALUE,
    spdx_version = (2, 2),
    with_notice_text=False,
):
    """
    Write scan output as SPDX to ``output_file`` file-like
    object using the ``files`` list of scanned file data.

    Use ``output_format`` to select the SPDX output format.

    Use the ``notice`` string as a notice included in a document comment.
    Include the ``tool_name`` and ``tool_version`` to indicate which tool is
    producing this SPDX document.
    Use ``package_name`` as a Package name and as a namespace prefix base.
    """
    from licensedcode import cache
    licenses = cache.get_licenses_db()
    licensing = Licensing()

    ns_prefix = '_'.join(package_name.lower().split())
    comment = notice + f'\nSPDX License List: {scancode_config.spdx_license_list_version}'

    version_major, version_minor = scancode_config.spdx_license_list_version.split(".")
    spdx_license_list_version = Version(major=version_major, minor=version_minor)

    tool_name = tool_name or 'ScanCode'
    creator = Actor(ActorType.TOOL, f'{tool_name} {tool_version}')

    creation_info = CreationInfo(
        spdx_id="SPDXRef-DOCUMENT",
        spdx_version=f"SPDX-{spdx_version[0]}.{spdx_version[1]}",
        data_license='CC0-1.0',
        document_comment=comment,
        document_namespace=f'http://spdx.org/spdxdocs/{ns_prefix}-{uuid.uuid4()}',
        license_list_version=spdx_license_list_version,
        name='SPDX Document created by ScanCode Toolkit',
        creators=[creator],
        created=datetime.now(),
    )


    package_id = '001'
    package = Package(
        name=package_name,
        download_location=download_location,
        spdx_id=f'SPDXRef-{package_id}',
    )

    doc = Document(
        creation_info=creation_info,
        packages=[package],
    )

    # Use a set of unique copyrights for the package.
    package_copyright_texts = set()

    all_files_have_no_license = True
    all_files_have_no_copyright = True

    # FIXME: this should walk the codebase instead!!!
    for sid, file_data in enumerate(files, 1):

        # Skip directories.
        if file_data.get('type') != 'file':
            continue

        # Set a relative file name as that is what we want in
        # SPDX output (with explicit leading './').
        name = './' + file_data.get('path')

        if file_data.get('file_type') == 'empty':
            checksum = Checksum(ChecksumAlgorithm.SHA1, "da39a3ee5e6b4b0d3255bfef95601890afd80709")
        else:
            # FIXME: this sets the checksum of a file to the empty string hash if unknown; tracked in https://github.com/nexB/scancode-toolkit/issues/3453
            checksum = Checksum(ChecksumAlgorithm.SHA1, file_data.get('sha1') or 'da39a3ee5e6b4b0d3255bfef95601890afd80709')

        file_entry = File(
            spdx_id=f'SPDXRef-{sid}',
            name=name,
            checksums=[checksum]
        )

        file_license_detections = file_data.get('license_detections')
        license_matches = get_matches_from_detection_mappings(file_license_detections)
        if license_matches:
            all_files_have_no_license = False
            # Licenses detected in this file, in the order they appear.
            # A license exception is never emitted on its own: the SPDX
            # specification only allows an exception on the right-hand side
            # of a WITH expression, so an exception is combined with the
            # closest preceding license detected in the same file instead.
            # See https://github.com/aboutcode-org/scancode-toolkit/issues/5546
            file_licenses = []
            # SPDX id of the closest preceding non-exception license in this
            # file, used to attach a following exception with WITH.
            last_license_spdx_id = None
            for match in license_matches:
                file_license_expression = match["license_expression"]
                file_license_keys = licensing.license_keys(
                    expression=file_license_expression,
                    unique=True
                )
                for license_key in file_license_keys:
                    file_license = licenses.get(license_key)
                    license_key = file_license.key

                    spdx_id = file_license.spdx_license_key
                    if not spdx_id:
                        spdx_id = f'LicenseRef-scancode-{license_key}'
                    is_license_ref = spdx_id.lower().startswith('licenseref-')

                    if is_license_ref:
                        text = match.get('matched_text')
                        # FIXME: replace this with the licensedb URL
                        comment = (
                            f'See details at https://github.com/nexB/scancode-toolkit'
                            f'/blob/develop/src/licensedcode/data/licenses/{license_key}.LICENSE\n'
                        )
                        extracted_license = ExtractedLicensingInfo(
                            license_id=spdx_id,
                            # always set some text, even if we did not extract the
                            # matched text
                            extracted_text=text if text else comment,
                            license_name=file_license.short_name,
                            comment=comment,
                        )
                        doc.extracted_licensing_info.append(extracted_license)

                    if file_license.is_exception and last_license_spdx_id:
                        # Combine the exception with the closest preceding
                        # license using WITH rather than emitting the
                        # exception as a standalone license, which is
                        # invalid SPDX.
                        spdx_license = licensing.parse(
                            f'{last_license_spdx_id} WITH {spdx_id}'
                        )
                        # Replace the plain license with the WITH expression
                        # so the file does not list the same license twice.
                        plain_license = licensing.parse(last_license_spdx_id)
                        if plain_license in file_licenses:
                            file_licenses = [
                                spdx_license if lic == plain_license else lic
                                for lic in file_licenses
                            ]
                        else:
                            # The license was already combined with a
                            # previous exception: keep both WITH expressions.
                            file_licenses.append(spdx_license)
                    else:
                        spdx_license = licensing.parse(spdx_id)
                        file_licenses.append(spdx_license)
                        if not file_license.is_exception:
                            last_license_spdx_id = spdx_id

            # Add licenses in the order they appear in the file. Maintaining
            # the order might be useful for provenance purposes.
            file_entry.license_info_in_file.extend(file_licenses)
            package.license_info_from_files.extend(file_licenses)

        elif license_matches is None:
            all_files_have_no_license = False
            file_entry.license_info_in_file.append(SpdxNoAssertion())

        else:
            file_entry.license_info_in_file.append(SpdxNone())

        file_entry.license_concluded = SpdxNoAssertion()

        file_copyrights = file_data.get('copyrights')
        if file_copyrights:
            all_files_have_no_copyright = False
            copyrights = []
            for file_copyright in file_copyrights:
                copyrights.append(file_copyright.get('copyright'))

            package_copyright_texts.update(copyrights)

            # Create a text of copyright statements in the order they appear in
            # the file. Maintaining the order might be useful for provenance
            # purposes.
            file_entry.copyright_text = '\n'.join(copyrights) + '\n'

        elif file_copyrights is None:
            all_files_have_no_copyright = False
            file_entry.copyright_text = SpdxNoAssertion()

        else:
            file_entry.copyright_text = SpdxNone()

        doc.files.append(file_entry)
        relationship = Relationship(package.spdx_id, RelationshipType.CONTAINS, file_entry.spdx_id)
        doc.relationships.append(relationship)

    # Remove duplicate licenses from the list for the package.
    package.license_info_from_files = list(set(package.license_info_from_files))
    if not package.license_info_from_files:
        if all_files_have_no_license:
            package.license_info_from_files = [SpdxNone()]
        else:
            package.license_info_from_files = [SpdxNoAssertion()]
    else:
        # List license identifiers alphabetically for the package.
        package.license_info_from_files = sorted(package.license_info_from_files)

    if not package_copyright_texts:
        if all_files_have_no_copyright:
            package.copyright_text = SpdxNone()
        else:
            package.copyright_text = SpdxNoAssertion()
    else:
        # Create a text of alphabetically sorted copyright
        # statements for the package.
        package.copyright_text = '\n'.join(sorted(package_copyright_texts)) + '\n'

    package.verification_code = calculate_package_verification_code(doc.files)
    package.license_declared = SpdxNoAssertion()
    package.license_concluded = SpdxNoAssertion()

    writer, stream_class = SPDX_WRITERS[output_format]

    spdx_output = stream_class()

    # The spdx-tools writer writes either:
    # - unicode for Tag/Value, JSON, YAML, and XML
    # - UTF8-encoded bytes for RDF because the RDF writer handles the
    #   encoding and writes bytes instead of text
    # The file passed by ScanCode for output is opened in text mode. Therefore,
    # in one case we need to decode bytes before writing, and in the other
    # cases we deal with text all the way.

    writer(doc, spdx_output, validate=False)
    result = spdx_output.getvalue()

    if isinstance(result, bytes):
        # rdf is utf-encoded bytes
        result = result.decode('utf-8')

    output_file.write(result)
