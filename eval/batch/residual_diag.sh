#!/bin/zsh
# diag.sh <out dir>: residual_diag.py on the six recordings of one run
d=$1; R=/tmp/vio_p/data/raw
/tmp/vio_p/code/.venv/bin/python /tmp/vio_p/code/experiments/batch/residual_diag.py \
 76f5cdbb01=$d/76f5cdbb01.res,$R/stray-se/76f5cdbb01 9559250e9a=$d/9559250e9a.res,$R/stray-nolidar/9559250e9a \
 77140aa721=$d/77140aa721.res,$R/phone-2026-11-30/77140aa721 ae44866562=$d/ae44866562.res,$R/phone-2026-12-01/ae44866562 \
 74f9907916=$d/74f9907916.res,$R/phone-2026-11-30/74f9907916 5027634d8d=$d/5027634d8d.res,$R/phone-2026-11-30/5027634d8d
