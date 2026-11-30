Contributing to GISCE pandapower
================================

Start a topic branch from GISCE's develop branch. Include a network that
reproduces a numerical defect, its original element indices, the MVA base,
the solver options, the reference result and the units. Include an assertion
against an independently derived value when possible. Preserve the public
functions and the network file formats used by GISCE installations.

Local verification
------------------

Use CPython 2.7.18 and CPython 3.10 through 3.14 with the corresponding constraints.
Install tox 4 on a development interpreter with the Python 3 executables on PATH.
The legacy job runs Python 2.7.18 in Docker and writes its reports inside .tox.
Run the full matrix or select an environment and pass pytest a specific test.

.. code-block:: console

   tox
   tox -e py311 -- -k circulating_current
   python -m pip install -c constraints/py311.txt '.[docs,plot]'
   sh tools/build_docs.sh

The library, its tests and examples use syntax accepted by Python 2.7.
Use six for runtime differences when the standard library has no common API.
For changes to a solver, check converged values, limits and failure behaviour.
Check that a saved network loads and solves on both interpreter generations.
For performance comparisons, run tools/benchmark.py with a single BLAS thread,
the same reference networks and the same acceleration setting.

Sphinx uses English sources with Catalan and Spanish gettext catalogs.
Build the gettext templates after editing source text, update the corresponding
PO files in doc/locale, then run the three HTML and doctest builds. Inspect
units, parameter names and the links between language versions. Use a Sphinx
testcode block for a runnable example with assertions.

Qualification and release
-------------------------

Open a pull request against GISCE's develop branch with the test counts for
each interpreter, branch and statement coverage, installation results and
numerical evidence. MIGRATION_STATUS.md lists reproducible measurements,
compatibility limits and open qualification work.

With the Python 3.11 packaging tools installed, the following commands use the
commit timestamp for both archives and install each artifact and the Git
revision in separate virtual environments.

.. code-block:: console

   python -m pip install -c constraints/py311.txt setuptools wheel twine
   python tools/build_distributions.py
   python -m twine check --strict dist/*
   sh tools/check_installations.sh
   python tools/prepare_release.py --artifacts dist
   (cd dist && sha256sum -c SHA256SUMS)

Use the manual Release workflow for a dry run. For a publication, maintainers
update CHANGELOG.rst and pandapower/_version.py, qualify the commit on develop
and create a new gisce-vMAJOR.MINOR.PATCH tag. The release requires the full
test matrix, 90% combined statement and branch coverage on each interpreter,
the documentation build and quality checks. Release assets and SHA256SUMS
go to GitHub Releases. GISCE has not configured a package registry in this
repository.
