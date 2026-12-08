########################################################################
# SimpleFIX
# Copyright (C) 2016-2026, David Arnold.
#
# Permission is hereby granted, free of charge, to any person obtaining a
# copy of this software and associated documentation files (the "Software"),
# to deal in the Software without restriction, including without limitation
# the rights to use, copy, modify, merge, publish, distribute, sublicense,
# and/or sell copies of the Software, and to permit persons to whom the
# Software is furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING
# FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
# DEALINGS IN THE SOFTWARE.
#
########################################################################

"""Tests for timestamp fields, with exact expected values.

Tests that depend on the local timezone set it with a POSIX `TZ` string,
so they don't need the system timezone database.  They need
`time.tzset()`, which Windows doesn't have, so they're skipped there.
"""

import datetime
import time

import pytest

from simplefix import FixMessage

UTC = datetime.timezone.utc

# 2017-01-16 15:51:12.933458 UTC, and the same time of day in July.
T_JAN = datetime.datetime(2017, 1, 16, 15, 51, 12, 933458, tzinfo=UTC).timestamp()
T_JUL = datetime.datetime(2017, 7, 16, 15, 51, 12, 933458, tzinfo=UTC).timestamp()

# T_JAN as an aware datetime at UTC-05:00, for tests that don't need to
# change the local timezone.
AWARE_MINUS_5 = datetime.datetime.fromtimestamp(T_JAN, datetime.timezone(datetime.timedelta(hours=-5)))

# POSIX TZ strings: the offset is hours *west* of UTC.
TZ_UTC = "UTC0"
TZ_SYDNEY = "AEST-10AEDT,M10.1.0,M4.1.0/3"
TZ_NEW_YORK = "EST5EDT,M3.2.0,M11.1.0"
TZ_INDIA = "IST-5:30"
TZ_NEWFOUNDLAND = "NST3:30NDT,M3.2.0,M11.1.0"
TZ_MINUS_30 = "MTH0:30"  # UTC-00:30: an offset of less than an hour west.

needs_tzset = pytest.mark.skipif(not hasattr(time, "tzset"), reason="time.tzset() is not available on Windows")


@pytest.fixture
def local_tz(monkeypatch):
    """Return a function that sets the process's local timezone."""

    def set_tz(tz):
        monkeypatch.setenv("TZ", tz)
        time.tzset()

    yield set_tz
    monkeypatch.undo()
    time.tzset()


def zone(name):
    """Return a ZoneInfo zone, or skip the test if there's no tz database."""
    zoneinfo = pytest.importorskip("zoneinfo")
    try:
        return zoneinfo.ZoneInfo(name)
    except zoneinfo.ZoneInfoNotFoundError:
        pytest.skip(f"timezone database has no {name}")


def seconds_apart(a, b):
    """Seconds between two times of day, allowing for midnight."""
    d = abs((a.hour * 3600 + a.minute * 60 + a.second) - (b.hour * 3600 + b.minute * 60 + b.second))
    return min(d, 86400 - d)


# (local timezone, timestamp, expected TZTimestamp with milliseconds)
LOCAL_CASES = [
    (TZ_UTC, T_JAN, "20170116-15:51:12.933Z"),
    (TZ_SYDNEY, T_JAN, "20170117-02:51:12.933+11"),
    (TZ_SYDNEY, T_JUL, "20170717-01:51:12.933+10"),
    (TZ_NEW_YORK, T_JAN, "20170116-10:51:12.933-05"),
    (TZ_NEW_YORK, T_JUL, "20170716-11:51:12.933-04"),
    (TZ_INDIA, T_JAN, "20170116-21:21:12.933+05:30"),
    (TZ_NEWFOUNDLAND, T_JAN, "20170116-12:21:12.933-03:30"),
    (TZ_NEWFOUNDLAND, T_JUL, "20170716-13:21:12.933-02:30"),
    (TZ_MINUS_30, T_JAN, "20170116-15:21:12.933-00:30"),
]


def time_only(timestamp_str):
    """The TZTimeOnly part of a TZTimestamp string."""
    return timestamp_str.split("-", 1)[1]


########################################################################
# TZTimestamp and TZTimeOnly, from the local timezone.


@needs_tzset
@pytest.mark.parametrize("tz, t, expected", LOCAL_CASES)
def test_tzts_float(local_tz, tz, t, expected):
    """A float timestamp gets the local offset in effect at that time."""
    local_tz(tz)
    msg = FixMessage()
    msg.append_tz_timestamp(1132, t)
    assert msg.get(1132) == expected.encode()


@needs_tzset
@pytest.mark.parametrize("tz, t, expected", LOCAL_CASES)
def test_tzto_float(local_tz, tz, t, expected):
    """A float timestamp gets the local offset in effect at that time."""
    local_tz(tz)
    msg = FixMessage()
    msg.append_tz_time_only(1079, t)
    assert msg.get(1079) == time_only(expected).encode()


@needs_tzset
@pytest.mark.parametrize("tz, t, expected", LOCAL_CASES)
def test_tzts_int(local_tz, tz, t, expected):
    """An int timestamp works like a float one."""
    local_tz(tz)
    msg = FixMessage()
    msg.append_tz_timestamp(1132, int(t), precision=0)
    # Drop the ".933": the int has no fraction, and precision 0 shows none.
    assert msg.get(1132) == (expected[:17] + expected[21:]).encode()


@needs_tzset
@pytest.mark.parametrize("tz, t, expected", LOCAL_CASES)
def test_tzts_naive_datetime(local_tz, tz, t, expected):
    """A naive datetime is local time, with the offset at that date."""
    local_tz(tz)
    naive = datetime.datetime.fromtimestamp(t)
    msg = FixMessage()
    msg.append_tz_timestamp(1132, naive)
    msg.append_tz_time_only(1079, naive)
    assert msg.get(1132) == expected.encode()
    assert msg.get(1079) == time_only(expected).encode()


@pytest.mark.parametrize(
    "precision, expected",
    [
        (0, "20170116-10:51:12-05"),
        (3, "20170116-10:51:12.933-05"),
        (6, "20170116-10:51:12.933458-05"),
    ],
)
def test_tzts_precision(precision, expected):
    msg = FixMessage()
    msg.append_tz_timestamp(1132, AWARE_MINUS_5, precision)
    assert msg.get(1132) == expected.encode()


@pytest.mark.parametrize(
    "precision, expected",
    [
        (None, "10:51-05"),
        (0, "10:51:12-05"),
        (3, "10:51:12.933-05"),
        (6, "10:51:12.933458-05"),
    ],
)
def test_tzto_precision(precision, expected):
    msg = FixMessage()
    msg.append_tz_time_only(1079, AWARE_MINUS_5, precision)
    assert msg.get(1079) == expected.encode()


@needs_tzset
def test_tzts_none_is_local_now(local_tz):
    """None gives the current local time, with the local offset."""
    local_tz(TZ_INDIA)
    msg = FixMessage()
    msg.append_tz_timestamp(1132)
    value = msg.get(1132).decode()
    assert value.endswith("+05:30")
    written = datetime.datetime.strptime(value[:-6], "%Y%m%d-%H:%M:%S.%f")
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5, minutes=30)))
    assert seconds_apart(written, now) < 5


@needs_tzset
def test_tzto_none_is_local_now(local_tz):
    """None gives the current local time (not UTC), with the local offset."""
    local_tz(TZ_INDIA)
    msg = FixMessage()
    msg.append_tz_time_only(1079)
    value = msg.get(1079).decode()
    assert value.endswith("+05:30")
    written = datetime.datetime.strptime(value[:-6], "%H:%M:%S.%f")
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5, minutes=30)))
    assert seconds_apart(written, now) < 5


@needs_tzset
def test_tz_naive_ambiguous_time_is_first(local_tz):
    """An ambiguous local time (DST ending) is taken as the first one."""
    local_tz(TZ_NEW_YORK)
    naive = datetime.datetime(2017, 11, 5, 1, 30)
    msg = FixMessage()
    msg.append_tz_timestamp(1132, naive, precision=0)
    assert msg.get(1132) == b"20171105-01:30:00-04"


@needs_tzset
def test_tz_naive_nonexistent_time(local_tz):
    """A local time skipped by DST uses the offset from before the change."""
    local_tz(TZ_NEW_YORK)
    naive = datetime.datetime(2017, 3, 12, 2, 30)
    msg = FixMessage()
    msg.append_tz_timestamp(1132, naive, precision=0)
    assert msg.get(1132) == b"20170312-02:30:00-05"


########################################################################
# TZTimestamp and TZTimeOnly, from aware datetimes: these don't depend
# on the local timezone, so they run everywhere.


@pytest.mark.parametrize(
    "hours, minutes, expected",
    [
        (0, 0, "20170116-15:51:12.933Z"),
        (-5, 0, "20170116-10:51:12.933-05"),
        (11, 0, "20170117-02:51:12.933+11"),
        (5, 30, "20170116-21:21:12.933+05:30"),
        (0, -30, "20170116-15:21:12.933-00:30"),
    ],
)
def test_tz_aware_fixed_offset(hours, minutes, expected):
    """An aware datetime is written in its own zone."""
    tz = datetime.timezone(datetime.timedelta(hours=hours, minutes=minutes))
    aware = datetime.datetime.fromtimestamp(T_JAN, tz)
    msg = FixMessage()
    msg.append_tz_timestamp(1132, aware)
    msg.append_tz_time_only(1079, aware)
    assert msg.get(1132) == expected.encode()
    assert msg.get(1079) == time_only(expected).encode()


@pytest.mark.parametrize(
    "t, expected",
    [
        (T_JAN, "20170116-10:51:12.933-05"),
        (T_JUL, "20170716-11:51:12.933-04"),
    ],
)
def test_tz_aware_zoneinfo(t, expected):
    """An aware datetime gets its zone's offset at that date."""
    aware = datetime.datetime.fromtimestamp(t, zone("America/New_York"))
    msg = FixMessage()
    msg.append_tz_timestamp(1132, aware)
    msg.append_tz_time_only(1079, aware)
    assert msg.get(1132) == expected.encode()
    assert msg.get(1079) == time_only(expected).encode()


@needs_tzset
def test_tz_aware_ignores_local_zone(local_tz):
    """An aware datetime keeps its own zone, whatever the local zone."""
    local_tz(TZ_SYDNEY)
    aware = datetime.datetime.fromtimestamp(T_JAN, datetime.timezone(datetime.timedelta(hours=-5)))
    msg = FixMessage()
    msg.append_tz_timestamp(1132, aware)
    msg.append_tz_time_only(1079, aware)
    assert msg.get(1132) == b"20170116-10:51:12.933-05"
    assert msg.get(1079) == b"10:51:12.933-05"


@pytest.mark.parametrize("bad", [True, "20170116", datetime.date(2017, 1, 16)])
def test_tz_bad_type(bad):
    msg = FixMessage()
    with pytest.raises(TypeError):
        msg.append_tz_timestamp(1132, bad)
    with pytest.raises(TypeError):
        msg.append_tz_time_only(1079, bad)


########################################################################
# UTCTimestamp and UTCTimeOnly.


def test_utc_int():
    msg = FixMessage()
    msg.append_utc_timestamp(52, int(T_JAN))
    msg.append_utc_time_only(273, int(T_JAN))
    assert msg.get(52) == b"20170116-15:51:12.000"
    assert msg.get(273) == b"15:51:12.000"


@pytest.mark.parametrize("hours", [-5, 0, 11])
def test_utc_aware_converted(hours):
    """An aware datetime in another zone is converted to UTC."""
    tz = datetime.timezone(datetime.timedelta(hours=hours))
    aware = datetime.datetime.fromtimestamp(T_JAN, tz)
    msg = FixMessage()
    msg.append_utc_timestamp(52, aware)
    msg.append_utc_time_only(273, aware)
    assert msg.get(52) == b"20170116-15:51:12.933"
    assert msg.get(273) == b"15:51:12.933"


def test_utc_naive_unchanged():
    """A naive datetime is taken to be UTC already."""
    naive = datetime.datetime(2017, 1, 16, 15, 51, 12, 933458)
    msg = FixMessage()
    msg.append_utc_timestamp(52, naive)
    assert msg.get(52) == b"20170116-15:51:12.933"


@pytest.mark.parametrize("bad", [True, "20170116", datetime.date(2017, 1, 16)])
def test_utc_bad_type(bad):
    msg = FixMessage()
    with pytest.raises(TypeError):
        msg.append_utc_timestamp(52, bad)
    with pytest.raises(TypeError):
        msg.append_utc_time_only(273, bad)


########################################################################
# append_time() (deprecated).


def test_time_epoch_is_not_now():
    """0.0 is the epoch, not "now"."""
    msg = FixMessage()
    with pytest.deprecated_call():
        msg.append_time(52, 0.0)
    assert msg.get(52) == b"19700101-00:00:00.000"


def test_time_int():
    msg = FixMessage()
    with pytest.deprecated_call():
        msg.append_time(52, int(T_JAN))
    assert msg.get(52) == b"20170116-15:51:12.000"


@needs_tzset
@pytest.mark.parametrize(
    "t, expected",
    [
        (T_JAN, "20170116-10:51:12.933"),
        (T_JUL, "20170716-11:51:12.933"),
    ],
)
def test_time_local_uses_offset_at_that_time(local_tz, t, expected):
    local_tz(TZ_NEW_YORK)
    msg = FixMessage()
    with pytest.deprecated_call():
        msg.append_time(52, t, utc=False)
    assert msg.get(52) == expected.encode()


@needs_tzset
def test_time_none_is_always_utc(local_tz):
    """Documented: None gives UTC, even with utc=False."""
    local_tz(TZ_INDIA)
    msg = FixMessage()
    with pytest.deprecated_call():
        msg.append_time(52, utc=False)
    written = datetime.datetime.strptime(msg.get(52).decode(), "%Y%m%d-%H:%M:%S.%f")
    assert seconds_apart(written, datetime.datetime.now(UTC)) < 5


########################################################################
# Offset formatting.


@pytest.mark.parametrize(
    "offset, expected",
    [
        (0, "Z"),
        (60, "+01"),
        (600, "+10"),
        (-60, "-01"),
        (-600, "-10"),
        (90, "+01:30"),
        (-90, "-01:30"),
        (330, "+05:30"),
        (-210, "-03:30"),
        (30, "+00:30"),
        (-30, "-00:30"),
        (-1, "-00:01"),
        (-59, "-00:59"),
        (1439, "+23:59"),
        (-1439, "-23:59"),
        (60.0, "+01"),  # A whole-valued float is fine.
        ("90", "+01:30"),  # As is a string of digits.
    ],
)
def test_offset_string(offset, expected):
    assert FixMessage._tz_offset_string(offset) == expected


@pytest.mark.parametrize("offset", [1440, 1500, -1440, -1500, 1440.0])
def test_offset_out_of_range(offset):
    """Offsets must be less than a day either side of UTC."""
    with pytest.raises(ValueError, match="out of allowed range"):
        FixMessage._tz_offset_string(offset)
    with pytest.raises(ValueError, match="out of allowed range"):
        FixMessage().append_tz_time_only_parts(1079, 15, 51, offset=offset)


@pytest.mark.parametrize("offset", [0.5, 90.5, -30.25, 1439.9, -1439.9])
def test_offset_fractional(offset):
    """Offsets must be whole minutes."""
    with pytest.raises(ValueError, match="whole number of minutes"):
        FixMessage._tz_offset_string(offset)
    with pytest.raises(ValueError, match="whole number of minutes"):
        FixMessage().append_tz_time_only_parts(1079, 15, 51, offset=offset)


def test_tzto_parts_small_negative_offset():
    msg = FixMessage()
    msg.append_tz_time_only_parts(1079, 15, 51, offset=-30)
    assert msg.get(1079) == b"15:51-00:30"
