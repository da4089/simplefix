Running the Unit Tests
======================

Development uses `uv <https://docs.astral.sh/uv/>`_ to manage Python
versions, the virtual environment, and the development tools.  Install
uv (see its documentation), and then, from the top-level directory, run:

.. code-block:: bash

   uv sync
   uv run pre-commit install
   git config blame.ignoreRevsFile .git-blame-ignore-revs

The first command creates a virtual environment in `.venv`, and installs
simplefix (in editable mode) and the development tools (pytest, coverage,
sphinx, and pre-commit), using the exact versions recorded in `uv.lock`.
There's no need to activate the environment: prefix commands with
`uv run`.

The second sets up the formatting and lint checks to run on every
commit (see below).  The third makes `git blame` skip commits that only
reformatted code (GitHub does this automatically).

CI (GitHub Actions) runs for every push to master and every pull
request; other branches can be run manually from the Actions tab.  It
builds and checks the sdist and wheel, then tests the wheel on every
supported Python on Linux, and on the oldest and newest on Windows and
macOS.  It also builds the documentation and runs the lint checks.  The
tests fail if branch coverage drops below the minimum set in
`pyproject.toml`.  CI will email your commit address the results of its
build.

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


Formatting and Lint Checks
==========================

Code is formatted with black and isort, and checked with flake8.  The
package (but not the tests) is type-checked with mypy, in strict mode:
every function in `simplefix/` must have type annotations.  Their
settings are in `pyproject.toml`, and pre-commit (configured in
`.pre-commit-config.yaml`) runs them, using the tool versions pinned
there.  pre-commit also runs some file hygiene checks: trailing
whitespace, a single newline at the end of each file, valid YAML and
TOML, unresolved conflict markers (while merging or rebasing), and newly
added large files.

Once `uv run pre-commit install` has been run, the checks run
automatically on the files in each commit.  Checks that can fix their
files (black, isort, and the whitespace and end-of-file checks) do so in
place: review the changes, `git add` them, and commit again.

To run all the checks over every file (as CI does):

.. code-block:: bash

   uv run pre-commit run --all-files

Or just one of them, using its hook id from `.pre-commit-config.yaml`
(for example `black`, `isort`, `flake8`, `mypy`, or
`trailing-whitespace`):

.. code-block:: bash

   uv run pre-commit run flake8 --all-files

Run flake8 through pre-commit, rather than directly: it needs the
Flake8-pyproject plugin to read its settings from `pyproject.toml`, and
without it, flake8 silently uses its defaults.

Dependabot proposes upgrades to the hook versions (see below).  If an
upgrade (for example, a new black release) means code needs
reformatting, CI's lint job will fail on that pull request: run
`uv run pre-commit run --all-files` on its branch, commit the
reformatting separately, and add its hash to `.git-blame-ignore-revs`.


Benchmarks
==========

`tools/benchmark.py` times the parser, `encode()`, and message
comparison.  Run it with:

.. code-block:: bash

   uv run python tools/benchmark.py

It times whichever simplefix is installed in `.venv` (normally the
checkout itself), so to compare two versions, run it in a checkout of
each.  The bulk parsing cases use buffers of 1000, 2000 and 4000
messages: the time per message should stay about the same as the
buffer grows.  It isn't run in CI, where timings are too noisy to
check.


Dependency Updates
==================

Dependabot (configured in `.github/dependabot.yml`) checks weekly for
new versions of the GitHub Actions used by CI, the development tools in
`uv.lock`, and the pre-commit hooks, and opens at most one pull request
for each.  It waits a week after a release before proposing it.  CI
runs on these pull requests as on any other: merge them once it passes.

The actions are pinned to full commit SHAs (with the version in a
comment), and Dependabot updates both.  When adding a new action, pin
it the same way.

Dependabot can only work out uv updates for the oldest supported Python
(see `requires-python`), so a tool that has dropped that Python version
may not be updated.  Security alerts that can't be fixed for the same
reason can be checked with `uv tree --invert --package <name>`.


Building the Documentation
==========================

.. code-block:: bash

   uv run make -C doc html

The output is in `doc/_build/html`.  CI builds the documentation with
Sphinx warnings treated as errors; to do the same locally:

.. code-block:: bash

   uv run make -C doc html SPHINXOPTS="-W --keep-going"

The published documentation at https://simplefix.readthedocs.io is built
by Read the Docs, configured in `.readthedocs.yaml`: it installs the
development tools with uv from `uv.lock`, and also treats Sphinx
warnings as errors.


Supporting Python Versions
==========================

The policy is in the Version Support section of README.rst: new Python
versions are tested from their beta releases, and old versions are
supported until one year after their end-of-life.  To find every place
that names a Python version, run:

.. code-block:: bash

   git grep -nE "py3[0-9]{2}|3\.1[0-9]" -- ':!uv.lock' ':!doc/changes.rst'

Testing a new version during its beta period:

* Check that the tests pass: `uv run --isolated -p 3.X pytest`.
* In `.github/workflows/build.yml`, add an Ubuntu job for it, allowed to
  fail, e.g. a matrix `include` entry with `experimental: true`, and
  `continue-on-error: ${{ matrix.experimental == true }}` on the job.

When the new version is released:

* `pyproject.toml`: add its `Programming Language :: Python :: 3.X`
  classifier.
* `.github/workflows/build.yml`: move it into the main
  `python-version` list (removing the experimental job), and change the
  newest-version Windows and macOS jobs to use it.
* Check that the development tools install on it:
  `uv sync --locked -p 3.X`.
* Update the supported range in `doc/getting.rst` and CONTRIBUTING.rst,
  and the version loop in this file.
* Optionally, move the tool-running jobs (the `build`, `docs` and `lint`
  jobs in the workflow, and `.readthedocs.yaml`) to a newer Python, once
  Read the Docs and the tools support it.
* Add an entry to doc/changes.rst.

Dropping the oldest version (one year after its end-of-life):

* `pyproject.toml`: raise `requires-python`, remove its classifier, and
  raise black's `target-version`.  Remove any `python_version` markers in
  the `dev` group that no longer matter.
* Run `uv lock`, and commit `uv.lock`.
* `.github/workflows/build.yml`: remove it from the `python-version`
  list, and change the oldest-version Windows and macOS jobs to the new
  oldest.
* Update the Version Support section of README.rst (the new earliest
  version and its dates), the supported range in `doc/getting.rst` and
  CONTRIBUTING.rst, and the examples in this file.
* Add an entry to doc/changes.rst.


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
* Check that Read the Docs has built the new version (rebuild it if not)
* Bump `__version__` for next time, and commit.
