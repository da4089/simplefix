#! /usr/bin/env python
########################################################################
# SimpleFIX
# Copyright (C) 2016-2023, David Arnold.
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
import time

import pytest

from simplefix import FixMessage
from simplefix.message import fix_tag, fix_val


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
    assert (b"8=FIX.4.4\x01"
            b"9=5\x01"
            b"35=0\x01"
            b"10=163\x01") == pkt.encode()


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
    msg.append_pair(8, b'FIX.4.2')
    msg.append_pair(35, b'D')
    msg.append_pair(5001, b'AAAAA')
    assert (b"8=FIX.4.2\x01"
            b"9=16\x01"
            b"35=D\x01"
            b"5001=AAAAA\x01"
            b"10=048\x01") == msg.encode()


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

    assert s.encode('ascii') == msg.get(52)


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


def test_offset_range():
    msg = FixMessage()
    with pytest.raises(ValueError):
        msg._tz_offset_string(1500)
    with pytest.raises(ValueError):
        msg._tz_offset_string(1440)

    msg._tz_offset_string(1439)
    msg._tz_offset_string(0)
    msg._tz_offset_string(-1439)

    with pytest.raises(ValueError):
        msg._tz_offset_string(-1440)
    with pytest.raises(ValueError):
        msg._tz_offset_string(-1500)


def test_offset_hours():
    msg = FixMessage()
    assert "Z" == msg._tz_offset_string(0)
    assert "+01" == msg._tz_offset_string(60)
    assert "+10" == msg._tz_offset_string(600)
    assert "-01" == msg._tz_offset_string(-60)
    assert "-10" == msg._tz_offset_string(-600)


def test_offset_minutes():
    msg = FixMessage()
    assert "+01:30" == msg._tz_offset_string(90)
    assert "-01:30" == msg._tz_offset_string(-90)
    assert "+23:59" == msg._tz_offset_string(1439)
    assert "-23:59" == msg._tz_offset_string(-1439)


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


def calculate_tz_offset(t):
    local = datetime.datetime.fromtimestamp(t, tz=datetime.datetime.now().astimezone().tzinfo)
    utc = datetime.datetime.fromtimestamp(t, tz=datetime.timezone.utc)
    td = local - utc
    offset = int(((td.days * 86400) + td.seconds) / 60)
    return offset


def test_append_tzts_float():
    msg = FixMessage()
    t = 1484581872.933458
    msg.append_tz_timestamp(1132, t)

    test = time.localtime(t)
    s = "%04u%02u%02u-%02u:%02u:%02u.%03u" % \
        (test.tm_year, test.tm_mon, test.tm_mday,
         test.tm_hour, test.tm_min, test.tm_sec,
         int((t - int(t)) * 1000))
    offset = calculate_tz_offset(t)
    if offset == 0:
        s += "Z"
    else:
        offset_hours = abs(offset) / 60
        offset_mins = abs(offset) % 60

        s += "%c%02u" % ("+" if offset > 0 else "-", offset_hours)
        if offset_mins > 0:
            s += ":%02u" % offset_mins

    assert s.encode('ascii') == msg.get(1132)


def test_append_tzts_datetime():
    msg = FixMessage()
    t = 1484581872.933458
    local = datetime.datetime.fromtimestamp(t, tz=datetime.datetime.now().astimezone().tzinfo)
    msg.append_tz_timestamp(1132, local)

    test = time.localtime(t)
    s = "%04u%02u%02u-%02u:%02u:%02u.%03u" % \
        (test.tm_year, test.tm_mon, test.tm_mday,
         test.tm_hour, test.tm_min, test.tm_sec,
         int((t - int(t)) * 1000))
    offset = calculate_tz_offset(t)
    if offset == 0:
        s += "Z"
    else:
        offset_hours = abs(offset) / 60
        offset_mins = abs(offset) % 60

        s += "%c%02u" % ("+" if offset > 0 else "-", offset_hours)
        if offset_mins > 0:
            s += ":%02u" % offset_mins

    assert s.encode('ascii') == msg.get(1132)


def test_tzts_microseconds():
    """Test formatting of TZTimestamp values with microseconds"""
    msg = FixMessage()
    t = 1484581872.933458
    msg.append_tz_timestamp(1253, t, 6)

    test = time.localtime(t)
    s = "%04u%02u%02u-%02u:%02u:%02u.%06u" % \
        (test.tm_year, test.tm_mon, test.tm_mday,
         test.tm_hour, test.tm_min, test.tm_sec,
         int((t % 1) * 1e6))
    offset = calculate_tz_offset(t)
    if offset == 0:
        s += "Z"
    else:
        offset_hours = abs(offset) / 60
        offset_mins = abs(offset) % 60

        s += "%c%02u" % ("+" if offset > 0 else "-", offset_hours)
        if offset_mins > 0:
            s += ":%02u" % offset_mins

    assert s.encode('ascii') == msg.get(1253)


def test_tzts_seconds_only():
    """Test formatting of TZTimestamp values with seconds only"""
    msg = FixMessage()
    t = 1484581872.933458
    msg.append_tz_timestamp(1253, t, 0)

    test = time.localtime(t)
    s = "%04u%02u%02u-%02u:%02u:%02u" % \
        (test.tm_year, test.tm_mon, test.tm_mday,
         test.tm_hour, test.tm_min, test.tm_sec)
    offset = calculate_tz_offset(t)
    if offset == 0:
        s += "Z"
    else:
        offset_hours = abs(offset) / 60
        offset_mins = abs(offset) % 60

        s += "%c%02u" % ("+" if offset > 0 else "-", offset_hours)
        if offset_mins > 0:
            s += ":%02u" % offset_mins

    assert s.encode('ascii') == msg.get(1253)


def test_tzts_bad_precision():
    """Test bad TZTimestamp precision value"""
    msg = FixMessage()
    t = 1484581872.933458
    with pytest.raises(ValueError):
        msg.append_tz_timestamp(1253, t, 9)


def test_tzto_datetime():
    msg = FixMessage()
    t = 1484581872.933458
    local = datetime.datetime.fromtimestamp(t, tz=datetime.datetime.now().astimezone().tzinfo)
    msg.append_tz_time_only(1079, local)

    test = time.localtime(t)
    s = "%02u:%02u:%02u.%03u" % \
        (test.tm_hour, test.tm_min, test.tm_sec, int((t % 1) * 1e3))
    offset = calculate_tz_offset(t)
    if offset == 0:
        s += "Z"
    else:
        offset_hours = abs(offset) / 60
        offset_mins = abs(offset) % 60

        s += "%c%02u" % ("+" if offset > 0 else "-", offset_hours)
        if offset_mins > 0:
            s += ":%02u" % offset_mins

    assert s.encode('ascii') == msg.get(1079)


def test_tzto_minutes():
    """Test TZTimeOnly formatting without seconds"""
    msg = FixMessage()
    t = 1484581872.933458
    msg.append_tz_time_only(1079, t, precision=None)

    test = time.localtime(t)
    s = "%02u:%02u" % (test.tm_hour, test.tm_min)
    offset = calculate_tz_offset(t)
    if offset == 0:
        s += "Z"
    else:
        offset_hours = abs(offset) / 60
        offset_mins = abs(offset) % 60

        s += "%c%02u" % ("+" if offset > 0 else "-", offset_hours)
        if offset_mins > 0:
            s += ":%02u" % offset_mins

    assert s.encode('ascii') == msg.get(1079)


def test_tzto_microseconds():
    """Test formatting of TZTimeOnly values with microseconds"""
    msg = FixMessage()
    t = 1484581872.933458
    msg.append_tz_time_only(1079, t, 6)

    test = time.localtime(t)
    s = "%02u:%02u:%02u.%06u" % \
        (test.tm_hour, test.tm_min, test.tm_sec, int((t % 1) * 1e6))
    offset = calculate_tz_offset(t)
    if offset == 0:
        s += "Z"
    else:
        offset_hours = abs(offset) / 60
        offset_mins = abs(offset) % 60

        s += "%c%02u" % ("+" if offset > 0 else "-", offset_hours)
        if offset_mins > 0:
            s += ":%02u" % offset_mins

    assert s.encode('ascii') == msg.get(1079)


def test_tzto_seconds_only():
    """Test formatting of TZTimeOnly values with seconds only"""
    msg = FixMessage()
    t = 1484581872.933458
    msg.append_tz_time_only(1079, t, 0)

    test = time.localtime(t)
    s = "%02u:%02u:%02u" % \
        (test.tm_hour, test.tm_min, test.tm_sec)
    offset = calculate_tz_offset(t)
    if offset == 0:
        s += "Z"
    else:
        offset_hours = abs(offset) / 60
        offset_mins = abs(offset) % 60

        s += "%c%02u" % ("+" if offset > 0 else "-", offset_hours)
        if offset_mins > 0:
            s += ":%02u" % offset_mins

    assert s.encode('ascii') == msg.get(1079)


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
    assert (b"20001=first\x01"
            b"20002=second\x01"
            b"20000=third\x01") == msg.encode(True)


def test_strings():
    """Test adding fields from a sequence of tag=value strings"""
    msg = FixMessage()
    msg.append_strings(["8=FIX.4.4", "35=0"])
    assert (b"8=FIX.4.4\x01"
            b"9=5\x01"
            b"35=0\x01"
            b"10=163\x01") == msg.encode()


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
    assert b'99999' not in msg


def test_remove_simple():
    """Test removal of single, existent field."""

    msg = FixMessage()
    msg.append_pair(8, b'FIX.4.2')
    assert 1 == msg.count()
    result = msg.remove(8)
    assert b'FIX.4.2' == result
    assert 0 == msg.count()


def test_remove_not_found():
    """Test removal of non-existent field."""
    msg = FixMessage()
    msg.append_pair(8, b'FIX.4.2')
    msg.append_pair(35, b'D')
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
    assert b'99999' == result
    assert 2 == msg.count()
    assert b'1' == msg.get(99999, 1)
    assert b'2' == msg.get(99999, 2)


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

    buffer = msg.to_string('XXX')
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
    assert b"123" == fix_tag(b"123")
    assert type(fix_tag(b"123")) is bytes


def test_tag_str():
    """Test string tag value returns bytes."""
    assert b"123" == fix_tag("123")
    assert type(fix_tag("123")) is bytes


def test_tag_int():
    """Test integer tag value returns bytes."""
    assert b"123" == fix_tag(123)
    assert type(fix_tag(123)) is bytes


def test_val_bytes():
    """Test bytes value returns bytes."""
    assert b"123" == fix_val(b"123")
    assert type(fix_val(b"123")) is bytes


def test_val_str():
    """Test string value returns bytes."""
    assert b"123" == fix_val("123")
    assert type(fix_val("123")) is bytes


def test_int_value_zero():
    """Test integer value: zero."""
    m = FixMessage()
    m.append_pair(34, 0)
    b = m.encode(raw=True)
    assert b == b'34=0\x01'


def test_int_value_one():
    """Test integer value: one"""
    m = FixMessage()
    m.append_pair(34, 1)
    b = m.encode(raw=True)
    assert b == b'34=1\x01'


def test_int_value_32bit():
    """Test integer value: 2**32-1"""
    m = FixMessage()
    m.append_pair(34, 0xffffffff)
    b = m.encode(raw=True)
    assert b == b'34=4294967295\x01'


def test_int_value_33bit():
    """Test integer value: 2**32"""
    m = FixMessage()
    m.append_pair(34, 0xffffffff + 1)
    b = m.encode(raw=True)
    assert b == b'34=4294967296\x01'


def test_int_value_64bit():
    """Test integer value: 2**64-1"""
    m = FixMessage()
    m.append_pair(34, 0xffffffffffffffff)
    b = m.encode(raw=True)
    assert b == b'34=18446744073709551615\x01'


def test_int_value_65bit():
    """Test integer value: 2**64"""
    m = FixMessage()
    m.append_pair(34, 0xffffffffffffffff + 1)
    b = m.encode(raw=True)
    assert b == b'34=18446744073709551616\x01'


def test_intenum_value():
    class TagEnum(enum.IntEnum):
        BeginString = 8
        Length = 9
        MsgType = 35
        Checksum = 10

    m = FixMessage()
    m.append_pair(TagEnum.MsgType, b'D')
    b = m.encode(raw=True)
    assert b == b'35=D\x01'
