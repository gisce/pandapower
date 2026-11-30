GISCE pandapower
================

.. image:: https://github.com/gisce/pandapower/actions/workflows/ci.yml/badge.svg
   :target: https://github.com/gisce/pandapower/actions/workflows/ci.yml
   :alt: CI

.. image:: https://github.com/gisce/pandapower/actions/workflows/docs.yml/badge.svg
   :target: https://github.com/gisce/pandapower/actions/workflows/docs.yml
   :alt: Sphinx

.. image:: https://img.shields.io/badge/coverage-82.69%25-yellowgreen
   :target: MIGRATION_STATUS.md
   :alt: Branch-inclusive coverage

.. image:: https://img.shields.io/github/v/tag/gisce/pandapower?filter=gisce-v*
   :target: https://github.com/gisce/pandapower/tags
   :alt: Git tags

.. image:: https://img.shields.io/badge/license-BSD--3--Clause-blue
   :target: https://github.com/gisce/pandapower/blob/develop/LICENSE
   :alt: BSD

`English <README.rst>`__ · `Català <README.ca.rst>`__ · `Castellano <README.es.rst>`__

GISCE maintains this distribution for balanced electrical network studies on the pandapower 2.0.1 data model. Build networks with pandas tables, solve AC and DC power flows, optimise dispatch, estimate network state and calculate short-circuit currents.

Based on work by the University of Kassel and Fraunhofer IEE. GISCE maintains legacy JSON conversion and qualifies its own dependency matrix.

Installation
------------

Use a separate virtual environment. Both distributions install the same Python module. From this checkout select the constraints matching your interpreter.

Verified CPython versions are 2.7.18, 3.10, 3.11, 3.12, 3.13 and 3.14 on Linux x86-64.

.. code-block:: console

   # CPython 2.7.18
   python -m pip install -c constraints/py27.txt .
   # CPython 3.10
   python -m pip install -c constraints/py310.txt .
   # CPython 3.11
   python -m pip install -c constraints/py311.txt .

For Python 3.12 through 3.14, use the matching constraints/py312.txt, py313.txt or py314.txt. Install the optional acceleration, excel or interactive extras for Numba, spreadsheets or Plotly.

Example
-------

.. code-block:: python

   import pandapower as pp
   import pandapower.networks as nw

   net = nw.simple_four_bus_system()
   pp.runpp(net, numba=False)
   print(net.res_bus.vm_pu.min())

The minimum bus voltage in this four-bus distribution network is 0.902000 pu.

Development
-----------

Use tox with the target interpreters installed. The migration ledger records measured coverage, dependencies, open issues and benchmark conditions. Only load networks from trusted sources. Python 2.7.18 requires isolated legacy dependencies and receives no upstream security fixes.

`MIGRATION_STATUS <MIGRATION_STATUS.md>`__ · `CONTRIBUTING <CONTRIBUTING.rst>`__ · `SECURITY <SECURITY.md>`__

Sphinx · `Català <https://gisce.github.io/pandapower/ca/>`__ · `Castellano <https://gisce.github.io/pandapower/es/>`__ · `English <https://gisce.github.io/pandapower/en/>`__
