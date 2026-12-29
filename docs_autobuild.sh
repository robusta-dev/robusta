#!/bin/bash
set -e

poetry install --extras=all --with docs
cd docs && make clean && cd ..
poetry run sphinx-autobuild -a $@ docs docs/_build/html || printf '\n\nError running docs_autobuild. \nCheck out https://docs.robusta.dev/master/extending/platform/docs-contributions.html\n'
