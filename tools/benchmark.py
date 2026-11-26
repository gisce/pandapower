"""Run each case in a fresh process with OPENBLAS_NUM_THREADS=1."""
from __future__ import print_function

import argparse
import json
import platform
import resource
import time

parser = argparse.ArgumentParser()
parser.add_argument("case", choices=["simple_four_bus_system", "case14", "case118", "case9241pegase"])
parser.add_argument("--numba", action="store_true")
args = parser.parse_args()

start = time.time()
import pandapower as pp
import pandapower.networks as networks
import numpy
import pandas
import scipy
import networkx

record = dict(case=args.case, python=platform.python_version(), platform=platform.platform(),
              import_s=time.time() - start, numba_requested=args.numba,
              numpy=numpy.__version__, pandas=pandas.__version__,
              scipy=scipy.__version__, networkx=networkx.__version__)
start = time.time()
net = getattr(networks, args.case)()
record["create_s"] = time.time() - start
start = time.time()
pp.runpp(net, numba=args.numba)
record.update(ac_s=time.time() - start, min_vm_pu=float(net.res_bus.vm_pu.min()),
              p_slack_mw=float(net.res_ext_grid.p_mw.sum()), numba_used=bool(net._options["numba"]))
start = time.time()
encoded = pp.to_json_string(net)
record["encode_s"] = time.time() - start
start = time.time()
restored = pp.from_json_string(encoded)
record["decode_s"] = time.time() - start
numpy.testing.assert_allclose(restored.res_bus.vm_pu, net.res_bus.vm_pu, rtol=0, atol=1e-12)
start = time.time()
pp.rundcpp(net)
record.update(dc_s=time.time() - start, min_angle_degree=float(net.res_bus.va_degree.min()),
              peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
print(json.dumps(record, sort_keys=True))
