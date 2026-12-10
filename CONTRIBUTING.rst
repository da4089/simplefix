
============
Contributing
============

Contributions to this project are very welcome!

It's a pretty simple project, so there's not a lot of structure.  While
contributions of code, documentation, examples, etc, are great, just pointing
out issues, weaknesses, missing features, possible enhancements, etc, is
really helpful and very welcome too!

Following the guidelines below helps to communicate that you respect the
time of the developers managing and developing this project.
In return, they should reciprocate that respect in addressing your issue,
assessing changes, and helping you finalize your pull requests.

Issues
======

The best way to ask a question, suggest a change, or whatever really, is
to create an issue on
`GitHub: <https://github.com/da4089/simplefix/issues/new>`_.

If you don't get a response within a day (or maybe two), feel free to
email me at d+simplefix@0x1.org.

Pull Requests
=============

Code or documentation changes should be submitted as a pull request
against the master branch.

Ground Rules
------------

* Ensure all code works across all supported Python versions (see
  Version Support in README.rst; currently 3.10 to 3.15).

* Ensure all code is cross-platform: Linux, Windows and MacOS.  While it
  normally shouldn't matter, at least Ubuntu and Red Hat/CentOS Linuxes
  must be supported (ideally, any Unix-like system should work fine).

* You must have the right to donate your changes to the project.  This
  is normally only an issue if you're employed full-time as a programmer,
  but it's your responsibility to make sure you own your contributions,
  and can donate them to the project under the MIT license.

* The goal of this project is to remain **simple**.  Large or complicated
  feature additions might be better developed as an independent project
  that uses *simplefix*, rather than part of *simplefix* itself.

Development Environment
-----------------------

Development uses `uv <https://docs.astral.sh/uv/>`_: run `uv sync` to
set up a virtual environment with simplefix and the development tools.
See NOTES.rst for details.

Continuous Integration
----------------------

The project uses `GitHub Actions <https://github.com/features/actions>`_
to automatically build and test changes.

Check the CI `dashboard <https://github.com/da4089/simplefix/actions>`_
for current build status.

Coding Style
------------

Python code is formatted with `black <https://black.readthedocs.io>`_
and `isort <https://pycqa.github.io/isort/>`_, and checked with
`flake8 <https://flake8.pycqa.org>`_, using a maximum line length of 120,
and all files are checked for trailing whitespace and a final newline.
The package is type-checked with `mypy <https://mypy.readthedocs.io>`_
in strict mode, so new or changed functions in `simplefix/` need type
annotations.
These checks run automatically on each commit once you've run
`uv run pre-commit install`, and CI runs them too.  See NOTES.rst for
details.

Unit Tests and Coverage
-----------------------

The unit tests use pytest: tests are plain functions named `test_*`
in the `test/` directory, using bare `assert` statements, and
`pytest.raises()` to check for exceptions.  See NOTES.rst for how to
run them.

CI measures code coverage on every push, and prints a coverage report
at the end of the test run.  Submissions should always aim to maintain
or improve test coverage, but there's no need for crazy contortions to get to 100%: just
be reasonable about covering things that can actually happen.


Finally, if anything's unclear or you're uncertain or would like to chat
about something before diving in, please feel free to reach out by email
to d+simplefix@0x1.org.

Thanks!
