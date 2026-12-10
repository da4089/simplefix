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

import pytest

from simplefix import SOH_STR, FixMessage, FixParser, errors
from simplefix.data import RAW_DATA
from simplefix.parser import DEFAULT_MAX_MESSAGE_SIZE


def test_parse_empty_string():
    """Test parsing empty string."""
    parser = FixParser()
    msg = parser.get_message()
    assert msg is None


def test_basic_fix_message():
    """Test parsing basic FIX message."""
    pkt = FixMessage()
    pkt.append_pair(8, "FIX.4.2")
    pkt.append_pair(35, "D")
    pkt.append_pair(29, "A")
    buf = pkt.encode()

    p = FixParser()
    p.append_buffer(buf)
    m = p.get_message()

    assert m is not None
    assert b"FIX.4.2" == m.get(8)
    assert b"D" == m.get(35)
    assert b"A" == m.get(29)


def test_parse_partial_string():
    """Test parsing incomplete FIX message."""
    parser = FixParser()
    parser.append_buffer("8=FIX.4.2\x019=")
    msg = parser.get_message()
    assert msg is None

    parser.append_buffer("5\x0135=0\x0110=161\x01")
    msg = parser.get_message()
    assert msg is not None
    assert b"FIX.4.2" == msg.get(8)
    assert b"5" == msg.get(9)
    assert b"0" == msg.get(35)
    assert b"161" == msg.get(10)


def test_get_buffer():
    """Test reassembly of message fragments."""
    parser = FixParser()
    parser.append_buffer("8=FIX.4.2\x019=")
    msg = parser.get_message()
    assert msg is None

    buf = parser.get_buffer()
    assert b"9=" == buf

    parser.append_buffer("5\x0135=0\x0110=161\x01")
    msg = parser.get_message()
    assert msg is not None

    buf = parser.get_buffer()
    assert b"" == buf


def test_empty_value():
    """Test empty value in message."""
    buf = b"8=FIX.4.2\x019=9\x0135=D\x0129=\x0110=098\x01"
    p = FixParser(allow_empty_values=True)
    p.append_buffer(buf)
    m = p.get_message()
    assert m is not None
    assert b"D" == m.get(35)
    assert b"" == m.get(29)

    p = FixParser()
    p.append_buffer(buf)
    with pytest.raises(errors.EmptyValueError):
        p.get_message()


def test_bad_tag():
    """Test that tag value is an integer."""
    buf = b"8=FIX.4.2\x019=10\x0135=D\x01xx=A\x0110=203\x01"
    p = FixParser()
    p.append_buffer(buf)
    with pytest.raises(errors.TagNotNumberError):
        p.get_message()


# FIXME: test stop_byte == \n, but have at least one tag digit first.
# FIXME: bad value for raw_length tag, eg 96=xx


def test_leading_junk_pairs():
    """Test that leading junk pairs are ignored."""
    parser = FixParser()
    parser.append_buffer("1=2\x013=4\x018=FIX.4.2\x01" "9=5\x0135=0\x0110=161\x01")
    msg = parser.get_message()
    assert msg is not None
    assert msg.get(1) is None
    assert msg.get(3) is None


def test_junk_pairs():
    """Test that complete junk paris are ignored."""
    parser = FixParser()
    parser.append_buffer("1=2\x013=4\x015=6\x01")
    msg = parser.get_message()
    assert msg is None


def test_int_value_zero():
    """Test integer value: zero."""
    parser = FixParser()
    parser.append_buffer(b"8=FIX.4.2\x0134=0\x0110=0\x01")
    msg = parser.get_message()
    assert msg is not None
    assert int(msg.get(34)) == 0


def test_int_value_one():
    """Test integer value: zero."""
    parser = FixParser()
    parser.append_buffer(b"8=FIX.4.2\x0134=1\x0110=0\x01")
    msg = parser.get_message()
    assert msg is not None
    assert int(msg.get(34)) == 1


def test_int_value_32bit():
    """Test integer value: zero."""
    parser = FixParser()
    parser.append_buffer(b"8=FIX.4.2\x0134=4294967295\x0110=0\x01")
    msg = parser.get_message()
    assert msg is not None
    assert int(msg.get(34)) == 4294967295


def test_int_value_33bit():
    """Test integer value: zero."""
    parser = FixParser()
    parser.append_buffer(b"8=FIX.4.2\x0134=4294967296\x0110=0\x01")
    msg = parser.get_message()
    assert msg is not None
    assert int(msg.get(34)) == 4294967296


def test_int_value_64bit():
    """Test integer value: zero."""
    parser = FixParser()
    parser.append_buffer(b"8=FIX.4.2\x0134=18446744073709551615\x0110=0\x01")
    msg = parser.get_message()
    assert msg is not None
    assert int(msg.get(34)) == 18446744073709551615


def test_int_value_65bit():
    """Test integer value: zero."""
    parser = FixParser()
    parser.append_buffer(b"8=FIX.4.2\x0134=18446744073709551616\x0110=0\x01")
    msg = parser.get_message()
    assert msg is not None
    assert int(msg.get(34)) == 18446744073709551616


def test_raw_data():
    """Test parsing of raw data fields."""
    raw = b"raw\x01data"

    pkt = FixMessage()
    pkt.append_pair(8, "FIX.4.2")
    pkt.append_pair(35, "D")
    pkt.append_data(95, 96, raw)
    pkt.append_pair(20000, "private tag")
    buf = pkt.encode()

    parser = FixParser()
    parser.append_buffer(buf)
    msg = parser.get_message()

    assert msg is not None
    assert b"FIX.4.2" == msg.get(8)
    assert b"D" == msg.get(35)
    assert len(raw) == int(msg.get(95))
    assert raw == msg.get(96)
    assert b"private tag" == msg.get(20000)


def test_raw_data_tags():
    """Test functions to add and remove raw data tags."""
    raw = b"raw\x015000=1"

    pkt = FixMessage()
    pkt.append_pair(8, "FIX.4.2")
    pkt.append_pair(35, "D")
    pkt.append_data(5001, 5002, raw)
    pkt.append_pair(20000, "private tag")
    buf = pkt.encode()

    parser = FixParser()
    parser.add_raw(5001, 5002)
    parser.append_buffer(buf)
    msg = parser.get_message()

    assert msg is not None
    assert b"FIX.4.2" == msg.get(8)
    assert b"D" == msg.get(35)
    assert len(raw) == int(msg.get(5001))
    assert raw == msg.get(5002)
    assert b"private tag" == msg.get(20000)

    parser.reset()
    parser.remove_raw(5001, 5002)
    parser.append_buffer(buf)
    msg = parser.get_message()

    assert msg is not None
    assert b"FIX.4.2" == msg.get(8)
    assert b"D" == msg.get(35)
    assert len(raw) == int(msg.get(5001))
    assert b"raw" == msg.get(5002)
    assert b"1" == msg.get(5000)
    assert b"private tag" == msg.get(20000)


def test_embedded_equals_96_no_95():
    """Test a Logon with 96 but no 95, and an embedded equals."""
    raw = (
        b"8=FIX.4.2"
        + SOH_STR
        + b"9=169"
        + SOH_STR
        + b"35=A"
        + SOH_STR
        + b"52=20171213-01:41:08.063"
        + SOH_STR
        + b"49=HelloWorld"
        + SOH_STR
        + b"56=1234"
        + SOH_STR
        + b"34=1"
        + SOH_STR
        + b"96=ABC=DE"
        + SOH_STR
        + b"98=0"
        + SOH_STR
        + b"108=30"
        + SOH_STR
        + b"554=HelloWorld"
        + SOH_STR
        + b"8013=Y"
        + SOH_STR
        + b"10=166"
        + SOH_STR
    )

    parser = FixParser()
    parser.append_buffer(raw)
    msg = parser.get_message()

    assert msg is not None


def test_simplefix_on_split_execution_report():
    """Test parsing with length and data appended separately."""
    part1 = (
        b"8=FIX.4.2\x019=606\x0135=n\x0134=18\x01369=XX\x01"
        b"52=XXXXXXXX-XX:XX:XX.XXX\x0143=Y\x0149=CME\x0150=G\x01"
        b"56=XXXXXXX\x0157=NULL\x01122=XXXXXXXX-XX:XX:XX.XXX\x01"
        b"143=XX\x01212=481\x01213=<RTRF>8=FIX.4"
    )

    part2 = (
        b".2\x019=XXX\x0135=8\x0134=2087\x01369=2122\x01"
        b"52=XXXXXXXX-XX:XX:XX.XXX\x0149=CME\x0150=G\x01"
        b"56=XXXXXXX\x0157=XXXXXXXXXX\x01143=XXXXX\x011=XXXXXXXX\x01"
        b"6=X\x0111=XXXXX\x0114=XX\x0117=XXXXXXXXXXXXXXXXXXXXXXX\x01"
        b"20=X\x0131=XXXXXX\x0132=X\x0137=XXXXXXXXXXXX\x0138=XXX\x01"
        b"39=X\x0140=X\x0141=X\x0144=XXXXXX\x0148=XXXXXX\x0154=X\x01"
        b"55=XX\x0159=X\x0160=XXXXXXXX-XX:XX:XX.XXX\x01"
        b"75=XXXXXXXX\x01107=XXXX\x01150=X\x01151=XX\x01167=FUT\x01"
        b"337=TRADE\x01375=CME000A\x01432=XXXXXXXX\x01"
        b"442=1\x01527=XXXXXXXXXXXXXXXXXXXXXXXX\x011028=Y\x01"
        b"1057=Y\x015979=XXXXXXXXXXXXXXXXXXX\x019717=XXXXX\x01"
        b"37711=XXXXXX\x0110=171\x01</RTRF>\x0110=169\x01"
    )

    # Test append / append / parse
    parser = FixParser()
    parser.append_buffer(part1)
    parser.append_buffer(part2)
    msg = parser.get_message()
    assert msg.get(10) == b"169"

    # Test append / parse / append / parse
    parser = FixParser()
    parser.append_buffer(part1)
    msg = parser.get_message()
    assert msg is None

    parser.append_buffer(part2)
    msg = parser.get_message()
    checksum = msg.get(10)
    assert checksum == b"169"


def test_stop_tag():
    """Test termination using alternative tag number."""
    pkt = FixMessage()
    pkt.append_pair(8, "FIX.4.2")
    pkt.append_pair(35, "D")
    pkt.append_pair(29, "A")
    pkt.append_pair(20000, "xxx")
    pkt.append_pair(10, "000")
    buf = pkt.encode()

    p = FixParser(stop_tag=20000)
    p.append_buffer(buf)
    m = p.get_message()

    assert m is not None
    assert b"FIX.4.2" == m.get(8)
    assert b"D" == m.get(35)
    assert b"A" == m.get(29)
    assert b"xxx" == m.get(20000)
    assert 10 not in m


def test_stop_tag_deprecated():
    """Test deprecated setting of stop tag."""
    pkt = FixMessage()
    pkt.append_pair(8, "FIX.4.2")
    pkt.append_pair(35, "D")
    pkt.append_pair(29, "A")
    pkt.append_pair(20000, "xxx")
    pkt.append_pair(10, "000")
    buf = pkt.encode()

    p = FixParser()
    with pytest.deprecated_call():
        p.set_message_terminator(tag=20000)
    p.append_buffer(buf)
    m = p.get_message()

    assert m is not None
    assert b"FIX.4.2" == m.get(8)
    assert b"D" == m.get(35)
    assert b"A" == m.get(29)
    assert b"xxx" == m.get(20000)
    assert 10 not in m


def test_stop_char_with_field_terminator():
    """Test stop character with field terminator."""
    buf = (
        b"8=FIX.4.2\x0135=d\x0134=1\x01369=XX\x01\n"
        + b"8=FIX.4.2\x0135=d\x0134=2\x01369=XX\x01\n"
        + b"8=FIX.4.2\x0135=d\x0134=3\x01369=XX\x01\n"
    )

    p = FixParser(stop_byte=b"\n")
    p.append_buffer(buf)

    m = p.get_message()
    assert m is not None
    assert b"1" == m.get(34)

    m = p.get_message()
    assert m is not None
    assert b"2" == m.get(34)

    m = p.get_message()
    assert m is not None
    assert b"3" == m.get(34)


def test_stop_char_without_field_terminator():
    """Test stop character without field terminator."""
    buf = (
        b"8=FIX.4.2\x0135=d\x0134=1\x01369=XX\n"
        + b"8=FIX.4.2\x0135=d\x0134=2\x01369=XX\n"
        + b"8=FIX.4.2\x0135=d\x0134=3\x01369=XX\n"
    )

    p = FixParser(stop_byte=b"\n")
    p.append_buffer(buf)

    m = p.get_message()
    assert m is not None
    assert b"1" == m.get(34)

    m = p.get_message()
    assert m is not None
    assert b"2" == m.get(34)

    m = p.get_message()
    assert m is not None
    assert b"3" == m.get(34)


def test_stop_char_deprecated():
    """Test stop character set with deprecated method."""
    buf = (
        b"8=FIX.4.2\x0135=d\x0134=1\x01369=XX\n"
        + b"8=FIX.4.2\x0135=d\x0134=2\x01369=XX\n"
        + b"8=FIX.4.2\x0135=d\x0134=3\x01369=XX\n"
    )

    p = FixParser()
    with pytest.deprecated_call():
        p.set_message_terminator(char=b"\n")
    p.append_buffer(buf)

    m = p.get_message()
    assert m is not None
    assert b"1" == m.get(34)

    m = p.get_message()
    assert m is not None
    assert b"2" == m.get(34)

    m = p.get_message()
    assert m is not None
    assert b"3" == m.get(34)


def test_eol_is_eom_after_soh():
    """Test parsing with EOL indicating EOM."""
    raw = (
        b"8=FIX.4.2"
        + SOH_STR
        + b"9=169"
        + SOH_STR
        + b"35=A"
        + SOH_STR
        + b"52=20171213-01:41:08.063"
        + SOH_STR
        + b"49=HelloWorld"
        + SOH_STR
        + b"56=1234"
        + SOH_STR
        + b"34=1"
        + SOH_STR
        + b"96=ABC=DE"
        + SOH_STR
        + b"98=0"
        + SOH_STR
        + b"108=30"
        + SOH_STR
        + b"554=HelloWorld"
        + SOH_STR
        + b"8013=Y"
        + SOH_STR
        + b"\n"
        + b"8=FIX.4,2"
        + SOH_STR
    )

    parser = FixParser(stop_byte=b"\n")
    # FIXME: deprecate and test  parser.set_message_terminator(char=b'\n')
    parser.append_buffer(raw)
    msg = parser.get_message()

    assert msg is not None


def test_eol_is_eom_ends_last_field():
    """Test parsing with EOL indicating EOM."""
    raw = (
        b"8=FIX.4.2"
        + SOH_STR
        + b"9=169"
        + SOH_STR
        + b"35=A"
        + SOH_STR
        + b"52=20171213-01:41:08.063"
        + SOH_STR
        + b"49=HelloWorld"
        + SOH_STR
        + b"56=1234"
        + SOH_STR
        + b"34=1"
        + SOH_STR
        + b"96=ABC=DE"
        + SOH_STR
        + b"98=0"
        + SOH_STR
        + b"108=30"
        + SOH_STR
        + b"554=HelloWorld"
        + SOH_STR
        + b"8013=Y"
        + b"\n"
        + b"8=FIX.4,2"
        + SOH_STR
    )

    parser = FixParser(stop_byte=b"\n")
    parser.append_buffer(raw)
    msg = parser.get_message()

    assert msg is not None


def test_cme_secdef():
    """Test parsing CME's secdef file."""
    raw = (
        "35=d\x015799=00000000\x01980=A\x01779=20180408160519000025\x01"
        "1180=310\x011300=64\x01462=5\x01207=XCME\x011151=ES\x01"
        "6937=ES\x0155=ESM9\x0148=736\x0122=8\x01167=FUT\x01"
        "461=FFIXSX\x01200=201906\x0115=USD\x011142=F\x01562=1\x01"
        "1140=3000\x01969=25.0000000\x019787=0.0100000\x01996=IPNT\x01"
        "1147=50.0000000\x011150=263175.0000000\x01731=00000111\x01"
        "5796=20180406\x011149=275950.0000000\x01"
        "1148=249950.0000000\x01"
        "1143=600.0000000\x011146=12.5000000\x019779=N\x01864=2\x01"
        "865=5\x011145=20180316133000000000\x01865=7\x01"
        "1145=20190621133000000000\x011141=1\x011022=GBX\x01264=10\x01"
        "870=1\x01871=24\x01872=00000000000001000010000000001111\x01"
        "1234=0\x01\n"
        "35=d\x015799=00000000\x01980=A\x01779=20180408160519000025\x01"
        "1180=310\x011300=64\x01462=5\x01207=XCME\x011151=ES\x01"
        "6937=ES\x0155=ESM8-ESZ8\x0148=1691\x0122=8\x01167=FUT\x01"
        "461=FMIXSX\x01200=201806\x0115=USD\x01762=EQ\x019779=N\x01"
        "1142=F\x01562=1\x011140=7500\x01969=5.0000000\x01"
        "9787=0.0100000\x01996=CTRCT\x011150=810.0000000\x01"
        "731=00000011\x015796=20180406\x011143=150.0000000\x01864=2\x01"
        "865=5\x011145=20170915133000000000\x01865=7\x01"
        "1145=20180615133000000000\x011141=1\x011022=GBX\x01264=10\x01"
        "870=1\x01871=24\x01872=00000000000001000010010000001011\x01"
        "1234=0\x01555=2\x01602=23252\x01603=8\x01624=2\x01623=1\x01"
        "602=16114\x01603=8\x01624=1\x01623=1\x01\n"
        "35=d\x015799=00000000\x01980=A\x01779=20180408160519000025\x01"
        "1180=310\x011300=64\x01462=5\x01207=XCME\x011151=ES\x01"
        "6937=ES\x0155=ESU8-ESZ8\x0148=2171\x0122=8\x01167=FUT\x01"
        "461=FMIXSX\x01200=201809\x0115=USD\x01762=EQ\x019779=N\x01"
        "1142=F\x01562=1\x011140=7500\x01969=5.0000000\x01"
        "9787=0.0100000\x01996=CTRCT\x011150=370.0000000\x01"
        "731=00000011\x015796=20180406\x011143=150.0000000\x01"
        "864=2\x01865=5\x011145=20170915133000000000\x01865=7\x01"
        "1145=20180921133000000000\x011141=1\x011022=GBX\x01264=10\x01"
        "870=1\x01871=24\x01872=00000000000001000010010000001011\x01"
        "1234=0\x01555=2\x01602=57287\x01603=8\x01624=2\x01623=1\x01"
        "602=16114\x01603=8\x01624=1\x01623=1\x01\n"
        "35=d\x015799=00000000\x01980=A\x01779=20180408160519000025\x01"
        "1180=310\x011300=64\x01462=5\x01207=XCME\x011151=ES\x01"
        "6937=ES\x0155=ESU8-ESH9\x0148=7293\x0122=8\x01167=FUT\x01"
        "461=FMIXSX\x01200=201809\x0115=USD\x01762=EQ\x019779=N\x01"
        "1142=F\x01562=1\x011140=7500\x01969=5.0000000\x01"
        "9787=0.0100000\x01996=CTRCT\x011150=1040.0000000\x01"
        "731=00000011\x015796=20180406\x011143=150.0000000\x01"
        "864=2\x01865=5\x011145=20171215143000000000\x01865=7\x01"
        "1145=20180921133000000000\x011141=1\x011022=GBX\x01264=10\x01"
        "870=1\x01871=24\x01872=00000000000001000010010000001011\x01"
        "1234=0\x01555=2\x01602=57287\x01603=8\x01624=2\x01623=1\x01"
        "602=18720\x01603=8\x01624=1\x01623=1\x01\n"
    )

    parser = FixParser(allow_missing_begin_string=True, strip_fields_before_begin_string=False, stop_byte=b"\n")
    parser.append_buffer(raw)
    msg = parser.get_message()

    assert msg is not None


def test_begin_string_config():
    """Check validation of constructor args."""
    with pytest.raises(errors.ParserConfigError):
        FixParser(allow_missing_begin_string=True, strip_fields_before_begin_string=True)


def test_raw_data_ending_on_packet_boundary():
    """Check parsing when raw data field ends on a packet boundary."""
    b1 = (
        b"8=FIX.4.2"
        + SOH_STR
        + b"9=169"
        + SOH_STR
        + b"35=A"
        + SOH_STR
        + b"52=20171213-01:41:08.063"
        + SOH_STR
        + b"49=HelloWorld"
        + SOH_STR
        + b"56=1234"
        + SOH_STR
        + b"34=1"
        + SOH_STR
        + b"95=6"
        + SOH_STR
        + b"96=ABC=DE"
    )

    # Packet boundary between end of data and SOH, as in
    # https://github.com/da4089/simplefix/issues/64

    b2 = SOH_STR + b"98=0" + SOH_STR + b"108=30" + SOH_STR + b"10=166" + SOH_STR

    parser = FixParser()
    parser.append_buffer(b1)
    msg = parser.get_message()
    assert msg is None

    parser.append_buffer(b2)
    msg = parser.get_message()
    assert msg is not None


# b"2018-05-06 12:34:56.789 RECV "


def test_raw_data_table_pairs():
    """Each raw data (length, data) pair uses two different tags, and no tag is reused."""
    for length_tag, data_tag in RAW_DATA:
        assert length_tag != data_tag, (length_tag, data_tag)
    tags = [tag for pair in RAW_DATA for tag in pair]
    assert len(tags) == len(set(tags))


@pytest.mark.parametrize("length_tag, data_tag", RAW_DATA)
def test_raw_data_table_round_trip(length_tag, data_tag):
    """Every raw data field's value may contain SOH and '10=' when parsed."""
    raw = b"x\x0158=not a field\x0110=000\x01y"
    m = FixMessage()
    m.append_pair(8, "FIX.4.4")
    m.append_pair(35, "D")
    m.append_data(length_tag, data_tag, raw)
    m.append_pair(20000, "after")
    p = FixParser()
    p.append_buffer(m.encode())
    parsed = p.get_message()
    assert parsed.get(length_tag) == str(len(raw)).encode()
    assert parsed.get(data_tag) == raw
    assert parsed.get(58) is None
    assert parsed.get(20000) == b"after"


# Strict parsing of tags and raw data lengths.


@pytest.mark.parametrize("tag", [b" 35", b"35 ", b"+35", b"-35", b"3_5", b"3a", b""])
def test_tag_not_digits(tag):
    """Tags must be made only of ASCII digits."""
    p = FixParser()
    p.append_buffer(b"8=FIX.4.2\x019=5\x01" + tag + b"=D\x0110=000\x01")
    with pytest.raises(errors.TagNotNumberError) as info:
        p.get_message()
    assert type(info.value) is errors.TagNotNumberError


def test_tag_with_space_and_plus():
    """The original report: b' 35' and b'+10' were parsed as tags 35 and 10."""
    p = FixParser()
    p.append_buffer(b"8=FIX.4.2\x01 35=0\x01+10=1\x01")
    with pytest.raises(errors.TagNotNumberError):
        p.get_message()


def test_tag_zero():
    """Tag 0 raises IllegalTagNumberError."""
    p = FixParser()
    p.append_buffer(b"8=FIX.4.2\x019=5\x0135=D\x0100=x\x0110=000\x01")
    with pytest.raises(errors.IllegalTagNumberError):
        p.get_message()


def test_tag_leading_zeros_accepted():
    """The parser accepts tags with leading zeros, as their number."""
    p = FixParser()
    p.append_buffer(b"8=FIX.4.2\x019=5\x01035=D\x010058=hi\x0110=000\x01")
    m = p.get_message()
    assert m.get(35) == b"D"
    assert m.get(58) == b"hi"


@pytest.mark.parametrize("length", [b" 5", b"+5", b"-5", b"5_0", b"5 ", b"x"])
def test_raw_length_not_digits(length):
    """Raw data lengths must be made only of ASCII digits."""
    p = FixParser()
    p.append_buffer(b"8=FIX.4.2\x019=5\x0135=D\x0195=" + length + b"\x0196=hello\x0110=000\x01")
    with pytest.raises(errors.RawLengthNotNumberError):
        p.get_message()


# Maximum message size.


def _message(text=b"hello", raw=None):
    """Encode a small message, optionally with raw data."""
    m = FixMessage()
    m.append_pair(8, "FIX.4.2")
    m.append_pair(35, "D")
    m.append_pair(58, text)
    if raw is not None:
        m.append_data(95, 96, raw)
    return m.encode()


def test_max_message_size_default():
    """The default limit is 1 MiB."""
    assert DEFAULT_MAX_MESSAGE_SIZE == 1024 * 1024
    assert FixParser().max_message_size == 1024 * 1024


def test_max_message_size_exact():
    """A complete message exactly at the limit is accepted; one byte more isn't."""
    buf = _message()
    p = FixParser(max_message_size=len(buf))
    p.append_buffer(buf)
    assert p.get_message().get(58) == b"hello"

    p = FixParser(max_message_size=len(buf) - 1)
    p.append_buffer(buf)
    with pytest.raises(errors.MessageTooLargeError):
        p.get_message()


def test_max_message_size_raw_length():
    """A huge raw data length is rejected at once, without waiting for the data."""
    p = FixParser()
    p.append_buffer(b"8=FIX.4.2\x019=5\x0135=D\x0195=999999999\x0196=")
    with pytest.raises(errors.MessageTooLargeError):
        p.get_message()


def test_max_message_size_endless_tag():
    """A tag that never reaches '=' is rejected once it passes the limit."""
    p = FixParser(max_message_size=1000)
    p.append_buffer(b"8=FIX.4.2\x01")
    p.append_buffer(b"1" * 900)
    assert p.get_message() is None
    p.append_buffer(b"1" * 200)
    with pytest.raises(errors.MessageTooLargeError):
        p.get_message()


def test_max_message_size_endless_junk():
    """Bytes before any BeginString count too."""
    p = FixParser(max_message_size=1000)
    p.append_buffer(b"1" * 1001)
    with pytest.raises(errors.MessageTooLargeError):
        p.get_message()


def test_max_message_size_no_checksum():
    """A message that never reaches 10= is rejected once it passes the limit."""
    p = FixParser(max_message_size=1000)
    p.append_buffer(b"8=FIX.4.2\x019=5\x0135=D\x01")  # 19 bytes
    for _ in range(22):  # 44 bytes each: 987 bytes in total
        p.append_buffer(b"58=" + b"x" * 40 + b"\x01")
        assert p.get_message() is None
    p.append_buffer(b"58=" + b"x" * 40 + b"\x01")
    with pytest.raises(errors.MessageTooLargeError):
        p.get_message()


def test_max_message_size_raw_length_counts_earlier_fields():
    """The raw data length check includes the fields before it."""
    head = b"8=FIX.4.2\x019=5\x0135=D\x0195=900\x01"  # 26 bytes
    p = FixParser(max_message_size=926)
    p.append_buffer(head + b"96=" + b"x" * 500)
    assert p.get_message() is None
    p.append_buffer(b"x" * 400 + b"\x0110=000\x01")
    with pytest.raises(errors.MessageTooLargeError):
        p.get_message()  # 26 + 904 + 7 bytes: complete, but too large

    p = FixParser(max_message_size=925)
    p.append_buffer(head)
    with pytest.raises(errors.MessageTooLargeError):
        p.get_message()  # 26 + 900 announced


def test_max_message_size_per_message():
    """The limit applies to each message, not to the whole buffer."""
    buf = _message()
    p = FixParser(max_message_size=len(buf))
    p.append_buffer(buf * 100)
    for _ in range(100):
        assert p.get_message() is not None
    assert p.get_message() is None


def test_max_message_size_junk_not_counted():
    """Junk fields before BeginString don't count towards the next message."""
    buf = _message()
    p = FixParser(max_message_size=len(buf))
    p.append_buffer(b"1=junk\x01" * 10 + buf)
    assert p.get_message().get(58) == b"hello"


def test_max_message_size_large_raw_data():
    """Messages over 1 MiB need a larger limit, or None."""
    buf = _message(raw=b"x" * (1024 * 1024))
    p = FixParser()
    p.append_buffer(buf)
    with pytest.raises(errors.MessageTooLargeError):
        p.get_message()

    for limit in (2 * 1024 * 1024, None):
        p = FixParser(max_message_size=limit)
        p.append_buffer(buf)
        assert len(p.get_message().get(96)) == 1024 * 1024


def test_max_message_size_reset():
    """After the error, reset() lets the parser carry on."""
    p = FixParser(max_message_size=100)
    p.append_buffer(b"8=FIX.4.2\x01" + b"1" * 200)
    with pytest.raises(errors.MessageTooLargeError):
        p.get_message()
    p.reset()
    p.append_buffer(_message())
    assert p.get_message().get(58) == b"hello"


def test_set_max_message_size():
    """The limit can be changed and removed after construction."""
    p = FixParser()
    p.set_max_message_size(10)
    assert p.max_message_size == 10
    p.set_max_message_size(None)
    assert p.max_message_size is None
    p.set_max_message_size()
    assert p.max_message_size == 1024 * 1024


@pytest.mark.parametrize("value", [0, -1, True, 1.5, "10"])
def test_max_message_size_bad_config(value):
    """The limit must be a positive integer or None."""
    with pytest.raises(errors.ParserConfigError):
        FixParser(max_message_size=value)
    with pytest.raises(errors.ParserConfigError):
        FixParser().set_max_message_size(value)


# CheckSum (10) and BodyLength (9) checks.


def _encoded(text="hello", raw=None):
    """Encode a correct message, optionally with raw data."""
    m = FixMessage()
    m.append_pair(8, "FIX.4.2")
    m.append_pair(35, "D")
    m.append_pair(58, text)
    if raw is not None:
        m.append_data(95, 96, raw)
    return m.encode()


def _replace(buf, tag, value):
    """Replace the value of a field in an encoded message."""
    start = buf.index(b"\x01" + tag + b"=") + len(tag) + 2 if not buf.startswith(tag + b"=") else len(tag) + 1
    end = buf.index(b"\x01", start)
    return buf[:start] + value + buf[end:]


def _checking_parser(**kwargs):
    """A parser that checks both CheckSum and BodyLength."""
    return FixParser(validate_checksum=True, validate_body_length=True, **kwargs)


def test_checks_off_by_default():
    """Neither check is on by default, so wrong values are accepted."""
    p = FixParser()
    assert p.validate_checksum is False
    assert p.validate_body_length is False
    buf = _replace(_replace(_encoded(), b"10", b"000"), b"9", b"99")
    p.append_buffer(buf)
    assert p.get_message().get(58) == b"hello"


@pytest.mark.parametrize("text", ["hello", "x" * 500, "café ☕"])
def test_checks_pass(text):
    """Correct messages pass both checks."""
    p = _checking_parser()
    p.append_buffer(_encoded(text))
    assert p.get_message().get(58) == text.encode()


def test_checks_pass_raw_data():
    """Raw data, including SOH and '10=', is counted correctly."""
    p = _checking_parser()
    p.append_buffer(_encoded(raw=b"a\x0110=000\x01b"))
    assert p.get_message().get(96) == b"a\x0110=000\x01b"


def test_checks_pass_many_messages_and_junk():
    """Each message is checked separately; junk before BeginString isn't counted."""
    p = _checking_parser()
    p.append_buffer(b"1=junk\x01" + _encoded("one") + b"2=junk\x01" + _encoded("two"))
    assert p.get_message().get(58) == b"one"
    assert p.get_message().get(58) == b"two"
    assert p.get_message() is None


def test_checks_pass_fragmented():
    """Messages delivered a byte at a time are checked correctly."""
    p = _checking_parser()
    buf = _encoded(raw=b"a\x01b")
    for i in range(len(buf) - 1):
        p.append_buffer(buf[i : i + 1])
        assert p.get_message() is None
    p.append_buffer(buf[-1:])
    assert p.get_message().get(96) == b"a\x01b"


def test_checks_pass_stop_byte():
    """With a stop byte, a correct message passes."""
    p = _checking_parser(stop_byte=b"\n")
    p.append_buffer(_encoded() + b"\n")
    assert p.get_message().get(58) == b"hello"


def test_checksum_wrong():
    """A wrong CheckSum raises, with the details, and parsing carries on."""
    good = _encoded()
    actual = int(good[-4:-1])
    bad = _replace(good, b"10", b"%03d" % ((actual + 1) % 256))
    p = FixParser(validate_checksum=True)
    p.append_buffer(bad + _encoded("next"))
    with pytest.raises(errors.BadChecksumValueError) as info:
        p.get_message()
    assert info.value.expected == actual
    assert info.value.received == b"%03d" % ((actual + 1) % 256)
    assert info.value.message.get(58) == b"hello"
    assert p.get_message().get(58) == b"next"


@pytest.mark.parametrize("value", [b"0", b"00", b"0000", b"+12", b" 12", b"abc"])
def test_checksum_badly_formatted(value):
    """The CheckSum must be exactly three digits."""
    p = FixParser(validate_checksum=True, allow_empty_values=True)
    p.append_buffer(_replace(_encoded(), b"10", value))
    with pytest.raises(errors.BadChecksumValueError) as info:
        p.get_message()
    assert info.value.received == value


def test_checksum_not_zero_padded():
    """A numerically correct CheckSum without its leading zeros is rejected."""
    for text in ("x", "xx", "xxx", "xxxx", "a", "b", "c", "d", "e"):
        m = FixMessage()
        for tag, value in ((8, "FIX.4.2"), (35, "D"), (58, text)):
            m.append_pair(tag, value)
        buf = m.encode()
        if buf[-4:-1].startswith(b"0"):
            break
    else:
        pytest.fail("no message with a zero-padded checksum")
    p = FixParser(validate_checksum=True)
    p.append_buffer(_replace(buf, b"10", buf[-4:-1].lstrip(b"0") or b"0"))
    with pytest.raises(errors.BadChecksumValueError):
        p.get_message()


def test_checksum_missing():
    """With a stop byte and no CheckSum field, the CheckSum check fails."""
    p = FixParser(validate_checksum=True, stop_byte=b"\n")
    p.append_buffer(b"8=FIX.4.2\x019=5\x0135=D\x01\n")
    with pytest.raises(errors.BadChecksumValueError) as info:
        p.get_message()
    assert info.value.received is None
    assert info.value.expected == sum(b"8=FIX.4.2\x019=5\x0135=D\x01") % 256


def test_checksum_not_last():
    """With only a stop byte ending messages, a field after the CheckSum fails the check."""
    p = FixParser(validate_checksum=True, stop_byte=b"\n", stop_tag=None)
    p.append_buffer(_encoded() + b"58=late\x01\n")
    with pytest.raises(errors.BadChecksumValueError):
        p.get_message()


def test_body_length_wrong():
    """A wrong BodyLength raises, with the details, and parsing carries on."""
    good = _encoded()
    actual = int(good.split(b"\x01")[1][2:])
    p = FixParser(validate_body_length=True)
    p.append_buffer(_replace(good, b"9", str(actual + 1).encode()) + _encoded("next"))
    with pytest.raises(errors.BadMessageLengthError) as info:
        p.get_message()
    assert info.value.expected == actual
    assert info.value.received == str(actual + 1).encode()
    assert info.value.message.get(58) == b"hello"
    assert p.get_message().get(58) == b"next"


@pytest.mark.parametrize("value", [b"+19", b" 19", b"19 ", b"abc", b"-1"])
def test_body_length_badly_formatted(value):
    """The BodyLength must be made of digits."""
    p = FixParser(validate_body_length=True)
    p.append_buffer(_replace(_encoded(), b"9", value))
    with pytest.raises(errors.BadMessageLengthError) as info:
        p.get_message()
    assert info.value.received == value


def test_body_length_missing():
    """A message without BodyLength fails the check."""
    p = FixParser(validate_body_length=True)
    p.append_buffer(b"8=FIX.4.2\x0135=D\x0110=000\x01")
    with pytest.raises(errors.BadMessageLengthError) as info:
        p.get_message()
    assert info.value.expected is None
    assert info.value.received is None


def test_body_length_misplaced():
    """BodyLength must immediately follow BeginString."""
    p = FixParser(validate_body_length=True)
    p.append_buffer(b"8=FIX.4.2\x0135=D\x019=5\x0110=000\x01")
    with pytest.raises(errors.BadMessageLengthError):
        p.get_message()


def test_body_length_without_begin_string():
    """If BeginString is allowed to be missing, BodyLength may come first."""
    body = b"35=D\x0158=hi\x01"
    buf = b"9=" + str(len(body)).encode() + b"\x01" + body + b"10=000\x01"
    p = FixParser(validate_body_length=True, allow_missing_begin_string=True, strip_fields_before_begin_string=False)
    p.append_buffer(buf)
    assert p.get_message().get(58) == b"hi"


def test_body_length_without_checksum():
    """Without a CheckSum field (stop byte mode), the body runs to the end."""
    body = b"35=D\x0158=hi\x01"
    p = FixParser(validate_body_length=True, stop_byte=b"\n")
    p.append_buffer(b"8=FIX.4.2\x019=" + str(len(body)).encode() + b"\x01" + body + b"\n")
    assert p.get_message().get(58) == b"hi"


def test_both_wrong_body_length_first():
    """If both values are wrong, the BodyLength error is raised."""
    p = _checking_parser()
    p.append_buffer(_replace(_replace(_encoded(), b"10", b"000"), b"9", b"99"))
    with pytest.raises(errors.BadMessageLengthError):
        p.get_message()


def test_check_errors_are_parsing_errors():
    """Both check errors are ParsingErrors, with default attributes."""
    for cls in (errors.BadChecksumValueError, errors.BadMessageLengthError):
        assert issubclass(cls, errors.ParsingError)
        e = cls("text")
        assert str(e) == "text"
        assert (e.expected, e.received, e.message) == (None, None, None)


def test_check_setters():
    """The checks can be turned on and off after construction."""
    p = FixParser()
    p.set_validate_checksum()
    p.set_validate_body_length()
    assert p.validate_checksum and p.validate_body_length
    p.set_validate_checksum(False)
    p.set_validate_body_length(False)
    assert not p.validate_checksum and not p.validate_body_length


def test_reset_clears_pair_sizes():
    """reset() discards the sizes of fields parsed so far."""
    p = _checking_parser()
    p.append_buffer(b"8=FIX.4.2\x019=5\x01")
    assert p.get_message() is None
    p.reset()
    p.append_buffer(_encoded())
    assert p.get_message().get(58) == b"hello"


# Buffering: messages split across appends, many messages in one buffer.


def _parse_pieces(pieces, parser=None):
    """Append each piece in turn, collecting the messages returned."""
    parser = parser or _checking_parser()
    found = []
    for piece in pieces:
        parser.append_buffer(piece)
        while (m := parser.get_message()) is not None:
            found.append(list(m))
    return found, parser


SPLIT_MESSAGES = [
    _encoded(),
    _encoded(raw=b"x\x0158=not a field\x0110=000\x01y"),
    _encoded() + _encoded(text="second", raw=b"\x01") + _encoded(text="third"),
    b"58=junk\x01" + _encoded(),
]


@pytest.mark.parametrize("buf", SPLIT_MESSAGES)
def test_split_at_every_point(buf):
    """A buffer split in two anywhere gives the same messages as whole."""
    whole, _ = _parse_pieces([buf])
    assert whole
    for i in range(len(buf) + 1):
        found, parser = _parse_pieces([buf[:i], buf[i:]])
        assert found == whole, i
        assert parser.get_buffer() == b""


@pytest.mark.parametrize("buf", SPLIT_MESSAGES)
def test_one_byte_at_a_time(buf):
    """A buffer appended one byte at a time gives the same messages."""
    whole, _ = _parse_pieces([buf])
    found, parser = _parse_pieces([buf[i : i + 1] for i in range(len(buf))])
    assert found == whole
    assert parser.get_buffer() == b""


def test_split_with_stop_byte():
    """Messages ended by a stop byte can be split anywhere."""
    buf = b"8=FIX.4.2\x0135=D\x0158=a\x01\n8=FIX.4.2\x0135=0\x0158=b\n"
    whole, _ = _parse_pieces([buf], FixParser(stop_byte=b"\n"))
    assert [dict(pairs)[58] for pairs in whole] == [b"a", b"b"]
    for i in range(len(buf) + 1):
        found, _ = _parse_pieces([buf[:i], buf[i:]], FixParser(stop_byte=b"\n"))
        assert found == whole, i


def test_many_messages_in_one_buffer():
    """Every message in a large buffer is returned, with the checks on."""
    buf = b"".join(_encoded(text=f"msg{i}") for i in range(2000))
    found, parser = _parse_pieces([buf])
    assert [dict(pairs)[58] for pairs in found] == [f"msg{i}".encode() for i in range(2000)]
    assert parser.get_buffer() == b""


def test_many_messages_in_small_appends():
    """Messages arriving in small, unaligned appends are all returned."""
    buf = b"".join(_encoded(text=f"msg{i}", raw=b"\x01" * (i % 5 + 1)) for i in range(300))
    found, parser = _parse_pieces([buf[i : i + 7] for i in range(0, len(buf), 7)])
    assert len(found) == 300
    assert parser.get_buffer() == b""


def test_get_buffer_returns_unparsed_bytes():
    """get_buffer() returns only the bytes not yet parsed, as bytes."""
    parser = FixParser()
    parser.append_buffer(_encoded() + b"8=FIX.4.2\x0135=")
    assert parser.get_message() is not None
    assert parser.get_message() is None
    buf = parser.get_buffer()
    assert type(buf) is bytes
    assert buf == b"35="


def _raw_value(parser, raw=b"a\x0158=b"):
    """Parse a message with raw data in 95/96, returning 96's value."""
    parser.append_buffer(_encoded(raw=raw))
    return parser.get_message().get(96)


def test_remove_raw_unknown_tags():
    """remove_raw() raises ValueError for unlisted tags, changing nothing."""
    parser = FixParser()
    with pytest.raises(ValueError):
        parser.remove_raw(5001, 96)
    with pytest.raises(ValueError):
        parser.remove_raw(95, 5002)
    # 95/96 are still raw data, so 96's value can contain SOH.
    assert _raw_value(parser) == b"a\x0158=b"


def test_remove_raw_then_add_raw():
    """remove_raw() and add_raw() change how a field is parsed."""
    parser = FixParser()
    parser.remove_raw(95, 96)
    # 96 is now an ordinary field, which ends at the first SOH.
    assert _raw_value(parser) == b"a"
    parser.reset()
    parser.add_raw(95, 96)
    assert _raw_value(parser) == b"a\x0158=b"


def test_stop_byte_inside_tag():
    """A stop byte in the middle of a tag raises IncompleteTagError."""
    parser = FixParser(stop_byte=b"\n")
    parser.append_buffer(b"8=FIX.4.2\x0135=D\x015\n8=x\x01")
    with pytest.raises(errors.IncompleteTagError):
        parser.get_message()


def test_raw_data_without_separator():
    """Raw data not followed by SOH raises RawDataNotFollowedByFieldSeparator."""
    parser = FixParser()
    parser.append_buffer(b"8=FIX.4.2\x0135=D\x0195=3\x0196=abcd\x0110=000\x01")
    with pytest.raises(errors.RawDataNotFollowedByFieldSeparator):
        parser.get_message()


def test_missing_begin_string():
    """Without junk stripping, a message must start with BeginString."""
    parser = FixParser(strip_fields_before_begin_string=False)
    parser.append_buffer(b"35=D\x0158=x\x0110=000\x01")
    with pytest.raises(errors.FieldOrderError):
        parser.get_message()


@pytest.mark.parametrize(
    "convert",
    [
        bytes,
        bytearray,
        memoryview,
        lambda b: memoryview(b"".join(bytes([c, 0]) for c in b))[::2],
        lambda b: b.decode("ascii"),
    ],
    ids=["bytes", "bytearray", "memoryview", "strided-memoryview", "str"],
)
def test_append_buffer_types(convert):
    """Each type of buffer appends the same bytes."""
    buf = _encoded(raw=b"a\x01b")
    found, parser = _parse_pieces([convert(buf[:30]), convert(buf[30:])])
    assert found == _parse_pieces([buf])[0]
    assert parser.get_buffer() == b""


def test_append_buffer_copies():
    """Reusing the caller's buffer after an append doesn't change the parser's data."""
    buf = _encoded()
    receive = bytearray(len(buf))
    parser = FixParser()
    receive[:30] = buf[:30]
    parser.append_buffer(memoryview(receive)[:30])
    receive[:] = b"x" * len(receive)
    parser.append_buffer(buf[30:])
    assert parser.get_message().get(58) == b"hello"


def test_set_message_terminator_warning_points_at_caller():
    """The set_message_terminator() deprecation warning names the caller's line."""
    parser = FixParser()
    with pytest.warns(DeprecationWarning, match="set_message_terminator") as record:
        parser.set_message_terminator(tag=10)
    assert record[0].filename == __file__


# A stop byte overrides the stop tag.

_AFTER_CHECKSUM = b"8=FIX.4.2\x0135=D\x0110=000\x0158=after checksum\x01\n" + b"8=FIX.4.2\x0135=0\x0158=second\x01\n"


def _all_messages(parser):
    """Return every message the parser can return, as lists of fields."""
    found = []
    while (m := parser.get_message()) is not None:
        found.append(list(m))
    return found


def test_stop_byte_overrides_stop_tag():
    """With a stop byte, a message doesn't end at the CheckSum field."""
    p = FixParser(stop_byte=b"\n")
    p.append_buffer(_AFTER_CHECKSUM)
    assert _all_messages(p) == [
        [(8, b"FIX.4.2"), (35, b"D"), (10, b"000"), (58, b"after checksum")],
        [(8, b"FIX.4.2"), (35, b"0"), (58, b"second")],
    ]
    assert p.get_buffer() == b""


def test_stop_byte_overrides_explicit_stop_tag():
    """A stop byte also overrides a stop tag given explicitly."""
    p = FixParser(stop_byte=b"\n", stop_tag=58)
    p.append_buffer(b"8=FIX.4.2\x0135=D\x0158=x\x0111=y\x01\n")
    assert _all_messages(p) == [[(8, b"FIX.4.2"), (35, b"D"), (58, b"x"), (11, b"y")]]


def test_set_stop_byte_overrides_stop_tag():
    """set_stop_byte() overrides the stop tag, like the constructor."""
    p = FixParser()
    p.set_stop_byte(b"\n")
    p.append_buffer(_AFTER_CHECKSUM)
    assert len(_all_messages(p)) == 2


def test_stop_byte_none_restores_stop_tag():
    """Clearing the stop byte makes the stop tag (as set before) take effect again."""
    p = FixParser(stop_tag=58)
    p.set_stop_byte(b"\n")
    p.set_stop_byte(None)
    assert p.stop_tag == 58
    p.append_buffer(b"8=FIX.4.2\x0135=D\x0158=x\x0111=y\x01")
    assert _all_messages(p) == [[(8, b"FIX.4.2"), (35, b"D"), (58, b"x")]]


def test_stop_byte_waits_for_stop_byte():
    """With a stop byte, a complete-looking message isn't returned until the stop byte arrives."""
    p = FixParser(stop_byte=b"\n")
    p.append_buffer(b"8=FIX.4.2\x0135=D\x0110=000\x01")
    assert p.get_message() is None
    p.append_buffer(b"58=late\x01\n")
    assert list(p.get_message()) == [(8, b"FIX.4.2"), (35, b"D"), (10, b"000"), (58, b"late")]


def test_checksum_not_last_stop_byte_only():
    """With a stop byte (and the default stop tag), a field after the CheckSum fails the check."""
    p = FixParser(validate_checksum=True, stop_byte=b"\n")
    p.append_buffer(_encoded() + b"58=late\x01\n")
    with pytest.raises(errors.BadChecksumValueError):
        p.get_message()
