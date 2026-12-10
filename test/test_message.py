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

import datetime
import enum

import pytest

from simplefix import FixMessage, FixParser
from simplefix.message import _fix_tag, _fix_val


def test_string_with_equals():
    """Test field set with tag=value string"""
    msg = FixMessage()
    msg.append_string("8=FIX.4.2")
    assert b"FIX.4.2" == msg.get(8)


def test_string_without_equals():
    """Test field set with string not containing equals sign"""
    msg = FixMessage()
    with pytest.raises(ValueError):
        msg.append_string("FIX.4.2")


def test_string_with_bad_tag():
    """Test field set with bad tag in tag=value string"""
    msg = FixMessage()
    with pytest.raises(ValueError):
        msg.append_string("foo=bar")


def test_raw_empty_message():
    """Test raw encoding of empty message"""
    pkt = FixMessage()
    assert b"" == pkt.encode(True)


def test_raw_begin_string():
    """Test raw encoding of BeginString(8)"""
    pkt = FixMessage()
    pkt.append_pair(8, "FIX.4.4")
    assert b"8=FIX.4.4\x01" == pkt.encode(True)


def test_set_session_version():
    """Test minimal message"""
    pkt = FixMessage()
    pkt.append_pair(8, "FIX.4.4")
    pkt.append_pair(35, "0")
    assert (b"8=FIX.4.4\x01" b"9=5\x01" b"35=0\x01" b"10=163\x01") == pkt.encode()


def test_get_repeating():
    """Test retrieval of repeating field's value"""
    pkt = FixMessage()
    pkt.append_pair(42, "a")
    pkt.append_pair(42, "b")
    pkt.append_pair(42, "c")

    assert b"a" == pkt.get(42)
    assert b"b" == pkt.get(42, 2)
    assert b"c" == pkt.get(42, 3)
    assert b"a" == pkt.get(42, 1)
    assert pkt.get(42, 4) is None


def test_raw_body_length():
    """Test encoding of BodyLength(9) in raw mode"""
    pkt = FixMessage()
    pkt.append_pair(9, 42)
    assert b"9=42\x01" == pkt.encode(True)


def test_raw_checksum():
    """Test encoding of CheckSum(10) in raw mode"""
    pkt = FixMessage()
    pkt.append_pair(10, 42)
    assert b"10=42\x01" == pkt.encode(True)


def test_cooked_checksum():
    """Test calculation of Checksum(10) in cooked mode"""
    msg = FixMessage()
    msg.append_pair(8, b"FIX.4.2")
    msg.append_pair(35, b"D")
    msg.append_pair(5001, b"AAAAA")
    assert (b"8=FIX.4.2\x01" b"9=16\x01" b"35=D\x01" b"5001=AAAAA\x01" b"10=048\x01") == msg.encode()


def test_raw_msg_type():
    """Test encoding of MessageType(35) in raw mode"""
    pkt = FixMessage()
    pkt.append_pair(35, "D")
    assert b"35=D\x01" == pkt.encode(True)


def test_empty_message():
    """Test encoding of empty message"""
    msg = FixMessage()
    with pytest.raises(ValueError):
        msg.encode()


def test_encode_no_35():
    """Test encoding without MessageType(35) field"""
    msg = FixMessage()
    msg.append_pair(8, "FIX.4.2")
    with pytest.raises(ValueError):
        msg.encode()


def test_encode_no_8():
    """Test encoding without BeginString(8) field"""
    msg = FixMessage()
    msg.append_pair(35, "D")
    with pytest.raises(ValueError):
        msg.encode()


def test_compare_equal():
    """Test comparison of equal messages"""
    a = FixMessage()
    a.append_pair(8, "FIX.4.2")
    a.append_pair(35, "0")

    b = FixMessage()
    b.append_pair(8, "FIX.4.2")
    b.append_pair(35, "0")

    assert a == b


def test_compare_not_message():
    """Test comparison fails against not-FixMessage."""
    msg = FixMessage()
    msg.append_pair(1, 1)
    assert not (msg == object())
    assert msg != object()
    assert msg != 1
    assert msg.__eq__(object()) is NotImplemented


def test_compare_other_type_decides():
    """An object that can compare itself with a message gets to answer."""

    class MatchesAnything:
        def __eq__(self, other):
            return True

    msg = FixMessage()
    msg.append_pair(1, 1)
    assert msg == MatchesAnything()
    assert not (msg != MatchesAnything())


def test_compare_not_equal_operator():
    """!= is the inverse of == for messages."""
    a = FixMessage()
    a.append_pair(8, "FIX.4.2")
    b = FixMessage()
    b.append_pair(8, "FIX.4.2")
    assert not (a != b)
    b.append_pair(35, "D")
    assert a != b


def test_compare_not_equal_extra_field_in_a():
    """Test comparison of extra field in this message"""
    a = FixMessage()
    a.append_pair(8, "FIX.4.2")
    a.append_pair(35, "0")
    a.append_pair(42000, "something")

    b = FixMessage()
    b.append_pair(8, "FIX.4.2")
    b.append_pair(35, "0")

    assert not (a == b)


def test_compare_not_equal_extra_field_in_b():
    """Test comparison of other message with extra field"""
    a = FixMessage()
    a.append_pair(8, "FIX.4.2")
    a.append_pair(35, "0")

    b = FixMessage()
    b.append_pair(8, "FIX.4.2")
    b.append_pair(35, "0")
    b.append_pair(42000, "something")

    assert not (a == b)


def test_compare_not_equal_different_tags():
    """Test comparison of different tagged fields"""
    a = FixMessage()
    a.append_pair(8, "FIX.4.2")
    a.append_pair(35, "0")
    a.append_pair(42000, "something")

    b = FixMessage()
    b.append_pair(8, "FIX.4.2")
    b.append_pair(35, "1")
    b.append_pair(24000, "something")

    assert not (a == b)


def test_compare_not_equal_different_values():
    """Test comparison of unequal message field values"""
    a = FixMessage()
    a.append_pair(8, "FIX.4.2")
    a.append_pair(35, "0")

    b = FixMessage()
    b.append_pair(8, "FIX.4.2")
    b.append_pair(35, "1")

    assert not (a == b)
    assert not (b == a)


def test_count():
    """Test count of message fields"""
    msg = FixMessage()
    msg.append_pair(8, "FIX.4.2")
    msg.append_pair(35, "A")
    msg.append_pair(108, 30)
    assert 3 == msg.count()

    msg.append_pair(141, "N")
    msg.append_pair(383, 16384)
    assert 5 == msg.count()


def test_sequence_access():
    """Test sequence access to message fields"""
    msg = FixMessage()
    msg.append_pair(8, "FIX.4.2")
    msg.append_pair(35, "A")
    msg.append_pair(108, 30)
    msg.append_pair(141, "N")
    msg.append_pair(383, 16384)

    assert 35 == msg[1][0]
    assert 141 == msg[3][0]

    fields = []
    for tag, _ in msg:
        fields.append(int(tag))

    assert [8, 35, 108, 141, 383] == fields


def test_time_defaults():
    """Test no supplied timestamp value"""
    msg = FixMessage()
    with pytest.deprecated_call():
        msg.append_time(52)
    assert msg.get(52) is not None


def test_time_explicit_none():
    """Test explicit None as timestamp value"""
    msg = FixMessage()
    with pytest.deprecated_call():
        msg.append_time(52, None)
    assert msg.get(52) is not None


def test_time_float():
    """Test floating point timestamp values"""
    msg = FixMessage()
    t = 1484581872.933458
    with pytest.deprecated_call():
        msg.append_time(52, t)
    assert b"20170116-15:51:12.933" == msg.get(52)


def test_time_datetime():
    """Test use of built-in datetime timestamp values"""
    msg = FixMessage()
    t = 1484581872.933458
    dt = datetime.datetime.fromtimestamp(t, datetime.timezone.utc).replace(tzinfo=None)
    with pytest.deprecated_call():
        msg.append_time(52, dt)
    assert b"20170116-15:51:12.933" == msg.get(52)


def test_time_microseconds():
    """Test formatting of time values with microseconds"""
    msg = FixMessage()
    t = 1484581872.933458
    with pytest.deprecated_call():
        msg.append_time(52, t, 6)
    assert b"20170116-15:51:12.933458" == msg.get(52)


def test_time_seconds_only():
    """Test formatting of time values with no decimal component"""
    msg = FixMessage()
    t = 1484581872.933458
    with pytest.deprecated_call():
        msg.append_time(52, t, 0)
    assert b"20170116-15:51:12" == msg.get(52)


def test_time_bad_precision():
    """Test bad time precision values"""
    msg = FixMessage()
    t = 1484581872.933458
    with pytest.raises(ValueError), pytest.deprecated_call():
        msg.append_time(52, t, 9)


def test_time_localtime():
    """Test non-UTC supplied time values"""
    msg = FixMessage()
    t = 1484581872.933458
    with pytest.deprecated_call():
        msg.append_time(52, t, utc=False)

    test = datetime.datetime.fromtimestamp(t)
    s = f"{test:%Y%m%d-%H:%M:%S}.{test.microsecond // 1000}"

    assert s.encode("ascii") == msg.get(52)


def test_utcts_default():
    """Test UTCTimestamp with no supplied timestamp value"""
    msg = FixMessage()
    msg.append_utc_timestamp(52)
    assert msg.get(52) is not None


def test_utcts_explicit_none():
    """Test UTCTimestamp with explicit None timestamp value"""
    msg = FixMessage()
    msg.append_utc_timestamp(52, None)
    assert msg.get(52) is not None


def test_utcts_float():
    """Test UTCTimestamp with floating point value"""
    msg = FixMessage()
    t = 1484581872.933458
    msg.append_utc_timestamp(52, t)
    assert b"20170116-15:51:12.933" == msg.get(52)


def test_utcts_datetime():
    """Test UTCTimestamp with datetime timestamp values"""
    msg = FixMessage()
    t = 1484581872.933458
    dt = datetime.datetime.fromtimestamp(t, datetime.timezone.utc).replace(tzinfo=None)
    msg.append_utc_timestamp(52, dt)
    assert b"20170116-15:51:12.933" == msg.get(52)


def test_utcts_microseconds():
    """Test UTCTimestamp formatting of microseconds"""
    msg = FixMessage()
    t = 1484581872.933458
    msg.append_utc_timestamp(52, t, 6)
    assert b"20170116-15:51:12.933458" == msg.get(52)


def test_utcts_seconds_only():
    """Test UTCTimestamp formatting of seconds only"""
    msg = FixMessage()
    t = 1484581872.933458
    msg.append_utc_timestamp(52, t, 0)
    assert b"20170116-15:51:12" == msg.get(52)


def test_utcts_bad_precision():
    """Test UTCTimestamp bad time precision values"""
    msg = FixMessage()
    t = 1484581872.933458
    with pytest.raises(ValueError):
        msg.append_utc_timestamp(52, t, 9)


def test_utcto_default():
    """Test UTCTimeOnly with no supplied timestamp value"""
    msg = FixMessage()
    msg.append_utc_time_only(273)
    assert msg.get(273) is not None


def test_utcto_explicit_none():
    """Test UTCTimeOnly with explicit None time value"""
    msg = FixMessage()
    msg.append_utc_time_only(273, None)
    assert msg.get(273) is not None


def test_utcto_float():
    """Test UTCTimeOnly with floating point value"""
    msg = FixMessage()
    t = 1484581872.933458
    msg.append_utc_time_only(273, t)
    assert b"15:51:12.933" == msg.get(273)


def test_utcto_datetime():
    """Test UTCTimeOnly with datetime timestamp values"""
    msg = FixMessage()
    t = 1484581872.933458
    dt = datetime.datetime.fromtimestamp(t, datetime.timezone.utc).replace(tzinfo=None)
    msg.append_utc_time_only(273, dt)
    assert b"15:51:12.933" == msg.get(273)


def test_utcto_microseconds():
    """Test UTCTimeOnly formatting of microseconds"""
    msg = FixMessage()
    t = 1484581872.933458
    msg.append_utc_time_only(273, t, 6)
    assert b"15:51:12.933458" == msg.get(273)


def test_utcto_seconds_only():
    """Test UTCTimeOnly formatting of seconds only"""
    msg = FixMessage()
    t = 1484581872.933458
    msg.append_utc_time_only(273, t, 0)
    assert b"15:51:12" == msg.get(273)


def test_utcto_bad_precision():
    """Test UTCTimeOnly bad time precision values"""
    msg = FixMessage()
    t = 1484581872.933458
    with pytest.raises(ValueError):
        msg.append_utc_time_only(273, t, 9)


def test_utcto_parts_15_51_12():
    msg = FixMessage()
    msg.append_utc_time_only_parts(1, 15, 51, 12)
    assert b"15:51:12" == msg.get(1)


def test_utcto_parts_15_51_12_933():
    msg = FixMessage()
    msg.append_utc_time_only_parts(1, 15, 51, 12, 933)
    assert b"15:51:12.933" == msg.get(1)


def test_utcto_parts_15_51_12_933_458():
    msg = FixMessage()
    msg.append_utc_time_only_parts(1, 15, 51, 12, 933, 458)
    assert b"15:51:12.933458" == msg.get(1)


def test_utcto_parts_bad_hour():
    msg = FixMessage()
    with pytest.raises(ValueError):
        msg.append_utc_time_only_parts(1, 24, 0, 0)
    with pytest.raises(ValueError):
        msg.append_utc_time_only_parts(1, -1, 0, 0)
    with pytest.raises(ValueError):
        msg.append_utc_time_only_parts(1, "a", 0, 0)


def test_utcto_parts_bad_minute():
    msg = FixMessage()
    with pytest.raises(ValueError):
        msg.append_utc_time_only_parts(1, 15, 60, 0)
    with pytest.raises(ValueError):
        msg.append_utc_time_only_parts(1, 15, -1, 0)
    with pytest.raises(ValueError):
        msg.append_utc_time_only_parts(1, 0, "b", 0)


def test_utcto_parts_bad_seconds():
    msg = FixMessage()
    with pytest.raises(ValueError):
        msg.append_utc_time_only_parts(1, 15, 51, 61)
    with pytest.raises(ValueError):
        msg.append_utc_time_only_parts(1, 15, 51, -1)
    with pytest.raises(ValueError):
        msg.append_utc_time_only_parts(1, 0, 0, "c")


def test_utcto_parts_bad_ms():
    msg = FixMessage()
    with pytest.raises(ValueError):
        msg.append_utc_time_only_parts(1, 15, 51, 12, 1000)
    with pytest.raises(ValueError):
        msg.append_utc_time_only_parts(1, 15, 51, 12, -1)
    with pytest.raises(ValueError):
        msg.append_utc_time_only_parts(1, 0, 0, 0, "d")


def test_utcto_parts_bad_us():
    msg = FixMessage()
    with pytest.raises(ValueError):
        msg.append_utc_time_only_parts(1, 15, 51, 12, 0, 1000)
    with pytest.raises(ValueError):
        msg.append_utc_time_only_parts(1, 15, 51, 12, 0, -1)
    with pytest.raises(ValueError):
        msg.append_utc_time_only_parts(1, 0, 0, 0, 0, "e")


def test_append_tzts_default():
    """Test TZTimeOnly with no supplied timestamp value"""
    msg = FixMessage()
    msg.append_tz_time_only(1253)
    assert msg.get(1253) is not None


def test_append_tzts_none():
    """Test TimezoneTimeOnly with explicit None"""
    msg = FixMessage()
    msg.append_tz_timestamp(1253, None)
    assert msg.get(1253) is not None


def test_tzts_bad_precision():
    """Test bad TZTimestamp precision value"""
    msg = FixMessage()
    t = 1484581872.933458
    with pytest.raises(ValueError):
        msg.append_tz_timestamp(1253, t, 9)


def test_tzto_bad_precision():
    """Test bad TZTimeOnly precision value"""
    msg = FixMessage()
    t = 1484581872.933458
    with pytest.raises(ValueError):
        msg.append_tz_time_only(1079, t, 9)


def test_tzto_parts_15_51_240():
    """Test TZTimeOnly with hour and minute components,
    full hour offset"""
    msg = FixMessage()
    msg.append_tz_time_only_parts(1, 15, 51, offset=-240)
    assert b"15:51-04" == msg.get(1)


def test_tzto_parts_15_51_270():
    """Test TZTimeOnly with hour, minute and second components,
    full hour offset"""
    msg = FixMessage()
    msg.append_tz_time_only_parts(1, 15, 51, offset=-270)
    assert b"15:51-04:30" == msg.get(1)


def test_tzto_parts_15_51_12_270():
    """Test TZTimeOnly with hour, minute and second components,
    partial hour offset."""
    msg = FixMessage()
    msg.append_tz_time_only_parts(1, 15, 51, 12, offset=-270)
    assert b"15:51:12-04:30" == msg.get(1)


def test_tzto_parts_15_51_12_933_270():
    """Test TZTimeOnly with h, m, s and ms components,
    partial hour offset."""
    msg = FixMessage()
    msg.append_tz_time_only_parts(1, 15, 51, 12, 933, offset=-270)
    assert b"15:51:12.933-04:30" == msg.get(1)


def test_tzto_parts_15_51_12_933_458_270():
    """Test TZTimeOnly with h, m, s, ms, and us components,
    partial hour offset."""
    msg = FixMessage()
    msg.append_tz_time_only_parts(1, 15, 51, 12, 933, 458, offset=-270)
    assert b"15:51:12.933458-04:30" == msg.get(1)


def test_tzto_parts_15_51_12_933_458_150():
    """Test TZTimeOnly with h, m, s, ms, and us components,
    partial hour offset."""
    msg = FixMessage()
    msg.append_tz_time_only_parts(1, 15, 51, 12, 933, 458, offset=150)
    assert b"15:51:12.933458+02:30" == msg.get(1)


def test_tzto_parts_bad_hour():
    """Test TZTimeOnly with out-of-range hour components"""
    msg = FixMessage()
    with pytest.raises(ValueError):
        msg.append_tz_time_only_parts(1, 24, 0, 0)
    with pytest.raises(ValueError):
        msg.append_tz_time_only_parts(1, -1, 0, 0)
    with pytest.raises(ValueError):
        msg.append_tz_time_only_parts(1, "a", 0, 0)


def test_tzto_parts_bad_minute():
    """Test TZTimeOnly with out-of-range minute components"""
    msg = FixMessage()
    with pytest.raises(ValueError):
        msg.append_tz_time_only_parts(1, 15, 60, 0)
    with pytest.raises(ValueError):
        msg.append_tz_time_only_parts(1, 15, -1, 0)
    with pytest.raises(ValueError):
        msg.append_tz_time_only_parts(1, 0, "b", 0)


def test_tzto_parts_bad_seconds():
    """Test TZTimeOnly with out-of-range seconds components"""
    msg = FixMessage()
    with pytest.raises(ValueError):
        msg.append_tz_time_only_parts(1, 15, 51, 61)
    with pytest.raises(ValueError):
        msg.append_tz_time_only_parts(1, 15, 51, -1)
    with pytest.raises(ValueError):
        msg.append_tz_time_only_parts(1, 0, 0, "c")


def test_tzto_parts_bad_ms():
    """Test TZTimeOnly with out-of-range milliseconds components"""
    msg = FixMessage()
    with pytest.raises(ValueError):
        msg.append_tz_time_only_parts(1, 15, 51, 12, 1000)
    with pytest.raises(ValueError):
        msg.append_tz_time_only_parts(1, 15, 51, 12, -1)
    with pytest.raises(ValueError):
        msg.append_tz_time_only_parts(1, 0, 0, 0, "d")


def test_tzto_parts_bad_us():
    """Test TZTimeOnly with out-of-range microseconds components"""
    msg = FixMessage()
    with pytest.raises(ValueError):
        msg.append_tz_time_only_parts(1, 15, 51, 12, 0, 1000)
    with pytest.raises(ValueError):
        msg.append_tz_time_only_parts(1, 15, 51, 12, 0, -1)
    with pytest.raises(ValueError):
        msg.append_tz_time_only_parts(1, 0, 0, 0, 0, "e")


def test_header_field():
    """Test use of header flag"""
    msg = FixMessage()
    msg.append_pair(20000, "third")
    msg.append_pair(20001, "first", header=True)
    msg.append_pair(20002, "second", header=True)
    assert (b"20001=first\x01" b"20002=second\x01" b"20000=third\x01") == msg.encode(True)


def test_strings():
    """Test adding fields from a sequence of tag=value strings"""
    msg = FixMessage()
    msg.append_strings(["8=FIX.4.4", "35=0"])
    assert (b"8=FIX.4.4\x01" b"9=5\x01" b"35=0\x01" b"10=163\x01") == msg.encode()


def test_contains():
    """Test use of 'in' and 'not in' operators"""
    msg = FixMessage()
    msg.append_strings(["8=FIX.4.4", "35=0"])
    assert 8 in msg
    assert 35 in msg
    assert 9 not in msg
    assert 10 not in msg


def test_none_value():
    """Test encoding of None value"""
    msg = FixMessage()
    msg.append_pair(99999, None)
    assert b"99999" not in msg


def test_remove_simple():
    """Test removal of single, existent field."""

    msg = FixMessage()
    msg.append_pair(8, b"FIX.4.2")
    assert 1 == msg.count()
    result = msg.remove(8)
    assert b"FIX.4.2" == result
    assert 0 == msg.count()


def test_remove_not_found():
    """Test removal of non-existent field."""
    msg = FixMessage()
    msg.append_pair(8, b"FIX.4.2")
    msg.append_pair(35, b"D")
    msg.append_utc_timestamp(52)
    assert 3 == msg.count()
    result = msg.remove(9)
    assert result is None
    assert 3 == msg.count()


def test_remove_nth():
    """Test removal of nth field."""
    msg = FixMessage()
    msg.append_pair(99999, 1)
    msg.append_pair(99999, 99999)
    msg.append_pair(99999, 2)
    assert 3 == msg.count()
    result = msg.remove(99999, 2)
    assert b"99999" == result
    assert 2 == msg.count()
    assert b"1" == msg.get(99999, 1)
    assert b"2" == msg.get(99999, 2)


def test_str():
    """Test conversion to string."""
    msg = FixMessage()
    msg.append_pair(1, 1)
    msg.append_pair(2, "foo")
    msg.append_pair(3, b"bar")
    msg.append_pair(4, 3.1415679)

    buffer = str(msg)
    assert buffer is not None
    assert type(buffer) is str
    assert "1=1|2=foo|3=bar|4=3.1415679" == buffer


def test_to_String():
    """Test conversion to string with separator."""
    msg = FixMessage()
    msg.append_pair(1, 1)
    msg.append_pair(2, "foo")
    msg.append_pair(3, b"bar")
    msg.append_pair(4, 3.1415679)

    buffer = msg.to_string("XXX")
    assert buffer is not None
    assert type(buffer) is str
    assert "1=1XXX2=fooXXX3=barXXX4=3.1415679" == buffer


def test_eq():
    """Test __equals__ override."""
    m1 = FixMessage()
    m1.append_pair(1, "one")
    m1.append_pair(2, "two")
    m1.append_pair(2, "to")
    m1.append_pair(2, "too")
    m1.append_pair(3, "end")

    m2 = FixMessage()
    m2.append_pair(3, "end")
    m2.append_pair(2, "too")
    m2.append_pair(2, "to")
    assert not (m1 == m2)

    m2.append_pair(2, "two")
    m2.append_pair(1, "one")
    assert m1 == m2


def test_ne():
    """Test __ne__ override."""
    m1 = FixMessage()
    m1.append_pair(1, "one")
    m1.append_pair(2, "two")
    m1.append_pair(2, "to")
    m1.append_pair(2, "too")
    m1.append_pair(3, "end")

    m2 = FixMessage()
    m2.append_pair(3, "end")
    m2.append_pair(2, "too")
    m2.append_pair(2, "to")
    assert m1 != m2

    m2.append_pair(2, "two")
    m2.append_pair(1, "one")
    assert not (m1 != m2)


def test_tag_bytes():
    """Test bytes tag value returns bytes."""
    assert b"123" == _fix_tag(b"123")
    assert type(_fix_tag(b"123")) is bytes


def test_tag_str():
    """Test string tag value returns bytes."""
    assert b"123" == _fix_tag("123")
    assert type(_fix_tag("123")) is bytes


def test_tag_int():
    """Test integer tag value returns bytes."""
    assert b"123" == _fix_tag(123)
    assert type(_fix_tag(123)) is bytes


def test_val_bytes():
    """Test bytes value returns bytes."""
    assert b"123" == _fix_val(b"123")
    assert type(_fix_val(b"123")) is bytes


def test_val_str():
    """Test string value returns bytes."""
    assert b"123" == _fix_val("123")
    assert type(_fix_val("123")) is bytes


def test_int_value_zero():
    """Test integer value: zero."""
    m = FixMessage()
    m.append_pair(34, 0)
    b = m.encode(raw=True)
    assert b == b"34=0\x01"


def test_int_value_one():
    """Test integer value: one"""
    m = FixMessage()
    m.append_pair(34, 1)
    b = m.encode(raw=True)
    assert b == b"34=1\x01"


def test_int_value_32bit():
    """Test integer value: 2**32-1"""
    m = FixMessage()
    m.append_pair(34, 0xFFFFFFFF)
    b = m.encode(raw=True)
    assert b == b"34=4294967295\x01"


def test_int_value_33bit():
    """Test integer value: 2**32"""
    m = FixMessage()
    m.append_pair(34, 0xFFFFFFFF + 1)
    b = m.encode(raw=True)
    assert b == b"34=4294967296\x01"


def test_int_value_64bit():
    """Test integer value: 2**64-1"""
    m = FixMessage()
    m.append_pair(34, 0xFFFFFFFFFFFFFFFF)
    b = m.encode(raw=True)
    assert b == b"34=18446744073709551615\x01"


def test_int_value_65bit():
    """Test integer value: 2**64"""
    m = FixMessage()
    m.append_pair(34, 0xFFFFFFFFFFFFFFFF + 1)
    b = m.encode(raw=True)
    assert b == b"34=18446744073709551616\x01"


def test_intenum_value():
    class TagEnum(enum.IntEnum):
        BeginString = 8
        Length = 9
        MsgType = 35
        Checksum = 10

    m = FixMessage()
    m.append_pair(TagEnum.MsgType, b"D")
    b = m.encode(raw=True)
    assert b == b"35=D\x01"


@pytest.mark.parametrize("value", [bytearray(b"a\x00b\xff"), memoryview(b"a\x00b\xff")])
def test_val_bytes_like(value):
    """bytearray and memoryview values are used as bytes, not as their repr."""
    assert _fix_val(value) == b"a\x00b\xff"
    assert type(_fix_val(value)) is bytes

    m = FixMessage()
    m.append_pair(58, value)
    assert m.get(58) == b"a\x00b\xff"


def test_str_utf8():
    """String values are UTF-8 encoded, so str() decodes them as UTF-8."""
    msg = FixMessage()
    msg.append_pair(58, "café ☕")
    assert str(msg) == "58=café ☕"


def test_to_string_invalid_utf8():
    """Bytes that aren't valid UTF-8 (e.g. binary raw data) are shown escaped."""
    msg = FixMessage()
    msg.append_data(95, 96, b"\xff\x00raw\x01")
    msg.append_pair(58, "ok")
    assert msg.to_string() == "95=6|96=\\xff\x00raw\x01|58=ok"


def _fields(*pairs):
    """Make a message from (tag, value) pairs."""
    msg = FixMessage()
    for tag, value in pairs:
        msg.append_pair(tag, value)
    return msg


def test_compare_any_order():
    """Messages with the same fields in a different order are equal."""
    a = _fields((8, "FIX.4.2"), (35, "D"), (11, "a"), (58, "b"))
    b = _fields((58, "b"), (11, "a"), (35, "D"), (8, "FIX.4.2"))
    assert a == b


def test_compare_counts_duplicates():
    """Repeated fields must be repeated the same number of times."""
    a = _fields((35, "D"), (58, "x"), (58, "x"), (58, "y"))
    b = _fields((35, "D"), (58, "x"), (58, "y"), (58, "y"))
    assert a != b
    assert a == _fields((58, "y"), (58, "x"), (35, "D"), (58, "x"))


def test_compare_unhashable_pairs():
    """Fields changed directly to unhashable values still compare."""
    a = _fields((35, "D"), (58, "x"))
    b = _fields((35, "D"))
    b._pairs.append((b"58", bytearray(b"x")))
    assert a == b
    b._pairs[-1] = (b"58", bytearray(b"y"))
    assert a != b


def test_encode_round_trip_checks():
    """Encoded messages pass the parser's BodyLength and CheckSum checks."""
    msg = _fields((8, "FIX.4.4"), (35, "D"), (49, "SENDER"), (58, "été"))
    msg.append_data(95, 96, b"\x01\xff=raw")
    msg.append_pair(52, "20261210-10:00:00.000", header=True)
    buf = msg.encode()
    parser = FixParser(validate_checksum=True, validate_body_length=True)
    parser.append_buffer(buf)
    parsed = parser.get_message()
    assert parsed.encode() == buf


def test_encode_field_order():
    """encode() writes 8, 9 and 35 first and 10 last, whatever their stored order."""
    msg = _fields((58, "x"), (10, "999"), (35, "D"), (9, "1"), (8, "FIX.4.2"))
    assert msg.encode() == b"8=FIX.4.2\x019=10\x0135=D\x0158=x\x0110=004\x01"


def test_encode_tags_not_bytes():
    """Integer and str tags put into 'pairs' directly are written normally."""
    msg = _fields((8, "FIX.4.2"), (35, "D"))
    msg._pairs.append((58, b"x"))
    msg._pairs.append(("049", b"y"))
    assert msg.encode() == _fields((8, "FIX.4.2"), (35, "D"), (58, "x"), (49, "y")).encode()


def test_get_begin_string_and_message_type():
    """The getters return the last BeginString and MsgType appended, or None."""
    msg = FixMessage()
    assert msg.get_begin_string() is None
    assert msg.get_message_type() is None
    msg.append_pair(8, "FIX.4.2")
    msg.append_pair(35, "D")
    assert msg.get_begin_string() == b"FIX.4.2"
    assert msg.get_message_type() == b"D"
    msg.append_pair(35, "8")
    assert msg.get_message_type() == b"8"


@pytest.mark.parametrize("name", ["pairs", "begin_string", "message_type"])
def test_deprecated_attribute_get(name):
    """Reading a deprecated attribute warns, pointing at the caller."""
    msg = _fields((8, "FIX.4.2"), (35, "D"))
    with pytest.warns(DeprecationWarning, match=name) as record:
        value = getattr(msg, name)
    assert record[0].filename == __file__
    expected = {
        "pairs": [(b"8", b"FIX.4.2"), (b"35", b"D")],
        "begin_string": b"FIX.4.2",
        "message_type": b"D",
    }
    assert value == expected[name]


def test_deprecated_pairs_is_live():
    """The deprecated 'pairs' list is the message's own list."""
    msg = _fields((35, "D"))
    with pytest.warns(DeprecationWarning):
        msg.pairs.append((b"58", b"x"))
    assert msg.get(58) == b"x"


@pytest.mark.parametrize(
    "name, value, check",
    [
        ("pairs", [(b"58", b"x")], lambda m: list(m) == [(58, b"x")]),
        ("begin_string", b"FIX.4.4", lambda m: m.get_begin_string() == b"FIX.4.4"),
        ("message_type", b"A", lambda m: m.get_message_type() == b"A"),
    ],
)
def test_deprecated_attribute_set(name, value, check):
    """Setting a deprecated attribute warns, and still sets it."""
    msg = FixMessage()
    with pytest.warns(DeprecationWarning, match=name) as record:
        setattr(msg, name, value)
    assert record[0].filename == __file__
    assert check(msg)


def test_append_time_warning_points_at_caller():
    """The append_time() deprecation warning names the caller's line."""
    msg = FixMessage()
    with pytest.warns(DeprecationWarning, match="append_time") as record:
        msg.append_time(52)
    assert record[0].filename == __file__


def test_len():
    """len() is the number of fields, as count() is."""
    msg = FixMessage()
    assert len(msg) == 0
    msg.append_pair(8, "FIX.4.2")
    msg.append_pair(35, "A")
    msg.append_pair(58, "x")
    msg.append_pair(58, "y")
    assert len(msg) == msg.count() == 4


def test_empty_message_is_false():
    """An empty message is false; a message with fields is true."""
    msg = FixMessage()
    assert not msg
    msg.append_pair(35, "0")
    assert msg


def test_parsed_message_is_true():
    """Messages from the parser always have fields, so are true."""
    parser = FixParser()
    parser.append_buffer(b"8=FIX.4.2\x019=5\x0135=0\x0110=161\x01")
    msg = parser.get_message()
    assert msg


def test_iteration():
    """Iteration gives each field as an integer tag and bytes value, in order."""
    msg = _fields((8, "FIX.4.2"), (35, "A"), (108, 30), (58, "x"), (58, "y"))
    assert list(msg) == [(8, b"FIX.4.2"), (35, b"A"), (108, b"30"), (58, b"x"), (58, b"y")]
    assert list(msg) == [msg[i] for i in range(len(msg))]


def test_iteration_tags_as_stored():
    """Tags stored in other forms are iterated as integers, like msg[n]."""
    msg = FixMessage()
    msg.append_pair("035", "D")
    msg.append_pair(" 49", "SENDER")
    assert list(msg) == [(35, b"D"), (49, b"SENDER")]
    assert list(msg) == [msg[0], msg[1]]


def test_index_out_of_range():
    """Indexing past the last field raises IndexError."""
    msg = _fields((8, "FIX.4.2"), (35, "A"))
    assert msg[1] == (35, b"A")
    with pytest.raises(IndexError):
        msg[2]
