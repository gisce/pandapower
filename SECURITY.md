# Security and support

Report suspected vulnerabilities through the GISCE repository's private
security reporting channel when enabled, or contact the maintainers privately.
Include the affected commit, interpreter, dependency versions and impact.

CPython 2 reached end of life on 1 January 2020. Vendor fixes for the
interpreter and legacy scientific packages may be unavailable. Isolate legacy
workloads, restrict their input sources and review the dependency audit for
each release. Python 3 deployments also need an audit of their pinned stack.
See [the Python support notice](https://www.python.org/doc/sunset-python-2/).

Treat pickle, historical JSON object encodings, Julia code and database inputs
as trusted application data. Run numerical workers with limited privileges.
Updates to the Python 2 constraints require a working wheel or a reproducible
source build and full numerical qualification on CPython 2.7.18.
