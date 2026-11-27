#!/bin/sh
set -eu
export MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1
for lang in en ca es; do
    sphinx-build -n -W --keep-going -b html -D language="$lang" doc "build/docs/$lang"
    sphinx-build -W -b doctest -D doctest_test_doctest_blocks='' -D language="$lang" doc "build/examples/$lang"
done
cp doc/_templates/languages.html build/docs/index.html
python tools/check_doc_links.py build/docs
