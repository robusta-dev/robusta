#!/usr/bin/env bash
# Fails when a packaged robusta chart holds a file git does not track.
# helm unpacks each dependency archive in robusta/charts/ into charts/<name>/;
# only the archives of dependencies declared in Chart.yaml are accepted.
set -euo pipefail
root="$(git rev-parse --show-toplevel)"
chart="$root/helm/robusta"
checker="${CHECK_PACKAGE_FILES:-$root/scripts/check_package_files.py}"
deps=()
while read -r name version; do
  deps+=(--dependency "$chart/charts/$name-$version.tgz")
done < <(helm dependency list "$chart" 2>/dev/null | awk -F'\t' 'NR > 1 && NF >= 4 { gsub(/ /, "", $1); gsub(/ /, "", $2); print $1, $2 }')
exec python3 "$checker" --root "$chart" ${deps[@]+"${deps[@]}"} "$@"
