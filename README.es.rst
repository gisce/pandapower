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

GISCE mantiene esta distribución para estudiar redes eléctricas equilibradas con el modelo de datos de pandapower 2.0.1. Permite construir redes con tablas de pandas, resolver flujos AC y DC, optimizar el despacho, estimar el estado de la red y calcular corrientes de cortocircuito.

Basado en el trabajo de la Universidad de Kassel y Fraunhofer IEE. GISCE mantiene la conversión de archivos JSON antiguos y valida su propia matriz de dependencias.

Instalación
-----------

Utilice un entorno virtual propio. Ambas distribuciones instalan el mismo módulo de Python. Desde este repositorio, seleccione el archivo de restricciones que corresponde al intérprete.

Las versiones de CPython verificadas en Linux x86-64 son la 2.7.18, la 3.10, la 3.11, la 3.12, la 3.13 y la 3.14.

.. code-block:: console

   # CPython 2.7.18
   python -m pip install -c constraints/py27.txt .
   # CPython 3.10
   python -m pip install -c constraints/py310.txt .
   # CPython 3.11
   python -m pip install -c constraints/py311.txt .

Para Python 3.12, 3.13 o 3.14, seleccione el archivo py312.txt, py313.txt o py314.txt del directorio constraints. Los extras acceleration, excel e interactive instalan el soporte para Numba, hojas de cálculo y Plotly, respectivamente.

Ejemplo
-------

.. code-block:: python

   import pandapower as pp
   import pandapower.networks as nw

   net = nw.simple_four_bus_system()
   pp.runpp(net, numba=False)
   print(net.res_bus.vm_pu.min())

La tensión mínima de los nudos en esta red de distribución de cuatro nudos es de 0,902000 pu.

Desarrollo
----------

Ejecute tox con los intérpretes instalados. El registro de migración recoge la cobertura medida, las dependencias, las incidencias abiertas y las condiciones de las medidas de rendimiento. Cargue únicamente redes de confianza. Python 2.7.18 requiere dependencias antiguas aisladas y ya no recibe correcciones de seguridad del proyecto Python.

`MIGRATION_STATUS <MIGRATION_STATUS.md>`__ · `CONTRIBUTING <CONTRIBUTING.rst>`__ · `SECURITY <SECURITY.md>`__

Sphinx · `Català <https://gisce.github.io/pandapower/ca/>`__ · `Castellano <https://gisce.github.io/pandapower/es/>`__ · `English <https://gisce.github.io/pandapower/en/>`__
