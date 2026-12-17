#!/bin/zsh
# scan_all.sh: every recording x parameter x candidate x seed, eight at a time
cd ${W:-/tmp/vio_w}
RECS=(stray-se/76f5cdbb01 stray-nolidar/9559250e9a phone-2026-11-30/74f9907916 phone-2026-11-30/5027634d8d phone-2026-11-30/77140aa721 phone-2026-12-01/ae44866562)
{
for r in $RECS; do for s in 20 21 22; do
  x=; [[ $s != 20 && ( $r == */77140aa721 || $r == */ae44866562 ) ]] && x=preroll=1   # the two long ones: whole fit on seed 20 only
  for v in -30 -25 -20 -15 -10 -5 0 5 10 15 20 25 30; do echo $r delayOffset $v $s $x; done
  for v in -30 -25 -20 -15 -10 -5 0 5 10 15 20 25 30 35 40; do echo $r readout $v $s $x; done
  for v in -0.12 -0.10 -0.08 -0.06 -0.04 -0.02 0 0.02 0.04 0.06 0.08 0.10 0.12; do echo $r k1 $v $s $x; done
done; done
} | xargs -P 7 -L 1 $(dirname $0:A)/scan_one.sh
echo scans done
