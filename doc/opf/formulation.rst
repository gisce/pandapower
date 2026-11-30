.. _opf:

Optimisation problem
====================

Optimal power flow (OPF) finds a feasible dispatch that minimises the sum of the element costs. An AC solution enforces active and reactive power balance, voltage bounds and branch loading limits. A DC solution uses a linear active-power balance and fixed voltage magnitudes.

Operating limits
----------------

Set the lower and upper limits on each controllable element. Use MW for active power and MVAr for reactive power. Positive generator output supplies the network. Positive load consumes power. Specify the current limit of a line in kA and its allowed loading as a percentage of the rated current.

.. csv-table::
   :file: opf_flexibility.csv
   :delim: ;

.. csv-table::
   :file: opf_constraints.csv
   :delim: ;

Costs and dispatch
------------------

A positive marginal cost penalises generation. A negative marginal cost favours production up to the specified maximum. For controllable demand, a negative cost per MW rewards consumption. Choose finite operating limits so the objective has a physical meaning.

The example supplies a fixed 10 MW demand from a local generator and an external grid. The cheaper generator reaches its 6 MW limit. The slack supplies the remaining 4 MW. Both sources are on the same bus so there are no branch losses.

.. testcode::

   import pandapower as pp

   net = pp.create_empty_network()
   bus = pp.create_bus(net, vn_kv=20.)
   grid = pp.create_ext_grid(net, bus, min_p_mw=0., max_p_mw=20.,
                             min_q_mvar=-10., max_q_mvar=10.)
   gen = pp.create_sgen(net, bus, p_mw=4., min_p_mw=0., max_p_mw=6.,
                        min_q_mvar=0., max_q_mvar=0., controllable=True)
   pp.create_load(net, bus, p_mw=10.)
   pp.create_poly_cost(net, grid, "ext_grid", cp1_eur_per_mw=30.)
   pp.create_poly_cost(net, gen, "sgen", cp1_eur_per_mw=10.)
   pp.runopp(net, numba=False)
   assert net.OPF_converged
   assert abs(net.res_sgen.p_mw.at[gen] - 6.) < 1e-4
   assert abs(net.res_cost - 180.) < 0.01

Define piecewise linear costs as consecutive intervals with a marginal price for each interval. Use a polynomial to add fixed, linear and quadratic terms. The implementation supports a separate cost for reactive power. Mixing quadratic and piecewise linear terms in one network raises an error.

.. autofunction:: pandapower.create_pwl_cost

.. autofunction:: pandapower.create_poly_cost

