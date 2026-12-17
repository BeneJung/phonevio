#!/bin/bash
# Compares the variants on the newest phone recordings, in one go:
#   1. eval/bench/new_phones.py prepares every recording in data/raw changed on or after
#      --since (or the ones named with --ids) and builds the set new-phones;
#   2. `phonevio bench run --variants` runs each variant on them, --seeds seeds, 2 jobs at a
#      time (finished runs in the output folder are kept, so a second call only adds what is new);
#   3. prints the table (also <out>/table.md): ATE against ARKit (for information), map losses /
#      maps started, start-to-end distance, one column per variant.
# The variants come from PHONEVIO_BENCH_VARIANTS or --variants-file (bench.load_variants).
#
# usage: eval/bench/compare_new.sh [--since 2026-12-11] [--ids a,b] [--variants all]
#                                  [--seeds 5] [--out ~/scratch/compare-new] [--variants-file f.yaml]
set -euo pipefail
CODE="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$CODE"
SINCE=2026-12-11 IDS="" VARIANTS=all SEEDS=5 OUT="${PHONEVIO_COMPARE_OUT:-$HOME/scratch/compare-new}" VFILE="${PHONEVIO_BENCH_VARIANTS:-}"
while [ $# -gt 0 ]; do
  case "$1" in
    --since) SINCE=$2; shift 2;;
    --ids) IDS=$2; shift 2;;
    --variants) VARIANTS=$2; shift 2;;
    --seeds) SEEDS=$2; shift 2;;
    --out) OUT=$2; shift 2;;
    --variants-file) VFILE=$2; shift 2;;
    *) sed -n '2,13p' "$0"; exit 2;;
  esac
done
[ -n "$VFILE" ] || { echo "no variants file: set PHONEVIO_BENCH_VARIANTS or pass --variants-file" >&2; exit 2; }
MANIFEST=$(uv run python -I eval/bench/new_phones.py --since "$SINCE" --ids "$IDS" | tee /dev/stderr | tail -1)
if ! uv run python -c "import yaml,sys; sys.exit(0 if yaml.safe_load(open('$MANIFEST'))['sets']['new-phones'] else 1)"; then
  echo "no new recordings"; exit 0
fi
mkdir -p "$OUT"
uv run phonevio bench run "$OUT" --manifest "$MANIFEST" --set new-phones --variants "$VARIANTS" \
  --variants-file "$VFILE" --seeds "$SEEDS" --parallel 2 > "$OUT/run.log" 2>&1 || true
uv run phonevio bench score "$OUT" --manifest "$MANIFEST" --set new-phones --variants "$VARIANTS" \
  --variants-file "$VFILE" > /dev/null
cat "$OUT/table.md"
