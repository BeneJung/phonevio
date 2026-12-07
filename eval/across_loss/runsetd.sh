#!/bin/zsh
# usage: runset.sh <label> [settings...]   the five main phone recordings, three seeds
S="${S:?set S to the folder that holds the built final_check and reference_check}"; D="${D:?set D to the folder with the recordings (data/raw)}"; l=$1; shift; mkdir -p $S/rs/$l
for r in phone-2026-11-30/74f9907916 phone-2026-11-30/5027634d8d phone-2026-11-30/77140aa721 stray-nolidar/9559250e9a stray-se/76f5cdbb01; do for s in 0 1 2; do ( $S/final_check_dev "$D/$r" $S/rs/$l/$(basename $r)_$s.txt seed=$s "$@" > /dev/null ) & done; done; wait
