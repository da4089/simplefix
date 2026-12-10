########################################################################
# SimpleFIX
# Copyright (C) 2018-2026, David Arnold.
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

"""Exceptions."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .message import FixMessage


class ParserConfigError(Exception):
    """Parser configuration is invalid."""


class ParsingError(Exception):
    """Base class for all parsing errors."""


class TagNotNumberError(ParsingError, ValueError):
    """Tag value could not be converted to integer."""


class IllegalTagNumberError(TagNotNumberError):
    """Tag is a number, but not a legal FIX tag number.

    Tags must be positive integers, written without leading zeros.
    """


class IllegalValueError(ValueError):
    """Field value is not allowed, for example because it contains SOH."""


class MessageTooLargeError(ParsingError):
    """Message is larger than the parser's maximum message size."""


class RawLengthNotNumberError(ParsingError, ValueError):
    """Raw length value could not be converted to integer."""


class RawDataNotFollowedByFieldSeparator(ParsingError):
    """Raw data field isn't followed by SOH field separator."""


class FieldOrderError(ParsingError):
    """Field not found where required by standard."""


class _MessageCheckError(ParsingError):
    """(Internal) Base for the BodyLength and CheckSum check errors.

    :ivar expected: The value calculated from the message, as an int,
    or None if it can't be calculated.
    :ivar received: The value received in the message, as bytes, or
    None if the field is missing.
    :ivar message: The parsed FixMessage.  It has already been removed
    from the parser's buffer, so the next call to get_message() will
    continue with the following message.
    """

    def __init__(
        self,
        text: str,
        expected: int | None = None,
        received: bytes | None = None,
        message: "FixMessage | None" = None,
    ) -> None:
        super().__init__(text)
        self.expected = expected
        self.received = received
        self.message = message


class BadChecksumValueError(_MessageCheckError):
    """Checksum (10) value incorrect, badly formatted, or missing."""


class BadMessageLengthError(_MessageCheckError):
    """BodyLength (9) value incorrect, badly formatted, missing, or misplaced."""


class IncompleteTagError(ParsingError):
    """And end-of-message byte was read in the middle of a tag."""


class EmptyValueError(ParsingError):
    """A zero-length value was parsed."""
