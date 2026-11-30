State Estimation
================

Estimate voltage magnitudes and phase angles from the network model and SCADA readings. Weighted least squares fits the available measurements, giving more weight to instruments with smaller standard deviations. The estimated state is written to ``res_bus_est``; branch results are also available for lines and transformers.

Observability and uncertainty
=============================

For :math:`n` active buses and :math:`k` fixed reference angles, the estimator has :math:`2n-k` voltage variables. At least that many independent scalar measurements are needed for ordinary weighted least squares. Their placement matters. An unmetered island can be unobservable even when the total count is sufficient.

Provide a finite, positive standard deviation in the physical unit of each meter. For example, a voltage uncertainty of 0.4% of nominal voltage corresponds to ``std_dev=0.004`` pu. A current uncertainty of 4 A corresponds to ``std_dev=0.004`` kA. Use the instrument specification and additional uncertainty in the telemetry chain to select the value.

Meter types and signs
=====================

At a bus, measure voltage magnitude (``v``, pu), active injection (``p``, MW) or reactive injection (``q``, MVAr). Power injected into the network is positive. The public bus result tables use the consumption convention, so a bus injection meter has the opposite sign to ``res_bus.p_mw`` or ``res_bus.q_mvar``.

At a branch terminal, measure P, Q or RMS line current (``i``, kA). Power entering the element at the measured terminal is positive. Specify ``from`` or ``to`` for a line, ``hv`` or ``lv`` for a transformer, and ``hv``, ``mv`` or ``lv`` for a three-winding transformer. The terminal bus index is also accepted. Each winding uses its own rated bus voltage.

.. autofunction:: pandapower.create.create_measurement

Run an estimate
===============

This example produces exact readings from a known operating point. It then recovers the voltage and line loading from the meter table on a 25 MVA system base. Real SCADA readings will have nonzero residuals.

.. testcode::

   import pandapower as pp
   from pandapower.estimation import estimate

   net = pp.create_empty_network(sn_mva=25.)
   source = pp.create_bus(net, 20.)
   load_bus = pp.create_bus(net, 20.)
   pp.create_ext_grid(net, source)
   line = pp.create_line_from_parameters(net, source, load_bus, 1., 0.2, 0.3, 0., 1.)
   pp.create_load(net, load_bus, p_mw=1., q_mvar=0.4)
   pp.runpp(net, numba=False)
   for bus in (source, load_bus):
       pp.create_measurement(net, "v", "bus", net.res_bus.vm_pu.at[bus], 0.001, bus)
   pp.create_measurement(net, "p", "bus", -1., 0.01, load_bus)
   pp.create_measurement(net, "q", "bus", -0.4, 0.01, load_bus)
   pp.create_measurement(net, "i", "line", net.res_line.i_from_ka.at[line], 0.0005, line, "from")
   assert estimate(net, tolerance=1e-8)
   assert abs(net.res_bus_est.vm_pu.at[load_bus] - net.res_bus.vm_pu.at[load_bus]) < 1e-7
   assert abs(net.res_line_est.i_from_ka.at[line] - net.res_line.i_from_ka.at[line]) < 1e-7

An ideal closed bus switch fixes the same voltage on both sides. For active and reactive power separately, the estimator combines independent readings of the same bus by inverse variance. When every member has an injection meter, their total constrains the voltage estimate and the balance correction is allocated in proportion to the meter variances. A single unmetered member receives the remaining injection. With multiple unmetered members, their individual results are NaN. A combined residual cannot identify a faulty individual meter for automatic removal.

.. autofunction:: pandapower.estimation.estimate

Checking bad data
=================

The chi-squared test evaluates the weighted residual of the complete measurement set. A large residual can indicate a bad reading or a topology error. The largest normalized residual test attempts to identify and remove individual suspect measurements. It is more difficult to isolate several interacting errors. Save the original meter table before testing removal.

.. autofunction:: pandapower.estimation.chi2_analysis

.. autofunction:: pandapower.estimation.remove_bad_data

Further reading
===============

* Ali Abur and Antonio Gómez Expósito, *Power System State Estimation: Theory and Implementation*, CRC Press, 2004.
* A. Monticelli, *State Estimation in Electric Power Systems: A Generalized Approach*, Springer, 1999.
* Allen J. Wood and Bruce Wollenberg, *Power Generation, Operation, and Control*, Wiley, 1996.
