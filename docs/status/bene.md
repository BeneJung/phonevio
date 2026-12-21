# Bene – status

**Updated:** 2026-12-21

## Working on
- `phonevio compare <recording>`: Our VIO against ORB-SLAM3 (and any loaded trajectory) on one
  recording, one table
- Review of the lean app branch for the submission

## Blocked by
- –

## Next
- Bring the report in line with the app version we submit

## Findings
- 2026-12-21: `phonevio bench` also scores as the RPG toolbox: 4-DoF ATE and relative error
  (10-50 % of the path). MH_01 pass 6.3 SE3 / 7.1 4-DoF cm, 0.78 %; port 5.9 / 6.0, 0.65 %.
- 2026-12-17: upstream ORB-SLAM3 (native) loses 74f9907916 completely (dim) and aborts at
  shutdown; on 77140aa721 it tracks 9 % of the frames. Our VIO's pass tracks 100 % on both.
- 2026-12-17: EuRoC MH_01, one run each: Our VIO pass 6.0 cm SE3 / 4.0 cm Sim3, ORB-SLAM3 9.7 /
  3.4 cm over the 70 % it tracks.
