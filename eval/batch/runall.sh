#!/bin/zsh
# runall.sh <tag> [name=value ...]: the batch fit on the six recordings from base/, then cm from ARKit
P=/tmp/vio_p/code; tag=$1; shift
RECS=(5027634d8d:phone-2026-11-30:0.015 74f9907916:phone-2026-11-30:0.01411 77140aa721:phone-2026-11-30:0.02114 9559250e9a:stray-nolidar:0.01684 76f5cdbb01:stray-se:0.01914 ae44866562:phone-2026-12-01:0.01755)
[[ -n $ONLY ]] && RECS=(${(M)RECS:#(${~ONLY})*})
mkdir -p out/$tag
for r in $RECS; do n=${r%%:*}
  ( gt/bin/python $P/experiments/batch/batch_vio.py base/$n.tracks base/$n ${START:-base}/$n.txt out/$tag/$n.txt "$@" > out/$tag/$n.log 2>&1 ) &
done; wait
for r in $RECS; do n=${r%%:*}; rest=${r#*:}; f=${rest%%:*}; d=${rest##*:}
  a=$($P/.venv/bin/python $P/eval/full_vs_live/tools/ate.py base/$n.txt /tmp/vio_p/data/raw/$f/$n/odometry.csv $d | cut -d, -f1)
  b=$($P/.venv/bin/python $P/eval/full_vs_live/tools/ate.py out/$tag/$n.txt /tmp/vio_p/data/raw/$f/$n/odometry.csv $d 2>&1| cut -d, -f1)
  echo "$n  app: $a   $tag: $b   $(tail -1 out/$tag/$n.log | cut -c1-150)"
done
