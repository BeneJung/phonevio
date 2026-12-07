#!/bin/zsh
# runset7.sh <label> [settings...]: the seven phone recordings, seeds 0-4
S="${S:?}"; D="${D:?}"; l=$1; shift; mkdir -p $S/r7/$l
R=(phone-2026-11-30/74f9907916 phone-2026-11-30/5027634d8d phone-2026-11-30/77140aa721 phone-2026-11-30/c4f26ee668 stray-nolidar/9559250e9a stray-nolidar/1b44435d50 stray-se/76f5cdbb01)
for r in $R; do for s in ${=SEEDS:-0 1 2 3 4}; do ( $S/${FC:-final_check} "$D/$r" $S/r7/$l/$(basename $r)_$s.txt seed=$s "$@" > /dev/null ) & done; wait; done
