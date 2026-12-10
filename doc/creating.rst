
Creating Messages
-----------------

To create a FIX message, first create an instance of the FixMessage class.

.. index:: FixMessage
.. code-block:: python
    :linenos:

    message = simplefix.FixMessage()

.. index:: header

You can then add fields to the message as required.  You should add the
standard header tags 8, 34, 35, 49, 52, and 56 to all messages, unless
you're deliberately creating a malformed message for testing or similar.

Simple Fields
.............

.. index:: append_pair

For most tags, using ``append_pair()`` is the easiest way to add a field
to the message.

.. code-block:: python
    :linenos:

    message.append_pair(1, "MC435967")
    message.append_pair(54, 1)
    message.append_pair(44, 37.0582)

Note that any type of value can be used: it will be explicitly converted
to a string before encoding the message.

.. index:: BeginString, BodyLength, MsgType, Checksum

With a few exceptions, the message retains the order in which fields are
added.  The exceptions are that fields BeginString (8), BodyLength (9),
MsgType (35), and Checksum (10) are encoded in their required locations,
regardless of what order they were added to the Message.

Header Fields
.............

The ``FixMessage`` class does not distinguish header fields from body
fields, with one exception.

.. index:: append_pair, header

To enable fields to be added to the FIX header after body fields have
already been added, there's an optional keyword parameter to the
``append_pair()`` method (and other append field methods).  If this
``header`` parameter is set to ``True``, the field is inserted after
any previously added header fields, starting at the beginning of the
message.

.. index:: MsgSeqNum, SendingTime

This is normally used for setting things like MsgSeqNum (34) and
SendingTime (52) immediately prior to encoding and sending the message.

.. code-block:: python
    :linenos:

    message.append_pair(8, "FIX.4.4")
    message.append_pair(35, 0)
    message.append_pair(49, "SENDER")
    message.append_pair(56, "TARGET")
    message.append_pair(112, "TR0003692")
    message.append_pair(34, 4684, header=True)
    message.append_time(52, header=True)

In the example above, field 34 would be inserted at the beginning of
the message.  After encoding, the order of fields would be: 8, 9, 35,
34, 52, 49, 56, 112, 10.

It's not necessary, but field 49 and 56 could also be written with
``header`` set ``True``, in which case, they'd precede 34 and 52 when
encoded.

.. index:: append_utc_timestamp

See ``append_utc_timestamp()`` below for details of that method.

Pre-composed Pairs
..................

.. index:: append_string, append_strings

In some cases, your FIX application might have the message content
as pre-composed "tag=value" strings.  In this case, as an optimisation,
the ``append_string()`` or ``append_strings()`` methods can be used.

.. code-block:: python
    :linenos:

    BEGIN_STRING = "8=FIX.4.2"
    STR_SEQ = ["49=SENDER", "56=TARGET"]

    message.append_string(BEGIN_STRING, header=True)
    message.append_strings(STR_SEQ, header=True)

As with ``append_pair()``, note that these methods have an optional
keyword parameter to ensure that their fields are inserted before
body fields.

Timestamps
..........

.. index:: UTCTimestamp, UTCTimeOnly, TZTimestamp, TZTimeOnly

The FIX protocol defines four time types: UTCTimestamp, UTCTimeOnly,
TZTimestamp, and TZTimeOnly.  Field values of these types can be added
using dedicated functions, avoiding the need to translate and format
time values in the application code.

.. index:: append_utc_timestamp, append_tz_timestamp
.. index:: append_utc_time_only, append_tz_time_only
.. code-block:: python
    :linenos:

    message.append_utc_timestamp(52, precision=6, header=True)
    message.append_tz_timestamp(1132, my_datetime)
    message.append_utc_time_only(1495, start_time)
    message.append_tz_time_only(1079, maturity_time)

.. index:: time, datetime

The first parameter to these functions is the field's tag number.  The
second parameter is optional: if None or not supplied, it defaults to the
current time, otherwise it must be a Unix epoch time (like from
``time.time()``), or a ``datetime`` instance.

.. index:: precision, second, milliseconds, microseconds, header

There are two keyword parameters: ``precision`` which can be 0 for just
seconds, 3 for milliseconds, or 6 for microseconds; and ``header`` to
insert this field in the header rather than the body.

In addition, there are a set of methods for creating correctly formatted
time only values from their components:

.. index:: append_utc_time_only_parts, append_tz_time_only_parts
.. code-block:: python
    :linenos:

    message.append_utc_time_only_parts(1495, 7, 0, 0, 0, 0)
    message.append_tz_time_only_parts(1079, 20, 0, 0, offset=-300)

As usual, the first parameter to these functions is the field's tag number.
The next three parameters are the hour, minute, and seconds of the time value,
followed by optional milliseconds and microseconds values.

.. index:: timezone

The timezone for the TZTimeOnly field is set using an offset value, the
number of minutes east of UTC.  Thus CET will be offset 60 minutes, and
New York offset -240 minutes (four hours west).

Finally, remember that time fields can always be set using a string value
if the application already has the value in the correct format or prefers
to manage the formatting itself.

Repeating Groups
................

.. index:: repeating group

There is no specific support for creating repeating groups in FixMessages.
The count field must be appended first, followed by the group's member's
fields.

Consequently, it's not an error to append two fields with the same tag,
but note that the count fields are not added automatically.

Data Fields
...........

.. index:: data, raw data

There are numerous defined fields in the FIX protocol that use the *data*
type.  These fields consist of two parts: a length, which must come first,
immediately followed by the value field, whose value may include the ASCII
SOH character, the ASCII NUL character, and in fact any 8-bit byte value.

.. index:: append_data

To append a data field to a message, the ``append_data()`` method can be
used.  It will correctly add both the length field and the value field.
The length is the number of bytes sent: a string is encoded as UTF-8
first.  If the data is ``None``, neither field is added.  Both tags are
required.

Some counterparties use a data tag on its own, without a length field:
for example, RawData (96) to send a password in a Logon message.  In that
case, it's an ordinary field: add it with ``append_pair()``.  When parsing
such messages, use ``FixParser.remove_raw()`` if the counterparty also uses
the length tag (95) for something else.

.. code-block:: python
    :linenos:

    message.append_data(95, 96, "RAW DATA \x00\x01 VALUE")

which will result in the FIX message content (where | represents the SOH):

.. epigraph::

    95=17|96=RAW DATA \\x00\\x01 VALUE|

Checking Fields
...............

.. index:: validate, set_validate, TagNotNumberError, IllegalTagNumberError, IllegalValueError

A ``FixMessage`` can check each field as it is added, so that a mistake
(or untrusted input) can't produce a malformed message.  The checks are
off by default; create the message with ``validate=True`` to turn them
on.  They are expected to be on by default in the next major release.

.. code-block:: python
    :linenos:

    message = simplefix.FixMessage(validate=True)

With the checks on:

* The tag must be a positive integer, or a string of ASCII digits
  without leading zeros.  A tag that isn't a whole number (like
  ``"abc"``, ``" 35"``, or ``35.5``) raises ``TagNotNumberError``.  A
  number that isn't a legal tag number (like ``0``, ``-5``, ``True``,
  or ``"035"``) raises ``IllegalTagNumberError``, a subclass of
  ``TagNotNumberError``.

* The value must not contain the SOH field separator, which would
  otherwise let a value add extra fields to the message.  For
  example, ``message.append_pair(58, "hi\x0149=EVIL")`` raises
  ``IllegalValueError``.  Only the data value passed to
  ``append_data()`` may contain SOH, because ``append_data()`` also adds
  the length field that lets the receiver parse it.  This applies to
  data tags too: ``append_pair(96, ...)`` sends RawData (96) as an
  ordinary field, as is sometimes used for a password.

* The value must not be empty (like ``""`` or ``b""``), which the FIX
  standard prohibits: this raises ``IllegalValueError``.  To leave a
  field out, pass ``None`` as its value: as with the checks off, the
  field is then silently omitted.

``append_data()`` checks both its fields before adding either, so if
one is rejected, the message is unchanged.

All of these exceptions are subclasses of ``ValueError``.

With the checks off (``validate=False``, the default), fields are stored
as given; this can be useful for creating malformed messages for
testing.  The checks can also be turned on or off after the message is
created, with ``set_validate()``; fields already added aren't checked
again.

When a message is encoded, ``encode()`` writes each tag in its normal
form: a tag stored as ``"035"`` with checks turned off is written as
``35``.  ``encode(raw=True)`` writes the fields exactly as stored.
