# Targets run this uv release through uvx, whatever uv is installed: uv before 0.9.17 cannot read a wait given in days.
UV_VERSION := 0.14.0
PINNED_UV := uvx uv@$(UV_VERSION)

.PHONY: update-deps
# Move every dependency to the newest version the wait in pyproject.toml allows
update-deps:
	$(PINNED_UV) run --no-project --python '>=3.11' scripts/prune_exceptions.py
	$(PINNED_UV) lock --upgrade
	$(PINNED_UV) pip compile .github/docs-requirements.in --upgrade --generate-hashes --no-annotate --python-version 3.11 --python-platform linux -o .github/docs-requirements.txt
