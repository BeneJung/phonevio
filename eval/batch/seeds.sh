#!/bin/zsh
P=/tmp/vio_p/code
for s in 21 22; do for r in 5027634d8d:phone-2026-11-30:0.015 74f9907916:phone-2026-11-30:0.01411 77140aa721:phone-2026-11-30:0.02114 9559250e9a:stray-nolidar:0.01684 76f5cdbb01:stray-se:0.01914; do n=${r%%:*}; rest=${r#*:}; f=${rest%%:*}; d=${rest##*:}
 ( mkdir -p out/seed$s; gt/bin/python $P/experiments/batch/batch_vio.py base/$n.tracks base/$n seed$s/$n.txt out/seed$s/$n.txt every=3 > out/seed$s/$n.log 2>&1
   echo "$n seed $s  app: $($P/.venv/bin/python $P/eval/full_vs_live/tools/ate.py seed$s/$n.txt /tmp/vio_p/data/raw/$f/$n/odometry.csv $d | cut -d, -f1)  batch: $($P/.venv/bin/python $P/eval/full_vs_live/tools/ate.py out/seed$s/$n.txt /tmp/vio_p/data/raw/$f/$n/odometry.csv $d | cut -d, -f1)" ) &
done; done; wait
