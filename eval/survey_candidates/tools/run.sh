#!/bin/zsh
# usage: run.sh <bin dir> <label> [settings...]  -> out/<label>/{L,F}_<rec>_<seed>.txt
B=/private/tmp/claude-501/s/902072571976/scratchpad/cand
C="/Users/bejung/Documents/01 Studium/Master ETH-UZH/Kurse/VAMR - Vision Algorithms for Mobile Robotics (UZH)/4 Projekt/Mini-Project 2026 - Smartphone VIO/code"
D="$C/../data/raw"; bin=$1; l=$2; shift 2; o=$B/out/$l; mkdir -p $o
jobs=0
for r in advio-15 9559250e9a 76f5cdbb01 iphone-lego1 iphone-lego2 iphone-lego3 iphone-pots1 iphone-pots2; do for s in 0 1 2 3 4; do
  [ -f $o/L_${r}_$s.txt ] || { $bin/live_check "$C/runs/$r/euroc" $o/L_${r}_$s.txt seed=$s "$@" >/dev/null 2>&1 & jobs=$((jobs+1)); }
  [ $jobs -ge 10 ] && { wait; jobs=0; }
done; done
for r in phone-2026-11-30/74f9907916 phone-2026-11-30/5027634d8d phone-2026-11-30/77140aa721 stray-nolidar/9559250e9a stray-se/76f5cdbb01; do n=$(basename $r); for s in 0 1 2; do
  [ -f $o/F_${n}_$s.txt ] || { $bin/final_check "$D/$r" $o/F_${n}_$s.txt seed=$s "$@" >/dev/null 2>&1 & jobs=$((jobs+1)); }
  [ $jobs -ge 10 ] && { wait; jobs=0; }
done; done; wait
