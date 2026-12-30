#!/bin/bash
# run_final.sh: the app's final stage (build_final.sh) over the job list of jobs.py, at most MAX at
# once, with the app's defaults. reread=0 keeps the pictures in memory instead of decoding the video
# twice (same trajectories). Skips runs that exist; run it again after a crash.
#   FC=<binary> (default <work>/fc-b14), MAX (default 10), PYTHON (default python3)
# Output: <work>/out/<variant>/<seq>_<seed>.txt, .txt.log (the app's own log, e.g. the estimated
# camera delay) and .log (console; last line: wall time and peak memory).
H=$(cd "$(dirname "$0")" && pwd); W=${PHONEVIO_WORK:-$HOME/vamr-eval}
FC=${FC:-$W/fc-b14}; MAX=${MAX:-10}; PY=${PYTHON:-python3}; VOCAB=$W/places.pvoc
export PHONEVIO_PLACES=$VOCAB
while :; do left=0
  while read -r v f q s o; do
    out=$W/out/$v/${q}_$s; { [ -e "$out.txt" ] || [ -e "$out.started" ]; } && continue
    left=1; R=$W/broot/$f/recording; [ -s "$R/size.txt" ] || continue
    while [ "$(pgrep -c -f "^$FC ")" -ge "$MAX" ]; do sleep 15; done
    mkdir -p "$W/out/$v"; touch "$out.started"
    [ "$o" = LEVER ] && o="$(cat "$R/lever_arm.txt")"   # the calibrated lever arm
    # shellcheck disable=SC2046,SC2086
    ( /usr/bin/time -f "%e s %M kB" "$FC" "$R" "$out.txt" seed="$s" $(cat "$R/lens.txt" 2>/dev/null) \
        reread=0 vocab="$VOCAB" $o > "$out.log" 2>&1 || echo "FAILED $v $q $s" ) &
    sleep 2; continue 2
  done < <(cd "$H" && "$PY" jobs.py)
  [ $left = 0 ] && break; sleep 60
done; wait; echo "ALL RUNS DONE"
