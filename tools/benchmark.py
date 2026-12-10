########################################################################
# simplefix
# Copyright (C) 2026, David Arnold.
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

"""Measure the speed of simplefix's parser, encoder and message comparison.

Run from the top of a checkout with::

    uv run python tools/benchmark.py

It uses the simplefix installed in the environment, which for ``uv run``
is the checkout itself.  To compare two versions, run it in a checkout
of each.  Each case is run several times, and the fastest run is shown.

The bulk-parsing cases use buffers of different sizes, so the time per
message shows how parsing scales: it should stay about the same as the
buffer grows.
"""

import argparse
import time

import simplefix

# Fields for a typical order message: tag and value.
ORDER_FIELDS = [
    (49, "SENDER"),
    (56, "TARGET"),
    (34, "12345"),
    (52, "20261210-10:00:00.000"),
    (11, "ORDER-0000001"),
    (55, "SYMBOL"),
    (54, "1"),
    (38, "100"),
    (40, "2"),
    (44, "123.45"),
    (59, "0"),
    (60, "20261210-10:00:00.000"),
]


def order_message():
    """Return a typical order message."""
    msg = simplefix.FixMessage()
    msg.append_pair(8, "FIX.4.4")
    msg.append_pair(35, "D")
    for tag, value in ORDER_FIELDS:
        msg.append_pair(tag, value)
    return msg


def best_time(func, repeat):
    """Run func() repeat times and return the fastest time in seconds."""
    best = None
    for _ in range(repeat):
        start = time.perf_counter()
        func()
        elapsed = time.perf_counter() - start
        if best is None or elapsed < best:
            best = elapsed
    return best


def parse_all(buf, chunk=None):
    """Parse every message in buf, appending it whole or in chunks."""
    parser = simplefix.FixParser(max_message_size=None)
    count = 0
    if chunk is None:
        parser.append_buffer(buf)
    else:
        for i in range(0, len(buf), chunk):
            parser.append_buffer(buf[i : i + chunk])
            while parser.get_message() is not None:
                count += 1
    while parser.get_message() is not None:
        count += 1
    return count


def parse_received(buf, size):
    """Parse every message in buf, as received with socket.recv_into().

    Each piece is copied into a reused bytearray of the given size, and
    a memoryview of it is appended."""
    parser = simplefix.FixParser(max_message_size=None)
    receive = bytearray(size)
    view = memoryview(receive)
    count = 0
    for i in range(0, len(buf), size):
        piece = buf[i : i + size]
        receive[: len(piece)] = piece
        parser.append_buffer(view[: len(piece)])
        while parser.get_message() is not None:
            count += 1
    return count


def parse_stream(encoded, count):
    """Append and parse count messages, one at a time."""
    parser = simplefix.FixParser()
    for _ in range(count):
        parser.append_buffer(encoded)
        parser.get_message()


def main():
    """Run the benchmark cases and print the results."""
    arg_parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    arg_parser.add_argument("--repeat", type=int, default=5, help="runs per case (default 5)")
    args = arg_parser.parse_args()

    encoded = order_message().encode()
    cases = []

    for count in (1000, 2000, 4000):
        buf = encoded * count
        cases.append((f"parse {count} messages from one buffer", count, lambda buf=buf: parse_all(buf)))

    cases.append(("parse 1000 messages, one per append", 1000, lambda: parse_stream(encoded, 1000)))

    received = encoded * 4000
    cases.append(("parse 4000 messages, 64 KiB recv_into", 4000, lambda: parse_received(received, 65536)))

    raw = simplefix.FixMessage()
    raw.append_pair(8, "FIX.4.4")
    raw.append_pair(35, "B")
    raw.append_data(95, 96, b"x" * (1024 * 1024))
    raw_buf = raw.encode()
    cases.append(("parse 1 MiB raw data in 1 KiB appends", 1, lambda: parse_all(raw_buf, chunk=1024)))

    msg = order_message()
    cases.append(("encode 1000 messages", 1000, lambda: [msg.encode() for _ in range(1000)]))

    big = simplefix.FixMessage()
    for i in range(2000):
        big.append_pair(1000 + i, f"value{i}")
    reverse = simplefix.FixMessage()
    for i in reversed(range(2000)):
        reverse.append_pair(1000 + i, f"value{i}")
    cases.append(("compare messages of 2000 fields (==)", 1, lambda: big == reverse))

    print(f"simplefix {simplefix.__version__}, {len(encoded)}-byte order message, best of {args.repeat} runs")
    print(f"{'case':42}  {'total':>10}  {'per item':>10}")
    for name, items, func in cases:
        total = best_time(func, args.repeat)
        print(f"{name:42}  {total * 1e3:8.2f}ms  {total / items * 1e6:8.2f}us")


if __name__ == "__main__":
    main()
