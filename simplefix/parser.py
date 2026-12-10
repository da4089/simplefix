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
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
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

import warnings

from . import errors
from .constants import SOH_BYTE
from .data import RAW_DATA_TAGS, RAW_LEN_TAGS
from .message import FixMessage, _fix_val

# By default, messages are terminated by the Checksum (10) tag.
DEFAULT_STOP_TAG = 10

# Default maximum size of a single message, in bytes (1 MiB).
DEFAULT_MAX_MESSAGE_SIZE = 1024 * 1024


class FixParser:
    """FIX protocol message parser.

    This class translates FIX application messages in raw (wire)
    format into instance of the FixMessage class.

    It can optionally check each message's BodyLength (9) and
    CheckSum (10) values, but it does not otherwise validate the
    fields, their presence or absence in a particular message, the
    data types of fields, or the values of enumerations.

    It is suitable for streaming processing, accumulating byte data
    from a network connection, and returning complete messages as they
    are delivered, potentially in multiple fragments.
    """

    def __init__(
        self,
        allow_empty_values: bool = False,
        allow_missing_begin_string: bool = False,
        strip_fields_before_begin_string: bool = True,
        stop_tag: int = DEFAULT_STOP_TAG,
        stop_byte: bytes | None = None,
        max_message_size: int | None = DEFAULT_MAX_MESSAGE_SIZE,
        validate_checksum: bool = False,
        validate_body_length: bool = False,
    ) -> None:
        """Constructor.

        :param allow_empty_values: If set, an empty field value is
        allowed, in violation of the FIX specification which prohibits
        this.
        :param allow_missing_begin_string: If set, an initial field
        other than BeginString (8) is permitted.
        :param strip_fields_before_begin_string: If set, tag:value pairs
        parsed before the BeginString (8) field are ignored.
        :param stop_tag: Tag number for final field in a message.  This
        setting is ignored while a stop_byte is set.
        :param stop_byte: Byte that indicates end of message.  Typically
        CR or LF.  While this is set, stop_tag is ignored: a message
        ends only at the stop byte, so fields after a CheckSum (10) are
        kept as part of the message.
        :param max_message_size: Maximum size of a single message, in
        bytes (default 1 MiB).  A larger message, or a raw data length
        field announcing more data than this, raises
        MessageTooLargeError.  None disables the limit.
        :param validate_checksum: If set, check each message's
        CheckSum (10) field, raising BadChecksumValueError if it is
        wrong, badly formatted, or missing.
        :param validate_body_length: If set, check each message's
        BodyLength (9) field, raising BadMessageLengthError if it is
        wrong, badly formatted, missing, or misplaced.
        """
        # Raw field length tags.
        self._raw_len_tags: set[int] = set(RAW_LEN_TAGS)

        # Raw field data tags.
        self._raw_data_tags: set[int] = set(RAW_DATA_TAGS)

        # Internal buffer used to accumulate message data.  Bytes before
        # '_pos' have been parsed.  Parsed bytes are only discarded from
        # the front of the buffer occasionally (see _compact()), and the
        # bytes of the message being parsed are kept until it's
        # complete, so its BodyLength and CheckSum can be checked.
        self._buf = bytearray()
        self._pos = 0

        # Position in the whole input stream of the start of '_buf'.
        self._base = 0

        # Parsed "tag=value" pairs, not yet returned as a message.
        self._pairs: list[tuple[int, bytes]] = []

        # For each parsed pair: the stream positions of its first
        # byte, and of the byte after its field separator.
        self._pair_spans: list[tuple[int, int]] = []

        # Parsed length of data field.
        self._raw_len = 0

        # Bytes of the current message parsed into pairs.
        self._message_size = 0

        # Behaviour flags.

        # Stop tag (default).
        self.stop_tag: int | None = stop_tag

        # Stop character (optional).
        self.stop_byte: int | None = ord(stop_byte) if stop_byte is not None else None

        # Don't insist on an 8= tag at the start of a message.
        self.allow_missing_begin_string = allow_missing_begin_string

        # Don't insist that fields have a non zero-length value.
        self.allow_empty_values = allow_empty_values

        # Discard any parsed fields prior to BeginString (8).
        self.strip_fields_before_begin_string = strip_fields_before_begin_string

        # Maximum size of one message.
        self.max_message_size: int | None = None
        self.set_max_message_size(max_message_size)

        # Check CheckSum (10) and BodyLength (9) values.
        self.validate_checksum = validate_checksum
        self.validate_body_length = validate_body_length

        # Validate settings.
        if self.allow_missing_begin_string and self.strip_fields_before_begin_string:
            raise errors.ParserConfigError(
                "Can't set 'allow_missing_begin_string' " "and 'strip_fields_before_begin_string' " "simultaneously."
            )

    def set_stop_tag(self, value: int = DEFAULT_STOP_TAG) -> None:
        """Set the tag number of the final field in a message.

        :param value: Final field tag number.

        The default value here is CheckSum (10): the parser recognizes
        a 10=xxx field as the end of a message.  Note that this value
        is ignored while a stop_byte is set (it takes effect again if
        the stop_byte is set to None).
        """
        self.stop_tag = value

    def set_stop_byte(self, value: bytes | None = None) -> None:
        """Set a byte value that will terminate a message.

        :param value: Byte (character) value, usually CR or LF.

        If the parser encounters this byte, anywhere in a message, it is
        interpreted as the end of that message.  This is often used when
        multiple messages are recorded in a file, separated by eg. LF.
        While a stop_byte is set, the stop_tag is ignored: a message ends
        only at the stop byte.

        Setting the stop_byte to None will disable it, and messages will
        again end at the stop_tag.
        """
        self.stop_byte = ord(value) if value is not None else None

    def set_allow_missing_begin_string(self, value: bool = True) -> None:
        """If set, the first field of a message must be BeginString (8).

        :param value: If True, check first field is begin.

        In some cases, especially FIX-encoded stored data, there might
        not be a Begin String (8) at the start of each message.

        Note this value cannot be True if strip_fields_before_begin_string
        is also True.
        """
        self.allow_missing_begin_string = value

    def set_allow_empty_values(self, value: bool = True) -> None:
        """Accept a zero-length value when parsing.

        :param value: If False, raise exception for zero-length values

        The FIX specification prohibits zero-length values, instead
        suggesting that the field be omitted from the message entirely.
        Some implementations do allow a zero-length value, and so this
        is accepted by default.

        If this setting is disabled, a ValueHasZeroLengthError is
        raised from get_message() if such a value is encountered.
        """
        self.allow_empty_values = value

    def set_strip_fields_before_begin_string(self, value: bool = True) -> None:
        """Choose whether to discard any fields parsed before 8=FIX.

        :param value: If set, discard any fields before the BeginString (8).

        Note that this setting cannot be set if a missing BeginString is
        also permitted.
        """
        self.strip_fields_before_begin_string = value

    def set_max_message_size(self, value: int | None = DEFAULT_MAX_MESSAGE_SIZE) -> None:
        """Set the maximum size of a single message.

        :param value: Maximum size in bytes, or None for no limit.
        Defaults to 1 MiB.

        This protects against a peer that sends a very large (or
        endless) message, or a raw data length field announcing a
        large amount of data, to exhaust memory.  If the limit is
        exceeded, get_message() raises MessageTooLargeError.  The
        parser state is then undefined: call reset(), or (better)
        close the connection.
        """
        if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value <= 0):
            raise errors.ParserConfigError(f"max_message_size must be a positive integer or None, not {value!r}")
        self.max_message_size = value

    def set_validate_checksum(self, value: bool = True) -> None:
        """Check the CheckSum (10) field of each message.

        :param value: If True, check the CheckSum; if False, don't.

        The CheckSum must be the last field in the message: three
        digits, giving the sum of all the bytes before it (from the
        start of the BeginString (8) field), modulo 256.  If it is
        wrong, badly formatted, or missing, get_message() raises
        BadChecksumValueError.  The message is removed from the buffer
        and attached to the exception (as its 'message' attribute), so
        the next call to get_message() continues with the following
        message.

        Off by default.
        """
        self.validate_checksum = value

    def set_validate_body_length(self, value: bool = True) -> None:
        """Check the BodyLength (9) field of each message.

        :param value: If True, check the BodyLength; if False, don't.

        The BodyLength must immediately follow the BeginString (8)
        field (or be the first field, if the BeginString is allowed to
        be missing), and give the number of bytes after it, up to and
        including the SOH before the CheckSum (10) field (or to the end
        of the message, if there is no CheckSum).  If it is wrong,
        badly formatted, missing, or misplaced, get_message() raises
        BadMessageLengthError.  The message is removed from the buffer
        and attached to the exception (as its 'message' attribute), so
        the next call to get_message() continues with the following
        message.

        Off by default.
        """
        self.validate_body_length = value

    def set_message_terminator(self, tag: int | None = None, char: bytes | None = None) -> None:
        """Set the end-of-message detection scheme.

        :param tag: FIX tag number of terminating field.  Default is 10.
        :param char: Alternative, terminating character.

        THIS METHOD IS DEPRECATED.
        Use set_stop_tag(), set_stop_byte(), or constructor keywords
        instead.

        By default, messages are terminated by the FIX Checksum (10)
        field.  This can be changed to use a different tag, or a reserved
        character using this function.

        Note that only one of 'tag' or 'char' should be set, using a
        named parameter.
        """
        warnings.warn(
            "simplefix.FixParser.set_message_terminator() is "
            "deprecated. Use set_stop_tag(), set_stop_byte(), "
            "or constructor keywords instead",
            DeprecationWarning,
            stacklevel=2,
        )

        if tag is not None and char is not None:
            raise ValueError("Only supply one of 'tag' or 'char'.")

        if tag is not None:
            self.stop_tag = tag
            self.stop_byte = None
        else:
            self.stop_tag = None
            self.stop_byte = ord(char) if char is not None else None

    def add_raw(self, length_tag: int, value_tag: int) -> None:
        """Define the tags used for a private raw data field.

        :param length_tag: tag number of length field.
        :param value_tag: tag number of value field.

        Data fields are not terminated by the SOH character as is usual for
        FIX, but instead have a second, preceding field that specifies the
        length of the value in bytes.  The parser is initialised with all the
        data fields defined in FIX.5.0, but if your application uses private
        data fields, you can add them here, and the parser will process them
        correctly.
        """
        self._raw_len_tags.add(length_tag)
        self._raw_data_tags.add(value_tag)

    def remove_raw(self, length_tag: int, value_tag: int) -> None:
        """Remove the tags for a data type field.

        :param length_tag: tag number of the length field.
        :param value_tag: tag number of the value field.

        You can remove either private or standard data field definitions in
        case a particular application uses them for a field of a different
        type.  Raises ValueError if either tag isn't a raw data tag.
        """
        if length_tag not in self._raw_len_tags:
            raise ValueError(f"{length_tag!r} is not a raw data length tag")
        if value_tag not in self._raw_data_tags:
            raise ValueError(f"{value_tag!r} is not a raw data tag")
        self._raw_len_tags.remove(length_tag)
        self._raw_data_tags.remove(value_tag)

    def reset(self) -> None:
        """Reset the internal parser state.

        This will discard any appended buffer content, and any fields
        parsed so far.
        """
        self._buf = bytearray()
        self._pos = 0
        self._base = 0
        self._pairs = []
        self._pair_spans = []
        self._raw_len = 0
        self._message_size = 0

    def append_buffer(self, buf: bytes | bytearray | memoryview | str) -> None:
        """Append a byte string to the parser buffer.

        :param buf: bytes, bytearray or memoryview to append.  A str is
        encoded as UTF-8.

        The parser maintains an internal buffer of bytes to be parsed.
        As raw data is read, it can be appended to this buffer.  Each
        call to get_message() will try to remove the bytes of a
        complete message from the head of the buffer.

        The bytes are copied into the parser's buffer, so the caller can
        reuse its own buffer afterwards (for example, with
        socket.recv_into() and a memoryview of the bytes received).
        """
        self._compact()
        if isinstance(buf, (bytes, bytearray)) or (isinstance(buf, memoryview) and buf.contiguous):
            # Copy bytes-like objects straight into the buffer.
            self._buf += buf
        else:
            self._buf += _fix_val(buf)

    def get_buffer(self) -> bytes:
        """Return the buffered bytes that haven't been parsed yet."""
        return bytes(self._buf[self._pos :])

    def _compact(self) -> None:
        """(Internal) Discard parsed bytes from the front of the buffer.

        The bytes of fields not yet returned in a message are kept.  To
        avoid copying the rest of the buffer every time, bytes are only
        discarded once they're at least half of it."""
        keep = self._pair_spans[0][0] - self._base if self._pairs else self._pos
        if keep > 0 and keep * 2 >= len(self._buf):
            del self._buf[:keep]
            self._base += keep
            self._pos -= keep

    def get_message(self) -> FixMessage | None:
        """Process the accumulated buffer and return the first message.

        If the buffer starts with FIX fields other than BeginString
        (8), these are discarded until the start of a message is
        found.

        If no BeginString (8) field is found, this function returns
        None.  Similarly, if (after a BeginString) no Checksum (10)
        field is found, the function returns None.

        Otherwise, it returns a simplefix.FixMessage instance
        initialised with the fields from the first complete message
        found in the buffer.
        """
        self._compact()

        # Break buffer into tag=value pairs.  self._pos is updated as
        # each field is parsed, so that if an exception is raised, the
        # parser's state is left after the last complete field.
        buf = self._buf
        size = len(buf)
        stop_byte = self.stop_byte
        # A stop byte, if set, overrides the stop tag.
        stop_tag = self.stop_tag if stop_byte is None else None
        eom: bool = False

        while self._pos < size:
            pos = self._pos

            # Find the end of the tag.
            equals = buf.find(b"=", pos)
            tag_end = equals if equals >= 0 else size

            # Check for the stop byte, either at the start of a field
            # (ending the message), or in the middle of a tag (an error).
            if stop_byte is not None:
                stop = buf.find(stop_byte, pos, tag_end)
                if stop == pos:
                    eom = True
                    self._pos = pos + 1
                    break
                if stop > pos:
                    raise errors.IncompleteTagError(bytes(buf[pos:stop]))

            if equals < 0:
                # Wait for the rest of the tag.
                break

            tag_string = bytes(buf[pos:equals])
            if not tag_string.isdigit():
                raise errors.TagNotNumberError(f"Tag is not a number: {tag_string!r}")
            tag = int(tag_string)
            if tag == 0:
                raise errors.IllegalTagNumberError(f"Tag must be a positive integer: {tag_string!r}")

            value_start = equals + 1
            if tag in self._raw_data_tags and self._raw_len > 0:
                # Extract the data value, and check its SOH.
                value_end = value_start + self._raw_len
                if value_end + 1 > size:
                    # The buffer doesn't yet contain all the raw data
                    # plus the following SOH, so wait for more to be added.
                    break

                if buf[value_end] != SOH_BYTE:
                    raise errors.RawDataNotFollowedByFieldSeparator(tag_string)

                value = bytes(buf[value_start:value_end])
                field_end = value_end + 1
                self._message_size += field_end - pos
                self._pairs.append((tag, value))
                self._pair_spans.append((self._base + pos, self._base + field_end))
                self._pos = field_end
                self._raw_len = 0
                continue

            # Find the end of the value: SOH, or the stop byte.
            value_end = buf.find(SOH_BYTE, value_start)
            if stop_byte is not None:
                stop = buf.find(stop_byte, value_start, value_end if value_end >= 0 else size)
                if stop >= 0:
                    value_end = stop

            if value_end < 0:
                # Wait for the rest of the value.
                break

            value = bytes(buf[value_start:value_end])
            if not self.allow_empty_values and len(value) == 0:
                raise errors.EmptyValueError(tag)

            if tag == 8 and self.strip_fields_before_begin_string:
                # Junk fields before BeginString are discarded.
                self._message_size = 0
            field_end = value_end + 1
            self._message_size += field_end - pos
            self._pairs.append((tag, value))
            self._pair_spans.append((self._base + pos, self._base + field_end))
            self._pos = field_end

            # Check for a stop_byte without a preceding end-of-field.
            if buf[value_end] == stop_byte:
                eom = True
                break

            # Check for end of message tag.
            if tag == stop_tag:
                break

            # If this was a raw data length tag, save the length value.
            if tag in self._raw_len_tags:
                if not value.isdigit():
                    raise errors.RawLengthNotNumberError(f"Raw data length is not a number: {value!r}")
                self._raw_len = int(value)
                if self.max_message_size is not None and self._message_size + self._raw_len > self.max_message_size:
                    raise errors.MessageTooLargeError(
                        f"Raw data length {self._raw_len} (tag {tag}) exceeds "
                        f"maximum message size of {self.max_message_size} bytes"
                    )

        # At this point, we have a sequence of pairs parsed from the buffer,
        # and have either a) run of of buffer, b) hit the end-of-message
        # character, or c) seen the end-of-message tag (and value).

        # Check the size of the message so far.  If the message is
        # incomplete, the rest of the buffer is part of it.
        complete = eom or (len(self._pairs) > 0 and self._pairs[-1][0] == stop_tag)
        if self.max_message_size is not None:
            msg_size = self._message_size if complete else self._message_size + size - self._pos
            if msg_size > self.max_message_size:
                raise errors.MessageTooLargeError(
                    f"Message exceeds maximum message size of {self.max_message_size} bytes"
                )

        # No pairs, so no message, so just return None.
        if len(self._pairs) == 0:
            return None

        # Strip leading junk pairs.
        if self.strip_fields_before_begin_string:
            # Discard pairs until we find the beginning of a message.
            first = next((i for i, (tag, _) in enumerate(self._pairs) if tag == 8), len(self._pairs))
            del self._pairs[:first]
            del self._pair_spans[:first]

            if len(self._pairs) == 0:
                self._message_size = 0
                return None

        # Check first pair is FIX BeginString.
        if not self.allow_missing_begin_string and self._pairs[0][0] != 8:
            raise errors.FieldOrderError()

        # If we don't have an explicit end-of-message byte, check
        # the last pair has the configured stop_tag (unless a stop byte
        # is set), otherwise return None and wait for more data.
        if not eom and self._pairs[-1][0] != stop_tag:
            return None

        # Extract message.
        m = FixMessage(validate=False)
        for tag, value in self._pairs:
            m._store(b"%d" % tag, tag, value, False)
        pairs, spans = self._pairs, self._pair_spans
        self._pairs = []
        self._pair_spans = []
        self._message_size = 0

        # The message's bytes are still in the buffer: they're only
        # discarded by the next _compact().
        if self.validate_body_length:
            self._check_body_length(pairs, spans, m)
        if self.validate_checksum:
            self._check_checksum(pairs, spans, m)

        return m

    def _byte_sum(self, spans: list[tuple[int, int]]) -> int:
        """(Internal) Return the sum of the bytes of the given fields.

        Fields are usually contiguous, but a byte that isn't part of any
        field (such as a stop byte that ended a rejected message) can
        separate them, and isn't counted."""
        base = self._base
        return sum(sum(self._buf[start - base : end - base]) for start, end in spans)

    @staticmethod
    def _check_body_length(pairs: list[tuple[int, bytes]], spans: list[tuple[int, int]], m: FixMessage) -> None:
        """(Internal) Check the BodyLength (9) field of a parsed message."""
        index = 1 if pairs[0][0] == 8 else 0
        if len(pairs) <= index or pairs[index][0] != 9:
            raise errors.BadMessageLengthError(
                "BodyLength (9) is missing, or doesn't immediately follow BeginString (8)", message=m
            )

        # The body is the fields after BodyLength, up to CheckSum (if
        # present).
        end = len(pairs) - 1 if pairs[-1][0] == 10 else len(pairs)
        expected = sum(field_end - field_start for field_start, field_end in spans[index + 1 : end])
        received = pairs[index][1]
        if not received.isdigit() or int(received) != expected:
            raise errors.BadMessageLengthError(
                f"BodyLength (9) is {received!r}, but the body is {expected} bytes",
                expected=expected,
                received=received,
                message=m,
            )

    def _check_checksum(self, pairs: list[tuple[int, bytes]], spans: list[tuple[int, int]], m: FixMessage) -> None:
        """(Internal) Check the CheckSum (10) field of a parsed message."""
        if pairs[-1][0] != 10:
            expected = self._byte_sum(spans) % 256
            raise errors.BadChecksumValueError(
                "CheckSum (10) is missing, or isn't the last field", expected=expected, message=m
            )

        expected = self._byte_sum(spans[:-1]) % 256
        received = pairs[-1][1]
        if len(received) != 3 or not received.isdigit() or int(received) != expected:
            raise errors.BadChecksumValueError(
                f"CheckSum (10) is {received!r}, but should be {expected:03}",
                expected=expected,
                received=received,
                message=m,
            )


########################################################################
