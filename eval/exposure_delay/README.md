# Camera delay by exposure (4 Dec 2026)

Survey candidate (Qin & Shen IROS 2018: about 0.5 ms more delay per ms of exposure). Delay by
the self-calibration (gyro against image rotation) per stretch of constant exposure
(`camera.csv`, one row per second). `uv run python -I eval/exposure_delay/delay_by_exposure.py <recording>`.

| recording | exposure | stretch | delay |
|---|---|---|---|
| 74f9907916 (dim) | 10.0 ms | 2.0-50.1 s | +0.02 +- 1.38 ms (halves -1.2 / +1.3) |
| 74f9907916 | 16.6 ms | 0-2 s and 50-55 s | too short |
| 5027634d8d (dark) | 16.6 ms | 0-37.3 s | +2.04 +- 2.08 ms (halves +10.3 / +1.4) |
| 5027634d8d | 10.0 ms | 37.3-46.4 s | +5.63 +- 1.72 ms (halves +7.5 / +1.4) |

The only usable pair goes the other way from the model (16.6 ms should be about 3.3 ms later)
and lies within the uncertainty. Not supported, not built. A decisive test needs two
recordings of one scene with the exposure locked at two values.
