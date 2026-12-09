# -*- coding: utf-8 -*-
#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import json
import os.path
import subprocess
import sys

import cluecode_test_utils  # NOQA
from commoncode.testcase import FileBasedTesting
from cluecode import copyrights
from cluecode.copyrights import prepare_text_line
from cluecode.copyrights import remove_non_chars


class TestTextPreparation(FileBasedTesting):
    test_data_dir = os.path.join(os.path.dirname(__file__), 'data')

    def test_strip_leading_numbers(self):
        a = '2.6.6 (r266:84297, Aug 24 2010, 18:46:32) [MSC v.1500 32 bit (Intel)] on win32'
        assert copyrights.strip_leading_numbers(a) == a

        a = '26 6 24 2010, 18:46:32) [MSC v.1500 32 bit (Intel)] on 12'
        expected = '2010, 18:46:32) [MSC v.1500 32 bit (Intel)] on 12'
        assert copyrights.strip_leading_numbers(a) == expected

    def test_prepare_text_line(self):
        cp = 'test (C) all rights reserved'
        result = prepare_text_line(cp)
        assert result == 'test (c) all rights reserved'

    def test_prepare_text_line_debian(self):
        cp = 'Parts Copyright (c) 1992 <s>Uri Blumentha<s>l, I</s>BM</s>'
        result = prepare_text_line(cp)
        assert result == 'Parts Copyright (c) 1992 Uri Blumenthal, IBM'

    def test_prepare_text_line_does_not_truncate_transliterable_unicode(self):
        cp = 'Muła'
        result = prepare_text_line(cp)
        assert result == 'Mula'

    def test_strip_markup_removes_debian_legacy_s_tags(self):
        cp = 'Parts Copyright (c) 1992 <s>Uri Blumentha<s>l, I</s>BM</s>'
        result = prepare_text_line(cp)
        assert result == 'Parts Copyright (c) 1992 Uri Blumenthal, IBM'

    def test_prepare_text_line_removes_C_comments(self):
        cp = '/*  Copyright 1996-2005, 2008-2011 by   */'
        result = prepare_text_line(cp)
        assert result == 'Copyright 1996-2005, 2008-2011 by'

    def test_prepare_text_line_removes_C_comments2(self):
        cp = '/*  David Turner, Robert Wilhelm, and Werner Lemberg. */'
        result = prepare_text_line(cp)
        assert result == 'David Turner, Robert Wilhelm, and Werner Lemberg.'

    def test_prepare_text_line_removes_Cpp_comments(self):
        cp = '//  David Turner, Robert Wilhelm, and Werner Lemberg. */'
        result = prepare_text_line(cp)
        assert result == 'David Turner, Robert Wilhelm, and Werner Lemberg.'

    def test_prepare_text_line_does_not_damage_urls(self):
        cp = 'copyright (c) 2000 World Wide Web Consortium, http://www.w3.org'
        result = prepare_text_line(cp)
        assert result == 'copyright (c) 2000 World Wide Web Consortium, http://www.w3.org'

    def test_prepare_text_line_does_replace_copyright_signs(self):
        cp = 'Copyright \\A9 1991, 1999 Free Software Foundation, Inc.'
        result = prepare_text_line(cp)
        assert result == 'Copyright (c) 1991, 1999 Free Software Foundation, Inc.'

    def test_prepare_text_line_does_not_munge_markup_like_emails(self):
        cp = 'Jason Hunter <jhunter AT jdom DOT org>'
        result = prepare_text_line(cp)
        assert result == 'Jason Hunter <jhunter AT jdom DOT org'

    def test_is_end_of_statement(self):
        line = '''          "All rights reserved\\n"'''
        prepped_line = prepare_text_line(line)
        char_only_line = remove_non_chars('', prepped_line.lower()).strip()
        assert char_only_line == 'allrightsreserved'
        assert copyrights.is_end_of_statement(char_only_line)

    def test_collect_candidate_lines_simple(self):
        lines = [(1, ' test (C) all rights reserved')]
        result = list(copyrights.collect_candidate_lines(lines))
        expected = [[(1, 'test (c) all rights reserved')]]
        assert result == expected

    def test_collect_candidate_lines_does_not_munge_markup_like_emails(self):
        cp1 = 'created by Jason Hunter <jhunter AT jdom DOT org> and'
        cp2 = 'Brett McLaughlin <brett AT jdom DOT org>.'
        lines = [(1, cp1), (2, cp2),]
        result = list(copyrights.collect_candidate_lines(lines))
        assert result == [
            [
                (1, 'created by Jason Hunter <jhunter AT jdom DOT org and'),
                (2, 'Brett McLaughlin <brett AT jdom DOT org .')
             ],
        ]


    def test_collect_candidate_lines_complex(self):
        lines = '''
           Apache Xalan (Xalan XSLT processor)
           Copyright 1999-2006 The Apache Software Foundation

           Apache Xalan (Xalan serializer)

           This product includes software developed at
           The Apache Software Foundation (http://www.apache.org/).


           =========================================================================
           Portions of this software was originally based on the following:
             - software copyright (c) 1999-2002, Lotus Development Corporation.,
               http://www.lotus.com.
             - software copyright (c) 2001-2002, Sun Microsystems.,
               http://www.sun.com.
             - software copyright (c) 2003, IBM Corporation.,
               http://www.ibm.com.

           =========================================================================
           The binary distribution package (ie. jars, samples and documentation) of
           this product includes software developed by the following:
        '''.splitlines(False)

        expected = [
            [(3,
              'Copyright 1999-2006 The Apache Software Foundation')],
            [(7,
              'This product includes software developed at'),
             (8,
              'The Apache Software Foundation (http://www.apache.org/).')],
            [(13,
              '- software copyright (c) 1999-2002, Lotus Development Corporation.,'),
             (14,
              'http://www.lotus.com.'),
             (15,
              '- software copyright (c) 2001-2002, Sun Microsystems.,'),
             (16,
              'http://www.sun.com.'),
             (17,
              '- software copyright (c) 2003, IBM Corporation.,'),
             (18,
              'http://www.ibm.com.')],
            [(22,
              'this product includes software developed by the following:')],
        ]

        result = list(copyrights.collect_candidate_lines(enumerate(lines, 1)))
        assert result == expected

    def test_collect_candidate_lines_complex2(self):
        lines = '''
            Copyright:

            Copyright 1998 - 2008 Double Precision, Inc.

            This software is released under the GPL, version 3.
            Additionally, compiling, linking, and/or using the OpenSSL toolkit in
            conjunction with this software is allowed.

            A copy of the GNU General Public License is available as
            /usr/share/common-licenses/GPL-3 in the Debian GNU/Linux distribution or on the
            World Wide Web at http://www.gnu.org/copyleft/gpl.html.  You can also
        '''.splitlines(False)

        expected = [
            [(2,
              'Copyright:'),
             (3,
              ''),
             (4,
              'Copyright 1998 - 2008 Double Precision, Inc.')],
            [(12,
              'World Wide Web at http://www.gnu.org/copyleft/gpl.html. You can also')],
        ]

        result = list(copyrights.collect_candidate_lines(enumerate(lines, 1)))
        assert result == expected

    def test_collect_candidate_lines_complex3(self):
        lines = '''
            COPYRIGHT
                 Copyright (c) 1999-2003 <s>Joshua Chamas</s>.
                 Copyright (c) 1998 <s>Gisle Aas</s>.

                This program is free software; you can redistribute it and/or modify it
                under the same terms as Perl itself.

            Perl is distributed under either the Artistic licence or the GPL.

            The full text of the GPL is available on Debian systems in
            /usr/share/common-licenses/GPL

            The full text of the Artistic Licence is available on Debian systems in
            /usr/share/common-licenses/Artistic.

            This package has been through multiple maintainers (for a list see
            /usr/share/doc/libcrypt-ssleay-perl/changelog.Debian.gz).

            Current Debian specific changes are copyright (c) 2003
            <s>Stephen Zander <gibreel@debian.org></s>
        '''.splitlines(False)

        expected = [
            [(2,
              'COPYRIGHT'),
             (3,
              'Copyright (c) 1999-2003 Joshua Chamas.'),
             (4,
              'Copyright (c) 1998 Gisle Aas.')],
            [(20,
              'Current Debian specific changes are copyright (c) 2003'),
             (21,
              'Stephen Zander <gibreel@debian.org>')],
        ]

        result = list(copyrights.collect_candidate_lines(enumerate(lines, 1)))
        assert result == expected

    def test_is_candidates_should_not_select_line_with_bare_full_year(self):
        line = '2012'
        line = prepare_text_line(line)
        assert not copyrights.is_candidate(line)

    def test_is_candidates_should_not_select_line_with_full_year_before_160_and_after_2018(self):
        line = '1959 2019'
        line = prepare_text_line(line)
        assert not copyrights.is_candidate(line)

    def test_is_candidate_should_not_select_line_with_only_two_digit_numbers(self):
        line = 'template<class V> struct v_iter<V, mpl::int_<10> > { typedef typename V::item10 type; typedef v_iter<V, mpl::int_<10 + 1> > next; };'
        line = prepare_text_line(line)
        assert not copyrights.is_candidate(line)

    def test_is_candidate_should_select_line_with_sign(self):
        line = 'template<class V> struct v_iter<V, mpl::int_<10> (c) { typedef typename V::item10 type; typedef v_iter<V, mpl::int_<10 + 1> > next; };'
        line = prepare_text_line(line)
        assert copyrights.is_candidate(line)

    def test_is_candidate_should_not_select_line_with_junk_hex(self):
        line = '01061C3F5280CD4AC504152B81E452BD82015442014'
        line = prepare_text_line(line)
        assert not copyrights.is_candidate(line)

    def test_is_candidate_should_select_line_with_iso_date_year(self):
        line = 'sig 3 ccd6f801 2006-11-15 nathan mittler <nathan.mittler@gmail.com>'
        line = prepare_text_line(line)
        assert copyrights.is_candidate(line)

    def test_is_candidate_should_not_select_lines_made_only_of_punct_and_digits(self):
        lines = '''
              25  17   1   -80.00000      .25000    37.00000      .25000
            0: 5107 -2502 -700 496 -656 468 -587 418 -481 347 -325 256 -111 152 166 50
            493 -37 854 -96 1221 -118 1568 -125 1953 -143 2433 -195 2464 -281 2529 -395
            1987 -729 447 -916 -3011 -1181 -5559 -406 -6094 541 -5714 1110 -5247 1289
            -4993 1254 -4960 1151
            1: 4757 -1695 -644 429 -627 411 -602 368 -555 299 -470 206 -328 96 -125 -15
            126 -105 391 -146 634 -120 762 -58 911 -13 1583 -8 1049 -28 1451 123 1377 -464
            907 -603 -4056 -1955 -6769 -485 -5797 929 -4254 1413 -3251 1295 -2871 993
            -2899 724
            2: 4413 -932 -563 355 -566 354 -582 322 -597 258 -579 164 -499 45 -341 -84
            -127 -192 93 -234 288 -157 190 -25 -145 65 1065 74 -1087 -40 -877 1058 -994 18
            1208 694 -5540 -3840 -7658 -332 -4130 1732 -1668 1786 -634 1127 -525 501
            -856 110
            '''.splitlines()

        for line in lines:
            line = prepare_text_line(line)
            assert not copyrights.is_candidate(line)


class TestCopyrightDetector(FileBasedTesting):
    test_data_dir = os.path.join(os.path.dirname(__file__), 'data')

    def test_detect(self):
        location = self.get_test_loc('copyrights_basic/essential_smoke-ibm_c.c')
        expected = [
            copyrights.CopyrightDetection('Copyright IBM and others (c) 2008', 6, 6),
            copyrights.CopyrightDetection('Copyright Eclipse, IBM and others', 8, 8),
            copyrights.CopyrightDetection('(c) 2008', 8, 8),
        ]
        results = list(copyrights.detect_copyrights(
            location,
            include_holders=False,
            include_authors=False,
        ))
        assert results == expected

    def test_detect_with_lines(self):
        location = self.get_test_loc('copyrights_basic/essential_smoke-ibm_c.c')
        expected = [
            copyrights.CopyrightDetection('Copyright IBM and others (c) 2008', 6, 6),
            copyrights.HolderDetection('IBM and others', 6, 6),
            copyrights.CopyrightDetection('Copyright Eclipse, IBM and others', 8, 8),
            copyrights.HolderDetection('Eclipse, IBM and others', 8, 8),
            copyrights.CopyrightDetection('(c) 2008', 8, 8)
        ]
        results = list(copyrights.detect_copyrights(location))
        assert results == expected

    def test_detect_with_lines_only_holders(self):
        location = self.get_test_loc('copyrights_basic/essential_smoke-ibm_c.c')
        expected = [
            copyrights.HolderDetection('IBM and others', 6, 6),
            copyrights.HolderDetection('Eclipse, IBM and others', 8, 8)
        ]
        results = list(copyrights.detect_copyrights(
            location,
            include_copyrights=False,
            include_holders=True,
            include_authors=False,
        ))
        assert results == expected


def check_full_detections(expected, test_file):
    """
    Run detection of copyright on the test_file, checking the results
    match the expected list of values.
    """
    results = list(copyrights.detect_copyrights(
        test_file,
        include_copyrights=True,
        include_authors=False,
        include_holders=False
    ))
    assert results == expected


class TestCopyrightLinesDetection(FileBasedTesting):
    test_data_dir = os.path.join(os.path.dirname(__file__), 'data')

    def test_company_lines_name_in_java(self):
        test_file = self.get_test_loc('copyrights_basic/company_name_in_java-9_java.java')
        expected = [
            copyrights.CopyrightDetection('Copyright (c) 2008-2011 Company Name Incorporated', 2, 2)
        ]
        check_full_detections(expected, test_file)

    def test_copyright_lines_03e16f6c_0(self):
        test_file = self.get_test_loc('copyrights_basic/03e16f6c_0-e_f_c.0')
        expected = [
            copyrights.CopyrightDetection('Copyright (c) 1997 Microsoft Corp.', 31, 31),
            copyrights.CopyrightDetection('Copyright (c) 1997 Microsoft Corp.', 35, 35),
            copyrights.CopyrightDetection('Copyright (c) 1997 Microsoft', 61, 61)
        ]
        check_full_detections(expected, test_file)

    def test_copyright_lines_3a3b02ce_0(self):
        # this is a certificate and the actual copyright holder is not clear:
        # could be either Wisekey or OISTE Foundation.
        test_file = self.get_test_loc('copyrights_basic/3a3b02ce_0-a_b_ce.0')
        expected = [
            copyrights.CopyrightDetection('Copyright (c) 2005, OU OISTE Foundation', 31, 31),
            copyrights.CopyrightDetection('Copyright (c) 2005, OU OISTE Foundation', 35, 35),
        ]
        check_full_detections(expected, test_file)

    def test_copyright_lines_boost_vector(self):
        test_file = self.get_test_loc('copyrights_basic/vector50.hpp')
        expected = [
            copyrights.CopyrightDetection('Copyright (c) 2005 Arkadiy Vertleyb', 2, 2),
            copyrights.CopyrightDetection('Copyright (c) 2005 Peder Holt', 3, 3),
        ]
        check_full_detections(expected, test_file)

    def test_copyright_lines_ABC_cpp(self):
        test_file = self.get_test_loc('copyrights_basic/ABC_cpp-Case_cpp.cpp')
        expected = [
            copyrights.CopyrightDetection('Copyright (c) ABC Company', 12, 12),
        ]
        check_full_detections(expected, test_file)

    def test_copyright_lines_ABC_file_cpp(self):
        test_file = self.get_test_loc('copyrights_basic/ABC_file_cpp-File_cpp.cpp')
        expected = [
            copyrights.CopyrightDetection('Copyright (c) ABC Company', 12, 12)
        ]
        check_full_detections(expected, test_file)

    def test_copyright_lines_heunrich_c(self):
        test_file = self.get_test_loc('copyrights_basic/heunrich_c-c.c')
        expected = [
            copyrights.CopyrightDetection('Copyright (c) 2000 HEUNRICH HERTZ INSTITUTE', 5, 5)
        ]
        check_full_detections(expected, test_file)

    def test_copyright_lines_isc(self):
        test_file = self.get_test_loc('copyrights_basic/isc-c.c')
        expected = [
            copyrights.CopyrightDetection('Copyright (c) 1998-2000 The Internet Software Consortium', 3, 3)
        ]
        check_full_detections(expected, test_file)

    def test_copyright_lines_sample_py(self):
        test_file = self.get_test_loc('copyrights_basic/sample_py-py.py')
        expected = [
            copyrights.CopyrightDetection('COPYRIGHT 2006 ABC ABC CONFIDENTIAL PROPRIETARY', 6, 7)
        ]
        check_full_detections(expected, test_file)

    def test_copyright_lines_abc(self):
        test_file = self.get_test_loc('copyrights_basic/abc')
        expected = [
            copyrights.CopyrightDetection('Copyright (c) 2006 abc.org', 2, 2)
        ]
        check_full_detections(expected, test_file)

    def test_copyright_lines_abc_loss_of_holder_c(self):
        test_file = self.get_test_loc('copyrights_basic/abc_loss_of_holder_c-c.c')
        expected = [
            copyrights.CopyrightDetection('copyright abc 2001', 1, 1)
        ]
        check_full_detections(expected, test_file)

    def test_copyright_lines_abiword_common_copyright(self):
        test_file = self.get_test_loc('copyrights_basic/abiword_common.copyright')
        expected = [
            copyrights.CopyrightDetection('Copyright (c) 1998- AbiSource, Inc. & Co.', 15, 17),
            copyrights.CopyrightDetection('Copyright (c) 2009 Masayuki Hatta (mhatta) <mhatta@debian.org>', 41, 41),
            copyrights.CopyrightDetection('Copyright (c) 2009 Patrik Fimml <patrik@fimml.at>', 42, 42),
        ]
        check_full_detections(expected, test_file)

    def test_copyright_lines_acme_c(self):
        test_file = self.get_test_loc('copyrights_basic/acme_c-c.c')
        expected = [
            copyrights.CopyrightDetection('Copyright (c) 2000 ACME, Inc.', 1, 1)
        ]
        check_full_detections(expected, test_file)

    def test_copyright_lines_activefieldattribute_cs(self):
        test_file = self.get_test_loc('copyrights_basic/activefieldattribute_cs-ActiveFieldAttribute_cs.cs')
        expected = [
            copyrights.CopyrightDetection('Copyright 2009 - Thomas Hansen thomas@ra-ajax.org', 3, 4)
        ]
        check_full_detections(expected, test_file)

    def test_copyright_lines_addr_c(self):
        test_file = self.get_test_loc('copyrights_basic/addr_c-addr_c.c')
        expected = [
            copyrights.CopyrightDetection('Copyright 1999 Cornell University', 4, 4),
            copyrights.CopyrightDetection('Copyright 2000 Jon Doe', 5, 5)
        ]
        check_full_detections(expected, test_file)

    def test_copyright_lines_adler_inflate_c(self):
        test_file = self.get_test_loc('copyrights_basic/adler_inflate_c-inflate_c.c')
        expected = [
            copyrights.CopyrightDetection('Not copyrighted 1992 by Mark Adler', 1, 1)
        ]
        check_full_detections(expected, test_file)

    def test_copyright_lines_aleal(self):
        test_file = self.get_test_loc('copyrights_basic/aleal-c.c')
        expected = [
            copyrights.CopyrightDetection('copyright (c) 2006 by aleal', 2, 2)
        ]
        check_full_detections(expected, test_file)

    def test_copyright_lines_andre_darcy(self):
        test_file = self.get_test_loc('copyrights_basic/andre_darcy-c.c')
        expected = [
            copyrights.CopyrightDetection('Copyright (c) 1995, Pascal Andre (andre@via.ecp.fr)', 5, 6),
            copyrights.CopyrightDetection(u"copyright 1997, 1998, 1999 by D'Arcy J.M. Cain (darcy@druid.net)", 25, 26)
        ]
        check_full_detections(expected, test_file)

    def test_copyright_lines_android_c(self):
        test_file = self.get_test_loc('copyrights_basic/android_c-c.c')
        expected = [
            copyrights.CopyrightDetection('Copyright (c) 2009 The Android Open Source Project', 2, 2),
            copyrights.CopyrightDetection('Copyright 2003-2005 Colin Percival', 23, 23)
        ]
        check_full_detections(expected, test_file)

    def test_copyright_lines_apache_notice(self):
        test_file = self.get_test_loc('copyrights_basic/apache_notice-NOTICE')
        expected = [
            copyrights.CopyrightDetection('Copyright 1999-2006 The Apache Software Foundation', 7, 7),
            copyrights.CopyrightDetection('Copyright 1999-2006 The Apache Software Foundation', 17, 17),
            copyrights.CopyrightDetection('Copyright 2001-2003,2006 The Apache Software Foundation', 28, 28),
            copyrights.CopyrightDetection('copyright (c) 2000 World Wide Web Consortium, http://www.w3.org', 34, 34)
        ]
        check_full_detections(expected, test_file)

    def test_copyright_lines_aptitude_copyright_label(self):
        test_file = self.get_test_loc('copyrights_basic/aptitude-aptitude.label')
        expected = [
            copyrights.CopyrightDetection('Copyright 1999-2005 Daniel Burrows <dburrows@debian.org>', 1, 1)
        ]
        check_full_detections(expected, test_file)

    def test_copyright_lines_atheros_spanning_lines(self):
        test_file = self.get_test_loc('copyrights_basic/atheros_spanning_lines-py.py')
        expected = [
            copyrights.CopyrightDetection('Copyright (c) 2000 Atheros Communications, Inc.', 2, 2),
            copyrights.CopyrightDetection('Copyright (c) 2001 Atheros Communications, Inc.', 3, 3),
            copyrights.CopyrightDetection('Copyright (c) 1994-1997 by Intel Corporation', 10, 11)
        ]
        check_full_detections(expected, test_file)

    def test_copyright_lines_att_in_c(self):
        test_file = self.get_test_loc('copyrights_basic/att_in_c-9_c.c')
        expected = [
            copyrights.CopyrightDetection('Copyright (c) 1991 by AT&T.', 5, 5),
        ]
        check_full_detections(expected, test_file)

    def test_copyright_lines_audio_c(self):
        test_file = self.get_test_loc('copyrights_basic/audio_c-c.c')
        expected = [
            copyrights.CopyrightDetection('copyright (c) 1995, AudioCodes, DSP Group, France Telecom, Universite de Sherbrooke', 3, 4)
        ]
        check_full_detections(expected, test_file)

    def test_copyright_lines_babkin_txt(self):
        test_file = self.get_test_loc('copyrights_basic/babkin_txt.txt')
        expected = [
            copyrights.CopyrightDetection('Copyright (c) North', 1, 1),
            copyrights.CopyrightDetection('Copyright (c) South', 2, 3),
            copyrights.CopyrightDetection('Copyright (c) 2001 by the TTF2PT1 project', 4, 4),
            copyrights.CopyrightDetection('Copyright (c) 2001 by Sergey Babkin', 5, 5),
        ]
        check_full_detections(expected, test_file)

    def test_copyright_lines_blender_debian(self):
        test_file = self.get_test_loc('copyrights_basic/blender_debian-blender.copyright')
        expected = [
            copyrights.CopyrightDetection('Copyright (c) 2002-2008 Blender Foundation', 9, 9),
            copyrights.CopyrightDetection('Copyright (c) 2004-2005 Masayuki Hatta <mhatta@debian.org>', 31, 31),
            copyrights.CopyrightDetection('(c) 2005-2007 Florian Ernst <florian@debian.org>', 32, 32),
            copyrights.CopyrightDetection('(c) 2007-2008 Cyril Brulebois <kibi@debian.org>', 33, 33),
        ]
        check_full_detections(expected, test_file)


_REF_YR_SCRIPT = r"""
import json, re, string, sys
_YEAR = r'(19[6-9][0-9]|20[0-3][0-9])'
_YEAR_SHORT = r'([6-9][0-9]|[0-][0-9])'
_YEAR_YEAR = (
    r'('
    r'(19[6-9][0-9][\.,\-]_)+[6-9][0-9]'
    r'|(19[6-9][0-9][\.,\-])+[0-9]'
    r'|(20[0-3][0-9][\.,\-])+[0-2][0-9]'
    r'|(20[0-3][0-9][\.,\-])+[0-9]'
    r'|(20[0-3][0-9][\.,\-])+20[0-3][0-9]'
    r'|(20[0-3][0-9][\.,\-])+20[0-3]x'
    r'|(20[0-3][0-9][\.,\-])+20[0-3][0-9]a'
    r')'
)
_PUNCT = fr'([{re.escape(string.punctuation)}i]|\\&nbsp)*'
_YEAR_OR_YEAR_YEAR = fr'({_YEAR}{_PUNCT}|{_YEAR_YEAR}{_PUNCT})'
_YEAR_THEN_SHORT = fr'({_YEAR_OR_YEAR_YEAR}({_YEAR_SHORT}{_PUNCT})*)'
_YEAR_SHORT_PUNCT = _YEAR_SHORT + _PUNCT
_YR1 = re.compile(
    rf'^{_PUNCT}{_YEAR_OR_YEAR_YEAR}+({_YEAR_OR_YEAR_YEAR}|{_YEAR_THEN_SHORT})*$'
).match
_YR2 = re.compile(
    rf'^{_PUNCT}{_YEAR_OR_YEAR_YEAR}+'
    rf'({_YEAR_OR_YEAR_YEAR}|{_YEAR_THEN_SHORT}|{_YEAR_SHORT_PUNCT})*$'
).match
_YR3 = re.compile(rf'^({_YEAR_YEAR})+$').match
tokens = json.loads(sys.stdin.read())
sys.stdout.write(json.dumps([bool(_YR1(t) or _YR2(t) or _YR3(t)) for t in tokens]))
"""


class TestYearRangeMatcher(FileBasedTesting):
    base_dir = os.path.join(os.path.dirname(__file__), 'data')

    def _lex_labels(self, text):
        detector = copyrights.CopyrightDetector()
        tokens = list(copyrights.get_tokens([(1, text)]))
        return [(tok.value, tok.label) for tok in detector.lexer.lex_tokens(tokens)]

    def test_yr_valid_year_ranges_and_punctuation(self):
        valid_tokens = [
            '1960',
            '1999',
            '2000',
            '2039',
            '(1999)',
            '[2001-2005],',
            '1994/1995.',
            '1987,88,89,90,91,92,93,94,95,96,98,99,2000,2001,2002,2003,2004,2006',
            '1999,2000,01,03,06',
            r'\&nbsp2001\&nbsp',
            'i2001i',
        ]
        for token in valid_tokens:
            assert copyrights.is_year_or_year_range(token), token
            labels = self._lex_labels(f'Copyright {token} Example')
            assert (token, 'YR') in labels, (token, labels)

    def test_yr_short_year_suffixes(self):
        short_tokens = [
            '1994/95.',
            '2002-04',
            '1991-9',
            '2001-4',
            '2001-16',
            '2012-04',
            '1960-_99',
            '1998-9',
            '1999-00',
            '2001-999',
        ]
        for token in short_tokens:
            assert copyrights.is_year_or_year_range(token), token

        detections = [
            d.copyright
            for d in copyrights.detect_copyrights_from_lines(
                [(1, 'Copyright (c) 1991-9, 2002-04 Example Corp')]
            )
            if isinstance(d, copyrights.CopyrightDetection)
        ]
        assert detections == ['Copyright (c) 1991-9, 2002-04 Example Corp']

    def test_yr_unusual_copyright_fixtures(self):
        unusual_tokens = [
            '2001-201x',
            '2010-2011a',
            '1991-9',
            '2004i-2010',
            '19680000',
            '2001-2002-201x',
            '2000-2001-2012a',
            '1960-_1961-_65',
        ]
        for token in unusual_tokens:
            assert copyrights.is_year_or_year_range(token), token
            labels = self._lex_labels(f'Copyright {token} Acme')
            assert (token, 'YR') in labels, (token, labels)

        detections = [
            d.copyright
            for d in copyrights.detect_copyrights_from_lines(
                [(1, 'Copyright (c) 2001-201x, 2004i-2010, 2010-2011a, 19680000 Acme')]
            )
            if isinstance(d, copyrights.CopyrightDetection)
        ]
        assert detections == ['Copyright (c) 2001-201x, 2004i-2010, 2010-2011a, 19680000 Acme']

    def test_yr_invalid_years_rejected(self):
        invalid_tokens = [
            '',
            '195',
            '1959',
            '2040',
            '0000',
            '99',
            '-9',
            '(1959)',
            '2001-204x',
            '2001-2040a',
            '1999-1999a',
            r'\&nbsp',
            '1999-1959',
            '2000-2040',
        ]
        for token in invalid_tokens:
            assert not copyrights.is_year_or_year_range(token), token

        for bad_year in ('1959', '2040'):
            labels = self._lex_labels(f'Copyright {bad_year} Example')
            assert all(lbl != 'YR' for _, lbl in labels), (bad_year, labels)

    def test_yr_long_consecutive_digit_sequences(self):
        invalid_long = '2020' * 250 + '1959'
        invalid_very_long = '2020' * 1000 + '1959'
        valid_long = '2000' * 250

        assert not copyrights.is_year_or_year_range(invalid_long)
        assert not copyrights.is_year_or_year_range(invalid_very_long)
        assert copyrights.is_year_or_year_range(valid_long)

        detections = list(
            copyrights.detect_copyrights_from_lines(
                [(1, f'Copyright 2024 Example Corp {invalid_long}')]
            )
        )
        assert any(isinstance(d, copyrights.CopyrightDetection) for d in detections)

    def test_yr_brotli_style_digit_plus_word_tokens(self):
        brotli_token = (
            '201420152016201720182019202020212022202320242025202620272028202920302031203220332034'
            '20352036203720132012201120102009200820072006200520042003200220012000'
            '19991998199719961995199419931992199119901989198819871986198519841983198219811980'
            '19791978197719761975197419731972197119701969196819671966196519641963196219611960'
            '195919581957195619551954195319521951195010001024139400009999comomas'
        )
        assert not copyrights.is_year_or_year_range(brotli_token)
        labels = self._lex_labels(f'(c) 2018 Google Inc {brotli_token}')
        assert all(val != brotli_token or lbl != 'YR' for val, lbl in labels), labels

        detections = [
            d.copyright
            for d in copyrights.detect_copyrights_from_lines(
                [(1, f'Copyright (c) 2018 Google Inc {brotli_token}')]
            )
            if isinstance(d, copyrights.CopyrightDetection)
        ]
        assert detections

    def test_yr_punctuation_separated_adversarial_sequences(self):
        dashed_2000s = '-'.join(str(2000 + i) for i in range(40)) + '-1959'
        dashed_1960s = '-'.join(str(1960 + i) for i in range(40)) + '-1959'
        short_comma_trap = '1999-9,' * 100 + 'z'
        valid_comma_seq = ','.join(str(1980 + i) for i in range(40))

        assert not copyrights.is_year_or_year_range(dashed_2000s)
        assert not copyrights.is_year_or_year_range(dashed_1960s)
        assert not copyrights.is_year_or_year_range(short_comma_trap)
        assert copyrights.is_year_or_year_range(valid_comma_seq)

        labels = self._lex_labels(f'{dashed_2000s} {valid_comma_seq}')
        assert (dashed_2000s, 'YR') not in labels
        assert (valid_comma_seq, 'YR') in labels

    def test_yr_matches_reference_regex_in_bounded_subprocess(self):
        reference_tokens = [
            '',
            '195',
            '1959',
            '1960',
            '1999',
            '2000',
            '2039',
            '2040',
            '(1999)',
            '[2001-2005],',
            '1994/95.',
            '2002-04',
            '1991-9',
            '1991-9,',
            '2001-4',
            '2001-16',
            '2001-201x',
            '2001-201x,',
            '2010-2011a',
            '2010-2011a,',
            '2004i-2010',
            '19680000',
            '1960-_99',
            '1987,88,89,90',
            '1999,2000,01,03,06',
            '2001-2002-201x',
            '2000-2001-2012a',
            '2001-201x2001-2012a',
            '2001-999',
            '2039.9,',
            r'1999.9/\&nbsp',
            r'\&nbsp2001\&nbsp',
            r'\&nbsp',
            '1999-1959',
            '2000-2040',
        ]
        proc = subprocess.run(
            [sys.executable, '-c', _REF_YR_SCRIPT],
            input=json.dumps(reference_tokens),
            text=True,
            capture_output=True,
            timeout=10,
            check=True,
        )
        expected = json.loads(proc.stdout)
        actual = [copyrights.is_year_or_year_range(tok) for tok in reference_tokens]
        assert actual == expected


_REF_EMAIL_SCRIPT = r"""
import json
import re
import sys

ref_re = re.compile(
    r'\A(?:[A-Za-z])*[\<\(]?[a-zA-Z0-9]+[a-zA-Z0-9\+_\-\.\%]*'
    r'(@|at)[a-zA-Z0-9][a-zA-Z0-9\+_\-\.\%]+\.[a-zA-Z]{2,3}[\>\)\.\,]*\Z'
)
tokens = json.loads(sys.stdin.read())
sys.stdout.write(json.dumps([bool(ref_re.match(tok)) for tok in tokens]))
"""


class TestEmailMatcher:

    def test_email_matcher_accepts_valid_forms(self):
        valid_tokens = [
            'a@bc.de',
            'user@example.com',
            'first.last+tag_1-2%3@sub-1.example.org',
            '123@456.io',
            '<a@bc.de>',
            '(a@bc.de)',
            '<user@example.com>,',
            '(user@example.com)).,',
            'user@example.com..',
            'a@b.c.de',
            'a@b+.de',
            'mailto<a@bc.de>',
            'Email(user@example.com).',
            'aatbc.de',
            'foo.baratbaz.org',
            'atatbc.de',
            'fooat+atbc.de',
            'fooat.batcd.de',
        ]
        for tok in valid_tokens:
            assert copyrights.is_email(tok) is True, tok

    def test_email_matcher_rejects_invalid_forms(self):
        invalid_tokens = [
            '',
            'a',
            'a@b.c',
            'a@b.cd',
            'a@bc.d',
            'a@bc.abcd',
            '@bc.de',
            '<@bc.de>',
            'atbc.de',
            'aatb.de',
            'a@@bc.de',
            'a@b@c.de',
            'mailto:foo@bar.com',
            'foo(bar)@baz.com',
            '1<a@bc.de',
            'mail1<a@bc.de',
            'a@.c.de',
            'fooat.bar.de',
            'fooat.batc.de',
            'fooATbar.com',
            'a@bc.12',
            'a@bc.d1',
            'a@bc..',
            'é@bc.de',
            'a@bc.dé',
            'a@bc.de\n',
        ]
        for tok in invalid_tokens:
            assert copyrights.is_email(tok) is False, tok

    def test_email_matcher_matches_reference_regex(self):
        reference_tokens = [
            '', 'a', 'a@b.c', 'a@b.cd', 'a@bc.d', 'a@bc.de', 'a@bc.def', 'a@bc.defg',
            '<a@bc.de>', '(a@bc.de)', '<a@bc.de>,', '(a@bc.de)).,', 'a@bc.de..', 'a@bc..de',
            'mailto<a@bc.de>', 'Email(user@example.com).', 'A<a@bc.de>', '1<a@bc.de>',
            'mail1<a@bc.de>', '<@bc.de>', '@bc.de', 'a@@bc.de', 'a@b@c.de',
            'user+tag_1-2.3%4@sub-1.example.org', '123@456.io', 'a@1b.de', 'a@12.de',
            'a@.c.de', 'a@b+.de', 'a@b.c.de', 'a@bc.12', 'a@bc.d1', 'a@bc.1d',
            'aatbc.de', 'aatb.de', 'atbc.de', 'atatbc.de', 'fooat.bar.de',
            'fooat.batc.de', 'fooat.batcd.de', 'fooatatbc.de', 'fooat+atbc.de',
            'fooATbar.com', 'foo.baratbaz.org', 'mailto:foo@bar.com', '<foo@bar.info>',
            'é@bc.de', 'a@bc.dé', 'foo(bar)@baz.com', 'abc<def<a@bc.de', '<<a@bc.de',
            'a@bc..', 'foo_at_bar.com', 'foo+atbar.com', '1at23.ab', 'aat+c.de', 'a@+b.de',
        ]
        proc = subprocess.run(
            [sys.executable, '-c', _REF_EMAIL_SCRIPT],
            input=json.dumps(reference_tokens),
            text=True,
            capture_output=True,
            timeout=10,
            check=True,
        )
        expected = json.loads(proc.stdout)
        actual = [copyrights.is_email(tok) for tok in reference_tokens]
        assert actual == expected

    def test_email_matcher_lexer_labels_and_copyright_detection(self):
        detector = copyrights.CopyrightDetector()
        sample_line = (
            'user@example.com <patrik@fimml.at> fooatbar.com '
            'mailto:me@ex.org bcdfg fooat.bar.de'
        )
        tokens = list(copyrights.get_tokens([(1, sample_line)]))
        lexed = [(tok.value, tok.label) for tok in detector.lexer.lex_tokens(tokens)]
        assert lexed == [
            ('user@example.com', 'EMAIL'),
            ('<patrik@fimml.at>', 'EMAIL'),
            ('fooatbar.com', 'EMAIL'),
            ('mailto:me@ex.org', 'EMAIL'),
            ('bcdfg', 'NN'),
            ('fooat.bar.de', 'URL2'),
        ]

        numbered_lines = [
            (1, 'bcdfg' * 200),
            (2, 'Copyright 2024 Alice Example <alice@example.org>'),
            (3, 'foo' * 200 + 'at' + 'bar' * 200),
        ]
        detections = list(copyrights.detect_copyrights_from_lines(numbered_lines))
        assert detections == [
            copyrights.CopyrightDetection(
                copyright='Copyright 2024 Alice Example <alice@example.org>',
                start_line=2,
                end_line=2,
            ),
            copyrights.HolderDetection(
                holder='Alice Example',
                start_line=2,
                end_line=2,
            ),
        ]

    def test_email_matcher_handles_adversarial_inputs(self):
        adversarial_non_matches = [
            'bcdfg' * 400,
            'abaataba' * 300,
            'a' * 2000 + 'b' * 2000 + '.com',
            '(' + 'a' * 2000 + 'b' * 2000 + '.com',
            'a' * 2000 + '@' + 'b' * 2000 + '@c.de',
            'foo' * 500 + 'at.' + 'bar' * 500 + '.de',
        ]
        adversarial_match = 'a' * 2000 + 'bat' + 'c' * 2000 + '.com'

        for tok in adversarial_non_matches:
            assert copyrights.is_email(tok) is False
        assert copyrights.is_email(adversarial_match) is True
        detections = list(copyrights.detect_copyrights_from_lines([(1, 'bcdfg' * 2000)]))

        assert detections == []
