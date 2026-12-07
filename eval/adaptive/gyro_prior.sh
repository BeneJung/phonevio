#!/bin/zsh
# gyro_prior.sh: sweep of how far vision may turn a frame's orientation away from the gyro's
# (OdometryConfig.biasSigma, standard 0.01 rad/s) at x0.25 .. x4; seeds 20-24; every recording at the rate
# rule L picks (every second frame for 5027 and 74f9), plus every frame for those two. Raw odometry dumped
# for the orientation check. Needs S (scratch with final_check_dev) and D (data/raw).
S="${S:?}"; D="${D:?}"
REC=(phone-2026-11-30/74f9907916:fps15 phone-2026-11-30/5027634d8d:fps15 phone-2026-11-30/74f9907916:std
     phone-2026-11-30/5027634d8d:std phone-2026-11-30/77140aa721:std phone-2026-11-30/c4f26ee668:std
     stray-nolidar/9559250e9a:std stray-nolidar/1b44435d50:std stray-se/76f5cdbb01:std phone-2026-12-01/ae44866562:std)
for b in 0.0025 0.005 0.01 0.02 0.04; do mkdir -p $S/bs/$b; for rr in $REC; do r=${rr%%:*}; rate=${rr##*:}
  for s in 20 21 22 23 24; do n=$(basename $r)_${rate}_$s; extra=(); [[ $rate == fps15 ]] && extra=(fps=15)
    printf '%s\0' "'$S/final_check_dev' '$D/$r' '$S/bs/$b/$n.txt' seed=$s biasSigma=$b $extra 'dumpOdometry=$S/bs/$b/$n' > /dev/null"
  done; done; done | xargs -0 -n 1 -P 8 zsh -c
