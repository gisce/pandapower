Voltage Source Elements
=======================

In the equivalent voltage source method, a single source is applied at the fault location. Each upstream source contributes its internal impedance to the network admittance matrix. Loads and ordinary shunts are omitted from this fault model.

.. image:: bus_voltage.png
   :width: 8em
   :align: center

.. image:: bus_equivalent.png
   :width: 10em
   :align: center

External Grid
-------------

Select the fault level and R/X ratio for the calculation case from the external grid table. Use ``s_sc_max_mva`` and ``rx_max`` for the maximum current, or ``s_sc_min_mva`` and ``rx_min`` for the minimum. With line-to-line voltage in kV and fault level in MVA, the following expressions give ohms.

.. math::

   |Z_Q|=c\,U_N^2/S''_{kQ},\quad X_Q=|Z_Q|/\sqrt{1+(R/X)^2},\quad R_Q=(R/X)X_Q

Asynchronous Motor
------------------

Represent an induction motor with a static generator of ``type="motor"``. Supply its rating in MVA, the locked-rotor to rated current ratio ``k`` and the resistance-to-reactance ratio ``rx``. Its admittance adds to the admittances of other machines connected at the same bus. For a 0.5 MVA motor at 0.4 kV with k = 7, the impedance magnitude is approximately 0.0457 ohms.

.. math::

   |Z_M|=\frac{U_N^2}{k S_N},\quad X_M=\frac{|Z_M|}{\sqrt{1+rx^2}},\quad R_M=rx\,X_M

Synchronous Generator
---------------------

Specify the machine rating ``sn_mva``, rated voltage ``vn_kv``, subtransient reactance ``xdss_pu`` and power factor ``cos_phi`` in the generator table. The calculation uses the internal resistance ``rdss_pu`` when supplied. Otherwise it estimates resistance from the reactance, rated voltage and machine rating.

.. math::

   z_{G,\mathrm{sys}}=(r''_d+jx''_d)\,\frac{S_{\mathrm{base}}}{S_{N,G}}\,\frac{U_{N,G}}{U_{N,\mathrm{bus}}}\,\frac{c_{\max}}{1+x''_d\sin\varphi}

This expression gives generator impedance per unit on the system base. The angle is obtained from the rated power factor.
