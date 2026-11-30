Current Source Elements
=======================

Model converter-fed generators, such as photovoltaic inverters, as static generators with ``current_source=True``. Set the nameplate apparent power ``sn_mva`` and the ratio ``k`` of short-circuit current to rated current. An asynchronous motor uses its impedance model.

.. image:: bus_current.png
   :width: 8em
   :align: center

.. math::

   \underline I_k=-j\,\frac{k\,S_N}{\sqrt{3}\,U_N}

With rated power in MVA and nominal line-to-line bus voltage in kV, the source current is in kA. Its contribution at a different fault bus depends on the transfer impedance between the two buses.
