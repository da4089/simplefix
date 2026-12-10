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
"""Tests for the tag and value checks when building messages."""

import array
import enum

import pytest

from simplefix import FixMessage, FixParser, errors
from simplefix.message import _fix_tag


def _raw(pairs):
    """The raw encoding of the given (tag, value) pairs."""
    return b"".join(tag + b"=" + value + b"\x01" for tag, value in pairs)


class Tag(enum.IntEnum):
    """An IntEnum, as used for named tags."""

    Text = 58


# Accepted tags, and the bytes they are stored as.
GOOD_TAGS = [
    (58, b"58"),
    (1, b"1"),
    (Tag.Text, b"58"),
    ("58", b"58"),
    (b"58", b"58"),
    ("9999999", b"9999999"),
]

# Tags that aren't whole numbers: TagNotNumberError, but not the subclass.
NOT_NUMBER_TAGS = ["abc", "", " 35", "35 ", "+10", "-5", "3.5", "35a", "٣٥", b"abc", b"", 35.0, 35.7, object()]

# Numbers that aren't legal tag numbers: IllegalTagNumberError.
ILLEGAL_TAGS = [0, -5, True, False, "0", "035", b"035", b"00"]


@pytest.mark.parametrize("tag, stored", GOOD_TAGS)
def test_good_tag(tag, stored):
    """Legal tags are accepted, and stored as plain digits."""
    m = FixMessage(validate=True)
    m.append_pair(tag, "x")
    assert m.encode(raw=True) == _raw([(stored, b"x")])


@pytest.mark.parametrize("tag", NOT_NUMBER_TAGS)
def test_tag_not_number(tag):
    """Tags that aren't whole numbers raise TagNotNumberError."""
    m = FixMessage(validate=True)
    with pytest.raises(errors.TagNotNumberError) as info:
        m.append_pair(tag, "x")
    assert type(info.value) is errors.TagNotNumberError
    assert m.encode(raw=True) == _raw([])


@pytest.mark.parametrize("tag", ILLEGAL_TAGS)
def test_tag_illegal_number(tag):
    """Zero, negative, boolean and zero-padded tags raise IllegalTagNumberError."""
    m = FixMessage(validate=True)
    with pytest.raises(errors.IllegalTagNumberError):
        m.append_pair(tag, "x")
    assert m.encode(raw=True) == _raw([])


def test_tag_error_classes():
    """Both tag errors are ValueErrors, and the illegal one is also a TagNotNumberError."""
    assert issubclass(errors.TagNotNumberError, ValueError)
    assert issubclass(errors.IllegalTagNumberError, errors.TagNotNumberError)
    assert issubclass(errors.IllegalValueError, ValueError)
    assert not issubclass(errors.IllegalValueError, errors.ParsingError)


def test_value_with_soh():
    """A value containing SOH can't be used to inject another field."""
    m = FixMessage(validate=True)
    m.append_pair(8, "FIX.4.2")
    m.append_pair(35, "D")
    with pytest.raises(errors.IllegalValueError):
        m.append_pair(58, "hi\x0149=EVIL")
    with pytest.raises(errors.IllegalValueError):
        m.append_pair(58, b"hi\x01")
    with pytest.raises(errors.IllegalValueError):
        m.append_pair(35, "\x01")
    assert m.encode() == b"8=FIX.4.2\x019=5\x0135=D\x0110=181\x01"


def test_value_with_soh_other_methods():
    """The SOH check applies to append_string() and append_strings() too."""
    m = FixMessage(validate=True)
    with pytest.raises(errors.IllegalValueError):
        m.append_string("58=a\x0149=EVIL")
    with pytest.raises(errors.IllegalValueError):
        m.append_strings(["1=ok", "58=a\x01"])
    assert m.encode(raw=True) == _raw([(b"1", b"ok")])


def test_other_append_methods_check_tag():
    """The tag check applies to the other append methods."""
    m = FixMessage(validate=True)
    with pytest.raises(errors.IllegalTagNumberError):
        m.append_utc_timestamp(0, 0)
    with pytest.raises(errors.IllegalTagNumberError):
        m.append_tz_time_only_parts("052", 1, 2)
    with pytest.raises(errors.TagNotNumberError):
        m.append_data("x", 96, b"data")
    with pytest.raises(errors.IllegalTagNumberError):
        m.append_string("035=D")
    assert m.encode(raw=True) == _raw([])


@pytest.mark.parametrize("tag", [96, 213, 5002])
def test_append_pair_data_tag_rejects_soh(tag):
    """append_pair() rejects SOH even for data tags: it never adds the length field."""
    m = FixMessage(validate=True)
    m.append_pair(95, 5)
    with pytest.raises(errors.IllegalValueError):
        m.append_pair(tag, b"a\x01b=c")
    assert m.encode(raw=True) == _raw([(b"95", b"5")])


def test_raw_data_tag_alone():
    """RawData (96) without a length field, e.g. for a password, is an ordinary field."""
    m = FixMessage(validate=True)
    m.append_pair(8, "FIX.4.4")
    m.append_pair(35, "A")
    m.append_pair(553, "user")
    m.append_pair(96, "secret")
    m.append_pair(98, 0)
    m.append_pair(108, 30)
    p = FixParser()
    p.append_buffer(m.encode())
    parsed = p.get_message()
    assert parsed.get(96) == b"secret"
    assert parsed.get(98) == b"0"
    assert parsed.get(108) == b"30"


def test_append_data_allows_soh():
    """append_data() may send SOH in any data field, including custom tags."""
    m = FixMessage(validate=True)
    m.append_data(5001, 5002, b"a\x01b")
    assert m.encode(raw=True) == _raw([(b"5001", b"3"), (b"5002", b"a\x01b")])


def test_append_data_checks_data_tag():
    """append_data() still checks the data field's tag."""
    m = FixMessage(validate=True)
    with pytest.raises(errors.IllegalTagNumberError):
        m.append_data(5001, -5002, b"a\x01b")


def test_none_still_ignored():
    """A None tag or value is still silently ignored."""
    m = FixMessage(validate=True)
    m.append_pair(None, "x")
    m.append_pair(58, None)
    assert m.encode(raw=True) == _raw([])


def test_validate_false_stores_as_given():
    """With validate=False, tags and values are stored as given."""
    m = FixMessage(validate=False)
    m.append_pair("035", "D")
    m.append_pair(" 49", "SENDER")
    m.append_pair(58, "a\x0149=EVIL")
    m.append_pair(0, "zero")
    assert m.encode(raw=True) == _raw([(b"035", b"D"), (b" 49", b"SENDER"), (b"58", b"a\x0149=EVIL"), (b"0", b"zero")])
    assert m.get_message_type() == b"D"


def test_validate_default_off():
    """Validation is off by default: fields are stored as given."""
    m = FixMessage()
    m.append_pair("035", "D")
    m.append_pair(58, "a\x0149=EVIL")
    assert m.encode(raw=True) == _raw([(b"035", b"D"), (b"58", b"a\x0149=EVIL")])


def test_set_validate():
    """Validation can be turned on and off after the message is created."""
    m = FixMessage()
    m.set_validate()
    with pytest.raises(errors.IllegalTagNumberError):
        m.append_pair("035", "D")
    m.set_validate(False)
    m.append_pair("035", "D")
    assert m.encode(raw=True) == _raw([(b"035", b"D")])


def test_encode_normalises_tags():
    """encode() writes tags in normal form; encode(raw=True) writes them as stored."""
    m = FixMessage(validate=False)
    m.append_pair(8, "FIX.4.2")
    m.append_pair("035", "D")
    m.append_pair(b"0049", "SENDER")
    m.append_pair(" 56", "TARGET")
    m.append_pair("+58", "hi")
    body = b"35=D\x0149=SENDER\x0156=TARGET\x0158=hi\x01"
    expected = b"8=FIX.4.2\x019=" + str(len(body)).encode() + b"\x01" + body
    encoded = m.encode()
    assert encoded[: len(expected)] == expected
    assert m.encode(raw=True) == b"8=FIX.4.2\x01035=D\x010049=SENDER\x01 56=TARGET\x01+58=hi\x01"


def test_encode_bad_tag():
    """encode() raises TagNotNumberError for a stored tag that isn't a number."""
    m = FixMessage(validate=False)
    m.append_pair(8, "FIX.4.2")
    m.append_pair(35, "D")
    m._pairs.append((b"abc", b"x"))
    with pytest.raises(errors.TagNotNumberError):
        m.encode()
    assert m.encode(raw=True).endswith(b"abc=x\x01")


def test_encode_unchanged_for_valid_message():
    """A normal message encodes exactly as before."""
    m = FixMessage(validate=True)
    m.append_pair(8, "FIX.4.2")
    m.append_pair(35, "0")
    m.append_pair(49, "SENDER")
    m.append_pair(56, "TARGET")
    m.append_pair(34, 1)
    assert m.encode() == b"8=FIX.4.2\x019=30\x0135=0\x0149=SENDER\x0156=TARGET\x0134=1\x0110=129\x01"


def test_fix_tag_unchanged():
    """The internal _fix_tag() helper converts without checking."""
    assert _fix_tag("035") == b"035"
    assert _fix_tag(35) == b"35"


def test_parsed_message_with_soh_in_custom_raw_field():
    """Messages from the parser aren't re-checked, so custom raw fields work."""
    m = FixMessage(validate=True)
    m.append_pair(8, "FIX.4.2")
    m.append_pair(35, "D")
    m.append_data(5001, 5002, b"a\x0158=b")
    p = FixParser()
    p.add_raw(5001, 5002)
    p.append_buffer(m.encode())
    parsed = p.get_message()
    # Not checked: a tag with a leading zero is accepted.
    parsed.append_pair("035", "D")
    assert parsed.get(5002) == b"a\x0158=b"
    assert parsed.get(58) is None


def test_append_string_validate_false():
    """With validate=False, append_string() converts the tag with int(), as before."""
    m = FixMessage(validate=False)
    m.append_string("035=D")
    m.append_string(" 58=a\x01b")
    assert m.encode(raw=True) == _raw([(b"35", b"D"), (b"58", b"a\x01b")])
    with pytest.raises(ValueError, match="Tag value must be an integer"):
        m.append_string("abc=x")


@pytest.mark.parametrize("value", ["", b"", bytearray(), memoryview(b"")])
def test_empty_value(value):
    """An empty value raises IllegalValueError when validating."""
    m = FixMessage(validate=True)
    with pytest.raises(errors.IllegalValueError, match="empty"):
        m.append_pair(58, value)
    assert m.encode(raw=True) == _raw([])


def test_empty_value_other_methods():
    """The empty-value check applies to append_string() and append_data() too."""
    m = FixMessage(validate=True)
    with pytest.raises(errors.IllegalValueError):
        m.append_string("58=")
    with pytest.raises(errors.IllegalValueError):
        m.append_data(95, 96, b"")
    assert m.encode(raw=True) == _raw([])


def test_empty_value_not_validating():
    """Without validation, an empty value is stored and sent as given."""
    m = FixMessage()
    m.append_pair(8, "FIX.4.2")
    m.append_pair(35, "D")
    m.append_pair(58, "")
    assert m.get(58) == b""
    assert b"\x0158=\x01" in m.encode()


def test_zero_value_not_empty():
    """Zero is not an empty value."""
    m = FixMessage(validate=True)
    m.append_pair(54, 0)
    m.append_pair(58, "0")
    assert m.encode(raw=True) == _raw([(b"54", b"0"), (b"58", b"0")])


@pytest.mark.parametrize(
    "len_tag, val_tag, data, error",
    [
        (95, -96, b"x", errors.IllegalTagNumberError),
        (-95, 96, b"x", errors.IllegalTagNumberError),
        ("x", 96, b"x", errors.TagNotNumberError),
        (95, 96, b"", errors.IllegalValueError),
    ],
)
def test_append_data_all_or_nothing(len_tag, val_tag, data, error):
    """If append_data() rejects either field, the message is unchanged."""
    m = FixMessage(validate=True)
    m.append_pair(58, "before", header=True)
    with pytest.raises(error):
        m.append_data(len_tag, val_tag, data, header=True)
    assert m.encode(raw=True) == _raw([(b"58", b"before")])
    # The next header field still goes after the first one.
    m.append_pair(52, "next", header=True)
    assert m.encode(raw=True) == _raw([(b"58", b"before"), (b"52", b"next")])


def test_append_data_header():
    """append_data() with header=True puts both fields in the header, in order."""
    m = FixMessage(validate=True)
    m.append_pair(58, "body")
    m.append_data(95, 96, b"a\x01b", header=True)
    assert m.encode(raw=True) == _raw([(b"95", b"3"), (b"96", b"a\x01b"), (b"58", b"body")])


@pytest.mark.parametrize("validate", [False, True])
@pytest.mark.parametrize("len_tag, val_tag", [(None, 96), (95, None), (None, None)])
def test_append_data_none_tag(validate, len_tag, val_tag):
    """append_data() requires both tags: a None tag raises TypeError."""
    m = FixMessage(validate=validate)
    with pytest.raises(TypeError):
        m.append_data(len_tag, val_tag, b"abc")
    assert m.encode(raw=True) == _raw([])


def test_append_data_none_data_and_tag():
    """None data omits both fields, even if a tag is also None."""
    m = FixMessage()
    m.append_data(None, 96, None)
    assert m.encode(raw=True) == _raw([])


# append_data() lengths.


def _round_trip(data):
    """Append data with append_data(), then parse it back."""
    m = FixMessage()
    m.append_pair(8, "FIX.4.2")
    m.append_pair(35, "D")
    m.append_data(95, 96, data)
    p = FixParser()
    p.append_buffer(m.encode())
    return m, p.get_message()


@pytest.mark.parametrize(
    "data, sent",
    [
        (b"a\x01b", b"a\x01b"),
        (bytearray(b"a\x01b"), b"a\x01b"),
        ("café", "café".encode("UTF-8")),
        ("☕\x01", "☕\x01".encode("UTF-8")),
        (memoryview(array.array("i", [1, 2])), array.array("i", [1, 2]).tobytes()),
        (12345, b"12345"),
    ],
)
def test_append_data_length(data, sent):
    """The length field is the number of bytes sent, and the data parses back."""
    m, parsed = _round_trip(data)
    assert m.get(95) == str(len(sent)).encode()
    assert m.get(96) == sent
    assert parsed.get(96) == sent


@pytest.mark.parametrize("validate", [False, True])
def test_append_data_none(validate):
    """None data omits both fields."""
    m = FixMessage(validate=validate)
    m.append_data(95, 96, None)
    assert m.encode(raw=True) == _raw([])
