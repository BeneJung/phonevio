#!/bin/bash
# run_live.sh: the live stage (build_live.sh, with the gyro-axes fix) on the nine EuRoC test
# flights, seeds 0-4, 3 at once. LIVE=<binary> (default <work>/live-b14fix).
# Output: <work>/out/livefix/<seq>_<seed>.txt (scale fitted at the stop) and .txt.live (strictly live).
W=${PHONEVIO_WORK:-$HOME/vamr-eval}; LIVE=${LIVE:-$W/live-b14fix}; O=$W/out/livefix; mkdir -p "$O"
for n in MH_02_easy MH_03_medium MH_04_difficult MH_05_difficult V1_02_medium V1_03_difficult \
         V2_01_easy V2_02_medium V2_03_difficult; do
  q=${n%_*}; d=$W/broot/euroc-$n/euroc
  for s in 0 1 2 3 4; do o=$O/${q}_$s.txt
    while [ "$(jobs -r | wc -l)" -ge 3 ]; do sleep 5; done
    ( /usr/bin/time -f "%e s %M kB" "$LIVE" "$d" "$o" seed=$s lens=1 > "${o%.txt}.log" 2>&1
      echo "LIVE $q $s $(tail -1 "${o%.txt}.log")" ) &
  done
done; wait; echo "ALL LIVE RUNS DONE"
