# Benjamin – status

**Updated:** 2026-12-29

## Working on
- Final report (Overleaf): one column, 8 pages, build-14 numbers throughout
- `eval/report/`: the scripts behind the report's tables and figures, now with the ORB-SLAM3 and
  DM-VIO runs, the shifted IMU clock and the lever-arm comparison (this
  branch, merged with main)

## Blocked by
- –

## Next
- Repos public before hand-in (links in the report give 404 while private)

## Findings
- Rerun from the stored runs, `eval/report/` gives the report's `data/b14_*.json` value for value
  and the same Figs. 1, 4-7 and Table 4 rows.
- Runtime in the report (46-200 s after the stop) is over walks 1, 6, 8-13: the walks whose
  computation did not overlap another recording on the phone.
