# -*- coding: utf-8 -*-
# Copyright (c) 2016-2019 by University of Kassel and Fraunhofer IEE.
from io import open
from runpy import run_path

from setuptools import find_packages, setup


def split_versions(legacy, modern):
    return ([dep + "; python_version < '3'" for dep in legacy] +
            [dep + "; python_version >= '3'" for dep in modern])


excel = split_versions(["xlrd==1.2.0", "XlsxWriter==2.0.0"],
                       ["openpyxl>=3.1,<3.2", "XlsxWriter>=3.2,<4"])
plot = split_versions(["matplotlib==2.2.5"], ["matplotlib>=3.7,<3.8"])
interactive = plot + ["plotly==4.14.3"]
tests = split_versions(["pytest==4.6.11", "coverage==5.5", "pytest-cov==2.12.1"],
                       ["pytest>=9.0.3,<10", "coverage>=7.6,<8", "pytest-cov==5.0.0"])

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
    python_requires=">=2.7.18,!=3.0.*,!=3.1.*,!=3.2.*,!=3.3.*,!=3.4.*,!=3.5.*,!=3.6.*,!=3.7.*,!=3.8.*,!=3.9.*,<3.12",
    install_requires=["six>=1.14,<2"] + split_versions(
        ["numpy==1.16.6", "scipy==1.2.3", "pandas==0.24.2", "networkx==2.2",
         "packaging==20.9", "singledispatch==3.7.0"],
        ["numpy>=1.26.4,<1.27", "scipy>=1.11.4,<1.12", "pandas==1.5.3",
         "networkx==2.8.8", "packaging>=24.2,<25"]),
    extras_require={"acceleration": split_versions(["numba==0.47.0", "llvmlite==0.31.0", "enum34==1.1.10"],
                                                  ["numba==0.59.1", "llvmlite==0.42.0"]),
                    "excel": excel, "plot": plot, "interactive": interactive,
                    "test": tests + excel + interactive + ["PYPOWER==5.1.15"],
                    "docs": ["sphinx==7.4.7; python_version >= '3.11'",
                             "numpydoc; python_version >= '3.11'",
                             "sphinx-rtd-theme; python_version >= '3.11'"]},
    classifiers=["Programming Language :: Python :: 2.7",
                 "Programming Language :: Python :: 3.10",
                 "Programming Language :: Python :: 3.11",
                 "License :: OSI Approved :: BSD License", "Topic :: Scientific/Engineering"],
)
