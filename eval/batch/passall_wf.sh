#!/bin/zsh
# BIN=<binary>, NEWDELAY=1 (compare with ARKit at the delay the run itself used), WF= (empty: without the whole fit)
# passall.sh <tag> [name=value ...]: the app's pass on the six recordings, cm from ARKit. ONLY=, SEED=, RES=1 (residual dump)
P=/tmp/vio_p/code; tag=$1; shift
W=${W:-/tmp/vio_w}; cd $W   # W: a folder holding the binary (built as scripts/final_check says)
RECS=(5027634d8d:phone-2026-11-30:0.015 74f9907916:phone-2026-11-30:0.01411 77140aa721:phone-2026-11-30:0.02114 9559250e9a:stray-nolidar:0.01684 76f5cdbb01:stray-se:0.01914 ae44866562:phone-2026-12-01:0.01755)
[[ -n $ONLY ]] && RECS=(${(M)RECS:#(${~ONLY})*})
S=${SEED:-20}; o=out/${tag}_$S
mkdir -p $o
for r in $RECS; do n=${r%%:*}; rest=${r#*:}; f=${rest%%:*}
  extra=(); [[ -n $RES ]] && extra=(residuals=$o/$n.res dumpOdometry=$o/$n.dump)
  ( ./${BIN:-final_check_wf} /tmp/vio_p/data/raw/$f/$n $o/$n.txt seed=$S ${WF-wholeFit=1} "$@" $extra > $o/$n.out 2>&1 ) &
done; wait
for r in $RECS; do n=${r%%:*}; rest=${r#*:}; f=${rest%%:*}; d=${rest##*:}
  u=$(grep -h 'camera delay' $o/$n.txt.log | sed -E 's/.*used (-?[0-9.]+) ms.*/\1/'); [[ -n $NEWDELAY ]] && d=$(echo "$u / 1000" | bc -l)
  b=$($P/.venv/bin/python $P/eval/full_vs_live/tools/ate.py $o/$n.txt /tmp/vio_p/data/raw/$f/$n/odometry.csv $d 2>&1| cut -d, -f1)
  echo "$n $tag seed $S: $b | $(grep -h 'whole fit:' $o/$n.txt.log | tail -1 | cut -c1-70)"
done
