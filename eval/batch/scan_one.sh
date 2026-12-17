#!/bin/zsh
# scan_one.sh <folder/recording> <name> <value> <seed>: the pass with the whole fit at one value of delayOffset [ms],
# readout [ms] or k1; one line: fitting points, located frames, picture error per observation, observations, IMU part,
# misfit sigma, misfit rms, points, delay used [ms], cm from ARKit. A fifth argument replaces wholeFit=1 (scan_all.sh passes preroll=1, which changes nothing: count only).
W=${W:-/tmp/vio_w}   # W: a folder holding final_check (built as scripts/final_check says)
P=/tmp/vio_p/code; n=$(basename $1); o=$W/scan/${n}_$2_$3_s$4
[ -s $o.line ] && exit 0
$W/final_check_n /tmp/vio_p/data/raw/$1 $o.txt seed=$4 ${5:-wholeFit=1} $2=$3 > $o.out 2>&1
fit=$(grep -h 'fitting points' $o.txt.log | sed -E 's/.*frames ([0-9]+), located frames ([0-9]+)/\1 \2/')
mis=$(grep -h 'misfit after the fit' $o.txt.log | tail -1 | sed -E 's/.*sigma ([0-9.]+) px.*rms ([0-9.]+) px, picture error per observation ([0-9.]+), ([0-9]+) observations, ([0-9]+) points/\3 \4 IMU \1 \2 \5/')
imu=$(grep -h 'whole fit, round' $o.txt.log | tail -1 | sed -E 's/.*IMU part [0-9]+ -> ([0-9]+).*/\1/')
u=$(grep -h 'camera delay' $o.txt.log | sed -E 's/.*used (-?[0-9.]+) ms.*/\1/')
a=$($P/.venv/bin/python $P/eval/full_vs_live/tools/ate.py $o.txt /tmp/vio_p/data/raw/$1/odometry.csv $(echo "$u / 1000" | bc -l) 2>&1 | cut -d, -f1 | sed -E 's/[^0-9.]//g')
[[ -z $mis ]] && mis="nan nan IMU nan nan nan" && imu=nan
echo "$fit ${mis/IMU/$imu} $u $a" > $o.line
rm -f $o.txt $o.txt.fit $o.txt.seg $o.out
