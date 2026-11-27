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

GISCE manté aquesta distribució per estudiar xarxes elèctriques equilibrades amb el model de dades de pandapower 2.0.1. Permet construir xarxes amb taules de pandas, resoldre fluxos AC i DC, optimitzar el despatx, estimar l’estat de la xarxa i calcular corrents de curtcircuit.

Basat en el treball de la Universitat de Kassel i Fraunhofer IEE. GISCE manté la conversió de JSON antics i valida la seva pròpia matriu de dependències.

Instal·lació
------------

Utilitzeu un entorn virtual propi. Totes dues distribucions instal·len el mateix mòdul de Python. Des d’aquest repositori, seleccioneu el fitxer de restriccions que correspon a l’intèrpret.

Les versions de CPython verificades en Linux x86-64 són la 2.7.18, la 3.10, la 3.11, la 3.12, la 3.13 i la 3.14.

.. code-block:: console

   # CPython 2.7.18
   python -m pip install -c constraints/py27.txt .
   # CPython 3.10
   python -m pip install -c constraints/py310.txt .
   # CPython 3.11
   python -m pip install -c constraints/py311.txt .

Per a Python 3.12, 3.13 o 3.14, trieu el fitxer py312.txt, py313.txt o py314.txt del directori constraints. Els extres acceleration, excel i interactive instal·len el suport per a Numba, fulls de càlcul i Plotly, respectivament.

Exemple
-------

.. code-block:: python

   import pandapower as pp
   import pandapower.networks as nw

   net = nw.simple_four_bus_system()
   pp.runpp(net, numba=False)
   print(net.res_bus.vm_pu.min())

La tensió mínima dels nusos en aquesta xarxa de distribució de quatre nusos és de 0,902000 pu.

Desenvolupament
---------------

Executeu tox amb els intèrprets instal·lats. El registre de migració recull la cobertura mesurada, les dependències, les incidències obertes i les condicions de les mesures de rendiment. Carregueu només xarxes de confiança. Python 2.7.18 requereix dependències antigues aïllades i ja no rep correccions de seguretat del projecte Python.

`MIGRATION_STATUS <MIGRATION_STATUS.md>`__ · `CONTRIBUTING <CONTRIBUTING.rst>`__ · `SECURITY <SECURITY.md>`__

Sphinx · `Català <https://gisce.github.io/pandapower/ca/>`__ · `Castellano <https://gisce.github.io/pandapower/es/>`__ · `English <https://gisce.github.io/pandapower/en/>`__
