# Targets run this uv release through uvx, whatever uv is installed: uv before 0.9.17 cannot read a wait given in days.
UV_VERSION := 0.14.0
PINNED_UV := uvx uv@$(UV_VERSION)

# The Python and platform .github/docs-requirements.txt is compiled for.
DOCS_TARGET := --python-version 3.11 --python-platform linux

# The lowest Python uv.lock supports, from its requires-python: check-pins resolves the lock from there up.
LOCK_PYTHON = $(shell sed -n 's/^requires-python = "[=>]=\([0-9.]*[0-9]\).*/\1/p' uv.lock)

.PHONY: update-deps check-pins
# Move every dependency to the newest version the wait in pyproject.toml allows
update-deps:
	$(PINNED_UV) run --no-project --python '>=3.11' scripts/prune_exceptions.py
	$(PINNED_UV) lock --upgrade
	$(PINNED_UV) pip compile .github/docs-requirements.in --upgrade --generate-hashes --no-annotate $(DOCS_TARGET) -o .github/docs-requirements.txt

# Fails a version in uv.lock or a pin in .github/docs-requirements.txt that the wait and its exceptions don't allow,
# however it was made. It resolves from the repository root, so a uv config in a subdirectory doesn't apply.
check-pins:
	pins=$$(mktemp) && trap 'rm -f "$$pins"' EXIT && \
	$(PINNED_UV) export --quiet --frozen --all-groups --all-extras --no-hashes --no-emit-project -o "$$pins" && \
	$(PINNED_UV) pip compile --quiet --universal --python-version $(LOCK_PYTHON) "$$pins" > /dev/null
	$(PINNED_UV) pip compile --quiet $(DOCS_TARGET) .github/docs-requirements.txt > /dev/null
