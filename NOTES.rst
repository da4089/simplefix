Running the Unit Tests
======================

In my development environment, I have multiple virtualenvs.  I run
the tests in each of these environments before committing changes.

Once committed, the CI runs the tests in all supported interpreters.
It will build pull-request branches also.  CI will email your commit
address the results of its build.

To run tests from a local shell, I use:

.. code-block:: bash

   env PYTHONPATH=. python test/all.py

You should expect to see a DeprecationWarning about `append_time()`, but
otherwise all 90 tests passing (that number might increase).

To run just one test case, pass the class name as an additional parameter:

.. code-block:: bash

   env PYTHONPATH=. python test/all.py ParserTest

To run just a single test, pass the test case class and method name:

.. code-block:: bash

   env PYTHONPATH=. python test/all.py ParserTest.test_raw_data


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
