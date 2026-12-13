#!/usr/bin/env bash
# Fails when a packaged robusta chart holds a file git does not track.
# helm unpacks each dependency archive into charts/<name>/.
set -euo pipefail
checker="${CHECK_PACKAGE_FILES:-$(git rev-parse --show-toplevel)/scripts/check_package_files.py}"
exec python3 "$checker" --root "$(git rev-parse --show-toplevel)/helm/robusta" \
  --allow 'charts/holmes/*' --allow 'charts/kube-prometheus-stack/*' "$@"
