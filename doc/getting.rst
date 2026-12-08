.. _getting:

Installation
============

simplefix has no dependencies other than Python itself.  It is known
to run on Python_ 3.10 through to 3.15.  It will not run on Python 3.9
or earlier versions, including Python 2.7.

You can install it using pip_::

    $ pip install simplefix

Or, if your project is managed with uv_, add it as a dependency::

    $ uv add simplefix

It's usually a good idea to install simplefix into a virtual environment
(uv creates and manages one for each project automatically), to avoid
issues with incompatible versions and system packaging schemes.

Getting the code
----------------

You can also get the code from PyPI_ or GitHub_. You can either clone the
public repository::

    $ git clone https://github.com/da4089/simplefix.git

Download the tarball::

    $ curl -OL https://github.com/da4089/simplefix/tarball/master

Or, download the zipball::

    $ curl -OL https://github.com/da4089/simplefix/zipball/master

Once you have a copy of the source you can install it into your site-packages
easily::

    $ pip install .

or, using uv::

    $ uv pip install .

If you want to work on simplefix itself, see NOTES.rst in the source for
how to set up a development environment with uv.



.. _GitHub: https://github.com/da4089/simplefix
.. _Python: http://www.python.org/
.. _PyPI: https://pypi.org/project/simplefix/
.. _pip: https://pip.pypa.io/
.. _uv: https://docs.astral.sh/uv/
