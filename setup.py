# -*- coding: utf-8 -*-
# Copyright (c) 2016-2019 by University of Kassel and Fraunhofer IEE.
from io import open
from runpy import run_path

from setuptools import find_packages, setup


def requires(marker, *packages):
    return [package + "; " + marker for package in packages]


py2 = "python_version == '2.7'"
py3 = "python_version >= '3'"
py310_311 = "python_version >= '3.10' and python_version < '3.12'"
py312 = "python_version == '3.12'"
py313 = "python_version == '3.13'"
py314 = "python_version == '3.14'"

runtime = (
    requires("python_version < '3.12'", "six>=1.14,<2") +
    requires("python_version >= '3.12'", "six>=1.16,<2") +
    requires(py2, "numpy==1.16.6", "scipy==1.2.3", "pandas==0.24.2",
             "networkx==2.2", "packaging==20.9", "singledispatch==3.7.0") +
    requires(py3, "networkx==2.8.8") +
    requires(py310_311, "numpy==1.26.4", "scipy==1.11.4", "pandas==1.5.3", "packaging>=24.2,<25") +
    requires("python_version >= '3.12'", "packaging==26.4") +
    requires(py312, "numpy==1.26.4", "scipy==1.11.4", "pandas==2.2.3") +
    requires(py313, "numpy==2.2.6", "scipy==1.15.3", "pandas==2.2.3") +
    requires(py314, "numpy==2.4.6", "scipy==1.17.1", "pandas==2.3.3")
)
excel = (requires(py2, "xlrd==1.2.0", "XlsxWriter==2.0.0") +
         requires(py3, "openpyxl>=3.1,<3.2", "XlsxWriter>=3.2,<4"))
plot = (requires(py2, "matplotlib==2.2.5") + requires(py310_311, "matplotlib==3.7.5") +
        requires(py312, "matplotlib==3.8.4") + requires("python_version >= '3.13'", "matplotlib==3.11.2"))
interactive = plot + ["plotly==4.14.3"]
tests = (requires(py2, "pytest==4.6.11", "coverage==5.5", "pytest-cov==2.12.1") +
         requires(py3, "pytest>=9.0.3,<10", "coverage>=7.6,<8", "pytest-cov==5.0.0"))
acceleration = (requires(py2, "numba==0.47.0", "llvmlite==0.31.0", "enum34==1.1.10") +
                requires("python_version >= '3.10' and python_version < '3.13'",
                         "numba==0.59.1", "llvmlite==0.42.0") +
                requires(py313, "numba==0.61.2", "llvmlite==0.44.0") +
                requires(py314, "numba==0.68.1", "llvmlite==0.50.0"))

with open("README.rst", encoding="utf-8") as readme:
    description = readme.read()

setup(
    name="gisce-pandapower",
    version=run_path("pandapower/_version.py")["__version__"],
    author="Leon Thurner, Alexander Scheidler",
    maintainer="GISCE",
    url="https://github.com/gisce/pandapower",
    description="GISCE distribution of the pandapower electric network analysis library",
    long_description=description,
    long_description_content_type="text/x-rst",
    license="BSD-3-Clause",
    packages=find_packages(),
    include_package_data=True,
    python_requires=">=2.7.18,!=3.0.*,!=3.1.*,!=3.2.*,!=3.3.*,!=3.4.*,!=3.5.*,!=3.6.*,!=3.7.*,!=3.8.*,!=3.9.*,<3.15",
    install_requires=runtime,
    extras_require={"acceleration": acceleration,
                    "excel": excel, "plot": plot, "interactive": interactive,
                    "test": tests + excel + interactive + ["PYPOWER==5.1.15"],
                    "docs": ["sphinx==7.4.7; python_version >= '3.11'",
                             "numpydoc; python_version >= '3.11'",
                             "sphinx-rtd-theme; python_version >= '3.11'"]},
    classifiers=["Programming Language :: Python :: 2.7",
                 "Programming Language :: Python :: 3.10",
                 "Programming Language :: Python :: 3.11",
                 "Programming Language :: Python :: 3.12",
                 "Programming Language :: Python :: 3.13",
                 "Programming Language :: Python :: 3.14",
                 "License :: OSI Approved :: BSD License", "Topic :: Scientific/Engineering"],
)
