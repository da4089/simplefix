
Change Log
==========

v1.0.18
--------------------
* Requires a minimum Python version 3.10 or later.  Earlier Python
  versions will continue to install v1.0.17.
* Added support for:

  * CPython 3.12 (Released: 2023-10-02)
  * CPython 3.13 (Released: 2024-10-07)
  * CPython 3.14 (Released: 2025-10-07)
  * CPython 3.15 (Released: 2026-10-09)

* Dropped support for:

  * CPython 3.7 (EOL: 2023-06-27)
  * CPython 3.8 (EOL: 2024-10-07)
  * CPython 3.9 (EOL: 2025-10-31)

* Fixed TZTimestamp and TZTimeOnly fields (`append_tz_timestamp()` and
  `append_tz_time_only()`), which could have the wrong UTC offset
  (often `Z`):

  * Timestamps, `None`, and naive datetimes are written as local time,
    with the local offset in effect at that date and time, so daylight
    saving is applied correctly.
  * Timezone-aware datetimes are written in their own timezone, with
    that zone's offset at that date and time.
  * `append_tz_time_only(None)` now gives the current local time, not
    UTC time.
  * Naive datetimes no longer raise `TypeError` in
    `append_tz_time_only()`.
  * Offsets of less than an hour west of UTC are now correctly written
    as `-00:30` (not `+00:30`).
  * `append_tz_time_only_parts()` now raises `ValueError` for an
    `offset` that isn't a whole number of minutes, instead of
    truncating it.

* `append_utc_timestamp()` and `append_utc_time_only()` now convert
  timezone-aware datetimes to UTC.  Naive datetimes are still taken to
  be UTC already.
* Timestamps can be integers as well as floats.  Other unsupported
  timestamp types (for example, `bool`, `str` or `datetime.date`) now
  raise `TypeError`.
* `append_time()` (deprecated): a timestamp of `0.0` is now the Unix
  epoch, not the current time, and `utc=False` uses the local offset in
  effect at that time.
* `bytearray` and `memoryview` values are now used as bytes, instead of
  being stored as their `repr()`.
* `str()` and `to_string()` no longer raise `UnicodeDecodeError` for
  non-ASCII values: values are decoded as UTF-8, and bytes that aren't
  valid UTF-8 (such as binary raw data) are shown as escapes like
  `\xff`.
* `pretty_print()` accepts a separator of any length, as `str` or
  `bytes`.
* Fixed the raw data field definition for
  EncodedMarketDisruptionFallbackUnderlierSecurityDesc (41102), so its
  value is parsed using its length field (41101).
* `FixMessage` now accepts a parameter, which when set, checks each
  field as it is added.  Create the message with
  `FixMessage(validate=True)` to turn the checks on, or use
  `set_validate()` to turn them on or off later.

  * Tags must be positive integers, or strings of ASCII digits without
    leading zeros.  Other tags raise `TagNotNumberError`, or the new
    `IllegalTagNumberError` (a subclass of it) for zero, negative,
    boolean or zero-padded tags.
  * Values must not contain SOH, so that a value can't add extra
    fields to the message, except in the data value passed to
    `append_data()`, which also adds the length field.  Other values
    containing SOH raise the new `IllegalValueError`, even for data
    tags such as RawData (96).
  * Values must not be empty: an empty value raises `IllegalValueError`.
    (A `None` value is still silently omitted.)
  * `append_data()` checks both fields before adding either, so if one
    is rejected, the message is unchanged.

  NOTE: It is expected that this validation will be enabled by default
  in the next major release.

* **Behaviour change:** `encode()` writes tags in their normal form
  (`035` is written as `35`), and raises `TagNotNumberError` for a tag
  that isn't a number.  `encode(raw=True)` still writes tags exactly as
  stored.
* **Behaviour change:** the parser limits the size of a single message
  to 1 MiB by default, raising the new `MessageTooLargeError` for a
  larger message, or a raw data length field announcing more data
  than that.  Use the `max_message_size` option (or
  `set_max_message_size()`) to change the limit, or `None` to remove it.
* **Behaviour change:** the parser only accepts tags and raw data lengths
  made of ASCII digits: tags like ` 35` or `+10` raise
  `TagNotNumberError`, and lengths like `+5` raise
  `RawLengthNotNumberError`.  A tag of `0` raises
  `IllegalTagNumberError`.
* Fixed the implementation of stop bytes to match the documentation.
* Fixed `append_data()`, which wrote the wrong length for data that
  isn't a plain byte string: the length is now the number of bytes
  sent, so non-ASCII text (encoded as UTF-8) and multi-byte
  `memoryview` data are parsed back correctly.  Numbers can also be
  used as data, and `None` data adds no fields, as with
  `append_pair()`.
* **Behaviour change:** `append_data()` raises `TypeError` for a `None`
  tag.  Previously, it silently omitted that field, adding a length
  field without its data, or data without its length.  To send a data
  field such as RawData (96) on its own, use `append_pair()`.
* The parser can check each message's BodyLength (9) and CheckSum (10)
  values, with the new `validate_body_length` and `validate_checksum`
  options (or `set_validate_body_length()` and
  `set_validate_checksum()`).  Both are off by default.
* Updated the raw data tag lists with the changes from FIX.latest.
* The parser is faster, and no longer slows down as its buffer grows:
  parsing a buffer of many messages, or a large message appended in
  small pieces, now takes time in proportion to its size.
* **Behaviour change:** the attributes of `FixMessage` objects are now
  private.  `pairs`, `begin_string` and `message_type` still work for
  now, but are deprecated (they raise `DeprecationWarning`), and will be
  removed in the next major release:

  * Instead of `pairs`, iterate over the message (`for tag, value in
    message`), or use indexing, `count()`, `get()`, `remove()`, or
    `encode(raw=True)`.
  * Instead of `begin_string` and `message_type`, use the new
    `get_begin_string()` and `get_message_type()` methods.

  `header_index` is private, without a deprecated alias.  The helper
  functions `fix_val()` and `fix_tag()` in `simplefix.message` are now
  private (`_fix_val()` and `_fix_tag()`).
* `encode()` is about twice as fast, and comparing messages (`==`)
  now takes time in proportion to the number of fields, rather than
  its square.
* Comparing a `FixMessage` with an object of another type now returns
  `NotImplemented` from `__eq__`, so Python asks the other object
  (comparisons with ordinary objects are still unequal).
* The deprecation warnings for `append_time()` and
  `set_message_terminator()` now point at the calling code.
* `len()` works on a `FixMessage`, giving its number of fields (as
  `count()` does).  **Behaviour change:** as a result, an empty message
  is now false (for example, in `if message:`).  Messages returned by
  `FixParser.get_message()` always have fields, so checking its result
  with `if message:` is unaffected.
* `FixMessage`, `FixParser` and the `errors` module are now explicitly
  exported by the package, so type checkers accept them (for example,
  `simplefix.FixMessage`).
* Added type annotations throughout, and a `py.typed` marker, so type
  checkers (such as mypy and pyright) check code that uses simplefix.
  Values returned by `get()`, `remove()`, `get_message_type()` and so on
  are typed as `bytes | None`, and `encode()` as `bytes`.
* **Behaviour change:** the internal state attributes of `FixParser`
  objects are now explicitly private.  Those that are intended for
  public use have accessor functions.
* `remove_raw()` still raises `ValueError` for a tag that isn't
  listed, but now changes nothing if either tag isn't listed.
  Previously, it could remove the length tag and then raise.

v1.0.17 (2023-09-12)
--------------------
* Fix checksum calculation bug introduced in v1.0.16.  This will break
  any usage that relies on simplefix calculating the checksum value:
  most users will need to upgrade.

v1.0.16 (2023-09-08)
--------------------
* Add missing EXECTYPE constants
* Better conversion to string (#40)
* Better installation instructions (#45)
* Add testing for large (64 bit) integer values (#52)
* Fixed handling of IntEnum tag values (#56)
* Added testing for CPython 3.11 (Released: 2022-10-24)
* Dropped testing for Python 3.6 (EOL: 2021-12-31)

v1.0.15 (2022-02-17)
--------------------
* Add framework for parser options
* Add parsing error exceptions
* Support parsing of empty values (#34)
* Updated programmer's guide
* Added testing for CPython 3.10 (Released: 2021-10-04)
* Removed testing for:

  * CPython 2.6 (EOL: 2013-10-29)
  * CPython 2.7 (EOL: 2020-01-01)
  * CPython 3.3 (EOL: 2017-09-29)
  * CPython 3.4 (EOL: 2019-03-18)
  * CPython 3.5 (EOL: 2020-09-30)

v1.0.14 (2020-04-30)
--------------------
* Fix typo in constant
* Add additional tags

v1.0.13 (2020-02-19)
--------------------
* Allow configuration of alternative end-of-message indicators. This is
  useful for parsing log files or mangled FIX with a non-standard
  terminating tag.
* Added various tags and their values (thanks Christian Oudard).
* Added testing for CPython 3.8 (Released: 2019-10-14)
* Dropped testing for CPython 3.3 (EOL: 2017-09-29)

v1.0.12 (2018-11-26)
--------------------
* Fix parser issue when parsing a message where the data field length is
  parsed from one call to append, but the content field is appended and
  parsed later (ie. append, parse -> None, append, parse -> msg).

v1.0.11
-------
* *Never released*

v1.0.10 (2018-09-28)
--------------------
* Fix a few issues pointed out by LGTM.
* Added testing for CPython 3.7 (Released: 2018-06-27)

v1.0.9 (2018-02-16)
-------------------
* Added new remove() function to delete a field from a message
* Added new __str__() special function, useful for showing a message in
  logging or debugging.
* Linked to https://simplefix.readthedocs.io from the README, hopefully
  making the detailed docs more visible.
* Added more constant values from the FIX specifications.

v1.0.8 (2017-12-15)
-------------------
* Added support for Python2.6 to support RHEL6/CentOS6 which doesn't EOL
  until November 2020.
* Added support for in and not in tests for tag numbers in messages.
* Adding a field with a value of None will silently fail.
* Unless it's preceded by a length field, a data type value will be
  treated as a standard (string) value.

v1.0.7 (2017-11-13)
-------------------
* Some major changes to the use of strings (vs. bytes) for Python 3.x,
  with all received values now exported as bytes, and input values being
  transformed to bytes using UTF-8 encoding (from strings) and ASCII
  encoding for everything else. If you want to use a different encoding,
  transform to bytes yourself first, but you probably should be using
  the FIX DATA type for encoded values anyway?
* Also a major expansion/rewrite of date and time value handling. Added
  a bunch of method covering all the FIX date/time types properly. The
  existing append_time method is deprecated, in favour of more
  specifically named methods for UTC and local timezones, and datetime,
  date-only and time-only values.

v1.0.6 (2017-08-24)
-------------------
* Add support for adding "header" fields: they are inserted, starting at
  the beginning of the message, prior to any existing fields. This allows
  FIX header fields, for instance SendingTime(52), to be added after the
  body fields.

v1.0.5 (2017-07-19)
-------------------
* Fix error in timestamp formatting
* Improved documentation

v1.0.4 (2017-07-07)
-------------------
* Flag release as Production/Stable.
* Added handling of FIX 'data' type fields to the parser. Data fields can
  contain arbitrary data, including the SOH character, and were not
  previously supported.
* Adding testing for CPython 3.6 (Released: 2016-12-23)

v1.0.3 (2017-01-17)
-------------------
* Added ability to iterate over the fields in a message.
* More test coverage.

v1.0.2 (2016-12-10)
-------------------
* Changes to raw mode, now supported only for ``encode()``.
* Improved test coverage.

v1.0.1 (2016-12-08)
-------------------
* Added software license.

v1.0.0 (2016-12-07)
-------------------
* Initial release
