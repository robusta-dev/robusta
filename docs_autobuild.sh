#!/bin/bash
set -e

uv sync --locked --extra all --group docs
cd docs && make clean && cd ..
uv run --no-sync sphinx-autobuild -a $@ docs docs/_build/html || printf '\n\nError running docs_autobuild. \nCheck out https://docs.robusta.dev/master/extending/platform/docs-contributions.html\n'
