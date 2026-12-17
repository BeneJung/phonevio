#!/bin/zsh
# runsetS.sh <label> [settings...]: the five main phone recordings, seeds from $SEEDS (default 0 1 2), binary $FC (default final_check)
S="${S:?}"; D="${D:?}"; FC="${FC:-final_check}"; l=$1; shift; mkdir -p $S/rs/$l
for r in phone-2026-11-30/74f9907916 phone-2026-11-30/5027634d8d phone-2026-11-30/77140aa721 stray-nolidar/9559250e9a stray-se/76f5cdbb01; do for s in ${=SEEDS:-0 1 2}; do ( $S/$FC "$D/$r" $S/rs/$l/$(basename $r)_$s.txt seed=$s "$@" > /dev/null ) & done; wait; done
