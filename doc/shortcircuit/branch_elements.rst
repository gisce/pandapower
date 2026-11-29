Branch Elements
=================

Branches are represented by a single short circuit impedance:

.. image:: branch2.png
	:width: 15em
	:align: center
    
Shunt admittances are neglected for all branch elements. 

Line
-----------------------

.. math::
   :nowrap:

   \begin{align*}
    \underline{R}_k &= r\_ohm\_per\_km \cdot \frac{length\_km}{parallel} \cdot K_L\\
    \underline{X}_k &= x\_ohm\_per\_km \cdot \frac{length\_km}{parallel} 
   \end{align*}
   
where the correction factor for the short-circuit resistance  :math:`K_L` is defined as:

.. math::

  K_{L,\max}=1,\qquad K_{L,\min}=1+0.004\,(T_{end}-20)

The end temperature in degree after a fault has to be defined with the parameter endtemp\_degree in the line table.

Two-Winding Transformer
-------------------------

The short-circuit impedance is calculated as:

.. math::
   :nowrap:

   \begin{align*}
   z_k &= \frac{vk\_percent}{100} \cdot \frac{S_{base}}{sn\_mva} \cdot K_T \\
   r_k &= \frac{vkr\_percent}{100} \cdot \frac{S_{base}}{sn\_mva} \cdot K_T \\
   x_k &= \sqrt{z_k^2 - r_k^2} \\
   \end{align*}    

where the correction factor :math:`K_T` is defined in the standard as:

.. math::

    K_{T} = 0.95 \frac{c_{max}}{1 + 0.6 x_T}

where :math:`c_{max}` is the :ref:`voltage correction factor <c>` on the low voltage side of the transformer and :math:`x_T` is the per-unit transformer reactance on its own rating.

The ratio of the transformer is considered to be the nominal ratio, the tap changer positions are not considered according to the standard. 

Three-Winding Transformer
--------------------------
Three Winding Transformers are modelled by three two-winding transformers:

.. image:: branch3.png
	:width: 15em
	:alt: Three equivalent windings connected to a common star point
	:align: center

The conversion from one two to three two winding transformer parameter is described :ref:`here<trafo3w_model>`.
    
For the short-circuit calculation, the loss parameters are neglected and the transformer correction factor is
applied for the equivalent two-winding transformers as follows:

.. math::
   :nowrap:

   \begin{align*}
    v'_{k, t1} &= \frac{1}{2} (v'_{k, h} \cdot K_{T, h} + v'_{k, l} \cdot K_{T, l} - v'_{k, m} \cdot K_{T, m}) \\
    v'_{k, t2} &= \frac{1}{2} (v'_{k, m} \cdot K_{T, m} + v'_{k, h} \cdot K_{T, h} - v'_{k, l} \cdot K_{T, l}) \\
    v'_{k, t3} &= \frac{1}{2} (v'_{k, m} \cdot K_{T, m} + v'_{k, l} \cdot K_{T, l} - v'_{k, h} \cdot K_{T, h})
    \end{align*}
    
Note that the correction factor has to be applied to the transformers before the wye-delta and not on the resulting 
two-winding transformers. 


Impedance
--------------------------
The impedance element is a generic element that is not desribed in the standard. It is considered in the short-circuit calculation just as in the power flow as described :ref:`here <impedance_model>`.



