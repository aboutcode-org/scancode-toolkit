#
# Copyright (c) nexB Inc. and others. All rights reserved.
# ScanCode is a trademark of nexB Inc.
# SPDX-License-Identifier: Apache-2.0
# See http://www.apache.org/licenses/LICENSE-2.0 for the license text.
# See https://github.com/nexB/scancode-toolkit for support or download.
# See https://aboutcode.org for more information about nexB OSS projects.
#

import hashlib
import os

import pytest

from commoncode.hash import b64sha1
from commoncode.hash import binary_chunks
from commoncode.hash import checksum
from commoncode.hash import checksum_from_chunks
from commoncode.hash import get_hasher
from commoncode.hash import hasher_from_chunks
from commoncode.hash import md5
from commoncode.hash import multi_checksums
from commoncode.hash import sha1
from commoncode.hash import sha1_git
from commoncode.hash import sha256
from commoncode.hash import sha512
from commoncode.testcase import FileBasedTesting


class TestHash(FileBasedTesting):
    test_data_dir = os.path.join(os.path.dirname(__file__), "data")

    def test_get_hasher(self):
        h = get_hasher(160)
        assert h(b"a").b64digest() == "hvfkN_qlp_zhXR3cuerq6jd2Z7g="
        assert h(b"aa").b64digest() == "4MkDWJjdUvxlxBRUzsnE0mEb-zc="
        assert h(b"aaa").b64digest() == "fiQN50-x7Qj6CNOAY_amqRRiqBU="

    def test_short_hashes(self):
        h = get_hasher(32)
        assert h(b"a").hexdigest() == "0cc175b9"
        assert h(b"aa").hexdigest() == "4124bc0a"
        h = get_hasher(64)
        assert h(b"aa").hexdigest() == "4124bc0a9335c27f"

    def test_sha1_checksum_on_text(self):
        test_file = self.get_test_loc("hash/dir1/a.txt")
        assert "3ca69e8d6c234a469d16ac28a4a658c92267c423" == sha1(test_file)

    def test_sha1_checksum_on_text2(self):
        test_file = self.get_test_loc("hash/dir2/a.txt")
        assert "3ca69e8d6c234a469d16ac28a4a658c92267c423" == sha1(test_file)

    def test_sha1_checksum_on_dos_text(self):
        test_file = self.get_test_loc("hash/dir2/dos.txt")
        assert "a71718fb198630ae8ba32926015d8555a03cb06c" == sha1(test_file)

    def test_sha1_checksum_base64(self):
        test_file = self.get_test_loc("hash/dir1/a.png")
        assert "NKxUZdSKmwT8J18JvCIwZg349Pc=" == b64sha1(test_file)

    def test_md5_checksum_on_text(self):
        test_file = self.get_test_loc("hash/dir1/a.txt")
        assert "40c53c58fdafacc83cfff6ee3d2f6d69" == md5(test_file)

    def test_md5_checksum_on_text2(self):
        test_file = self.get_test_loc("hash/dir2/a.txt")
        assert "40c53c58fdafacc83cfff6ee3d2f6d69" == md5(test_file)

    def test_md5_checksum_on_dos_text(self):
        test_file = self.get_test_loc("hash/dir2/dos.txt")
        assert "095f5068940e41df9add5d4cc396c181" == md5(test_file)

    def test_md5_checksum(self):
        test_file = self.get_test_loc("hash/dir1/a.png")
        assert "4760fb467f1ebf3b0aeace4a3926f1a4" == md5(test_file)

    def test_sha1_checksum(self):
        test_file = self.get_test_loc("hash/dir1/a.png")
        assert "34ac5465d48a9b04fc275f09bc2230660df8f4f7" == sha1(test_file)

    def test_sha256_checksum(self):
        test_file = self.get_test_loc("hash/dir1/a.png")
        assert "1b598db6fee8f1ec7bb919c0adf68956f3d20af8c9934a9cf2db52e1347efd35" == sha256(
            test_file
        )

    def test_sha512_checksum(self):
        test_file = self.get_test_loc("hash/dir1/a.png")
        assert (
            "5be9e01cd20ff288fd3c3fc46be5c2747eaa2c526197125330947a95cdb418222176b182a4680f0e435ba8f114363c45a67b30eed9a9222407e63ccbde46d3b4"
            == sha512(test_file)
        )

    def test_checksum_sha1(self):
        test_file = self.get_test_loc("hash/dir1/a.txt")
        assert "3ca69e8d6c234a469d16ac28a4a658c92267c423" == checksum(test_file, "sha1")

    def test_checksum_md5(self):
        test_file = self.get_test_loc("hash/dir1/a.txt")
        assert "40c53c58fdafacc83cfff6ee3d2f6d69" == checksum(test_file, "md5")

    def test_multi_checksums(self):
        test_file = self.get_test_loc("hash/dir1/a.png")
        expected = dict(
            [
                ("md5", "4760fb467f1ebf3b0aeace4a3926f1a4"),
                ("sha1", "34ac5465d48a9b04fc275f09bc2230660df8f4f7"),
                ("sha256", "1b598db6fee8f1ec7bb919c0adf68956f3d20af8c9934a9cf2db52e1347efd35"),
            ]
        )
        result = multi_checksums(test_file, "md5 sha1 sha256".split())
        assert result == expected

    def test_multi_checksums_custom(self):
        test_file = self.get_test_loc("hash/dir1/a.png")
        result = multi_checksums(test_file, ("sha512",))
        expected = dict(
            [
                (
                    "sha512",
                    "5be9e01cd20ff288fd3c3fc46be5c2747eaa2c526197125330947a95cdb418222176b182a4680f0e435ba8f114363c45a67b30eed9a9222407e63ccbde46d3b4",
                ),
            ]
        )
        assert result == expected

    def test_multi_checksums_shattered1(self):
        test_file = self.get_test_loc("hash/sha1-collision/shattered-1.pdf")
        expected = dict(
            [
                ("md5", "ee4aa52b139d925f8d8884402b0a750c"),
                ("sha1", "38762cf7f55934b34d179ae6a4c80cadccbb7f0a"),
                ("sha256", "2bb787a73e37352f92383abe7e2902936d1059ad9f1ba6daaa9c1e58ee6970d0"),
                (
                    "sha512",
                    "3c19b2cbcf72f7f5b252ea31677b8f2323d6119e49bcc0fb55931d00132385f1e749bb24cbd68c04ac826ae8421802825d3587fe185abf709669bb9693f6b416",
                ),
                ("sha1_git", "ba9aaa145ccd24ef760cf31c74d8f7ca1a2e47b0"),
            ]
        )
        result = multi_checksums(test_file)
        assert result == expected

    def test_multi_checksums_shattered2(self):
        test_file = self.get_test_loc("hash/sha1-collision/shattered-2.pdf")
        expected = dict(
            [
                ("md5", "5bd9d8cabc46041579a311230539b8d1"),
                ("sha1", "38762cf7f55934b34d179ae6a4c80cadccbb7f0a"),
                ("sha256", "d4488775d29bdef7993367d541064dbdda50d383f89f0aa13a6ff2e0894ba5ff"),
                (
                    "sha512",
                    "f39a04842e4b28e04558496beb7cb84654ded9c00b2f873c3ef64f9dfdbc760cd0273b816858ba5b203c0dd71af8b65d6a0c1032e00e48ace0b4705eedcc1bab",
                ),
                # Note: this is not the same as the sha1_git for shattered-1.pdf ;)
                ("sha1_git", "b621eeccd5c7edac9b7dcba35a8d5afd075e24f2"),
            ]
        )
        result = multi_checksums(test_file)
        assert result == expected

    def test_sha1_git_checksum(self):
        # $ pushd tests/commoncode/data && for f in `find hash/ -type f` ;
        # do echo -n "$f ";git hash-object --literally $f; done && popd
        tests = [
            t.strip().split()
            for t in """
            hash/dir1/a.txt de980441c3ab03a8c07dda1ad27b8a11f39deb1e
            hash/dir1/a.png 5f212358671a3ada8794cb14fb5227f596447a8c
            hash/sha1-collision/shattered-1.pdf ba9aaa145ccd24ef760cf31c74d8f7ca1a2e47b0
            hash/sha1-collision/shattered-2.pdf.ABOUT b332179480cc839f856652be34e1232309d3c077
            hash/sha1-collision/shattered-1.pdf.ABOUT 56a0048f5639b2d14b02f06d26d5c849fba2bc13
            hash/sha1-collision/shattered-2.pdf b621eeccd5c7edac9b7dcba35a8d5afd075e24f2
            hash/dir2/dos.txt 0d2d3a69833f1ebcbf420875cfbc93f132bc8a0b
            hash/dir2/a.txt de980441c3ab03a8c07dda1ad27b8a11f39deb1e
        """.splitlines()
            if t.strip()
        ]
        for test_file, expected_sha1_git in tests:
            test_file = self.get_test_loc(test_file)
            # test that we match the git hash-object
            assert sha1_git(test_file) == expected_sha1_git

    def test_checksum_from_chunks_can_stream_gigabytes(self):
        chunk_16mb = b"0" * 16000000
        chunks_3dot2gb = (chunk_16mb for _ in range(200))
        result = checksum_from_chunks(
            chunks=chunks_3dot2gb, total_length=16000000 * 200, name="sha1_git"
        )
        assert result == "494caf26c43c4473f6e930b0f5c2ecf8121bcf24"

    def test_checksum_from_chunks_from_stream_is_same_as_plain(self):
        chunk = b"0" * 16000
        chunks = (chunk for _ in range(100))
        result1 = checksum_from_chunks(chunks=chunks, name="sha256")

        result2 = hashlib.sha256()
        for _ in range(100):
            result2.update(chunk)
        assert result1 == result2.hexdigest()

    def test_checksum_empty_file(self):
        test_file = self.get_test_loc("hash/empty")
        checksums = multi_checksums(location=test_file, checksum_names=("sha1",))
        assert checksums == {"sha1": "da39a3ee5e6b4b0d3255bfef95601890afd80709"}

    def test_multi_checksums_empty_file(self):
        test_file = self.get_test_loc("hash/empty")
        # checksums of empty content, including the git blob hash of an
        # empty file for sha1_git: see https://github.com/aboutcode-org/scancode-toolkit/issues/461
        expected = dict(
            [
                ("md5", "d41d8cd98f00b204e9800998ecf8427e"),
                ("sha1", "da39a3ee5e6b4b0d3255bfef95601890afd80709"),
                (
                    "sha256",
                    "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
                ),
                (
                    "sha512",
                    "cf83e1357eefb8bdf1542850d66d8007d620e4050b5715dc83f4a921d36ce9ce47d0d13c5d85f2b0ff8318d2877eec2f63b931bd47417a81a538327af927da3e",
                ),
                ("sha1_git", "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391"),
            ]
        )
        assert multi_checksums(location=test_file) == expected

    def test_multi_checksums_empty_file_unknown_algorithm(self):
        test_file = self.get_test_loc("hash/empty")
        with pytest.raises(ValueError):
            multi_checksums(location=test_file, checksum_names=("sha1", "nope"))

    def test_hasher_from_chunks(self):
        test_file = self.get_test_loc("hash/dir1/a.png")
        chunks = binary_chunks(location=test_file)
        hasher = hasher_from_chunks(chunks=chunks, name='sha256')
        expected = "1b598db6fee8f1ec7bb919c0adf68956f3d20af8c9934a9cf2db52e1347efd35"
        assert hasher.hexdigest() == expected
