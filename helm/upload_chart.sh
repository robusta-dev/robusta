set -euo pipefail
CHECK_CHART_FILES="$(cd "$(dirname "$0")" && pwd)/check_chart_files.sh"
rm -rf ./tmp
mkdir ./tmp
cd ./tmp
helm package ../robusta
"$CHECK_CHART_FILES" ./*.tgz || exit 1
mkdir robusta
mv *.tgz ./robusta
curl -f https://robusta-charts.storage.googleapis.com/index.yaml > index.yaml
helm repo index --merge index.yaml --url https://robusta-charts.storage.googleapis.com ./robusta
gsutil rsync -r robusta gs://robusta-charts
gsutil setmeta -h "Cache-Control:max-age=0" gs://robusta-charts/index.yaml
cd ../
rm -rf ./tmp
