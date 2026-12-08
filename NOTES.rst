Running the Unit Tests
======================

Development uses `uv <https://docs.astral.sh/uv/>`_ to manage Python
versions, the virtual environment, and the development tools.  Install
uv (see its documentation), and then, from the top-level directory, run:

.. code-block:: bash

   uv sync

This creates a virtual environment in `.venv`, and installs simplefix
(in editable mode) and the development tools (pytest, coverage, and
sphinx), using the exact versions recorded in `uv.lock`.  There's no
need to activate the environment: prefix commands with `uv run`.

Once committed, the CI runs the tests in all supported interpreters.
It will build pull-request branches also.  CI will email your commit
address the results of its build.

Run all the tests with:

.. code-block:: bash

   uv run pytest

The pytest settings in `pyproject.toml` put the top-level directory on
the path, so the tests use the source tree rather than any installed
copy of simplefix.

To run just the tests in one file:

.. code-block:: bash

   uv run pytest test/test_parser.py

To run just a single test, give the file and function name:

.. code-block:: bash

   uv run pytest test/test_parser.py::test_raw_data

Or, to run all tests whose names contain a string:

.. code-block:: bash

   uv run pytest -k raw_data

To run the tests with a specific Python version (uv will download it,
if needed), use an isolated environment, which leaves `.venv` alone:

.. code-block:: bash

   uv run --isolated -p 3.10 pytest

And to run them with every supported version before committing:

.. code-block:: bash

   for v in 3.10 3.11 3.12 3.13 3.14 3.15; do
       uv run --isolated -p $v pytest -q || break
   done

If you add or change a development tool in `pyproject.toml`, run
`uv lock` and commit the updated `uv.lock`: CI will fail if it is out
of date.


Building the Documentation
==========================

.. code-block:: bash

   uv run make -C doc html

The output is in `doc/_build/html`.


Publishing a Release
====================

The version number is set only in `simplefix/__init__.py` (`__version__`);
`pyproject.toml` and `doc/conf.py` both read it from there.

* Check the `__version__` value in simplefix/__init__.py.
* Update doc/changes.rst using commit log.
* Commit and push everything.
* Run: rm -rf dist
* Run: uv build
* Set `UV_PUBLISH_TOKEN` to a PyPI API token for the project.
* Run: uv publish
* Run: git tag v$VERSION
* Run: git push --tags
* Go to GitHub and make a release
* Go to ReadTheDocs and rebuild to pick up new version
* Bump `__version__` for next time, and commit.
