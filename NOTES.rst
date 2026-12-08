Running the Unit Tests
======================

In my development environment, I have multiple virtualenvs.  I run
the tests in each of these environments before committing changes.

Once committed, the CI runs the tests in all supported interpreters.
It will build pull-request branches also.  CI will email your commit
address the results of its build.

The tests use pytest.  Install it (with the other development tools)
using `pip install -e ".[dev]"`.  Then, from the top-level directory,
run all the tests with:

.. code-block:: bash

   pytest

The pytest settings in `pyproject.toml` put the top-level directory on
the path, so the tests use the source tree rather than any installed
copy of simplefix.

To run just the tests in one file:

.. code-block:: bash

   pytest test/test_parser.py

To run just a single test, give the file and function name:

.. code-block:: bash

   pytest test/test_parser.py::test_raw_data

Or, to run all tests whose names contain a string:

.. code-block:: bash

   pytest -k raw_data


Publishing a Release
====================

The version number is set only in `simplefix/__init__.py` (`__version__`);
`pyproject.toml` and `doc/conf.py` both read it from there.

* Check the `__version__` value in simplefix/__init__.py.
* Update doc/changes.rst using commit log.
* Commit and push everything.
* Activate a venv with the dev extras: `pip install -e ".[dev]"`
* Run: rm -rf dist
* Run: flit build
* Run: flit publish --repository simplefix
* Run: git tag v$VERSION
* Run: git push --tags
* Go to GitHub and make a release
* Go to ReadTheDocs and rebuild to pick up new version
* Bump `__version__` for next time, and commit.
