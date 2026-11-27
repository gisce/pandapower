Topological Searches
====================

Use NetworkX to study electrical connectivity. Each in-service bus becomes a graph node. Lines, transformers and closed bus switches connect the nodes. Parallel circuits can have the same end nodes and different edge keys.

A switching study can identify which customers lose supply if a feeder opens. In this radial example the remote bus has a path to the source until the line switch opens.

.. testcode::

   import pandapower as pp
   import pandapower.topology as top

   grid = pp.create_empty_network()
   source, end = pp.create_buses(grid, 2, vn_kv=20.)
   pp.create_ext_grid(grid, source)
   line = pp.create_line_from_parameters(grid, source, end, 2., 0.3, 0.4, 0., 0.25)
   switch = pp.create_switch(grid, source, line, et="l")
   assert top.calc_distance_to_bus(grid, source).at[end] == 2.
   assert not top.unsupplied_buses(grid)
   grid.switch.at[switch, "closed"] = False
   assert top.unsupplied_buses(grid) == {end}

.. toctree::
    :maxdepth: 1

    topology/create_graph
    topology/searches
    topology/examples
