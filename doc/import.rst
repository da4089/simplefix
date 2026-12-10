Importing
=========

You can import the *simplefix* module maintaining its internal structure,
or you can import some or all bindings directly.

.. index:: simplefix, FixMessage
.. code-block:: python
    :linenos:

    import simplefix

    message = simplefix.FixMessage()


Or

.. code-block:: python
    :linenos:

    from simplefix import *

    message = FixMessage()


.. index:: import, namespace

Note that the "import \*" form is supported.  It provides
``FixMessage``, ``FixParser``, ``pretty_print()``, the ``errors`` module
(containing the exceptions), and all the constants.  It also currently
exposes the names of the package's own modules (``constants``,
``data``, ``message`` and ``parser``), which aren't intended for direct
use.

All the example code in this document will use the first form, which is
recommended.
