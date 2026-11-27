.. _file_io:

========================
Save and Load Networks
========================

JSON is suitable for exchanging element tables and public results. This example preserves the original bus index, network name and MVA base. Recalculate the restored network before relying on previously saved results.

.. testcode::

   import pandapower as pp

   grid = pp.create_empty_network(name="Feeder 7", sn_mva=25.)
   bus = pp.create_bus(grid, 20., index=17)
   pp.create_ext_grid(grid, bus, vm_pu=1.02)
   pp.create_load(grid, bus, p_mw=0.2)
   restored = pp.from_json_string(pp.to_json_string(grid))
   assert restored.name == grid.name and restored.sn_mva == 25.
   pp.runpp(restored, numba=False)
   assert abs(restored.res_bus.vm_pu.at[17] - 1.02) < 1e-12
   assert abs(restored.res_ext_grid.p_mw.at[0] - 0.2) < 1e-12

.. tabularcolumns:: |l|l|l|l|
.. csv-table:: 
   :file: fileIO.csv
   :delim: ;
   :widths: 20, 20, 20, 20



pickle
-----------

.. autofunction:: pandapower.to_pickle

.. autofunction:: pandapower.from_pickle


Excel
-----------

.. autofunction:: pandapower.to_excel

.. autofunction:: pandapower.from_excel


Json
-----------

.. autofunction:: pandapower.to_json

.. autofunction:: pandapower.from_json

SQL
-----------

.. autofunction:: pandapower.to_sqlite

.. autofunction:: pandapower.from_sqlite