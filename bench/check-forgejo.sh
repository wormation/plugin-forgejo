#!/usr/bin/env bash
# Run from plugin-forgejo. Never reuse an installation or tear down another bench.
set -euo pipefail
umask 077
if [[ $# == 2 && $1 == --review ]]; then
  if [[ ! -t 0 || ! -t 1 ]]; then
    echo "Use a private interactive terminal for participant review." >&2
    exit 2
  fi
elif [[ $# != 3 || $1 == --review ]]; then
  echo "Usage: bash bench/check-forgejo.sh SOURCE BUNDLE PREVIOUS_BUNDLE | --review BUNDLE" >&2
  exit 2
fi
export COMPOSE_PROJECT_NAME=forgejo-plugin-bench
existing=$(docker ps -aq --filter "label=com.docker.compose.project=$COMPOSE_PROJECT_NAME")
if [[ -e bench/.state || -n $existing ]]; then
  echo 'A plugin bench already exists. Finish that check first.' >&2
  exit 1
fi
export WORMATION_VERSION=${WORMATION_VERSION:-v0.68.0}
trap 'python3 bench/bench.py down' EXIT
python3 bench/bench.py up forgejo
bash bench/setup.sh
if [[ $1 == --review ]]; then
  python3 -B bench/participant.py "$2"
  read -r -p "Press Enter to remove the participant bench. "
  exit 0
fi
out=$(mktemp -d "${TMPDIR:-/tmp}/forgejo-check.XXXXXXXX")
echo "Local evidence: $out"
python3 -Bu bench/forgejo_checks.py "$@" --baseline
result=0
python3 -Bu bench/forgejo.py "$1" "$2" || result=1
python3 -Bu bench/forgejo_checks.py "$@" || result=1
uv run --with playwright python bench/forgejo_ui.py "$1" "$2" || result=1
uv run --with playwright python -u bench/forgejo_ui.py "$1" "$2" --forms-only || result=1
python3 -B bench/forgejo_checks.py "$@" --finalize
for file in forgejo-results.json forgejo-limits.json forgejo-lookups.json forgejo-checks.json forgejo-picker.png forgejo-run.png forgejo-forms.json; do
  cp "bench/.state/$file" "$out/" || result=1
done
exit "$result"
