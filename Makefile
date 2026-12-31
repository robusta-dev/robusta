# Targets run this uv release through uvx, whatever uv is installed: uv before 0.9.17 cannot read a wait given in days.
UV_VERSION := 0.14.0
PINNED_UV := uvx uv@$(UV_VERSION)

# The Python and platform .github/docs-requirements.txt is compiled for.
DOCS_TARGET := --python-version 3.11 --python-platform linux

.PHONY: update-deps check-pins
# Move every dependency to the newest version the wait in pyproject.toml allows
update-deps:
	$(PINNED_UV) run --no-project --python '>=3.11' scripts/prune_exceptions.py
	$(PINNED_UV) lock --upgrade
	$(PINNED_UV) pip compile .github/docs-requirements.in --upgrade --generate-hashes --no-annotate $(DOCS_TARGET) -o .github/docs-requirements.txt

# Fails a pin in a compiled requirements file that the wait and its exceptions don't allow, however the file
# was made. Run from the repository root, uv reads only the root config.
check-pins:
	$(PINNED_UV) pip compile --quiet $(DOCS_TARGET) .github/docs-requirements.txt -o /dev/null
