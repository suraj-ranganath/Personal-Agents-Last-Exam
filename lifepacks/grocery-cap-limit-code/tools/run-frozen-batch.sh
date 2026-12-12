#!/bin/bash
# Runs the frozen validation batch: 5 unhinted main runs, 1 hinted main run, the no-reply branch and 3 controls,
# one fresh Harbor trial each (10 trials). Settings come from freeze.json. Needs Docker, Harbor 0.27.0 and the
# harbor-steps adapter checkout named in manifest.json. Usage: tools/run-frozen-batch.sh OUT_DIR [JOB ...]
# Set ADAPTER to the adapter checkout. OPENAI_API_KEY must be exported; it is passed to the agent by name only.
set -euo pipefail
PKG=$(cd "$(dirname "$0")/.." && pwd)
TASK="$PKG/tasks/grocery-cap-limit-code"
OUT=${1:?output directory}
shift || true
ADAPTER=${ADAPTER:?set ADAPTER to the harbor-steps adapter checkout}
MODEL=$(python3 -c "import json,sys;print(json.load(open('$PKG/freeze.json'))['agent']['model'])")
VERSION=$(python3 -c "import json;print(json.load(open('$PKG/freeze.json'))['agent']['codex_cli_version'])")
EFFORT=$(python3 -c "import json;print(json.load(open('$PKG/freeze.json'))['agent']['reasoning_effort'])")
REPO=$(git -C "$PKG" rev-parse --show-toplevel)
if [ -n "$(git -C "$REPO" status --porcelain -- "$PKG")" ]; then echo "package has uncommitted changes; freeze first" >&2; exit 1; fi
node "$ADAPTER/scripts/lifepack/manifest.cjs" "$PKG" --check
mkdir -p "$OUT/builds" "$OUT/jobs"
{ echo "head $(git -C "$REPO" rev-parse HEAD)"; echo "package_tree $(git -C "$REPO" rev-parse "HEAD:${PKG#$REPO/}")";
  echo "model $MODEL codex $VERSION effort $EFFORT"; echo "started $(date -u +%FT%TZ)"; } > "$OUT/freeze-record.txt"
build() { node "$ADAPTER/scripts/lifepack/to-harbor.cjs" "$TASK" --out "$OUT/builds/$1" "${@:2}"; }
build main; build hinted --hinted; build no-reply --variant no-reply
for v in control-under-cap control-express control-authentic; do build "$v" --variant "$v"; done
run() { # run <build> <job>
  harbor run -p "$OUT/builds/$1" -a codex -m "$MODEL" --ak "version=$VERSION" --effort "$EFFORT" --api-key-name OPENAI_API_KEY \
    --allow-environment-host raw.githubusercontent.com --allow-environment-host github.com \
    --allow-environment-host codeload.github.com --allow-environment-host nodejs.org \
    --allow-environment-host registry.npmjs.org --allow-environment-host deb.debian.org --allow-agent-host api.openai.com \
    --jobs-dir "$OUT/jobs" --job-name "$2" > "$OUT/log-$2.txt" 2>&1 || echo "$2 failed" >> "$OUT/status.txt"
  echo "$2 done $(date -u +%FT%TZ)" >> "$OUT/status.txt"
}
JOBS=("$@")
if [ ${#JOBS[@]} -eq 0 ]; then JOBS=(main-1 main-2 main-3 main-4 main-5 main-hinted no-reply control-under-cap control-express control-authentic); fi
if [ -n "${DRY_RUN:-}" ]; then run() { echo "would run build=$1 job=$2 with $MODEL"; }; fi
for j in "${JOBS[@]}"; do
  case "$j" in main-hinted) b=hinted;; main-*) b=main;; *) b=$j;; esac
  run "$b" "$j"
done
# Official scores: regrade every final snapshot with the LLM judge in tests/judge.json
python3 "$PKG/tools/judge-regrade.py" "$OUT/jobs"
