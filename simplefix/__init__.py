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

"""A simple FIX protocol implementation for Python."""

from . import errors as errors
from .constants import *
from .message import FixMessage as FixMessage
from .parser import FixParser as FixParser

__version__ = "1.0.18"


def pretty_print(buf: bytes | bytearray | memoryview, sep: str | bytes = "|") -> bytes:
    """Pretty-print a raw FIX buffer.

    :param buf: Byte sequence containing raw message.
    :param sep: Separator to use in place of SOH, as str (UTF-8 encoded)
    or bytes; any length.  Default is '|'.
    :returns: Formatted bytes."""

    if isinstance(sep, str):
        sep = sep.encode("UTF-8")
    return bytes(buf).replace(b"\x01", sep)


########################################################################
