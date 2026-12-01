#!/bin/zsh
# args: recording-relpath setting-index seed
S="${S:?set S to the folder that holds the built final_check and reference_check}"; D="${D:?set D to the folder with the recordings (data/raw)}"
rec=$1; i=$2; seed=$3
name=$(basename $rec)
set=$(sed -n "${i}p" $S/sweep/settings2.txt); [ "$set" = base ] && set=""
out=$S/sweep/out2/$name/s${i}_${seed}.txt
mkdir -p $(dirname $out)
[ -f $out.log ] && exit 0
/usr/bin/time -p $S/final_check "$D/$rec" $out seed=$seed ${=set} > $out.stdout 2> $out.time
