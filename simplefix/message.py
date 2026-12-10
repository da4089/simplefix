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

# Implements generic FIX protocol.
#
# Each message is a collection of tag+value pairs.  Tags are integers,
# but values are converted to strings when they're set (if not
# before).  The pairs are maintained in order of creation.  Duplicates
# and repeating groups are allowed.
#
# If tags 8, 9 or 10 are not supplied, they will be automatically
# added in the correct location, and with correct values.  You can
# supply these tags in the wrong order for testing error handling.

import collections
import datetime
import numbers
import warnings
from collections.abc import Iterable, Iterator
from typing import Any, SupportsInt, TypeGuard, cast

from . import errors
from .constants import SOH_STR

# Types accepted for a tag: an integer (or anything with __int__), or
# its digits as str or bytes.
_Tag = SupportsInt | str | bytes

# Types accepted for a value: text (encoded as UTF-8), bytes or another
# bytes-like object, or a number (written in decimal).
_Value = str | bytes | bytearray | memoryview | SupportsInt

# Types accepted for a timestamp: a datetime, seconds since the Unix
# epoch, or None for now.
_Timestamp = datetime.datetime | float | None

# Types accepted for a time component (hours, minutes, etc.).
_Number = SupportsInt | str

# Fields that encode() writes itself, in the header and trailer.
_ENCODE_SKIP_TAGS = frozenset((b"8", b"9", b"35", b"10"))

_UTC = datetime.timezone.utc


def _fix_val(value: object) -> bytes:
    """(Internal) Make a FIX value from a string, bytes-like object, or number."""
    if isinstance(value, bytes):
        return value

    if isinstance(value, (bytearray, memoryview)):
        return bytes(value)

    if isinstance(value, str):
        return value.encode("UTF-8")

    return str(value).encode("ASCII")


def _fix_tag(value: Any) -> bytes:
    """(Internal) Make a FIX tag value from string, bytes, or integer."""
    if hasattr(value, "__int__"):
        return str(int(value)).encode("ASCII")

    if isinstance(value, bytes):
        return value

    if isinstance(value, str):
        return value.encode("ASCII")

    return str(value).encode("ASCII")


def _checked_tag(tag: object) -> tuple[bytes, int]:
    """(Internal) Check a tag, returning its wire bytes and integer value.

    A tag must be a positive integer, or a str or bytes made only of
    ASCII digits, without leading zeros.  Raises TagNotNumberError if
    the tag isn't a whole number, or IllegalTagNumberError if it is a
    number, but not a legal tag number.
    """
    if isinstance(tag, bool):
        raise errors.IllegalTagNumberError(f"Tag must be a positive integer, not {tag!r}")

    if isinstance(tag, numbers.Integral):
        number = int(tag)
        if number <= 0:
            raise errors.IllegalTagNumberError(f"Tag must be a positive integer, not {number}")
        return str(number).encode("ASCII"), number

    if isinstance(tag, str):
        if not tag.isascii():
            raise errors.TagNotNumberError(f"Tag must contain only ASCII digits: {tag!r}")
        tag_bytes = tag.encode("ASCII")
    elif isinstance(tag, bytes):
        tag_bytes = tag
    else:
        raise errors.TagNotNumberError(f"Tag must be an integer, str or bytes, not {type(tag).__name__}: {tag!r}")

    if not tag_bytes.isdigit():
        raise errors.TagNotNumberError(f"Tag must contain only ASCII digits: {tag!r}")
    if tag_bytes.startswith(b"0"):
        raise errors.IllegalTagNumberError(f"Tag must be a positive integer without leading zeros: {tag!r}")
    return tag_bytes, int(tag_bytes)


def _is_number(value: object) -> TypeGuard[float]:
    """(Internal) True for an int or float timestamp (but not a bool)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _bad_timestamp(value: object) -> TypeError:
    """(Internal) Make the TypeError for an unsupported timestamp type."""
    return TypeError(f"Timestamp must be None, a number, or a datetime.datetime, not {type(value).__name__}: {value!r}")


def _utc_datetime(timestamp: object) -> datetime.datetime:
    """(Internal) Get a datetime in UTC, for UTCTimestamp-type fields.

    :param timestamp: None (now), seconds since the Unix epoch, or a
    datetime.  A naive datetime is assumed to be UTC already; an aware
    one is converted to UTC.
    """
    if timestamp is None:
        return datetime.datetime.now(_UTC)
    if _is_number(timestamp):
        return datetime.datetime.fromtimestamp(timestamp, _UTC)
    if isinstance(timestamp, datetime.datetime):
        if timestamp.utcoffset() is None:
            return timestamp
        return timestamp.astimezone(_UTC)
    raise _bad_timestamp(timestamp)


def _local_datetime(timestamp: object) -> tuple[datetime.datetime, int]:
    """(Internal) Get a datetime and its UTC offset, for TZTimestamp-type fields.

    :param timestamp: None (now), seconds since the Unix epoch, or a
    datetime.
    :returns: (datetime, offset in minutes east of UTC).

    None and numbers give local time, with the local offset in effect at
    that moment.  A naive datetime is taken to be local time, with the
    local offset in effect at that date and time.  An aware datetime is
    kept in its own timezone, with that zone's offset at that date and
    time.

    For a naive local time that is ambiguous (repeated when daylight
    saving ends) or doesn't exist (skipped when it starts), the offset is
    the one in effect before the change, following Python's `fold=0`
    rule.  FIX has no way to distinguish the repeated times.
    """
    if timestamp is None:
        t = datetime.datetime.now(_UTC).astimezone()
    elif _is_number(timestamp):
        t = datetime.datetime.fromtimestamp(timestamp, _UTC).astimezone()
    elif isinstance(timestamp, datetime.datetime):
        if timestamp.utcoffset() is not None:
            t = timestamp
        else:
            # Naive: find the local offset at that local time.  Whole
            # seconds only, so float rounding can't affect the result.
            whole = timestamp.replace(microsecond=0)
            utc = datetime.datetime.fromtimestamp(whole.timestamp(), _UTC).replace(tzinfo=None)
            return timestamp, _offset_minutes(whole - utc)
    else:
        raise _bad_timestamp(timestamp)

    # t is aware, so it has a UTC offset.
    return t, _offset_minutes(cast(datetime.timedelta, t.utcoffset()))


def _offset_minutes(delta: datetime.timedelta) -> int:
    """(Internal) Convert a UTC offset timedelta to whole minutes east."""
    return int(delta.total_seconds() / 60)


class FixMessage:
    """FIX protocol message.

    FIX messages consist of an ordered list of tag=value pairs.  Tags
    are numbers, represented on the wire as strings.  Values may have
    various types, again all presented as strings on the wire.

    This class stores a FIX message.  With validation enabled, it
    checks that each tag is a legal tag number, and that values don't
    contain SOH (except in data added by append_data()).  It does
    not check the
    content of values, nor the presence of tags required for
    compliance with a specific FIX protocol version.

    """

    def __init__(self, validate: bool = False) -> None:
        """Initialise a FIX message.

        :param validate: If True, check each field as it is added:
        tags must be positive integers (or strings of ASCII digits)
        without leading zeros, and values must not be empty, nor
        contain SOH, except in the data value passed to append_data()
        (which also adds the length field that lets the data be
        parsed).  If False (the default), fields are
        stored as given, for example to create malformed messages for
        testing.

        NOTE: message validation will be enabled by default in the
        next major release.

        Validation can be turned on or off later with set_validate().
        """
        self._validate = validate
        self._begin_string: bytes | None = None
        self._message_type: bytes | None = None
        self._pairs: list[tuple[bytes, bytes]] = []
        self._header_index = 0

    def set_validate(self, value: bool = True) -> None:
        """Turn checking of fields added to this message on or off.

        :param value: If True, check each field as it is added (see
        the constructor's 'validate' parameter).  Fields already added
        aren't checked.
        """
        self._validate = value

    def get_begin_string(self) -> bytes | None:
        """Return the value of the BeginString (8) field, or None.

        This is the value of the last BeginString field appended, as
        bytes, or None if there isn't one.
        """
        return self._begin_string

    def get_message_type(self) -> bytes | None:
        """Return the value of the MsgType (35) field, or None.

        This is the value of the last MsgType field appended, as bytes,
        or None if there isn't one.
        """
        return self._message_type

    @staticmethod
    def _deprecated_attribute(name: str, instead: str) -> None:
        """(Internal) Warn that an attribute is deprecated."""
        warnings.warn(
            f"simplefix.FixMessage.{name} is deprecated, and will be removed in "
            f"the next major release.  Use {instead} instead.",
            DeprecationWarning,
            stacklevel=3,
        )

    @property
    def pairs(self) -> list[tuple[bytes, bytes]]:
        """(Deprecated) The message's (tag, value) pairs, as a list.

        Use iteration ('for tag, value in message'), indexing
        (message[n]), count(), get(), or encode(raw=True) instead.
        """
        self._deprecated_attribute("pairs", "iteration over the message, or get()")
        return self._pairs

    @pairs.setter
    def pairs(self, value: list[tuple[bytes, bytes]]) -> None:
        self._deprecated_attribute("pairs", "append_pair() and remove()")
        self._pairs = value

    @property
    def begin_string(self) -> bytes | None:
        """(Deprecated) The BeginString (8) value: use get_begin_string()."""
        self._deprecated_attribute("begin_string", "get_begin_string()")
        return self._begin_string

    @begin_string.setter
    def begin_string(self, value: bytes | None) -> None:
        self._deprecated_attribute("begin_string", "append_pair(8, ...)")
        self._begin_string = value

    @property
    def message_type(self) -> bytes | None:
        """(Deprecated) The MsgType (35) value: use get_message_type()."""
        self._deprecated_attribute("message_type", "get_message_type()")
        return self._message_type

    @message_type.setter
    def message_type(self, value: bytes | None) -> None:
        self._deprecated_attribute("message_type", "append_pair(35, ...)")
        self._message_type = value

    def count(self) -> int:
        """Return the number of pairs in this message."""
        return len(self._pairs)

    def __len__(self) -> int:
        """Return the number of fields in this message, for len().

        Note that this means an empty message is false (for example, in
        'if message:').  Messages returned by FixParser.get_message()
        always have at least one field.
        """
        return len(self._pairs)

    def __iter__(self) -> Iterator[tuple[int, bytes]]:
        """Iterate over the fields, as (tag, value) pairs.

        Tags are returned as integers, and values as bytes.
        """
        for tag, value in self._pairs:
            yield int(tag), value

    def append_pair(self, tag: _Tag | None, value: _Value | None, header: bool = False) -> None:
        """Append a tag=value pair to this message.

        :param tag: Integer or string FIX tag number.
        :param value: FIX tag value.
        :param header: Append to header if True; default to body.

        Both parameters are explicitly converted to strings before
        storage, so it's ok to pass integers if that's easier for
        your program logic.

        Note: a Python 'None' value will be silently ignored, and
        no field is appended.

        If validation is enabled for this message TagNotNumberError is
        raised if the tag isn't a whole number, IllegalTagNumberError
        if it is zero, negative, or has leading zeros, and
        IllegalValueError if the value is empty or contains SOH.  To
        send data that may contain SOH, use append_data(), which also
        adds the length field.  A data tag such as RawData (96) used on
        its own, without a length field, is an ordinary field.

        """
        self._append(tag, value, header, False)

    def _append(self, tag: _Tag | None, value: _Value | None, header: bool, allow_soh: bool) -> None:
        """(Internal) Append a tag=value pair, checking it if required."""
        if tag is None or value is None:
            return

        self._store(*self._prepare(tag, value, allow_soh), header)

    def _prepare(self, tag: _Tag, value: _Value, allow_soh: bool) -> tuple[bytes, int, bytes]:
        """(Internal) Convert (and if required, check) a tag and value.

        Returns the tag as bytes, the tag as an integer, and the value
        as bytes.
        """
        if not self._validate:
            return _fix_tag(tag), int(tag), _fix_val(value)

        tag_bytes, tag_int = _checked_tag(tag)
        value_bytes = _fix_val(value)
        if len(value_bytes) == 0:
            raise errors.IllegalValueError(f"Value for tag {tag_int} is empty")
        if not allow_soh and SOH_STR in value_bytes:
            raise errors.IllegalValueError(f"Value for tag {tag_int} contains SOH: {value_bytes!r}")
        return tag_bytes, tag_int, value_bytes

    def _store(self, tag_bytes: bytes, tag_int: int, value_bytes: bytes, header: bool) -> None:
        """(Internal) Store a converted tag and value."""
        if tag_int == 8:
            self._begin_string = value_bytes

        if tag_int == 35:
            self._message_type = value_bytes

        if header:
            self._pairs.insert(self._header_index, (tag_bytes, value_bytes))
            self._header_index += 1
        else:
            self._pairs.append((tag_bytes, value_bytes))

    def append_time(
        self, tag: _Tag, timestamp: _Timestamp = None, precision: int = 3, utc: bool = True, header: bool = False
    ) -> None:
        """Append a time field to this message.

        :param tag: Integer or string FIX tag number.
        :param timestamp: Time (see below) value to append, or None for now.
        :param precision: Number of decimal digits.  Zero for seconds only,
        three for milliseconds, 6 for microseconds.  Defaults to milliseconds.
        :param utc: Use UTC if True, local time if False.  Only applies
        to a numeric timestamp: None always gives the current UTC time,
        and a datetime is written as it is.
        :param header: Append to header if True; default to body.

        THIS METHOD IS DEPRECATED!
        USE append_utc_timestamp() OR append_tz_timestamp() INSTEAD.

        Append a timestamp in FIX format from a Python time.time() value
        (an int or float), or a datetime.datetime value.  No UTC offset is
        written, so local time (utc=False) is not valid in a FIX
        UTCTimestamp field.

        Note that prior to FIX 5.0, precision must be zero or three to be
        compliant with the standard.
        """
        warnings.warn(
            "simplefix.FixMessage.append_time() is deprecated. "
            "Use append_utc_timestamp() or append_tz_timestamp() "
            "instead.",
            DeprecationWarning,
            stacklevel=2,
        )
        if timestamp is None:
            t = datetime.datetime.now(_UTC)

        elif _is_number(timestamp):
            t = datetime.datetime.fromtimestamp(timestamp, _UTC)
            if not utc:
                t = t.astimezone()

        else:
            t = cast(datetime.datetime, timestamp)

        s = f"{t:%Y%m%d-%H:%M:%S}"
        if precision == 3:
            s += f".{t.microsecond // 1000:03d}"
        elif precision == 6:
            s += f".{t.microsecond:06d}"
        elif precision != 0:
            raise ValueError("Precision should be one of 0, 3 or 6 digits")

        self.append_pair(tag, s, header=header)

    def _append_utc_datetime(self, tag: _Tag, fmt: str, ts: _Timestamp, precision: int, header: bool) -> None:
        """(Internal) Append formatted datetime."""
        t = _utc_datetime(ts)

        if precision == 0:
            s = t.strftime(fmt)
        elif precision == 3:
            s = f"{t.strftime(fmt)}.{t.microsecond // 1000:03d}"
        elif precision == 6:
            s = f"{t.strftime(fmt)}.{t.microsecond:06d}"
        else:
            raise ValueError("Precision should be one of 0, 3 or 6 digits")

        self.append_pair(tag, s, header=header)

    def append_utc_timestamp(
        self, tag: _Tag, timestamp: _Timestamp = None, precision: int = 3, header: bool = False
    ) -> None:
        """Append a field with a UTCTimestamp value.

        :param tag: Integer or string FIX tag number.
        :param timestamp: Time value, see below.
        :param precision: Number of decimal places: 0, 3 (ms) or 6 (us).
        :param header: Append to FIX header if True; default to body.

        The `timestamp` value should be a datetime, such as created by
        datetime.datetime.now(datetime.timezone.utc); a number (int or
        float) of seconds since midnight 1 Jan 1970 UTC, such as returned
        by time.time(); or, None, to use the current UTC time.

        A timezone-aware datetime is converted to UTC.  A naive datetime
        is assumed to be in UTC already.

        Precision values other than zero (seconds), 3 (milliseconds),
        or 6 (microseconds) will raise an exception.  Note that prior
        to FIX 5.0, only values of 0 or 3 comply with the standard.
        """
        self._append_utc_datetime(tag, "%Y%m%d-%H:%M:%S", timestamp, precision, header)

    def append_utc_time_only(
        self, tag: _Tag, timestamp: _Timestamp = None, precision: int = 3, header: bool = False
    ) -> None:
        """Append a field with a UTCTimeOnly value.

        :param tag: Integer or string FIX tag number.
        :param timestamp: Time value, see below.
        :param precision: Number of decimal places: 0, 3 (ms) or 6 (us).
        :param header: Append to FIX header if True; default to body.

        The `timestamp` value should be a datetime, such as created by
        datetime.datetime.now(datetime.timezone.utc); a number (int or
        float) of seconds since midnight 1 Jan 1970 UTC, such as returned
        by time.time(); or, None, to use the current UTC time.

        A timezone-aware datetime is converted to UTC.  A naive datetime
        is assumed to be in UTC already.

        Precision values other than zero (seconds), 3 (milliseconds),
        or 6 (microseconds) will raise an exception.  Note that prior
        to FIX 5.0, only values of 0 or 3 comply with the standard.
        """
        self._append_utc_datetime(tag, "%H:%M:%S", timestamp, precision, header)

    def append_utc_time_only_parts(
        self,
        tag: _Tag,
        h: _Number,
        m: _Number,
        s: _Number,
        ms: _Number | None = None,
        us: _Number | None = None,
        header: bool = False,
    ) -> None:
        """Append a field with a UTCTimeOnly value from components.

        :param tag: Integer or string FIX tag number.
        :param h: Hours, in range 0 to 23.
        :param m: Minutes, in range 0 to 59.
        :param s: Seconds, in range 0 to 59 (60 for leap second).
        :param ms: Optional milliseconds, in range 0 to 999.
        :param us: Optional microseconds, in range 0 to 999.
        :param header: Append to FIX header if True; default to body.

        Formats the UTCTimeOnly value from its components.

        If `ms` or `us` are None, the precision is truncated at
        that point.  Note that seconds are not optional, unlike in
        TZTimeOnly.
        """
        ih = int(h)
        if ih < 0 or ih > 23:
            raise ValueError(f"Hour value `h` ({ih}) out of range 0 to 23")
        im = int(m)
        if im < 0 or im > 59:
            raise ValueError(f"Minute value `m` ({im}) out of range 0 to 59")
        isec = int(s)
        if isec < 0 or isec > 60:
            raise ValueError(f"Seconds value `s` ({isec}) out of range 0 to 60")

        v = f"{ih:02d}:{im:02d}:{isec:02d}"

        if ms is not None:
            ims = int(ms)
            if ims < 0 or ims > 999:
                raise ValueError(f"Milliseconds value `ms` ({ims}) out of range 0 to 999")
            v += f".{ims:03d}"

            if us is not None:
                ius = int(us)
                if ius < 0 or ius > 999:
                    raise ValueError(f"Microseconds value `us` ({ius}) out of range 0 to 999")
                v += f"{ius:03d}"

        self.append_pair(tag, v, header=header)

    def append_tz_timestamp(
        self, tag: _Tag, timestamp: _Timestamp = None, precision: int = 3, header: bool = False
    ) -> None:
        """Append a field with a TZTimestamp value, derived from local time.

        :param tag: Integer or string FIX tag number.
        :param timestamp: Time value, see below.
        :param precision: Number of decimal places: 0, 3 (ms) or 6 (us).
        :param header: Append to FIX header if True; default to body.

        The `timestamp` value can be None, to use the current local time;
        a number (int or float) of seconds since midnight 1 Jan 1970 UTC,
        such as returned by time.time(), written as local time; or a
        datetime.datetime.

        A naive datetime, such as created by datetime.datetime.now(), is
        taken to be local time.  A timezone-aware datetime is written in
        its own timezone, not converted to local time.

        The UTC offset written is the one in effect at that date and time
        (so daylight saving is applied correctly).  For a naive local
        time that is repeated or skipped when daylight saving changes,
        the offset from before the change is used: FIX cannot represent
        the second of two repeated times.

        Precision values other than zero (seconds), 3 (milliseconds),
        or 6 (microseconds) will raise an exception.  Note that prior
        to FIX 5.0, only values of 0 or 3 comply with the standard.
        """
        local, offset = _local_datetime(timestamp)

        fmt = "%Y%m%d-%H:%M:%S"
        if precision == 0:
            s = local.strftime(fmt)
        elif precision == 3:
            s = f"{local.strftime(fmt)}.{local.microsecond // 1000:03d}"
        elif precision == 6:
            s = f"{local.strftime(fmt)}.{local.microsecond:06d}"
        else:
            raise ValueError(f"Precision ({precision}) should be one of 0, 3 or 6 digits")

        s += self._tz_offset_string(offset)
        self.append_pair(tag, s, header=header)

    def append_tz_time_only(
        self, tag: _Tag, timestamp: _Timestamp = None, precision: int | None = 3, header: bool = False
    ) -> None:
        """Append a field with a TZTimeOnly value.

        :param tag: Integer or string FIX tag number.
        :param timestamp: Time value, see below.
        :param precision: Number of decimal places: 0, 3 (ms) or 6 (us).
        :param header: Append to FIX header if True; default to body.

        The `timestamp` value can be None, to use the current local time;
        a number (int or float) of seconds since midnight 1 Jan 1970 UTC,
        such as returned by time.time(), written as local time; or a
        datetime.datetime.

        A naive datetime, such as created by datetime.datetime.now(),
        is taken to be local time.  A timezone-aware datetime is
        written as given with the offset derived from its timezone.

        The UTC offset written is the one in effect at that date and time
        (so daylight saving is applied correctly).  For a naive local
        time that is repeated or skipped when daylight saving changes,
        the offset from before the change is used: FIX cannot represent
        the second of repeated times.

        Precision values other than None (minutes), zero (seconds),
        3 (milliseconds), or 6 (microseconds) will raise an exception.
        Note that prior to FIX 5.0, only values of 0 or 3 comply with the
        standard.

        """
        t, offset = _local_datetime(timestamp)

        if precision is None:
            s = f"{t:%H:%M}"
        elif precision == 0:
            s = f"{t:%H:%M:%S}"
        elif precision == 3:
            s = f"{t:%H:%M:%S}.{t.microsecond // 1000:03d}"
        elif precision == 6:
            s = f"{t:%H:%M:%S}.{t.microsecond:06d}"
        else:
            raise ValueError("Precision should be one of None, 0, 3 or 6 digits")

        s += self._tz_offset_string(offset)
        self.append_pair(tag, s, header=header)

    def append_tz_time_only_parts(
        self,
        tag: _Tag,
        h: _Number,
        m: _Number,
        s: _Number | None = None,
        ms: _Number | None = None,
        us: _Number | None = None,
        offset: float | str = 0,
        header: bool = False,
    ) -> None:
        """Append a field with a TZTimeOnly value from components.

        :param tag: Integer or string FIX tag number.
        :param h: Hours, in range 0 to 23.
        :param m: Minutes, in range 0 to 59.
        :param s: Optional seconds, in range 0 to 59 (60 for leap second).
        :param ms: Optional milliseconds, in range 0 to 999.
        :param us: Optional microseconds, in range 0 to 999.
        :param offset: Whole minutes east of UTC, in range -1439 to +1439.
        :param header: Append to FIX header if True; default to body.

        Formats the TZTimeOnly value from its components.

        If `s`, `ms` or `us` are None, the precision is truncated at
        that point.
        """
        ih = int(h)
        if ih < 0 or ih > 23:
            raise ValueError(f"Hour value `h` ({ih}) out of range 0 to 23")

        im = int(m)
        if im < 0 or im > 59:
            raise ValueError(f"Minute value `m` ({im}) out of range 0 to 59")

        v = f"{ih:02}:{im:02}"

        if s is not None:
            isec = int(s)
            if isec < 0 or isec > 60:
                raise ValueError(f"Seconds value `s` ({isec}) " "out of range 0 to 60")
            v += f":{isec:02d}"

            if ms is not None:
                ims = int(ms)
                if ims < 0 or ims > 999:
                    raise ValueError(f"Milliseconds value `ms` ({ims}) " "out of range 0 to 999")
                v += f".{ims:03d}"

                if us is not None:
                    ius = int(us)
                    if ius < 0 or ius > 999:
                        raise ValueError(f"Microseconds value `us` ({ius}) " "out of range 0 to 999")
                    v += f"{ius:03d}"

        v += self._tz_offset_string(offset)
        self.append_pair(tag, v, header=header)

    def append_string(self, field: str, header: bool = False) -> None:
        """Append a tag=value pair in string format.

        :param field: String "tag=value" to be appended to this message.
        :param header: Append to header if True; default to body.

        The string is split at the first '=' character, and the resulting
        tag and value strings are appended to the message.
        """
        # Split into tag and value.
        bits = field.split("=", 1)
        if len(bits) != 2:
            raise ValueError("Field missing '=' separator.")

        # With validation, append_pair() checks the tag as written.
        if self._validate:
            self.append_pair(bits[0], bits[1], header=header)
            return

        # Check tag is an integer.
        try:
            tag_int = int(bits[0])
        except ValueError:
            raise ValueError("Tag value must be an integer")

        # Save.
        self.append_pair(tag_int, bits[1], header=header)

    def append_strings(self, string_list: Iterable[str], header: bool = False) -> None:
        """Append tag=pairs for each supplied string.

        :param string_list: List of "tag=value" strings.
        :param header: Append to header if True; default to body.

        Each string is split, and the resulting tag and value strings
        are appended to the message.
        """
        for s in string_list:
            self.append_string(s, header=header)

    def append_data(self, len_tag: _Tag, val_tag: _Tag, data: _Value | None, header: bool = False) -> None:
        """Append raw data, possibly including a embedded SOH.

        :param len_tag: Tag number for length field.
        :param val_tag: Tag number for value field.
        :param data: Raw data: bytes or another bytes-like object, a
        string (encoded as UTF-8), or a number.
        :param header: Append to header if True; default to body.

        Appends two pairs: a length pair, followed by a data pair,
        containing the raw data supplied.  The length is the number of
        bytes sent, after encoding.  Example fields that should use
        this method include: 95/96, 212/213, 354/355, etc.

        If data is None, both fields are silently omitted.  Both tags
        are required: a None tag raises TypeError.  (To send a data
        field such as RawData (96) on its own, without a length field,
        use append_pair().)

        The data value may contain SOH, even with validation enabled,
        and even if val_tag isn't one of the standard data fields.  If
        validation is enabled, both fields are checked before either is
        appended, so if one is rejected, the message is unchanged.
        """
        # As with append_pair(), a None value means no fields are added.
        if data is None:
            return

        if len_tag is None or val_tag is None:
            raise TypeError("append_data() requires both a length tag and a data tag, not None")

        data_bytes = _fix_val(data)

        length = self._prepare(len_tag, len(data_bytes), False)
        value = self._prepare(val_tag, data_bytes, True)
        self._store(*length, header)
        self._store(*value, header)

    def get(self, tag: _Tag, nth: SupportsInt = 1) -> bytes | None:
        """Return n-th value for tag.

        :param tag: FIX field tag number.
        :param nth: Index of tag if repeating, first is 1.
        :return: None if nothing found, otherwise value matching tag.

        Defaults to returning the first matching value of 'tag', but if
        the 'nth' parameter is overridden, can get repeated fields.
        """
        needle = _fix_tag(tag)
        n = int(nth)

        for t, v in self._pairs:
            if t == needle:
                n -= 1
                if n == 0:
                    return v

        return None

    def remove(self, tag: _Tag, nth: SupportsInt = 1) -> bytes | None:
        """Remove the n-th occurrence of tag in this message.

        :param tag: FIX field tag number to be removed.
        :param nth: Index of tag if repeating, first is 1.
        :returns: Value of the field if removed, None otherwise.
        """
        needle = _fix_tag(tag)
        n = int(nth)

        for i in range(len(self._pairs)):
            t, v = self._pairs[i]
            if t == needle:
                n -= 1
                if n == 0:
                    self._pairs.pop(i)
                    return v

        return None

    def encode(self, raw: bool = False) -> bytes:
        """Convert message to on-the-wire FIX format.

        :param raw: If True, encode pairs exactly as provided.

        Unless 'raw' is set, this function will calculate and
        correctly set the BodyLength (9) and Checksum (10) fields, and
        ensure that the BeginString (8), Body Length (9), Message Type
        (35) and Checksum (10) fields are in the right positions.  It
        also writes each tag in its normal form (for example, a tag
        stored as "035" with validation disabled is written as "35"),
        and raises TagNotNumberError for a tag that isn't a number.

        If 'raw' is set, tags are written exactly as stored.

        This function does no further validation of the message content.
        """
        if raw:
            return b"".join([tag + b"=" + value + SOH_STR for tag, value in self._pairs])

        # Cooked: the body is the message type, then the other fields.
        # (The message type is filled in once it has been checked, after
        # the tags.)
        parts = [b"35=", b"", SOH_STR]
        for tag, value in self._pairs:
            if tag.__class__ is not bytes or not tag.isdigit() or tag[0] == 0x30:
                # Not already in its normal form (digits, with no
                # leading zero), so normalise it.
                try:
                    tag = b"%d" % int(tag)
                except (TypeError, ValueError) as e:
                    raise errors.TagNotNumberError(f"Tag is not a number: {tag!r}") from e
            if tag in _ENCODE_SKIP_TAGS:
                continue
            parts.append(tag + b"=" + value + SOH_STR)

        if self._message_type is None:
            raise ValueError("No message type set")
        if not self._begin_string:
            raise ValueError("No begin string set")
        parts[1] = self._message_type
        body = b"".join(parts)

        # BodyLength is the length of the body: from the byte after the
        # BodyLength field's SOH, up to (and including) the SOH before
        # the CheckSum.  CheckSum is the sum of all the bytes before it.
        header = b"8=" + self._begin_string + SOH_STR + b"9=%d" % len(body) + SOH_STR
        checksum = (sum(header) + sum(body)) % 256
        return b"".join((header, body, b"10=%03d" % checksum, SOH_STR))

    def __str__(self) -> str:
        """Return string form of message contents."""
        return self.to_string("|")

    def to_string(self, separator: str = "|") -> str:
        """Return string form of message.

        :param separator: Field separator, defaults to '|'.
        :returns: String representation of this FIX message.

        Note that the output from this function is NOT a legal
        FIX message (see encode() for that): this is for logging
        or other human-oriented consumption.

        Values are decoded as UTF-8.  Bytes that aren't valid UTF-8
        (such as binary raw data) are shown as escapes like `\\xff`."""

        return separator.join(
            f"{tag.decode('ascii')}={value.decode('utf-8', 'backslashreplace')}" for tag, value in self._pairs
        )

    def __eq__(self, other: object) -> bool:
        """Compare with another FixMessage.

        :param other: Message to compare.

        Messages are equal if they have the same fields (tag=value
        pairs), in any order, with any repeated field repeated the same
        number of times.  Comparing with anything other than a
        FixMessage returns NotImplemented, so Python can ask the other
        object (and otherwise treats them as unequal).
        """
        if not isinstance(other, FixMessage):
            return NotImplemented

        # Check pairs list lengths.
        if len(self._pairs) != len(other._pairs):
            return False

        # Compare the fields in any order, counting duplicates.
        try:
            return collections.Counter(self._pairs) == collections.Counter(other._pairs)
        except TypeError:
            # A field that can't be hashed (only possible if the
            # deprecated 'pairs' list was changed directly): compare one
            # field at a time.
            pass

        tmp = [(pair[0], pair[1]) for pair in self._pairs]
        for pair in other._pairs:
            try:
                tmp.remove(pair)
            except ValueError:
                return False

        return True

    # Disable hashing, since FixMessage is mutable.
    __hash__ = None  # type: ignore[assignment]

    def __getitem__(self, item_index: int) -> tuple[int, bytes]:
        """Return the field at a position, as a (tag, value) pair.

        :param item_index: Numeric index in range 0 to length - 1

        Supports 'message[n]' access.  Tags are returned as integers,
        and values as bytes.
        """
        if item_index >= len(self._pairs):
            raise IndexError

        tag, value = self._pairs[item_index]
        return int(tag), value

    def __contains__(self, item: object) -> bool:
        """Directly support 'in' and 'not in' operators.

        :param item: Tag value to check.
        """
        needle = _fix_tag(item)
        for tag, _ in self._pairs:
            if tag == needle:
                return True

        return False

    @staticmethod
    def _tz_offset_string(offset: float | str) -> str:
        """(Internal) Convert TZ offset in minutes east to string.

        :param offset: Offset in whole minutes east (-1439 to +1439).
        """
        io = int(offset)
        if isinstance(offset, numbers.Real) and io != offset:
            raise ValueError(f"Timezone `offset` ({offset!r}) must be a whole number of minutes")

        if io < -1439 or io > 1439:
            raise ValueError(f"Timezone `offset` ({io}) out of allowed range -1439 to +1439 minutes")

        if io == 0:
            return "Z"

        sign = "+" if io > 0 else "-"
        h, m = divmod(abs(io), 60)
        if m == 0:
            return f"{sign}{h:02d}"
        return f"{sign}{h:02d}:{m:02d}"


########################################################################
