#! /usr/bin/env python
########################################################################
# SimpleFIX
# Copyright (C) 2016-2026, David Arnold.
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
#
########################################################################

import simplefix


def test_pretty_print():
    str_input = b"1=2\x013=foo\x01"
    str_output = simplefix.pretty_print(str_input)
    assert b"1=2|3=foo|" == str_output


def test_pretty_print_multi_character_separator():
    assert simplefix.pretty_print(b"1=2\x013=foo\x01", " | ") == b"1=2 | 3=foo | "


def test_pretty_print_newline_separator():
    assert simplefix.pretty_print(b"1=2\x013=foo\x01", "\n") == b"1=2\n3=foo\n"


def test_pretty_print_bytes_separator():
    assert simplefix.pretty_print(b"1=2\x013=foo\x01", b"^A") == b"1=2^A3=foo^A"


def test_pretty_print_non_ascii_separator():
    """A str separator is UTF-8 encoded."""
    assert simplefix.pretty_print(b"1=2\x013=foo\x01", "¦") == "1=2¦3=foo¦".encode()


def test_pretty_print_bytearray_input():
    out = simplefix.pretty_print(bytearray(b"1=2\x013=foo\x01"))
    assert out == b"1=2|3=foo|"
    assert type(out) is bytes


def test_import_star():
    """'from simplefix import *' provides the public names."""
    names = {}
    exec("from simplefix import *", names)
    for name in ("FixMessage", "FixParser", "pretty_print", "errors", "SOH_STR", "TAG_ACCOUNT", "MSGTYPE_LOGON"):
        assert name in names, name
    assert names["errors"].ParsingError is simplefix.errors.ParsingError
