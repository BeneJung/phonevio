# Own visual-inertial odometry: development log

This is the record of how the own pipeline in `src/phonevio/vio/` was built: for every step
the question, the reasoning from first principles, what was measured, and what was decided.
Negative results are kept, because they explain why the code looks the way it does.

Goal: the best odometry we can build ourselves that runs as our own app on an iPhone.
Fixed decisions: no LiDAR, no Kalibr, no mandatory calibration step, no lookup table of
per-device constants. ORB-SLAM3 stays the reference pipeline until the own one beats it.

`OPEN_ITEMS.md` and `PLAN.md`, cited in places, were the team's to-do list and schedule. They were
removed from the repository for the hand-in (23 Dec 2026).

## Chronology

One line per step, in the order it was done; the section of the same name below has the
reasoning and the numbers. Steps before 27 Nov 2026 carry no date in this log.

| When | Step | Why it was done | What came of it |
|---|---|---|---|
| before 27 Nov | Stage 1, tracker | rotation between frames is known from the gyro, so the image only has to give the rest | gyro-first tracker |
| | Stage 2, visual odometry | a path and a map from the tracks, without a scale | monocular odometry |
| | Stage 3 to 3f, scale from the accelerometer | metres without LiDAR and without calibration | alignment to the accelerometer, inertial terms in the bundle adjustment, late switch to metres |
| | Live guidance in the app, parts 1 and 2 | most failures are caused by how the phone is moved | warnings while recording, before tracking fails |
| 27 Nov | Landscape, memory on long recordings, fixed focus | recordings failed or were unusable in these cases | fixed in the app |
| 28 Nov | The process end to end | one path from recording to result for a grader | README walk-through |
| 28 Nov | Map and odometry on the phone, stages 1 to 3 | the goal is an app of our own, not a Mac pipeline | Swift port: live preview while recording, full pass on the stored video |
| 28 Nov | Export, coloured map | results have to leave the phone | export from the app |
| 28 Nov | ORB-SLAM3 on the phone | the reference pipeline next to ours, on the same recording | C++ build of ORB-SLAM3 for iOS (in the app until 5 Dec), both engines after a recording |
| 28-29 Nov | ORB-SLAM3: Docker against native builds | runs of the same build differed | cause found (shared random generator), fixed |
| 30 Nov | Five additions before the phone tests | open points from the plan: stored results, return-to-start error, camera delay live, bridging gaps, comparison rerun | all in; live delay estimate later switched off |
| 30 Nov | First run of ORB-SLAM3 on the phone: a crash | it crashed at 10-20 % | two causes (stack size, one IMU sample between frames), both fixed |
| 30 Nov | First recordings from the phone, analysed | first real data from the app itself | four problems named |
| 30 Nov, evening | The phone's recordings: causes and fixes | each of the four investigated | frame choice by time, per-frame focal length, frame rate, dropped frames fixed; ORB-SLAM3's half coverage left open |
| 30 Nov | The odometry starts with the screen, not with the recording | the scale needs seconds of motion that the user otherwise has to record | warm-up before the recording, pre-recording |
| 30 Nov | A verdict in words, focus lock into the settings | numbers alone do not tell a user whether to trust a result | verdict on the result page |
| 30 Nov, night | Full pass against live on the phone's recordings | the full pass was worse than live | no single cause; defaults unchanged, decision waits for new recordings |
| 30 Nov, night | ORB-SLAM3 keeps its young maps | it had a path for only a third of a recording, or none | cause: two reset rules of the inertial mode; keeping young maps (an option of the build then, not in the app's plain port) raised coverage from 37 to 100 % on the loop; crashes in ORB-SLAM3 guarded; plausibility check |
| 30 Nov, night | The warm-up, finished: memory, ORB-SLAM3, export, licence text | the live odometry kept everything since the screen opened; ORB-SLAM3 and the Mac pipeline ignored the pieces | 330 to 53 MB after 10 min, same path; ORB-SLAM3 reads the pieces; Mac pipeline with `--preroll` (off: worse there) |
| 1 Dec | Full pass against live: where it loses | find the mechanism instead of comparing settings | short maps got a free scale: tie across maps (default); full pass now with the live tracker settings (74f9 60 to 40, 5027 154 to 99 cm); four hypotheses refuted |
| 1 Dec | ARKit as a result page and as an optional reference | the app is also meant as a general tool, and ARKit's path is in every recording anyway | third page "ARKit"; every result says how far it is from ARKit; switch "Use ARKit as reference" (off by default): several runs, the nearest kept, its size set to ARKit's, marked ARKit-assisted |
| 1 Dec | Refining ARKit's path with our own points (Mac prototype) | computing after the recording, we can look at the whole video, which ARKit cannot | ARKit's stored poses are 16 ms ahead of the pictures (the camera delay); refined poses fit held-back points twice as well, but nothing here proves they are nearer the truth; jump repair unreliable; not in the app |
| 1 Dec | A few settings to choose from | the switch ran one setting three times; the idea was different settings, each good somewhere | 55 settings, seven recordings: two hold on fresh seeds (every second frame, triangulation angle 2 deg); the switch now runs standard + these two (0.80 of a single run against 0.87 for three draws); "more of everything" was worse |
| 1 Dec | Four improvements: triangulation angle, size, every second frame, loop closing | the four accuracy items of the open list | angle 2 deg is the default (live chain 5.8 to 4.5 cm); every second frame fails on a regular pattern (cause seen, stays a candidate); the size in near-darkness is not solved (fit made balanced as an option, costs on bright recordings); loop closing built, off by default: recognises few places and does not bring the path nearer to ARKit |
| 1 Dec | Fixing the three | items 2 to 4 were left unsolved | every second frame: repaired at its cause (a position is judged by how widely its points are spread; advio-15 33.5 to 9.9 cm, the eight 4.5 to 4.3 cm), now the default; size in the dark: cause found (points stuck to the sensor's pattern), no fix that is nearer to ARKit, the result page now warns; loop closing: a fault in it corrected, neutral against ARKit, a switch in the app, off by default |
| 1 Dec | Rolling shutter in the app | the project description names it; the app ignored it | correction built into the pass (rays turned by the gyro over the row's time); the usual estimate of the readout time fails on hand-held recordings; measured instead by the odometry itself (count of fitting points per candidate readout time, checked by injection): 17 Pro about 3 ms, SE about 2 ms; correcting for it changes nothing measurable, default off |
| 1 Dec | With and without loop closing from one recording | the return-to-start measure should show both without a second recording | switch under the compute button; our own odometry gives both distances from one computation, ORB-SLAM3 keeps the one from the computation with the other setting |
| 1 Dec | Log checked against the code | details and settings were only in the code; analysis tools lay in a scratchpad or were ignored by git | section "How the code does it"; Python found to be the state of 27 Nov; tools in `eval/`; unused `jumpShare` removed |
| 1 Dec, night | Three ideas from the literature: lens distortion, still moments, rejoining after a loss | each aimed at a measured weakness (bundle adjustment, scale across gaps, map breaks) | none helps, each with its reason measured: distortion is not why a converging bundle adjustment hurts; the phone is never still when a map is lost; the old map is out of view after a turning loss; all three off; plan for choosing among runs without ARKit in `docs/PLAN.md` |
| 1 Dec, night | Early signs of a loss; three ways to keep the map; the triangulation angle finely; settings that follow the conditions | the user saw many losses with no warning; asked whether 2 deg matters; asked whether the pipeline can adapt to the light | no per-frame signal warns 0.5 s ahead (four tested, and the app's hint); handover, turning on the spot and a lower angle built, off (turning helps bright recordings, hurts the dim one); 2 deg is the bottom of a U (1 deg 11 % worse); switching settings frame by frame fails (each switch costs the map), every second frame throughout is a third better on the dim recordings, a rule per recording by the dim share is consistent with all seven and waits for held-out recordings |
| 1 Dec, night | Making the switch free (step 4) | the user asked for a switch that costs nothing, then for one structure that unifies several runs | finished paths joined by a shift are nearly free (12 of 14 within the runs' range); every deeper join was worse (rigid 9, inside one fit 4 and 4, one fit over all runs not built: runs disagree exactly at the breaks); stitching the two rates by brightness lost to choosing one rate per recording; consensus of seeds is a typical run |
| 1 Dec, night | The app's pages redone: one page per recording | a recording had two pages for one thing, a video on its side, and a third result view after recording | one page (map, verdict, numbers, video upright, details) used everywhere; export, delete, rename; record button waits for the map; branch `ui-refresh`, to be tried on the phone ("One page per recording") |
| 1 Dec, night | Advanced settings, a variant to compare, paths in one map, video tied to the path | people should be able to play with the pipeline and see what each part does | 26 values with what was measured for each; a second result beside the standard; all engines' paths in one map; a mark on the path that follows the video; the map's points on the video; presets ("Advanced settings and the variant", "Paths together ...") |
| 1 Dec, night | Hints from the odometry itself | half the map losses came without a hint, and no count of points falls early enough to warn | a loss is said when it happens, with cause and count; the reserve bar shows the odometry's own points; breaks named as breaks on the result page ("Hints from the odometry itself") |
| 1 Dec, late night | One fit over the whole recording; LiDAR as the judge (first tries) | the user asked for a new way to compute the path in which every frame can have its own settings, tuned with LiDAR | prototype on the Mac (`experiments/batch/`): all tracks, gyro and accelerometer in one fit, started from the app's result; no map to lose, a weight per frame instead of a setting. Dim 74f9 46 to 17 cm, long ae44 16.5 to 10.7, bright ones level or slightly worse (loop 10.0 against 5.9-8.0), dark 5027 unstable (26 to 111 by the start). LiDAR on the one recording that has depth (the dark one) could not be validated as a judge: recordings with LiDAR in good light are needed |
| 2 Dec | The whole-recording fit in Swift, in the app's pass | the user decided: own solver in Swift, no GTSAM in the app, start now | `Odometry/WholeFit.swift` (since 5 Dec `OurVIO/`), about 600 lines, simd and one Accelerate dot product; same result as the GTSAM prototype on five of six recordings (the sixth is the dark one, unstable in both), 1 to 5 times faster; in the pass behind `wholeFit` (off), in the app as an Advanced setting and a preset; app builds, not yet run on a phone |
| 2 Dec, later | Three more terms in the whole fit, and a page to compare runs | the user: add what is not ported yet (loop closing in the fit, ARKit refinement), and a "Compare" button on the recording's page to compute with other settings (with or without LiDAR) and compare runs directly | ties between two frames in the solver; places seen again as ties in a second fit (loop 9.1 to 6.8 cm, long walk 11.1 to 8.0, dim light 14 to 18); the fit started from ARKit's path ends where ours ends in good light; LiDAR distance per observation (dark recording 98/38/96 to 27/66/34 cm); page "Compare runs" with kept runs; build on the iPhone 17 Pro |
| 2 Dec, evening | Per-frame weights in the whole fit | the user: give each frame its own weight from what it looks like; diagnosis first, a null with shuffled weights, criterion fixed before running | misfits after the fit: 0.5 to 0.7 px in good light, 0.7 to 0.9 correlated along a track; their spread grows with falling brightness and point count (up to 3 times), not with turn rate or blur. Three rules built (`frameWeight`, off): by brightness, by brightness or count, per track by length. None passes: dim 17.0 against 13.6 / 15.4 / 12.1, no better than shuffled; dark 36 to 118 under every variant ("Per-frame weights in the whole fit") |
| 2 Dec, night | Every picture one frame late | the ARKit offset of 16 ms is exactly one frame at 60 per second; checked before it went into a paper | the recorder (upstream Stray Scanner since Feb 2022) gives the first frame the time -1/60 s, every decoder drops it, all our readers pair by order: each picture carries the stamp of the frame before. The ARKit offset is withdrawn; the camera delay of 13-21 ms is mostly this frame. Fix waits for the user ("Every picture one frame late") |
| 2 Dec, late night | Every n-th observation of a long track | the user: the candidate left by the weights, same null; n fixed from how long a misfit stays (gone after 3 to 10 fitted frames) | `trackEvery` 3 and 5, off. Fails: dim worse on every seed (16 to 18 against 13 to 14), dark without order, the two long good-light recordings gain under 1 cm of which random thinning gains half; the fit is not faster ("Every n-th observation of a long track") |
| 2 Dec, late night | Fitting points against misfit: delay, readout time, distortion | the user: compare the two readings for delay and distortion too; the delay's value is known since the frame fix, so it tests the readings | the whole fit's misfit finds the delay to 0.2 ms on four recordings and 2 ms on the fifth; counting fitting points misses by 10 ms on one and has no peak on another. Readout by misfit: 2 to 3 ms (17 Pro), 5 ms (SE, one recording); k1 about 0.01 on both. Putting a known value in could not have shown the bias ("Fitting points against misfit") |
| 3 Dec | Readout time and distortion from the fit itself; the distortion tested; settings | the user: do what was left open, and a setting for everything built since 2 Dec | both are two more unknowns of the whole fit (`estimateCamera`, off): 17 Pro 2.0 to 2.4 ms and k1 about 0.01, SE about 4 ms and 0.006, as the scan. k1 = 0.012 on the 17 Pro: 0.3 to 0.8 cm nearer to ARKit on three recordings, the wrong sign 0.4 to 1.1 cm farther; misses its criterion by the rounding on one, no held-out recording, stays off. Six settings and three presets in the app ("Readout time and distortion from the fit itself") |
| 3 Dec | The app restructured | the user: clearer and easier, above all the advanced settings and the page after a recording; planned first | one Experiments screen instead of Variant tab, Compare sheet and Advanced list; a recording's page as verdict, map, four tiles, one action, grouped details; the 40 values as one line each in six groups with what was found, dependencies shown, details on a tap. A run now starts from what the standard runs with. Built and looked at in the simulator, not operated by hand, not on a phone ("The app restructured") |
| 3 Dec | ORB-SLAM3 ported to Swift | the user: take over what ORB-SLAM3 has and we lack, as a direct port to Swift, everything except what has no use; research project, GPLv3 | ORB extractor identical to the C++ on 158,192 keypoints; core in layers by multi-agent workflows, layers 0 to 2 bit-exact or within tolerance; reference runs of the C++ on EuRoC, TUM-VI, TUM RGB-D; ROS 2 bridge, fisheye model, OpenCV in Swift, depth PNG via ImageIO |
| 3-4 Dec, night | The app faster, switches per method | the user: exact speed-ups go in, anything that changes results is a switch per method, off by default | decode once and variants at the same time: identical bytes, pass 2 to 2.8x faster; time markers and timing.json; switches for small pictures from the decoder, compressed depth, vImage and GPU tracker |
| 4 Dec | ORB-SLAM3 core in Swift done | first workflow end to end | 8 of 8 recordings within the C++'s spread, deterministic; one bug found by review and fixed |
| 4 Dec | Compute during the recording | the user's idea | video in pieces: result byte-identical to the pass after, ready 0.4-0.9 s after the stop instead of 0.7-3.9 s (short recordings); ORB-SLAM3 same calls; C++ intrinsics bug across recordings found |
| 4 Dec | Bugs fixed | the user: every bug fixed | 5 of 6 fixed (principal point, GPU in the background, recorder races, semi-live robustness, crash-safe video); own result chaotic on long recordings under a 0.08 px change; 9559250e9a not ours |
| 4 Dec | Faster again, identical | the user's rule | half-rate lane during the recording (stop to result 4.7 s instead of 19.9 s on the longest), vDSP working image, parallel tracker, closed-form check in the odometry; pass about 1.4-1.8x faster again; one new GPU switch |
| 4 Dec | Renamed to PocketVIO (PhoneVIO since 7 Dec) | the user: everything, incl. bundle id, and the method's name | step 1: name, icon, bundle ids, target/scheme/module, texts, time markers; results identical; folders and paths in step 2 (`OPEN_ITEMS.md`, "The app's name inside its repository") |
| 4 Dec | Optimizer in the C++ order | the gate found the Swift Schur products summed in another order | user: adopt and renew the baseline; 411 optimizer calls and 19 loop-closing cases bit-identical to the C++; applied after the extensions workflow |
| 4 Dec | Why ORB-SLAM3 fails on 9559250e9a | it builds no map there | two real losses before the second inertial BA clear healthy maps, and fresh maps are cleared with 35 to 49 inliers where 50 are needed before IMU init; ORB-SLAM3 as published, not our recording |
| 4 Dec | Crashes only the port has | a trap in IMU preintegration with only stale samples | whole port audited: 1 reachable trap, 4 guards where the C++ reads past the end; one patch, regressions identical |
| 4 Dec | ADVIO's lens judged by ORB-SLAM3 | our method moved away from ARKit with the lens correction | ORB-SLAM3 does the same (about 4 % shorter with the lens); our pipeline is not at fault; ADVIO's ground truth is 63-92 cm from ARKit and cannot decide |
| 4 Dec | Recorder status, leaving mid-recording, names; defaults | two recorder bugs; names undecided; the user wants the best setting as default | status waits for the video; leaving keeps a readable recording; one place for method names; loop closing and whole fit on by default |
| 4 Dec | Relocalisation stall: a bug in ORB-SLAM3 | `||` instead of `&&` in MLPnPsolver's RANSAC loop | candidates retried for minutes to hours; fixed in the port (budget + 1 calls at most), longest relocalisation 40 ms, mono runs identical |
| 4 Dec | Every screen turns with the phone (iPhone Duo) | the user: no page may depend on portrait, landscape recording may be better; iPhone Duo resizes apps anyway | recording screen in two arrangements by window shape, picture turned by ARKit's display transform, gravity turn only where the screen did not turn; data unchanged; checked in the simulator; multi-camera capture designed, not built |
| 4 Dec, night | What other VIO systems and papers do that ours does not | the user: before our method gets a name, survey the other implementations and papers; the app keeps the name PhoneVIO | seven agents (VINS, OpenVINS/MSCKF, Basalt/OKVIS2/Kimera, HybVIO/DM-VIO/SVO/ROVIO, three paper topics); 24 candidates by building block in `OWN_VIO_SURVEY.md`. Checked: ADVIO's lens distortion (8 px at a corner at 240 rows) was ignored in every ADVIO number; its camera sits 7.6 cm from the IMU (lever arm, not modelled). Strongest new angles: a geometric gate in the tracker (five sources), points accepted by depth uncertainty instead of 2 deg, weights from the misfit reached. Nothing built |
| 4 Dec, night | ADVIO's lens | the survey found ADVIO's distortion (8 px at a corner at 240 rows) and the 7.6 cm lever arm unused in every ADVIO number; the user: fix it first | importer reads ADVIO's Kalibr file per batch (lens, camera-IMU transform, both focal lengths), turned into sensor orientation; ORB-SLAM3 configs in `runs/advio-15-lens*`; Swift checks undistort with `lens=1`. The lens fits the gyro better (rotation-only pairs, outer image 1.79 to 1.66 px), yet our method moves away from ARKit as the correction grows (9.9 / 9.7 / 15.4 / 19.9 cm for none / half / ADVIO's / self-calibrated, scale +0.2 to -5.8 %, fewer points): cause open, lens off by default in the checks; ORB-SLAM3 with the corrected config decides whether the judge or our pipeline is at fault |
| 4 Dec, night | The survey's cheap candidates, measured | the user: after the ADVIO fix, build the five candidates (judged against ARKit; see the next row for ground truth) | geometric gate, point by depth uncertainty, lever arm, weighted and shorter accelerometer stencils as switches (off: same bytes on 13 recordings); delay by exposure tested on existing data, not supported. Gate, depth uncertainty and lever arm within chance; the shorter stencil hurts the full pass; the stencils weighted by accelerometer noise help the live chain (4.36 to 4.07 cm, confirmed on five new seeds, 8.83 to 8.10 on the three long recordings), full pass level; off by default. The lever arm estimated on ADVIO is 8.4 cm against Kalibr's 7.6 cm (1.5 cm apart): the accelerometer equations are right, and the lever arm is not what keeps the path from ARKit |
| 4 Dec, night | Our own method against real ground truth | the user: judge against real ground truth, precision, return to start, correctness; ARKit only as information | EuRoC MH_01/V1_01 turned into our export (`eval/ground_truth`): 37.4 / 20.4 cm SE3 median of 5 seeds (live path with the scale fitted at the stop, wrong gyro axes in the tracker: corrected 22 Dec) against ORB-SLAM3's 7.1 / 3.5 cm; locally 3-4 cm per 10 s, so drift: ORB-SLAM3 re-observes old map points, our tracker does not. The noise weighting is within the spread here. The full pass with loop closing and the whole fit reaches 8.5 / 3.9 cm, as good as ORB-SLAM3 and steadier; the user: defaults as good as possible, so both are on by default now. TUM-VI room1 (fisheye added): 7.33 cm against ORB-SLAM3's 3.85, mostly 4.4 % scale. Map reuse in the live chain (candidate 11): level within the spread (MH_01 33.1 vs 37.4, V1_01 23.0 vs 20.4), 0.6 % of hints found, so off. The lever arm: with the accelerometer moved to the camera centre, 6.01 / 3.62 / 4.32 cm (MH_01, V1_01, room1), as good as ORB-SLAM3; put into the pass on 5 Dec: known 6.01 / 3.62 / 4.32, estimated (now the default) 6.28 / 4.59 / 4.31; settings under "Motion sensors" |
| 5 Dec | ORB-SLAM3 port: extensions finished, staging patches in | extensions stopped after round 2 (user: why so long); 7 review fixes; 9/14 inside the C++ range, 5 explained | four patches on the finished port, identical to the staging baseline |
| 5 Dec | The app runs ORB-SLAM3 as the Swift port | user: no C++ in the app | engine, reset, leak fixed, viewer; no C++ symbols; identical proofs |
| 5 Dec | The whole fit's progress line and Stop | the app phase: the progress stood still during the fit, most of the time after the tracking, and Stop did not reach it | a line per round on the page, the fit's share of the progress, Stop at the next round; results byte-identical; lower priority left out (efficiency cores) |
| 5 Dec, midday | The method's name | the app took "PhoneVIO" alone on 4 Dec; the method needed a name of its own before the App Store | "Our VIO" (section "The method's name") |
| 5 Dec, afternoon | Recording without ARKit | the user: the pipeline must not depend on ARKit, to be carried to other languages later; ARKit kept as the default option; one camera and a probe page first, then multi-camera; test phone an iPhone Pro with LiDAR; scripted project.pbxproj edit allowed | one frame-source interface, ARKit source (recordings byte-identical, argued from the code) and a camera-only source on AVCaptureSession (host clock, per-frame intrinsics, focus/exposure/white balance/format/rate/LiDAR depth, all written to `capture.json`); no pose of any kind in that mode; readers and Python import both (`ref_poses` None); probe page "Cameras of this phone"; `RECORDING_FORMAT.md`; builds and 55 tests pass; nothing recorded yet (no camera in the simulator), checklist `PHONE_TEST.md` |
| 5 Dec, evening | Our VIO's Swift code in the app, and the camera's rotation from the recording | two questions (whether the Python odometry is brought in line with the Swift one; where Our VIO's Swift code lives in the app) and one phone-specific assumption: the camera-IMU rotation came from the iPhone's known build | the app's Our VIO Swift code is copied in from its own source by `app/PhoneVIO/scripts/import_our_vio.sh`; the camera's rotation is estimated from the recording in the app, behind a switch per method, off; `src/phonevio/vio` stays the Python prototype of 27 Nov (closed 5 Dec) ("Our VIO's Swift code in the app ...") |
| 5-6 Dec | The plain port in the app | ORB-SLAM3 is the comparison method of the course, so it must be ORB-SLAM3 as published | options and speed-ups of our own that interim versions of the port had were removed again; the guards where upstream crashes, hangs or is undefined stay ("The plain port in the app") |
| 7 Dec | Checks of the plain port against upstream ORB-SLAM3 | the user: the checks must compare with normal upstream 4452a3c, not with a C++ build that had guards too | build recipe in the app (`scripts/orbslam3_upstream`), every check but atlas-files run once against it: the same results wherever upstream is defined; every difference is a guard or a listed deviation (crashes in `UpdateFrameIMU` and `ChangeParent(NULL)`, undefined reads); the open V1_01 frame-0 difference explained; recordings missing, so EuRoC substitutes and no stall cases ("Checks of the plain port against upstream ORB-SLAM3") |
| 7 Dec | Project structure cleaned up | the user: a clean structure, clean commit history, and clear what belongs to the course | app renamed to PhoneVIO in folders and Xcode project; unpushed history of both repositories in themed commits; leftovers removed ("Project structure cleaned up") |
| 10 Dec 2026 | App Store build without ORB-SLAM3 | ORB-SLAM3's authors did not agree to its use in the App Store | configuration Store in the app (Archive only): port and vocabulary left out; Debug/Release unchanged (app commit cc439b0) |
| 17 Dec 2026 | Report told from zero; pipeline details kept | the user: the report must show the starting point and each change with its reason; the ORB-SLAM3 port needs only two sentences; nothing of the removed team note on the pipeline may be lost | report rebuilt (start, six changes, method now, evaluation), 7 of 8 pages, readout correction described as off by default as in the code; `docs/PIPELINE.md` holds the laptop pipeline's thresholds, outputs and checks |
| 17 Dec 2026 | One command to compare methods on a recording; the lean app checked | the user: always be able to compare a recording against ORB-SLAM3 locally, also once the app no longer holds it; is the lean app really the same | `phonevio compare`; lean pass byte-identical to the full app on 8 recordings only with pre-roll off and `lowAngleBelow` back at 0; ORB-SLAM3 (native C++) loses 74f9 entirely |
| 18 Dec 2026 | Lean app: live map from the camera screen, computing during the recording on | the user: computing during the recording in and on by default; the live map runs from when the camera opens but is shown only from the record button, with the points seen again | both in `lean-submission` (PR 3); pass byte-identical on 8 recordings; replayed on the Mac, the pass from the lanes taken while recording gives the same bytes on 4 of 4; the join now keeps a piece's own HEVC parameter sets; after the stop the whole fit still takes most of the time |
| 21 Dec 2026 | Ground-truth gaps left out of the scores | Oscar: TUM-VI's motion capture has gaps, and scoring drew a straight line across them (room2: 10.5 to 2.35 cm without) | room1: Our VIO 4.3 to 2.0 cm, ORB-SLAM3 4.3 to 1.9; EuRoC unchanged (no gaps); `near_reference` in `bench.py`, `score.py`, `evaluate.py`; report updated |
| 21 Dec 2026 | The RPG toolbox's scores beside ours: 4-DoF ATE and relative error | the user: measure as the RPG toolbox and VIO papers do, not only SE3 and one-point drift | `bench` scores `ate4` and `rpe` beside the old ones; gravity of ORB-SLAM3's output fitted from its poses and the accelerometer; EuRoC/TUM-VI references now carry orientations; Our VIO pass MH_01 6.3 SE3 / 7.1 4-DoF cm, 0.78 % relative; Hilti checked, not downloaded |
| 21 Dec 2026 | Hilti handheld sequences, first runs | the user: Hilti as an extra benchmark, downloaded on their yes | `hilti_to_asl.py`, set `hilti`; exp14: Our VIO 4.1 cm SE3 / 5.5 4-DoF, ORB-SLAM3 port never initialises; UZH 2 (10 Hz camera): ours 117 cm with 210 map losses, port 15 cm |
| 22 Dec 2026 | Dataset videos one frame late, fixed | front-end work: the estimated camera delay came out at one frame (about -50 ms at 20 Hz, -72 to -98 ms on a 10 Hz sequence) | `make_recording.py` encodes without B-frames; dataset videos written again; delay estimate now -0.2 to +2.2 ms; scores on 20 Hz sequences about unchanged |
| 22 Dec 2026 | Live numbers on datasets corrected | the user: is it honestly a VIO if the good result comes after the recording? | `live_check` gave the tracker the iPhone's gyro axes on every dataset, and the bench's `live` column was the path with the scale fitted at the stop; both fixed. Strictly live, right axes: MH_01 50.1, V1_01 21.3, room1 105.8, exp14 68.1, UZH 316.8 cm; phone recordings, the app and the pass are unaffected; older live numbers on datasets marked |

## Dataset videos were one frame late (22 Dec 2026)

The camera delay that the pass estimates came out at one frame on every dataset: about -50 ms on
EuRoC and TUM-VI (20 Hz), and -72 to -98 ms on a 10 Hz sequence, where it was too far off.

Cause: `make_recording.py` encoded `rgb.mp4` with libx264's default B-frames. With B-frames the
mp4's edit list starts two frames into the track (0.1 s at the 20 fps of the file). The app's
`firstVideoFrameLost()` reads a start later than one frame as an old recording whose first frame
cannot be read, so it dropped the first row of `timestamps.txt`. Every picture was then paired
with the next row, one frame late. Phone recordings are not affected: they come from the app's
own writer.

Fix: `-bf 0` (no B-frames). The edit list now starts at 0.0, checked with AVFoundation. The
dataset videos in `code/runs` are written again: EuRoC MH_01, V1_01, TUM-VI room1, corridor1 and
corridor4. Each new video has as many frames as `timestamps.txt`, and the other files of the
recordings are byte-identical. The old videos are in `~/scratch/runs-backup-bframes`.

Our VIO pass, one run each, no forced delay. Estimated delay in ms, the old value in brackets;
SE3 ATE in cm: MH_01 +0.02 (-50), 6.8; V1_01 +0.43 (-49.5), 3.9; room1 +1.13 (-50), 1.7;
corridor1 -0.20; corridor4 +0.07. On 20 Hz sequences the scores stay about as before, because the
estimate had made up the frame. Earlier dataset runs that forced a delay must not be repeated on
the new videos.

## Open items (as of 1 Dec 2026)

Kept current: an item is struck from here when it is solved, with the section that solved it.

**Built, to be confirmed by a recording on the phone** (none was made with the builds since the fixes):
- Live frame rate back at about 30 per second (`guidance.csv`).
- No video frames dropped with LiDAR depth on (`camera.csv`, `dropped_frames`).
- Verdict on the result page, focus setting, map points in the camera view, depth overlay.
- Warm-up and pre-recording: their cost in memory and frame gaps on the phone.
- ARKit page, the line "Against ARKit" on both result pages, and the switch "Use ARKit as reference": built and checked on the Mac only up to the choice and the size ("ARKit as a reference", 1 Dec); the runs on the phone, their time and the memory of three ORB-SLAM3 runs are not confirmed.
- Recording without ARKit ("Recording without ARKit", 5 Dec): ARKit-mode recordings unchanged, the camera-only mode as a whole (clock, intrinsics, exposure, depth, focus and white balance held), the probe page's JSON; checklist in `results/capture_without_arkit_2026-12-05/PHONE_TEST.md`.
- Our VIO's copied-in Swift code ("Our VIO's Swift code in the app ...", 5 Dec) and the two switches "Camera turn from the recording" (Our VIO and ORB-SLAM3) have not run on a phone.

**Done on 5 Dec (evening):** the Python odometry is not brought in line with the Swift one: `src/phonevio/vio` is the prototype of 27 Nov and is not developed further here; the numbers of Our VIO come from the app's Swift. The camera-IMU rotation can be estimated from the recording in the app, behind a switch per method, off.

**Not solved:**
1. Full pass against live on the 17 Pro recordings ("Full pass against live: where it loses", 1 Dec). Found: in dim light the 480-row full pass broke into maps of 1-2 s, and a map that short got an arbitrary scale. Done: scale tie across maps (`segmentStepSigma` 0.15, default; neutral on the eight recordings), and the full pass now tracks with the live settings (74f9 60 to 40, 5027 154 to 99 cm). Open: confirm on new 17 Pro recordings against live at 30 fps; why 480 rows breaks up in dim light (noise refuted); why every second frame helps the 17 Pro but hurts advio-15; the loop's remaining gap (13.9 against 9.2 cm live at 14 fps).
2. The live camera delay estimate is about 14 ms off on the phone (switched off; the full pass's value is used). Very likely explained on 2 Dec: the pass's value held the video's lost first frame ("Every picture one frame late").
3. Frame gaps in recordings without depth (3-71 per recording): cause not shown, main thread suspected.
4. ORB-SLAM3's wrong-scale runs with young maps kept: withdrawn on 5-6 Dec, the app's plain port keeps no young maps.
5. ORB-SLAM3 time and memory on the phone. The 260-550 MB kept per run and the local mapping thread that sometimes did not stop belonged to the C++ build the app ran until 5 Dec; the port is sequential and kept 70-100 MB per run until its reference cycles were cut after each run. Open: time and memory of the port on the phone.
6. The limits behind the verdict (good / usable / not reliable) are first settings, to be tuned on real recordings.

**Not started:**
7. Loop closing for our own odometry.
8. Closed-loop check: first against last picture, to say whether the walk ended where it began.
9. UI refinement of the app: one page per recording, list, settings done on the branch `ui-refresh` ("One page per recording", 1 Dec), to be tried on the phone. Done there too on 1 Dec, night: the recording screen's buttons, the name "phonevio", advanced settings with a variant to compare, paths in one map, the video tied to the path. All of it waits for the phone.
10. Rooms in 3D instead of points: with LiDAR on, fuse the recorded depth pictures along the path; without LiDAR, dense depth from the video (larger).
11. The current build on the iPhone SE.
12. With ARKit as the reference our own odometry is tracked three times for three draws; tracking once and drawing three times would cost a fifth more instead of three times (needs a change in `RecordingPass.swift`).
13. A search over the tracker and odometry settings on all recordings for better defaults, each setting checked on recordings it was not chosen on.
14. Android: the reference is read from the poses in `odometry.csv`, so an app that writes ARCore's poses there gets the same page, comparison and switch.
15. Refining ARKit's path ("Refining ARKit's path with our own points", 1 Dec): a measure of truth is missing (recordings that start and end on a marked spot, a taped distance, or LiDAR depth in good light); the jump repair is unreliable; place recognition from ORB-SLAM3 and the port to the app are not started.
16. The size of our own path in near-darkness ("Fixing the three", 1 Dec): the cause is known (tracked points on the sensor's own pattern, which stay put in the image). Giving them up (`stuckBelow`, off) gives the right size on the darkest recording and a worse path, because nothing but the accelerometer then carries the position. Open: what carries the position through seconds without vision (a limit on how long, a speed held constant), and noise that is taken out before tracking (a dark frame, or the mean of neighbouring frames).
17. Choosing among several runs without ARKit: a score from the runs themselves (agreement between runs, reprojection error, the return-to-start distance), so that the choice is our own and may be used for numbers in the report. Depends on item 12 for its cost.
18. Loop closing ("Fixing the three", 1 Dec), in the app behind its own switch, off: recognises 0 to 2 places per recording; neutral against ARKit. Open: recordings that come back to a place more than once, to judge it at all; a description of points that survives a turned phone or another distance; orientation is not corrected; its memory on the phone is not measured.
19. `inertial=1` changed nothing in `final_check`, not followed up. `pathSide` and `pathSideWeak` (the balanced size fit, and the same only where few points fit) are in the code and off: the number of fitting points does not tell dark from bright.
20. More recordings, with a marked start and end: seven cannot show a third candidate setting beyond chance, and without a measure of truth neither loop closing nor the size can be judged except against ARKit.
21. The camera-IMU rotation from the recording ("Our VIO's Swift code in the app ...", 5 Dec; in the app behind a switch per method, off) passes its checks on EuRoC and on none of the hand-held iPhone recordings (too few pairs, turned about one axis, halves apart). Open: recordings turned about two axes, to see whether a phone recording can be trusted at all; whether a value per phone model is the better answer.

**Decided on 1 Dec:** everything is committed; repositories: `phonevio` (this one) and `phonevio-ios` (the app, its own repository with Stray Scanner's history, no longer a GitHub fork; the fork `scanner` stays only for the pull request to StrayRobots). ORB-SLAM3 was then built as a C++ library for iOS in a folder beside `code` and `app` (GPLv3); the app linked it until 5 Dec and now runs the Swift port. **Waiting for a decision:** which engine is the result of the project.

## Test set

Eight recordings, always evaluated together so that a change that helps one and hurts
another is seen.

| Name | Device | Motion | Reference |
|---|---|---|---|
| `advio-15` | iPhone 6s (ADVIO) | walking indoors, 19.4 m | ground truth |
| `9559250e9a` | iPhone 17 Pro | hand-held room walk, 9.6 m, turns up to 90 deg/s | ARKit |
| `76f5cdbb01` | iPhone SE | hand-held room walk, 6.4 m, turns up to 75 deg/s | ARKit |
| `iphone-lego1..3`, `iphone-pots1..2` | iPhone 15 Pro | circling an object | ORB-SLAM3 inertial |

Error measure: root-mean-square position error after a rigid alignment without scale
("metric error"), and the scale factor a similarity alignment would have chosen
("scale error"). Images are 640x480 at 30 Hz, IMU at 100 Hz.

## How the code does it (state of 1 Dec 2026)

The sections below explain each decision with its numbers. Comparing this log with the code
on 1 Dec showed that some details of how things are done, and most settings that were never
tested, were only in the code. They are collected here, so that the report and whoever
continues do not have to read the Swift for them. Values are the defaults. Pixels are at the
tracker's working height of 240 rows unless "at 480 rows" is said; the odometry states its
pixel limits at 480 rows and scales them (`referenceRows`). Files are in
`app/PhoneVIO/PhoneVIO/`. Since 5 Dec 2026 the method's files named below (tracker,
odometry, alignment, live odometry, loop closing, whole fit, the pass) are in
`app/PhoneVIO/PhoneVIO/OurVIO/` under the same names, copied in from the method's own
source by `app/PhoneVIO/scripts/import_our_vio.sh`; beside them the app keeps what reads the
recording and the settings ("Our VIO's Swift code in the app ...").

### Python and Swift are no longer the same

**State since 5 Dec 2026:** this stays so. `src/phonevio/vio/` is the Python prototype of
27 Nov and is not developed further here (closed 5 Dec); the numbers of Our VIO come
from the app's Swift (`final_check`).

Stages 1 to 3f describe the Python pipeline (`src/phonevio/vio/`). The phone runs a Swift
port of it since 28 Nov, and the changes to tracker, odometry and fit from 30 Nov on went
into Swift only (Python got the map export and the pieces from before the recording, not
these). Python's tracker and odometry are therefore the state of 27 Nov, and its numbers
are not those of the app:

| | Python (`FrontendConfig`, `VOConfig`) | Swift, app and `final_check` |
|---|---|---|
| Tracker height | 480 rows | 240 rows (the pass since 1 Dec too) |
| Triangulation angle | 1 deg | 2 deg |
| Accelerometer in the bundle adjustment | on (`inertial`) | off: the bundle adjustment only removes points (`baEvaluations` 1), metres come from the alignment afterwards |
| Points counted per part of the image | all | at most 2 per cell of 0.2 focal lengths |
| Scale tie across maps | none | 0.15 (`segmentStepSigma`) |
| Rejecting bad matches | geometric gate: essential matrix or homography, RANSAC, 1.5 px at 480 rows | median motion gate (below) |

### Tracker (`Guidance/LiveTracker.swift`)

- **Brightness normalisation.** Each image becomes `96 (I + 8) / (m + 8)`, clipped at 255,
  where m is the local mean. The +8 keeps the noise of nearly black pixels from being
  blown up without limit; it still lifts it, which is the sensor pattern found in "The size
  in the dark". Python takes m from a Gaussian (sigma 10 px at 480 rows), Swift from a box of
  19 x 19 px (`gainRadius` 9) through a summed-area table. The two spread alike (the box has
  a standard deviation of 5.5 px at 240 rows, 11 at 480). Corners are found on the original
  image, tracked on the normalised one.
- **Lucas-Kanade.** Window 15 x 15, 10 iterations, one level. The gradients are taken from
  the first image, so the 2 x 2 system is built once per point. A point whose window has too
  little texture is dropped (smaller eigenvalue of the gradient matrix under 0.002 per pixel,
  `minTexture`). Forward-backward limit 0.5 px; 4 px kept free at the border.
- **Where KLT starts.** At the gyro's prediction plus the motion the gyro did not explain for
  this point in the last frame, per second times the frame interval (`residual`). The gyro
  is read at frame time plus the camera delay (15 ms assumed); 600 samples are kept.
- **Bad matches.** The median of all points' motion left over after the gyro prediction is
  taken as the common motion; a point more than 10 px from it is dropped (a wrong match or a
  moving object; `outlier`). This replaces Python's geometric gate. It is cheaper and was
  never compared with it.
- **New corners.** Shi-Tomasi (Sobel gradients, 3 x 3 sums), threshold 0.01 of the strongest
  corner in the still empty part of the image, at least 7.5 px apart, up to 300 points, two
  candidates per free slot (`detectOver`). A new corner starts with the median unexplained
  motion of the existing points. It is verified by following it into the previous image,
  starting from where the gyro puts it there minus that motion, and back.
- **Counts for the hints.** A point is "established" after 0.3 s, "mappable" once its
  direction, with the rotation taken out, has changed by 1 deg.

### Odometry (`Odometry/Odometry.swift`; Python `vo.py` alike except as in the table)

- **Starting a map.** Two frames that share 40 tracks or more, with a median parallax of
  1.5 deg after the rotation is taken out. Translation direction by 2-point RANSAC; at least
  24 tracks (60 % of 40) must agree. Orientation of the second frame and the direction are
  then refined together (5 degrees of freedom) with the gyro as prior, and taken only if at
  least as many points fit afterwards; half of that orientation correction goes into the
  gyro bias. At least 20 points must be triangulated, else no map. The frames between the
  two are then located against the new points and add points of their own.
- **Which frames a new map starts from.** The frame of the loss, moved forward until it
  still shares 40 tracks with the current frame. The baseline between the two is not 1:
  before metres it is the speed of the last 30 frames before the loss times the time since,
  so a new map starts at about the old one's scale; in metres it is the distance the
  accelerometer carried. The first map of a recording has a baseline of 1.
- **Locating a frame.** Needs 12 points with a 3D position. RANSAC with 40 draws of 2
  points, the previous position counted as one more hypothesis; a point fits if its ray is
  within 2 px (at 480 rows) of the point; the score counts at most 2 fitting points per cell.
  Then four rounds of least squares weighted by 1/depth^2, with the fitting points chosen
  anew each round. Then orientation and position are refined together, the gyro rotation
  as prior (0.01 rad/s times the frame interval, plus 1e-4 rad), and 2 % of that orientation
  correction goes into the gyro bias (`biasGain`).
- **New points.** At every located frame, for tracks without a point: the newest keyframe
  in the window that saw the track and opens 2 deg with the current ray, else the first
  sighting. A third ray from the frame half way between is added if it saw the track. The
  point is kept if all rays are within 2 px of it.
- **Keyframes.** A frame becomes a keyframe if 20 frames have passed since the last one, or
  fewer than 60 % of the last keyframe's mapped points are still seen, or the median angle
  at those points between the two positions is over 2 deg.
- **Bundle adjustment.** Window of 8 keyframes; without the accelerometer the two oldest
  stay fixed (they set position and scale). Gyro prior between consecutive keyframes
  0.002 rad plus 0.002 rad per second. Keyframes that have left the window keep their
  observations of points still in it, with their poses fixed, so that the map's scale does
  not drift with every new window. Levenberg-Marquardt with the points eliminated first; at
  the default of one evaluation it removes the points that miss by more than 2 px and
  moves nothing.
- **When the map is lost.** Orientation from the gyro alone; position held, or in metres
  carried by the accelerometer from the last keyframe. What was seen in a frame is given up
  after 30 s.
- **Switching to metres** (only with the accelerometer in the bundle adjustment, i.e. in
  Python by default; in Swift off). Tried every 30 frames once 12 s have been located. Taken
  if the fit rests on 40 equations of the current map and gives a gravity of 9.3 to 10.3
  m/s^2 with its size free. The scale is the median of the fitted scale over the last second
  of the current map; the window is scaled as one piece, older frames take the fitted path;
  velocities from the positions 3 frames either side; accelerometer bias clamped to 0.1 m/s^2.

### Scale and gravity from the accelerometer (`Odometry/InertialAlign.swift`, `inertial.py`)

Equations over three frames with half widths of 0.5 and 1 s, each good to 1 cm. A scale
value every 3 s, allowed to change by 15 % between two; a gravity value every 4 s, allowed
to change by 1 m/s^2; accelerometer bias with a prior of 0.15 m/s^2. Across a gap between
two maps the velocity at each end (from the last or first 0.4 s of the map) must agree
within 0.03 m/s plus 0.15 m/s^2 times the length of the gap. Swift only: the scale tie of
0.15 across maps.

### While recording (`Odometry/LiveOdometry.swift`)

First fit of the scale after 4 s of located path, then every second, over the last 30 s.
A frame waits for its IMU samples, at most 45 frames, then goes ahead without them. A picture
of the map every 0.2 s. Camera delay estimated after 10 s within +-60 ms and applied from
3 ms on (switched off since 30 Nov). Across a lost map the shown position is carried for up
to 3 s from the velocity of the last 0.3 s. Before the recording frames flow out after
60 s, or 2 s before the frame the current map started from, in batches of 150.

### After the recording (`Guidance/RecordingPass.swift`)

Frames chosen by time at 30 per second; camera delay assumed 15 ms, estimated within
+-60 ms of it; each frame's own focal length; the pieces from before the recording read
first; a frame with a mean brightness under 12 counts as too dark. Rolling shutter: 15
candidates from -30 to +40 ms in steps of 5 ms.

### Loop closing (`Odometry/LoopClosing.swift`), what is not in "Four improvements"

A descriptor matches if at most 60 of its 256 comparisons differ and it is clearly better
than the second best (ratio 0.8). Corners described are at least 4 px apart. In the spread
of the drift, a position that was carried by the accelerometer instead of the map counts
with 0.1 m/s, and every step with at least 2 mm.

### Tools of the analyses

Scripts used for a section and not part of the package are kept in `code/eval/<section>/`:
`four_improvements/tools/`, `settings_search/`, `rolling_shutter/` and, copied from a
scratchpad on 1 Dec, `full_vs_live/tools/` (`diag.py`, `rpe.py`, `trackq.py`, `score.py`,
`ate.py`; see its README). Until 1 Dec `.gitignore` let only the first two into git, so
`rolling_shutter/` was never committed although its log entry says so.

## Stage 1: tracker (`frontend.py`)

**Reasoning.** Over one frame interval the gyro gives the rotation far more accurately than
the image can, and rotation causes almost all image motion of a hand-held phone. KLT has a
small basin of convergence, so it is started where the gyro says each point went. It then
only has to find the few pixels caused by translation.

**What is in it.** Shi-Tomasi corners, KLT with one pyramid level started at the gyro
prediction, forward-backward check (1 px), then a geometric gate (essential matrix or
homography, RANSAC, 1.5 px). The part of the motion the gyro did not explain is carried to
the next frame per point, because translation-induced motion changes slowly; without this
the prediction is wrong when circling a near object.

**Measured.** Median distance between prediction and KLT result 0.2-0.9 px.

## Stage 2: visual odometry (`vo.py`)

**Reasoning.** With the rotation known from the gyro, every remaining problem is linear in
position: a ray d towards a point X from position p satisfies `d x (X - p) = 0`.

- translation direction between two frames: 2 points instead of 5, so RANSAC needs far
  fewer samples;
- position of a frame from mapped points: 2 points;
- triangulation: a 3x3 linear system.

**What is in it.** Keyframes, a sliding-window bundle adjustment over the last keyframes,
coasting through frames without enough mapped points, and a new map segment when tracking
is lost.

**Changes made to reduce restarts**

| Change | Why |
|---|---|
| New points are triangulated at every frame, not only at keyframes | in a turn points leave the image before the next keyframe |
| Orientation is refined against the image with the gyro as prior | the integrated gyro drifts by degrees within seconds |
| Gyro bias is estimated online from that refinement | see next paragraph |
| Two-view start refined in 5 degrees of freedom | the linear start is sensitive to small rotation errors |

**Finding: the stored gyro bias is wrong.** The bias in `calibration.json` comes from
comparing gyro and image motion in the self-calibration. Steady sideways motion looks like
rotation there. Subtracting it doubled the orientation drift against ARKit (SE: 1.70 deg/s
instead of 0.80 deg/s). The odometry therefore uses the raw gyro and estimates its own bias,
which stays below 0.007 rad/s. Open: whether the same wrong bias hurts the ORB-SLAM3 path.

**Rolling shutter.** An optional per-row correction of the rays exists (`readout_s`). A scan
of the readout time from -30 to +30 ms showed no clear effect on the test set, so it is off.

**Result.** Restarts: 17 Pro 4 -> 2, SE 8 -> 1, ADVIO 1 -> 0. Object scans agree with
ORB-SLAM3 to 1.2-1.8 cm with scale freed.

## Stage 3: scale and gravity from the accelerometer (`inertial.py`)

**Reasoning.** The accelerometer measures `f = R^T (p'' - g) + b`. With the visual
trajectory `p_vo` known up to a scale s, the quantity
`s * p_vo - (double integral of R f) + (double integral of R) b - g t^2 / 2`
is linear in time. Its second difference over three frames is therefore zero, which gives
equations that are linear in scale, gravity and bias, with no velocity unknowns.

**What had to be added, each after a measured failure**

| Assumption that failed | Measured | Replacement |
|---|---|---|
| gravity direction constant in the odometry frame | fit rejected itself, 0.2 m residual; orientation tilt drifts 2-9 deg | gravity piecewise linear in time, node every 4 s |
| one scale per map segment | scale +11 % / +26 %; visual scale drifts 40 % in 10 s (17 Pro), x5 during a fast turn (SE) | scale piecewise linear in time, node every 3 s |
| segments independent | short segments -36 % / -80 % | velocity must be continuous across a gap, which ties the scales together |

Gaps between segments are bridged by integrating the IMU with a constant-acceleration
correction so that position and velocity meet on both sides.

**Result (default pipeline)**

| Recording | Metric error | Scale error |
|---|---|---|
| ADVIO-15 | 0.145 m (0.7 % of path) | -1.4 % |
| 17 Pro | 0.141 m (1.5 %) | +14.0 % |
| SE | 0.195 m (3.1 %) | -9.9 % |
| lego1 / lego2 / lego3 | 1.4 / 1.8 / 1.6 cm | +0.5 / +2.8 / -0.8 % |
| pots1 / pots2 | 1.4 / 2.4 cm | +0.5 / -1.8 % |

For comparison, ORB-SLAM3 inertial on ADVIO-15: 0.161 m metric (scale 10 % off), 0.049 m
with scale freed. Its trajectory shape is better than ours; our scale is better there.

## Stage 3b: accelerometer inside the bundle adjustment (`VOConfig.inertial`)

**Reasoning.** Fitting scale afterwards cannot stop the visual scale from drifting in the
first place. With velocity per keyframe, gravity and accelerometer bias as unknowns in the
bundle adjustment, the IMU constrains consecutive keyframes directly:

    p_j = p_i + v_i dt + g dt^2 / 2 + R_i (alpha - A b)
    v_j = v_i + g dt + R_i (beta - B b)

**Failures on the way**

| Symptom | Cause | Fix |
|---|---|---|
| scale x7 to x18 on 17 Pro | the robust loss of the solver treated IMU terms as outliers | robust loss on image residuals only |
| bias ran to 0.8 m/s^2 | bias is not observable in a 1 s window | absolute prior of 0.1 m/s^2 |
| default pipeline changed (ADVIO 0.62 m) | the loss change also touched the vision-only path | original loss when not inertial |

**Result (window of 8 keyframes).** ADVIO 0.125 m, 17 Pro 0.156 m, SE 0.124 m, object scans
2.2-6.0 cm. Better on the SE, equal on ADVIO and 17 Pro, worse on the object scans.

**Decision.** Off by default (changed in stage 3f). The window covers about 1 s, which holds too little
accelerometer information to fix scale; what was learned is forgotten when a keyframe
leaves. Next step: keep that information as a prior (marginalisation).

## Stage 3c: tracker at fast turns

**Starting belief.** Above 45 deg/s the tracker loses 20-60 % of its points per frame,
probably from motion blur.

**Measurement 1: at which stage are points lost?** Nearly all losses are at the
forward-backward check, not in KLT itself. Split by age: points detected in the previous
frame survive only 24-75 %, older points 86-97 %. In fast turns up to a third of all points
are new, because points leave the image quickly.

**Measurement 2: speed, or change of speed?** Motion blur only changes a point's appearance
when the blur changes. Survival of established points, by rotation speed and by its change
between two frames, split into image centre and the 40 px next to the border:

| Rotation speed | Centre | Border zone |
|---|---|---|
| below 30 deg/s | 98-99 % | 88-94 % |
| 45-60 deg/s | 97-98 % | 84-86 % |
| above 60 deg/s | 96-97 % | 80-82 % |

No dependence on the change of speed was found.

**Conclusion.** The starting belief was wrong. Motion blur costs about 2 percentage points.

**Measurement 3: does fixing those two help the odometry?** Two fixes were built: a new
corner is kept only if KLT can follow it into the previous image and back (`verify_new`),
and points near the border get a second try with a small window (`edge_win`). Per-frame
survival went up (SE above 45 deg/s: 83 % -> 92 %), but the number of points that had been
tracked for 10 frames or more did not (17 Pro, fast turns: 80 -> 73). The odometry needs
exactly those points. So these two losses were real but not what empties the map.

**Measurement 4: what happens at the moments the map is lost?** Looking at single frames
around a loss showed something the averages had hidden: on individual frames the tracker
loses more than half of all points at once, while the frames before and after are fine
("bursts"; 17 Pro 28 frames, SE 42, ADVIO 6, object scans 0-5).

| Recording | What the burst frames show | Cause |
|---|---|---|
| 17 Pro | every third frame, each a few grey levels brighter than its neighbours | brightness changes between frames; KLT assumes a point keeps its brightness |
| SE | three episodes of 5-20 frames looking at a white wall and a plain table top | nothing to track |

Ruled out on the way: frame timing (stamps exactly 33.3 ms apart, gyro prediction off by
only 1-3 px), video compression (the HEVC stream alternates large P and small B frames
with period 4 at 60 Hz, which cannot give period 3 at 30 Hz), rolling shutter.

**Fix for brightness: `gain_sigma`.** Every image is divided by its own local mean
(Gaussian, 10 px) before tracking; corners are still detected on the original image.
Bursts on the 17 Pro: 28 -> 8; together with `verify_new`: 4. On the SE `verify_new`
removes the bursts as counted (42 -> 0) because untrackable corners on the blank wall are
no longer accepted, but there is still nothing to track there.

**What cannot be fixed in the tracker.** A view without texture. This is a property of the
scene, so it is handled in two other places: the accelerometer carries the position across
(stage 3), and the app warns the person while recording (see "Live guidance").

### How results are compared from here on

The same recording gives different errors when a few points change, because the RANSAC
steps draw different samples. Measured over five random seeds with nothing else changed:

| Recording | Metric error, mean +- spread over seeds |
|---|---|
| ADVIO-15 | 14.4 +- 1.0 cm |
| 17 Pro | 12.9 +- 1.7 cm |
| SE | 15.0 +- 5.3 cm (6.5 to 19.7) |
| object scans | 1.3-2.1 cm, each +- 0.1-0.2 |

A single run is therefore not enough to judge a change: on the SE a difference under 5 cm
means nothing. All comparisons below are means over five seeds (`VOConfig.seed`). The
single-run comparisons of stage 3b above were made before this was known and are repeated
below.

**Result of stage 3c (default pipeline, mean over five seeds)**

| Tracker | ADVIO | 17 Pro | SE | object scans | mean of all eight | mean of the worst seed |
|---|---|---|---|---|---|---|
| as in stage 3 | 14.4 cm | 12.9 cm | 15.0 cm | 1.3-2.1 cm | 6.3 cm | 7.3 cm |
| + brightness normalisation | 11.7 cm | 12.2 cm | 12.0 cm | 1.2-2.3 cm | 5.5 cm | 6.2 cm |
| + verified new corners | 12.2 cm | 10.1 cm | 10.0 cm | 1.3-1.9 cm | 5.0 cm | 6.5 cm |

Scale error on the 17 Pro: +12.2 % -> +5.3 %. Both fixes are now the default
(`FrontendConfig.gain_sigma = 10`, `verify_new = True`). The tracker takes 10 ms per frame
instead of 5 ms (the Gaussian blur).

## Stage 3d: why the map is lost while the tracker is healthy

**Observation.** On the 17 Pro the odometry loses its map at 10.4 s for 1.3 s, in every
seed, although the tracker holds 290 of 300 points there.

**Measurement.** Per frame: points tracked, and of those how many have a 3D position.

| Frame | 300 | 304 | 308 | 312 |
|---|---|---|---|---|
| tracked | 299 | 300 | 297 | 290 |
| with a 3D position | 170 | 106 | 59 | 10 |

The phone turns at 30-45 deg/s almost on the spot. Points leave the image as usual, but
their replacements are never seen from a second place: without a baseline their rays stay
parallel and they cannot be triangulated (1 degree of parallax is required). The map runs
empty and the odometry has to start a new one, whose scale it cannot know.

**Conclusion.** This is the limit of a single camera, not a defect: a point seen from one
place has no depth. It has two consequences. The accelerometer has to carry position and
scale across (stage 3 and 3e). And the person recording can avoid it by moving the phone
sideways while turning, which is what the app now says (next section).

**Why the restart took so long.** A new map needs 40 tracks with a median parallax of 1.5
degrees between two frames. Traced frame by frame after the loss at frame 312:

| Seconds after the loss | 0.1 | 0.5 | 1.0 | 1.3 | 1.8 |
|---|---|---|---|---|---|
| median parallax since the loss | 0.07 deg | 0.40 deg | 0.58 deg | 0.67 deg | 0.58 deg |
| tracks still shared with that frame | 253 | 250 | 249 | 228 | 56 |

The phone really did not move sideways for more than two seconds. The restart is slow
because the motion gives nothing to restart from, not because of a defect.

**But the loss itself was marginal.** At the frame of the loss 10 points had a 3D position
and 12 are required, while 280 further tracked points were just short of the 1 degree of
parallax needed to triangulate them; about 130 of them passed it within the next half
second. Two thresholds decide this, and both were chosen, not derived:

- `min_pose_inliers = 12`. With the rotation known a position needs 2 points.
- `tri_parallax_deg = 1.0`. With rays good to about 1 px (0.13 degrees) a point triangulated
  at 1 degree has its depth to 13 %, at 0.5 degrees to 26 %. For locating the next frames
  from nearly the same place the depth matters little.

Tested below ("Earlier triangulation").

## Live guidance in the app

**Requirement.** While recording, the app should say when something is going wrong, and
distinguish "still fine, but getting close" (warning) from "it broke" (error). Shown by
default, with a setting to switch it off.

**Reasoning.** What decides whether the odometry works is how many tracked points it can
place in 3D, because it locates every frame against those (it needs 12, and 40 to start a
new map). Rotation speed alone does not decide it: the object scans reach 100-200 deg/s
without any loss (the object stays in view), while the 17 Pro lost its map at 32 deg/s.
So the app has to measure the points themselves, which means running the tracker on the
phone.

**What was built** (`app/PhoneVIO/PhoneVIO/Guidance/`)

| File | What it does |
|---|---|
| `LiveTracker.swift` | the tracker of `frontend.py` in Swift, at 320x240: gyro-predicted Lucas-Kanade, brightness normalisation, verified new corners. Per point it also keeps the direction of the first sighting; once the direction, with the gyro rotation removed, has changed by 1 degree the point counts as "mappable". No dependencies. |
| `GuidanceMonitor.swift` | the rules below |
| `LiveGuidance.swift` | feeds frames and gyro, shows the banner (yellow / red), the "Hints on/off" button (stored, on by default), writes `guidance.csv` into the recording |
| `scripts/guidance_check/` | command line tool that runs the same two Swift files on an exported recording |

This is also the first part of stage 4 (the odometry on the phone): the tracker is ported.

**Rules**

| State | Condition | Shown |
|---|---|---|
| before the first map | fewer than 60 mappable points so far | nothing; after 3 s of motion a hint |
| warning | fewer than 60 mappable points for 0.2 s while moving | yellow |
| error | fewer than 25 for 0.1 s while moving; stays until there are 40 again | red |
| at rest | image motion under 0.7 px per frame and under 5 deg/s | never starts a message |

The message names the cause: turning at 45 deg/s or more ("Turn more slowly"), fewer than
100 points tracked at all ("Few details in view"), otherwise points are tracked but not
seen from a second place ("Move the phone sideways, not only turn it"). Messages stay for
1.5 s so they can be read. There is no vibration, because the accelerometer being recorded
would measure it. Nothing is required at the start of a recording.

**Checks**

1. *Does the Swift tracker see what the offline tracker sees?* Points tracked for 10 frames
   or more, per frame, on the eight recordings: correlation 0.83-0.96, similar means
   (e.g. 17 Pro 141 against 159). Two differences had to be removed first: the corner
   threshold must be relative to the strongest corner in the still empty part of the image
   (as OpenCV does with a mask), otherwise one lamp in a dark room rules out all other
   corners; and one pyramid level is better than two at this resolution.
2. *Does "mappable" follow the odometry's own count of points with a 3D position?*
   Correlation per recording 0.5-0.8 on seven recordings and none on lego3, where both stay
   high throughout. Through the map loss above: odometry 170 / 106 / 59 / 10, live 182 /
   157 / 91 / 20.
3. *Do the messages come at the right moments?* (`guidance_check` on the eight recordings)

| Recording | What the odometry did | What the app would have shown |
|---|---|---|
| 17 Pro | map lost at 10.4 s and 22.9 s | red at 10.5 s ("turned on the spot") and 22.9 s ("turned too fast"); red again at 12.5 s, where the restarted map was down to 40 points; yellow at 6.3 s (blank view) |
| SE | no loss, three weak stretches | three times yellow (blank wall, fast turn), never red |
| ADVIO | no loss | once yellow, in a dark stairwell |
| five object scans | no loss | nothing |

**Limits of this check, stated plainly.** The thresholds were set on the same eight
recordings they were checked on, and those contain only two real map losses. The app has
not been run on a phone yet: it builds for iOS, and the tracker was run on recorded frames
on a Mac (about 8-12 ms per frame there). `guidance.csv` in every new recording holds what
was measured and shown, so the rules can be checked against the offline odometry on new
data. What the live check cannot see are failures inside the odometry that do not show in
the points; that needs the odometry itself on the phone (stage 4).

**Build note.** Without compiler optimisation the tracker takes 477 ms per frame instead of
10 ms (measured on the Mac). The Debug configuration of the app is therefore set to compile
with optimisation, and if the tracker still needs more than 50 ms per frame for a second the
app shows no messages and labels the button "Hints n/a".

## Stage 3e: memory for the inertial bundle adjustment

**Starting belief (from stage 3b).** Tight coupling is not better because the window of
about 1 s forgets what the accelerometer said once a keyframe leaves.

**What was built**

1. *Inertial prior* (`inertial_memory`, function `advance_inertial_prior`). When the oldest
   keyframe leaves, its accelerometer term and the old prior are reduced to a Gaussian on
   velocity, accelerometer bias and gravity at the next keyframe (marginalisation: the two
   accelerometer equations are linear in these, so this is exact), then widened by the
   random walk of bias and gravity. It replaces three fixed, uncorrelated step priors.
   Test: `test_inertial_prior_carried_to_the_next_keyframe`.
2. *Scale prior* (`scale_step_sigma`). With only the oldest keyframe fixed, the window can
   rescale freely about it without changing any image residual, so the scale the camera
   had carried was thrown away at every bundle adjustment. The prior holds the longest
   already estimated distance in the window to 1 % per bundle adjustment.

**Result (metric error, mean over five seeds, improved tracker of stage 3c)**

| Recording | Loose (default) | Tight as in 3b | Tight with memory and scale prior |
|---|---|---|---|
| ADVIO-15 | 12.2 cm, scale -0.9 % | 13.4 cm, +1.3 % | 13.3 cm, +5.4 % |
| 17 Pro | 10.1 cm, +5.3 % | 21.3 cm, +17.9 % | 23.7 cm, +25.0 % (9.9 to 49.5) |
| SE | 10.0 cm, -7.7 % | 7.1 cm, -4.6 % | 8.4 cm, +6.8 % |
| lego1 | 1.4 cm, +0.9 % | 2.2 cm, +3.9 % | 2.0 cm, +3.9 % |
| lego2 | 1.4 cm, +2.2 % | 3.6 cm, +8.6 % | 3.5 cm, +10.6 % |
| lego3 | 1.3 cm, -1.5 % | 3.6 cm, +3.1 % | 3.3 cm, +2.6 % |
| pots1 | 1.5 cm, -0.8 % | 2.5 cm, +1.6 % | 2.1 cm, +0.5 % |
| pots2 | 1.9 cm, -0.5 % | 3.6 cm, +1.8 % | 3.4 cm, +3.0 % (3 seeds) |
| mean / mean of worst seed | 5.0 / 6.5 cm | 7.2 / 8.4 cm | 7.5 / 11.2 cm |

**The starting belief was wrong.** Memory does not help. Tight coupling is better only on
the SE and worse everywhere else, with or without it.

**What the numbers show instead**

1. *The scale is biased, not noisy.* In both tight variants the trajectory is too large on
   7 of 8 recordings. The loose default has no such bias (5 negative, 3 positive).
2. *The bias is there from the start.* The odometry switches to metres after about 6 s
   with the scale that `inertial.align` finds on the frames so far. That scale, compared
   with the true scale of the last seconds before the switch:

   | Data used | Error on the eight recordings |
   |---|---|
   | first 6 s | +7.0, +7.7, +4.2, +5.8, +7.3, +6.1, -0.9, +3.0 % |
   | first 12 s | +0.7, +0.8, -1.8, +4.2, -3.5, -0.7, -6.0 % (one failed) |

   After the switch the tight bundle adjustment holds the scale steady, including this
   error: on the object scans the final scale errors (+3.9, +8.6, +3.1, +1.6, +1.8 %) follow
   the errors at the switch (+5.8, +7.3, +6.1, -0.9, +3.0 %). The scale prior makes it hold
   even more firmly, which is why it does not help.
3. *The shape gets worse where vision is precise.* With the scale freed, the object scans
   are at 2.0-3.6 cm tight against 1.2-1.9 cm loose. Between two keyframes 0.13 s apart
   the accelerometer terms are trusted to about 1 mm, the same order as what the camera
   gives on these recordings, so accelerometer errors (tilt, bias) bend the trajectory.
4. *Re-fitting one scale over the whole tight trajectory afterwards* corrects in the right
   direction on six recordings by 1-3 %, but is wrong by 11 % on ADVIO. Not a remedy.

*Why is the 6 s estimate too large?* Partly the scale model. The estimate is the last
value of a piecewise linear scale (a value every 3 s, free to change by 15 %), which has
data on one side only. On the same 6 s of data:

| Scale model | Mean error | Mean absolute error | Too large on |
|---|---|---|---|
| value every 3 s, step 15 % (as used) | +5.0 % | 5.3 % | 7 of 8 |
| value every 3 s, step 3 % | +2.8 % | 3.5 % | 5 of 8 |
| one scale | +2.0 % | 3.7 % | 6 of 8 |

A stiffer model halves the bias. The rest is not explained: lego1 and lego2 stay at +5 %
and +10 % with a single scale, although the whole recording gives +0.9 % and +2.2 %.

**First-principles reading.** Over 0.1 s the camera measures the change of position better
than the accelerometer does; over many seconds the accelerometer knows scale and gravity,
which the camera cannot. Tight coupling in a short window asks the accelerometer for the
first and gets little of the second. The loose design asks each sensor for what it is good
at, which is why it wins here.

**Decision at this point.** `inertial_memory` and `scale_step_sigma` are kept in the code,
tested and off. For `inertial` see stage 3f, which follows from finding 2.

### Earlier triangulation (follow-up to stage 3d)

**Question.** Does triangulating at 0.5 degrees of parallax instead of 1 degree prevent the
marginal map loss, and is the result better?

**Result (default pipeline, five seeds).**

| | 1.0 degree (default) | 0.5 degrees |
|---|---|---|
| 17 Pro: maps needed / frames located by vision | 4.0 / 94.6 % | 2.2 / 98.7 % |
| ADVIO / 17 Pro / SE | 12.2 / 10.1 / 10.0 cm | 14.7 / 11.5 / 21.1 cm |
| object scans | 1.3-1.9 cm | 1.4-2.1 cm |
| mean / mean of worst seed | 5.0 / 6.5 cm | 6.9 / 8.2 cm |

**Conclusion.** It does prevent losses, but points with less parallax have poorer depth and
that costs more accuracy than the avoided restarts gain. Not adopted. Not tried: lowering
the threshold only while the map is about to run out.

**Fewer points required to locate a frame** (`min_pose_inliers` 6 instead of 12, three
seeds): mean 5.2 cm against 5.0 cm, 17 Pro 3.0 maps instead of 4.0. No difference beyond
the spread between seeds. Not adopted.

## Stage 3f: switching to metres later

**Reasoning.** Finding 2 of stage 3e says the tight version starts from a scale that is
about 5 % too large because it is taken from 6 s of data, and that 12 s of data give an
unbiased one. So: wait for 12 s (`metric_min_s = 12`).

**First attempt and what it exposed.** On seven recordings this removed the bias. On the
17 Pro the odometry never switched to metres and the result was meaningless (16 m error):
the waiting time was counted from the start of the current map, and that recording loses
its map twice within 12 s. Two changes:

- the waiting time counts all time with a position from the map, over all map segments;
- if the odometry never switches, the result is put in metres by the alignment of stage 3
  (`pipeline.run_own_vio`), so there is always an answer in metres.

**Result (metric error and scale error; five seeds, last column three)**

| Recording | Loose (default) | Tight, switch after 12 s | ... with memory and scale prior |
|---|---|---|---|
| ADVIO-15 | 12.2 cm, -0.9 % | 10.8 cm, -0.3 % | 13.6 cm, +4.9 % |
| 17 Pro | 10.1 cm, +5.3 % | 11.8 cm, +6.9 % | 12.5 cm, +6.1 % |
| SE | 10.0 cm, -7.7 % | 6.8 cm, -3.1 % | 7.2 cm, +2.1 % |
| lego1 | 1.4 cm, +0.9 % | 1.6 cm, +1.1 % | 1.5 cm, +1.1 % |
| lego2 | 1.4 cm, +2.2 % | 1.4 cm, +2.1 % | 1.3 cm, +1.9 % |
| lego3 | 1.3 cm, -1.5 % | 1.3 cm, -0.8 % | 1.2 cm, -0.8 % |
| pots1 | 1.5 cm, -0.8 % | 2.2 cm, -0.3 % | 1.6 cm, -0.2 % |
| pots2 | 1.9 cm, -0.5 % | 1.9 cm, -0.7 % | 2.0 cm, -0.3 % |
| mean / mean of worst seed | 5.0 / 6.5 cm | 4.7 / 5.9 cm | 5.1 / 6.2 cm |

The one-sided scale bias of stage 3e is gone (4 negative, 4 positive). Tight coupling is
now clearly better on the two longest hand-held recordings (ADVIO, SE), a little worse on
the 17 Pro and equal on the object scans. Note that the object scans last 13-16 s, so with
a switch after 12 s most of each is still the loose result; the comparison there says
little.

Memory and scale prior still do not help on top: they hold the scale more firmly, which
makes the longest recording (ADVIO) worse.

**Status.** With the late switch, tight coupling is ahead of the loose default on the mean
(4.7 against 5.0 cm) and on the worst seed (5.9 against 6.5 cm), at twice the time for the
bundle adjustment. The differences on the 17 Pro (+1.7 cm) and pots1 (+0.7 cm) go the other
way; the one on the 17 Pro is inside its spread between seeds (2.6 cm). `inertial` was still
off by default at this point.

**Decision (27 Nov 2026).** `inertial` is now on by default. Reasons: ahead on the mean and
on the worst seed, and the one-sided scale bias is gone. Accepted costs: twice the time for
the bundle adjustment, and the 17 Pro result 1.7 cm worse (inside its seed spread). The
loose result is still available with `--set inertial=0` and remains the fallback whenever
the odometry never switches to metres. In the tables above, "Loose (default)" means the
default at the time of the measurement. The new default was run once more through
`scripts/eval_own_vio.py` and gives the same numbers as the table (4.7 / 5.9 cm).

## Reproducing the numbers

    uv run python scripts/eval_own_vio.py tight
    uv run python scripts/eval_own_vio.py loose --set inertial=0

Five seeds on the eight recordings in `runs/`, results in `eval/<label>/summary.txt`.
`phonevio.vio.pipeline.run_euroc(<run>/euroc)` gives the trajectory of one recording.
The live guidance is checked with `app/PhoneVIO/scripts/guidance_check` (build line in
its `main.swift`).

**The accelerometer weight** (`accel_sigma` 0.1 instead of 0.03, three seeds): mean 6.6 cm,
ADVIO 25.2 cm. Trusting the accelerometer less makes the tight version worse, so finding 3
of stage 3e (it bends the trajectory) is not what limits it. 0.03 stays.

## Live guidance, part 2: warning before it fails

**Requirement (user, 27 Nov 2026).** The value of an own app is that nobody makes a
recording that later does not work. So the app should not report at the point of failure,
but guide the person early enough that the failure does not happen.

**How much lead time do the current rules give?** Time from the first yellow message to
the red one, for the three red states in the test recordings: 0.0 s, 0.0 s and 0.1 s. The
number of mappable points collapses within 0.3 to 0.5 s (17 Pro: 211 at 9.9 s, 20 at
10.4 s), so a threshold on that number cannot warn early, whatever its value.

**Tried: a signal that should lead.** A point has to stay in view long enough to be seen
from a second place. Time in view = image width / image motion (mean over 0.5 s).

| | hand-held with losses (17 Pro) | object scans without any problem |
|---|---|---|
| share of frames with under 1.5 s in view | 31 % | 0.2 % to 25 % |
| lead before the three red states | 0.0 s, 0.0 s, 1.0 s | - |

It does not separate the cases (circling an object also moves the image fast, and is fine)
and leads in one of three. Not used.

**What was done instead**

- A bar at the top edge, always visible while hints are on, shows the number of mappable
  points (full at 120, green / yellow / red). The reserve is visible while it shrinks, not
  only once a threshold is crossed.
- The hints already run before the record button is pressed, so a plain view or a start
  without sideways motion shows before the recording begins.
- Every red message says how to recover.

**Open, and what it needs.** A real early warning needs a predictor of the collapse, and
three red states in eight recordings are too few to find one. Every recording made with
the app now logs the tracker's numbers (`guidance.csv`); recordings in which the red state
occurs are the data for this.

## Recording in landscape (27 Nov 2026)

**Observation.** The app is used in portrait, but the stored video plays sideways. Reason:
the sensor is mounted in landscape and ARKit hands out its picture unrotated; the app
stores it as it comes (so the stored intrinsics fit) and only turns the preview.

**Reasoning.** Holding the phone in landscape changes nothing in the stored data or in the
pipeline. It may still help: the picture is 4:3, so the wide side (about 60 degrees instead
of 47) is then horizontal, and most motion in a recording is horizontal (panning, walking
around an object). Points should stay in view longer, which is what runs out in the two
failures of stage 3d. This is expected, not measured.

**What was built.** The recording screen now works held either way, in the manner of the
system camera: the screen stays in portrait, so the camera picture is right without any
change to the renderer, and only the texts and buttons turn to face the person (banner and
reserve bar along the upper long edge of the picture; fps, time and "Hints" button turned
and moved into the strip beside it). How the phone is held is taken from the accelerometer
(smoothed gravity, decided only when clearly on one side), not from the system's
orientation, so it also works with the rotation lock on. `guidance.csv` has a new last
column `orientation`: `portrait`, `landscape` (top of the phone to the left, stored video
upright) or `landscape_flipped` (video upside down; no difference to the odometry).

**Not decided.** Whether to only hint at landscape or to require it. To be decided from
paired recordings: same scene and motion, once in portrait and once in landscape,
including a pan; compared on mappable points in `guidance.csv` and on the odometry result.

**Not verified.** Built for iOS only. The direction in which the texts turn follows from
the axis conventions and has not been seen on a device.

## App: memory on long recordings, fixed focus (27 Nov 2026)

Two points taken from the Stray Scanner issue tracker (PR 9, issue 10), read-only.

**Memory.** PR 9 (Feb 2025, not merged) says the app crashes after a few minutes because
frames pile up in the encoder. Reading the code as it is now:

- The pile-up it describes is already prevented upstream: since April 2026 at most three
  frames wait for encoding and further ones are dropped (`encodingSemaphore`).
- What still grew or was held without need, now removed: a list of every camera pose that
  was appended to and never read (64 bytes per frame), and the last frame kept whole,
  with its image, only to read its intrinsics at the end.
- Found on the way: the accelerometer and gyro handlers ran on a queue that allows several
  at once, while they share the pairing of samples and the IMU file. That is a data race
  (possible mangled lines in `imu.csv`), not a memory problem. The queue now runs one
  handler at a time.
- The live tracker holds a fixed amount (one small image, 600 gyro samples).

This is from reading the code; memory was not measured, since it only shows on a device.
So that it can be measured, each recording now gets `camera.csv`, one line per second with
the memory the system counts against the app. A recording of 5-10 minutes shows whether
it stays flat.

**Focus and exposure.** With autofocus the lens moves during a recording and the focal
length with it. The app now holds the focus while recording (button "Lock focus", on by
default; also "Lock foc+exp" and "Lock off"). Decisions:

- The lens is held where autofocus left it when the recording starts, not put at a preset
  distance. Nothing to set up, and close objects are sharp as well as rooms. If the camera
  is still adjusting at the start, the lock waits for it, 1.5 s at most.
- Exposure is not held by default: a fixed exposure fails when the light changes along the
  way (room to window), and the tracker already copes with brightness changes (stage 3c).
- Automatic settings come back when the recording stops.
- `camera.csv` also logs lens position, exposure time and ISO once per second.

**Dropped frames.** The limit of three waiting frames means a frame is left out when the
encoder is behind. That is the right trade (a missing frame is a gap of one interval that
the gyro-predicted tracker bridges; growing memory ends the recording), but it happened
silently. Measured from the timestamps of the three raw phone recordings on disk: 1 frame
missing in 3294 (none in the two used for evaluation). Those were made without the live
tracker, which now shares the processor, so `camera.csv` also counts dropped frames.

**Not verified.** Built for iOS only. Open until seen in a recording: whether ARKit keeps
the lock for the whole recording, and whether its reported intrinsics (per frame in
`odometry.csv`) are then constant. Needs iOS 16; on older systems the button is hidden.

## The process end to end (28 Nov 2026)

Target: install the app, record with hints that say in the moment when something is off,
get the result. Two gaps closed.

**The own odometry was not reachable.** `phonevio run` meant ORB-SLAM3 in Docker (image
build of 20-25 minutes); the own pipeline existed as a function and an evaluation script.
Now `phonevio run <recording> --engine own` (also `receive --engine own`) goes from the
raw recording to plot and viewer with no Docker and no setup. Checked on the raw 17 Pro
recording: 66 s in total for 26 s of video, 10.2 cm against the phone's tracker, the same
as in the evaluation. The default engine is still `orbslam3`, by the standing decision
that it stays the graded demo until the own one has beaten it on a fair comparison.
The result also prints what the app logged, if present (`applog.py`): warnings and losses
with time and cause, how the phone was held, whether the focus stayed put, frames left
out, memory. Tried on sample files only; no recording from the device has these logs yet.

**How long to record.** The odometry fixes its scale after 12 s of located frames (stage
3f); a shorter recording comes out with a scale a few percent off, and nothing said so.
The app now counts the seconds in which at least 40 mappable points are in view, from the
start of the recording, and shows "Keep recording: n s more for the scale", then "Scale
ready". It informs and does not block: stopping early is allowed. The tracker and the
rules are reset when the recording starts, because the odometry sees the recording only.
A summary after the recording was considered and dropped: the information is of use while
one can still act on it.

Check against the offline odometry (time at which it switched to metres, one seed):

| Recording | Offline switch | App says ready |
|---|---|---|
| ADVIO-15 | 12.1 s | 13.0 s |
| 17 Pro | 17.4 s | 13.7 s |
| SE | 12.8 s | 12.5 s |
| lego1 | 12.0 s | 14.0 s |
| lego2 | 12.0 s | 12.4 s |
| lego3 | 12.0 s | not within 13.2 s (11.9 s counted) |
| pots1 | 12.0 s | 12.3 s |
| pots2 | 12.0 s | 13.2 s |

On six recordings the app is 0.3-2 s late, which is the safe side. On the 17 Pro it is
3.7 s early: that recording loses its map, and the odometry then needs time to build a new
one, which the count does not model. Known limit; to be revisited with recordings that
contain losses.

**Frame rate (question, no change).** ARKit world tracking delivers at most 60 frames per
second. 120 or 240 would need AVFoundation instead of ARKit, at lower resolution and
without ARKit's pose as reference. Not pursued: stage 3c showed the losses do not come
from too much motion between frames, and the live tracker already uses only every second
frame.

## The map on the phone, stage 1 (28 Nov 2026)

**Goal.** See the result, including the 3D map, on the phone. Three stages were laid out:
(1) the Mac computes and the phone shows, (2) the phone computes after the recording,
(3) the phone computes while recording. This is stage 1; it reuses what exists and its
viewer carries over to the later stages.

**What the map is.** The points the odometry triangulated and kept through bundle
adjustment (`VOResult.points`, now with the track of each point in `point_ids`). It is a
sparse map: corners and edges, not surfaces. A dense model without LiDAR would need a
separate reconstruction step on top of the poses and is not part of this.

**Changes.**
- `vio/pipeline.py`: `map_cloud` gives the points in the frame of the trajectory, with the
  image brightness at each point and the time it was first seen. When the bundle adjustment
  worked in metres, that frame is the odometry's own. When the scale came from the
  alignment afterwards (piecewise), one similarity transform is fitted and the map is only
  given if it fits within 5 % of the path's extent. `write_ply` writes `map.ply` (MeshLab,
  CloudCompare, Blender).
- `viewer.py`: a 3D panel on top. One finger or the mouse turns, two fingers or the wheel
  zoom, double tap resets. Points appear as playback reaches the time they were first seen.
  "Up" comes from the accelerometer's gravity estimate; the grid lies at the floor (2nd
  percentile of point height, never above the path). Points further from the path than the
  98th percentile or 6 times the median distance are left out. No library, still one file.
  The page now also has a one-column layout for narrow screens.
- `webrec/server.py`, `index.html`, `cli.py`: `phonevio receive` serves the viewer of a
  finished run at `/viewer?id=...`, and the phone's upload page shows "Open the 3D view".

**Checks.**
- 17 Pro recording, own engine: 6924 map points, 216 left out as far outliers, viewer
  2.5 MB, total 68 s (unchanged).
- Gravity: "up" of the map, turned into the phone tracker's frame, is (-0.014, 0.999,
  -0.052); ARKit's vertical is (0, 1, 0). About 3 degrees apart.
- `receive --engine own` (not run before): a recording uploaded over HTTP as the phone does
  is processed and the viewer comes back with the map (HTTP 200, 2.5 MB). 35 tests pass.
- Rendered in headless Chrome at desktop size only. Touch control on a real phone not yet
  tried.

**Open.**
- ORB-SLAM3 runs get no map: its map points are not exported from the container.
- `receive --once` exits right after the run, before the phone can fetch the result.
- The app has no upload button; the phone uploads through the browser page, where picking
  the files of a Stray Scanner folder is awkward.
- Points are grey; colour would need the original video frames.

## The odometry on the phone, stage 2 (28 Nov 2026)

**Goal.** The phone computes the result itself after a recording (stage 2 of "the map on
the phone"). That needs the pipeline in a language the app can run. Chosen: Swift with
Foundation and simd only, no library. Reasons: the tracker of the live hints is already
written that way, the same files compile into a command line tool on the Mac, so every
part is checked on the recorded data against the Python version before it goes near a
phone, and the app build stays free of third-party code.

**Order of work.** The riskiest unknown first, each part checked on its own:

| Step | Question | Check |
|---|---|---|
| 2a | Is the phone's tracker good enough as the front end? | its tracks into the Python odometry |
| 2b | Does the Swift odometry match the Python one? | both on the same tracks |
| 2c | Does the whole phone chain match? | phone tracker into Swift odometry |
| 2d | App: run after a recording, show path and map | on the phone (not started) |

All numbers below: eight recordings, five seeds, error in metres as they come out (rigid
alignment, no scale freed), mean over recordings / mean of the worst seed.

**2a. Phone tracker into the Python odometry.** `LiveTracker` got stable point ids and a
`tracks` accessor; `scripts/track_dump` (app repo) writes them; `eval_own_vio.py
--tracks-dir` reads them.

| Front end | Result | Time per frame (Mac) |
|---|---|---|
| Python (OpenCV), 480 rows | 4.7 / 5.9 cm | - |
| Phone tracker, 480 rows | 5.2 / 6.0 cm | 12 ms |
| Phone tracker, 240 rows (as in the live hints) | 5.8 / 7.4 cm | 4 ms |

The phone tracker is close enough at full resolution. After a recording there is no need
to work at half resolution.

**2b. The odometry in Swift.** `app/PhoneVIO/PhoneVIO/Odometry/`: `Maths.swift`
(rotations, 3x3 eigenvalues, Cholesky, Levenberg-Marquardt, seeded random numbers),
`Odometry.swift` (vo.py), `InertialAlign.swift` (inertial.py), `Pipeline.swift`; 1530 lines.
`scripts/vio_check` runs it on a EuRoC folder and a tracks file; `scripts/eval_swift_vio.py`
evaluates it like the Python one. The bundle adjustment is written out: analytic
derivatives for the image residuals (checked against finite differences: equal to three
decimals), points eliminated first (Schur complement), numeric derivatives for the few
gyro and accelerometer terms.

First result on the Python front end's tracks: 5.9 / 6.6 cm against 4.7 / 5.9 cm, with a
scale error of +5 to +7 % on two object scans that Python does not have. Finding the
reason, in the order tried:

1. *Is the alignment port wrong?* The Swift odometry's output through the Python alignment
   gives the same error to 0.1 cm as through the Swift alignment. The alignment is exact.
2. *Where do the two odometries part?* Map start identical (173 points, 1.11 degrees of
   correction, same frame). The orientations then separate by 0.3 to 1 degree at each
   keyframe: in the bundle adjustment.
3. *What does each bundle adjustment do?* Swift: cost 404 -> 69 on the first window, the
   newest keyframe moved by 9 % of the baseline. Python: cost 387 -> 387. scipy's optimiser
   reaches its cap of 12 evaluations in 100 % of the windows of that recording, mostly
   without an accepted step; with a cap of 60 it still stops at the cap in 89 %.
   **The Python bundle adjustment mostly takes no step. What it does do every time is
   remove the points that no longer fit the window.**
4. *Is the converging Swift bundle adjustment wrong, or is converging worse?* Derivatives
   are right (see above), the gyro prior holds (its cost stays below 12). Variants:

| Swift odometry, Python tracks | Loose (alignment afterwards) | Tight |
|---|---|---|
| bundle adjustment to convergence (12 evaluations) | 6.4 / 7.6 cm | 5.9 / 6.6 cm |
| + 8 older keyframes held fixed as anchors | 6.6 / 7.4 cm | 7.0 / 8.2 cm |
| + rolling shutter correction, 20 ms | 10.7 / 12.1 cm | 9.5 / 10.5 cm |
| 5 evaluations | - | 5.6 / 6.0 cm |
| 2 evaluations (one step) | 6.0 / 6.8 cm | 6.3 / 7.8 cm |
| no bundle adjustment at all | 5.3 / 6.8 cm | - |
| **point removal only (1 evaluation)** | **4.8 / 6.0 cm** | 6.7 / 9.1 cm |

So a bundle adjustment that converges makes this odometry worse, and the scale error on the
object scans appears with the first step it takes. Why is not settled. What is ruled out:
wrong derivatives, a loose gyro prior, points drifting for lack of older views (anchors),
and the rolling shutter at the nominal 20 ms. Still open: the residuals stay at 0.5 to
0.8 px after convergence, which is systematic, so the model misses something (candidates:
the true readout time, the time offset, lens distortion, drift of the tracks themselves).

**Decision.** Default of the Swift odometry: point removal only, metres from the alignment
afterwards. It matches the Python result (4.8 / 6.0 against 4.7 / 5.9 cm) and takes 0.4 s
per recording on the Mac, where Python takes about 50 s.

**2c. The whole phone chain** (phone tracker into Swift odometry, defaults):

| Tracker resolution | Result | ADVIO | 17 Pro | SE | object scans |
|---|---|---|---|---|---|
| 480 rows | 4.7 / 5.4 cm | 12.7 | 5.7 | 11.6 | 1.1-2.0 cm |
| 240 rows | 5.1 / 6.9 cm | 12.8 | 10.2 | 7.8 | 1.3-2.5 cm |
| Python pipeline, for comparison | 4.7 / 5.9 cm | 10.8 | 11.8 | 6.8 | 1.3-2.2 cm |

The code that will run on the phone is level with the Python pipeline on these recordings.
Time on the Mac for a 25 s recording: about 9 s tracking at 480 rows plus 0.4 s odometry.

**What this says about the Python pipeline.** Its "tight coupling" result (4.7 cm) and its
"loose" result (5.0 cm) both rest on a bundle adjustment that rarely moves anything. The
tight variant does move velocities, bias and gravity, since those start far from their
optimum. Not changed here; the Python default stays as evaluated. Worth a separate look:
whether the Python odometry is equally good, and ten times faster, with the optimiser
call replaced by the point removal alone.

**Limits.**
- Same eight recordings as everything else; nothing here was tried on new data.
- The thresholds and the choice "point removal only" were picked on these recordings.
- Run on the Mac only. Time and memory on a phone are not measured.
- The app still needs: frames from the recorded video instead of PNG files, the time offset
  between camera and IMU (the Mac estimates it per recording; the app assumes 15 ms), and
  the screen that shows the result (2d).

## The odometry while recording, stage 3 (28 Nov 2026)

**Goal.** The phone computes while it records, and shows path and map as they grow.

**What had to change.** Three things stood between the odometry of stage 2 and a live one.

1. *Frames one at a time.* `Odometry` took a finished recording. It now also takes frames
   as they come (`addGyro`, `add`); `run()` is a loop over the same step. Check: the eight
   recordings give the same numbers as before to the last digit (5.1 / 6.9 cm on the
   240-row tracks).
2. *Memory.* The odometry kept what was seen in every frame, about 25 kB per frame, which
   is some 400 MB after ten minutes. It now gives that up after 30 s (`keepSeconds`); a
   point not placed in 3D by then starts again. Check: no change in any of the 40 runs.
3. *Metres without the whole recording.* The fit of scale and gravity (`inertialAlign`)
   builds a dense system whose size grows with the square of the recording's length. Two
   uses, one function (`inertialAlign(frames:)` on a range):
   - while recording, the last 30 s are fitted about once a second, on a queue of its own;
   - at the end, a recording longer than 90 s is fitted in pieces of 60 s with 15 s on
     either side, joined by their steps (`inertialAlignPieces`). Check with pieces made
     small on purpose (8 s with 6 s on either side): 5.1 / 6.1 cm, against 5.1 / 6.9 cm in
     one piece.

Because the bundle adjustment only removes points (stage 2), a pose is never changed after
its frame. So the live path differs from the final one only in scale and in how gaps are
bridged.

**The live scale.** A fit is taken over when it rests on at least 40 equations of the
current map and gives a gravity of 9.3 to 10.3 m/s^2 with its size left free. First try:
the fitted scale at the newest frame. That is the value with the least data behind it; it
was off by up to 77 % against the final scale. Taken instead: the median of the fitted
scale over the current map's part of the window, off by up to 16 % on the same run.

**Check on the Mac** (`app/scripts/live_check`): a recording is replayed image by image
through the phone's tracker and `LiveOdometry`, the IMU arriving in between, as on the
phone. Five seeds, eight recordings (`eval/swift_live_240`, `swift_live_480`):

| | Result at the end | Shown live | First scale |
|---|---|---|---|
| Tracker at 240 rows (as in the app) | 5.0 / 6.3 cm | 11.7 cm | after 6 s |
| Tracker at 480 rows | 4.6 / 5.5 cm | 10.0 cm | after 6 s |

"Shown live" is the path at the scale known when each frame came in. Per recording at 240
rows: object scans 1.5-2.9 cm (as good as the final result), ADVIO 16 cm, SE 17 cm, 17 Pro
50 cm. The 17 Pro recording loses its map three times; live, the position is held across
such a stretch, where the final fit carries it by the accelerometer. Live scale against
the final one: median 1-3 % on the object scans, 5-15 % on the other three.

**Cost** (Mac, per frame): tracker 4 ms at 240 rows (12.5 ms at 480), odometry step 0.5-0.9
ms (longest 31 ms), live fit 3-30 ms on its own queue, picture of the map up to 2.4 ms.

**Long recordings.** Made by replaying a recording forwards and backwards (gyro mirrored
in time). This tests time, memory and drift; the scene is the same each pass, and the
odometry does not recognise a place it has seen.

| Replay | Length | Path | Memory peak | Final fit | Back at a known place, off by |
|---|---|---|---|---|---|
| lego1 x 22 | 5.3 min | 145 m | 75 MB | 2.0 s | 45 cm (0.3 % of the path) |
| pots1 x 40 | 9.8 min | 311 m | 98 MB | 2.9 s | 83 cm (0.3 %) |
| ADVIO x 12 | 10.3 min | 238 m | 119 MB | 4.8 s | 4.2 m (1.8 %) |

Memory includes the tool's own image decoding. The cost per frame stays as in the short
runs. Drift grows evenly with the path: there is no loop closure.

**Camera delay.** The app assumes that a frame's timestamp is 15 ms behind the IMU clock.
The Mac estimates this per recording (17 Pro 15.1 ms, SE 20.3 ms). Replays with the image
times shifted on purpose (`eval/swift_live_variants`):

| Error in the delay | -20 ms | -10 ms | 0 | +10 ms | +20 ms |
|---|---|---|---|---|---|
| Result | 15.2 cm | 12.5 cm | 5.0 cm | 6.9 cm | 16.0 cm |

So 10 ms wrong costs 2 to 7 cm. This is the largest known risk of the phone's own result.

**In the app.**
- `LiveGuidance` feeds `LiveOdometry` with the tracker's points and the IMU while a
  recording runs, also with the hints switched off.
- `MapView` (Core Graphics): path, map points, camera, scale bar; gravity down. One finger
  turns, two zoom, double tap resets, a tap switches between a 150 pt corner view and the
  full picture. A red frame while the map is lost.
- On stop, a result view covers the screen: the map from the final fit, path length,
  points, share of frames located, number of losses. `phone_vio/trajectory.txt`,
  `map.ply` and `summary.json` (with the times measured on the phone) go into the
  recording's folder. Frame times in `trajectory.txt` are those of the recording.
- `guidance.csv` has one more column, `odometry_s`.

The views were drawn in the iOS simulator from replayed recordings
(`app/scripts/map_render`) and looked at: the 17 Pro recording shows the door frame
upright, so the direction of gravity is right.

**Decision.** Live, the tracker stays at 240 rows. The hints were tuned on it and are
being tested on the phone now; 480 rows is better (4.6 against 5.0 cm) but takes three
times as long per frame, and that time is not measured on a phone yet.

**Limits.**
- Nothing here ran on a phone. The app builds; whether it keeps up at 30 frames per
  second, and what it costs in battery and heat, is not known.
- Touch control of the map and the layout in landscape were not tried.
- Same eight recordings as everything before.
- No loop closure and no return to an old map after a loss: a new map starts.
- Live, a loss of the map is not bridged by the accelerometer.

**Next.**
1. Install and record: `phone_vio/summary.json` then holds the times on the phone, and
   `phonevio run` on the same recording gives the Mac's result to compare with.
2. Estimate the camera delay on the phone, as the Mac does (gyro against image motion).
3. With time to spare on the phone: tracker at 480 rows.

## Preview and full result apart (28 Nov 2026)

**Goal.** The live view only has to be good enough to guide. The result that is kept is
computed after the recording, without the limit of keeping up with the camera.

**How.** `runRecordingPass` (app, `Guidance/RecordingPass.swift`) reads the finished
recording back as the Mac does: `rgb.mp4` through the system's video decoder, frame times
and intrinsics from `odometry.csv`, the IMU from `imu.csv`. Then: tracker at 480 rows on
30 frames per second, camera delay estimated from the tracks, odometry, fit in pieces.
`scripts/final_check` runs the same function on the Mac.

**A correction to the numbers above.** The Mac check tools (`track_dump`, `live_check`)
read the exported images through a colour conversion that turned the values into light
intensities (gamma 2.2 undone). The phone uses the camera's values as they are. Found
because the pass over the stored video gave different tracks from identical images
(difference 0.3 grey levels). The conversion is now a named option (`linear`), off in the
tools by default, and measured on its own (`eval/swift_brightness`, live chain, final
result, five seeds, eight recordings):

| Tracker | Values as stored | Turned into light |
|---|---|---|
| 240 rows | 5.9 / 6.9 cm | 6.0 / 7.5 cm |
| 480 rows | 5.9 / 7.3 cm | 4.3 / 5.7 cm |

So the live chain as the app runs it stands at 5.9 / 6.9 cm, not at the 5.0 / 6.3 cm
reported for stage 3 (that number, like 4.6 / 5.5 cm at 480 rows and the 2c table, was on
converted images). At 480 rows the conversion is worth 1.6 cm, most of it on the 17 Pro
recording (16.3 to 6.9 cm); the five object scans do not change. Why it helps there is
not understood. The spread between runs that should be alike (5.0 and 6.0 cm at 240 rows,
both on converted images, one through the system's conversion and one through the power
law) says that differences under 1 cm on these eight recordings are not resolved.

**Decision.** Full pass: 480 rows with the conversion. Preview: 240 rows, values as stored
(no gain, and the hints were tuned on it).

**Camera delay** (`Odometry/CameraDelay.swift`). The turn between frames 66 ms apart that
explains the tracks best gives the camera's rotation rate; the delay is the shift at which
the gyro agrees. Mounting known, bias taken out, Huber weights. Taken over when the two
rates correlate above 0.6 and both halves of the recording agree within 4 ms.

| Recording | App's estimate | Mac's estimate |
|---|---|---|
| 17 Pro, stored recording | 16.8 ms | 15.1 ms |
| SE, stored recording | 18.8 ms | 20.3 ms |
| Exports (delay already applied; should be 0): ADVIO, 17 Pro, SE | 0.6, 1.9, -1.2 ms | |
| Exports of the object scans | 0.8 to 8.0 ms, four of five refused as untrustworthy | |

Within 2 ms of the Mac where there is enough rotation. On the object scans the camera
turns little and the estimate is poor; the check refuses most of those, and the assumed
15 ms is used then. One (lego3, 3.8 ms off) was accepted.

**The full pass on stored recordings** (`eval/swift_final`; only two of the eight
recordings exist the way the app stores them):

| | 17 Pro | SE |
|---|---|---|
| Full pass, own delay estimate | 8.4 cm | 15.9 +- 4.3 cm |
| Full pass, 15 ms assumed | 7.4 cm | 13.3 +- 4.8 cm |
| Full pass, Mac's delay | 7.4 cm | 10.6 cm |
| Preview chain (240 rows) | 12.4 cm | 12.0 cm |
| On every frame (60 per second) | 13.7 cm | 11.6 cm |
| At 720 rows (settings scaled, not tuned) | 15.2 cm | 14.0 cm |

Tracking takes 12 to 15 ms per frame on the Mac, about 10 s for a 25 s recording; the
odometry and the fit 0.4 s. The delay estimate shows no gain here: both phones are within
5 ms of the assumed value, and the SE numbers vary by 4 to 5 cm from seed to seed. Its
purpose is a phone or an exposure where the delay is elsewhere (10 ms off cost 2 to 7 cm
in the replay); that case is not in the data. 60 frames per second and 720 rows are worse
as tried and were dropped.

**In the app.**
- After a recording the result view shows the preview at once, then a progress bar while
  the full pass runs on the stored video; the full result replaces the preview. "Done"
  stops the pass.
- The page of a stored recording has "Path and map on this phone": the same pass on any
  recording, also old ones.
- Files in `phone_vio`: `live_trajectory.txt`, `live_map.ply`, `live_summary.json` from the
  preview (frame times); `trajectory.txt`, `map.ply`, `summary.json` from the full pass
  (times on the IMU clock, with the delay used and the time each stage took).

**Limits.**
- Nothing ran on a phone. How long the full pass takes there is not known.
- The full pass against the preview rests on two recordings with a large spread; over all
  eight (through the exports) it is 4.3 against 5.9 cm.
- The stored-recording page always computes anew; it does not load an earlier result.
- Recordings where the app stored fewer frames than the camera delivered (lower fps
  setting) were not tried.

## Export of the phone's result, coloured map (28 Nov 2026)

**Colour.** The full pass takes each track's colour from the frame it is first seen in
(colour planes of the decoded video, BT.709 full range). `map.ply` carries red, green,
blue per point and the result view draws them. Looked at on the 17 Pro recording: the
wooden door comes out in wood tones. The preview stays without colour.

**Export.** The result is stored once (`phone_vio/trajectory.txt`: time in ns, position,
quaternion x y z w, in the first camera frame; `map.ply`). Files in other formats are made
from it when asked for (`Odometry/ResultExport.swift`), so a result computed earlier can
be exported in any format.

One export page (`Views/ExportView.swift`), reached from "Export" on a recording's page
and from the share button of the result view. It replaces the app's "Share" button.

| Choice | Options | Default |
|---|---|---|
| What | Result, Recording (video, intrinsics, frame times, IMU, logs, as stored), Everything | Result, or Recording if the phone has no result |
| Format of the path | TUM, EuRoC CSV, KITTI | TUM |
| Advanced: Z axis up | on: z against gravity, x along the horizontal part of the first viewing direction, y left, origin at the first pose; off: first camera frame as computed | on |
| Advanced: others | path in all three formats; map also as PCD, as XYZ; include the preview's result | off |

The map is always PLY, in the same world as the path. A `README.txt` in the zip states
what was written and the conventions. With "Recording" the stored files are hard-linked
into the export, so the video is not copied a second time before packing.

**Decision: z up by default.** Tools and people expect it, and a path whose axes are those
of a tilted first camera frame is hard to read. The stored result stays in the first
camera frame, so nothing is lost and the choice is made at export.

Check (`scripts/export_check` on the result of `final_check` for the 17 Pro recording):
- TUM, EuRoC and KITTI agree with the stored path to rounding.
- Z up: the stored direction "up" lands on (0, 0, 1) to 1e-8, the first pose at the
  origin, its viewing direction in the x-z plane, step lengths unchanged, map and
  orientations turned consistently (5e-5 m, 2e-7).
- The page was drawn in the iOS simulator and looked at.

Not checked: opening the files in evo, CloudCompare or PCL (none installed here); the
share sheet and the packing on a phone.

**Installed** on the 17 Pro (28 Nov 2026, evening): preview, full pass, export.

## ORB-SLAM3 on the phone (28 Nov 2026)

**Goal.** The established engine on the phone as well, next to our own odometry, so both
can be run on one recording there.

**Where.** ORB-SLAM3 was built as a C++ library for iOS in a folder beside `code` and `app`
(it is under the GPLv3, and whatever links it is too). Its README held the build, the list of
changes to upstream and the measurements; it is not kept in the course repositories, and the
numbers that matter are in this log. The app linked the library until 5 Dec and now runs the
Swift port ("The app runs ORB-SLAM3 as the Swift port").

**How.** ORB-SLAM3 at the commit the Docker image uses, compiled with Xcode's compiler for
the phone, the simulator and the Mac. Left out: the viewer (Pangolin), saving the map to a
file (Boost, OpenSSL). Added: a C interface for Swift, and a binary form of the vocabulary
(49 MB and 0.1 s to load, against 145 MB and 5 s). Nothing of the SLAM itself is changed.

**Checks on the Mac.**

| | Result |
|---|---|
| Mac build against Docker, lego1 | paths differ by 0.9 cm |
| Simulator build (called from Swift) against Docker, lego1 | 2.2 cm |
| ADVIO against ground truth, Mac build | 4.9 cm (Docker run on file: 16.1 cm) |
| As fast as possible against the recording's pace (lego1, ADVIO, pots1) | 1.0 / 6.5 / 1.4 cm against 1.6 / 8.3 / 1.9 cm, in 40 % of the time |
| App's pass on a stored recording, SE | 6.8 cm over the 4 s it covers (114 to 120 poses of 648 frames) |
| App's pass on a stored recording, 17 Pro | no map, as in Docker; reported, not a crash |

Two runs of ORB-SLAM3 differ by a centimetre or two (threads, random sampling), so these
are agreement within its own spread, not equality. Tracking: 11 to 17 ms per frame.

**In the app.** "ORB-SLAM3 on this phone" on a recording's page runs it on the stored
video (`Guidance/OrbSlamPass.swift`) and shows path and map in the same view. Files:
`phone_vio/orbslam3_trajectory.txt`, `orbslam3_map.ply`, `orbslam3_summary.json`; the
export page includes them. The camera delay is the one our own full pass measured for the
recording, if it ran, else 15 ms. ORB-SLAM3 writes device poses in a world that starts at
its first keyframe; the app turns them into camera poses, takes the map points in the
same frame, and gets "up" from the accelerometer along the path.

**Limits.**
- Installed on the 17 Pro, not yet run there; time and memory on a phone unknown.
- On the two hand-held recordings we have in the app's format, ORB-SLAM3 covers 4 s of
  22 s (SE) and nothing (17 Pro). That is ORB-SLAM3 on these recordings, on any platform.
- The app is now GPLv3 when built with the framework. Without the built framework the
  button is absent, but the project file references the framework, so the build needs it.

## Both engines after a recording, settings (28 Nov 2026)

The result view has one page per engine ("Own odometry", "ORB-SLAM3"), chosen at the top.
A page shows the engine's result, its progress, or a "Compute now" button.

- After a recording: the preview of our own odometry at once; then the full pass, then
  ORB-SLAM3, one after the other (`ResultCoordinator`; both are heavy, two at once would
  slow each other down).
- Settings on the information page, "After a recording": "Compute the full result" and
  "Run ORB-SLAM3", both on by default. Off: the page offers the button instead.
- A recording's page keeps its two buttons; each opens the same view on that engine's page
  and starts it.

Looked at in the simulator with one engine (preview with button, progress). The page with
both engines was not drawn there (the renderer is built without ORB-SLAM3). Installed on
the 17 Pro; not run on it.

## ORB-SLAM3: Docker against the native builds (28 and 29 Nov 2026)

The full tables were in the README of the C++ build (sections "Builds compared" and "Why runs
differed"), which is not kept in the course repositories; the numbers that matter are below.

**Question.** The port runs the same code as the Docker image. Does it give the same
results?

**Measured.** Six recordings, ten runs each, Docker, Mac build and iOS build in the
simulator (180 runs, none failed). With ground truth (ADVIO): 11.2 cm Docker, 9.4 cm Mac,
9.6 cm simulator, no difference (rank test p = 0.27, 0.19). On the object scans, measured
against an earlier Docker run: Docker 0.3 to 1.0 cm, native 0.8 to 1.6 cm.

**Found.** The native builds started their path earlier and differed from run to run;
Docker repeats exactly. Cause: ORB-SLAM3 samples its RANSAC from the process-wide
`rand()`, which on macOS and iOS is also drawn from by other code. Ruled out on the way:
image reading, the binary vocabulary, thread sleep timing, the OpenCV version (built
against 4.5.4), unset memory. Fixed with a generator of ORB-SLAM3's own that reproduces
Linux's sequence; the first map now repeats.

**Settled.** The port's prepared sources, compiled with GCC on Linux, build Docker's first
map (507 points): the changes of the port do not alter the computation. Against the Mac
the first frame already differs in the positions of its features (same count, 6093, same
number of matches, 677, other checksum). What is left is rounding that differs between
compilers, processors and builds of OpenCV, which ORB-SLAM3's thresholds turn into a
different first map. Not an error of the port.

**For the report.** Three things worth telling: (1) ORB-SLAM3 is not deterministic and a
single run says little, so builds are compared by distributions; (2) a shared random
generator made the same code behave differently on another platform, found by printing
per-frame numbers until two runs first differed; (3) a wrong lead on the way (`mFastInit`)
was caught because the fix changed nothing; (4) compiling the port's sources on Linux
separated "the port changed something" (no) from "the platform rounds differently" (yes).

## Five additions before the phone tests (30 Nov 2026)

Asked for together: a walk-through of the README, the distance between start and end in
the app, stored results instead of recomputing, the camera delay for the live chain,
carrying the position across a lost map while recording, and the build comparison of
ORB-SLAM3 once more with the generator fix. Also a switch for ORB-SLAM3's loop closing.

### Distance between start and end, loop closing switch

Titus's suggested measure (20 Nov): loop closure off, walk back to the start, the distance
between start and end is the error. The result pages now say it: "Ends 0.43 m from its
start (4.4 % of the path)", for the preview, the full result and ORB-SLAM3, and it is
written to the summary files (`start_to_end_m`).

- Our own odometry has no loop closing, so the number is its drift whenever the person
  really came back.
- ORB-SLAM3 closes loops by default, which makes the number meaningless as drift. New
  setting "Loop closing" (information page, on by default; `loopClosing` in the settings
  file ORB-SLAM3 reads). The page says which it was, and `orbslam3_summary.json` records it
  (`loop_closing`).
- Not checked: whether the person came back. The Mac pipeline matches the first and the
  last image for that; the app does not.

### Stored results

A recording's page used to compute again every time it was opened. It now reads what is in
`phone_vio` (`storedSummary` in MapView.swift: path, map with colours, summary) for both
engines and computes only what is missing. "Compute again" stays as a quiet button, for
instance after changing the loop closing setting. Drawn in the simulator from a stored
result (`map_render ... stored`).

### Camera delay while recording

Until now only the full pass measured the delay; the live chain assumed 15 ms. Two parts.

1. *Measured while recording.* After 10 s of frames the estimator of the full pass
   (CameraDelay.swift) runs on the live tracker's points, on the queue of the fits, and
   again every 10 s until an estimate passes the same test as in the full pass. A
   correction of 3 ms or more is applied to the frames from then on; smaller ones are
   within the estimate's own spread (its two halves differ by up to 4 ms) and would only
   disturb. Frames from before keep their poses but get their corrected time in the fits
   against the accelerometer.
2. *Remembered.* A trusted estimate, from the live chain or the full pass, is kept on the
   phone (`CameraDelaySeconds`); the next recording and the next full pass start from it
   instead of 15 ms. The delay belongs to the phone, so one good recording sets it.

Check (`live_check`, eight recordings, five seeds, image times shifted on purpose;
`eval/swift_live_delay_bridge`):

| Error in the delay | Estimate found | Result before | Result now | Shown live before | now |
|---|---|---|---|---|---|
| 0 | ADVIO 0.1, 17 Pro 1.7, SE -0.6 ms: none applied | 5.9 / 6.9 cm | 5.9 / 6.9 cm | 13.9 cm | 13.0 cm |
| +10 ms | -9.9, -8.4, -10.4 ms | 8.1 / 10.3 cm | 7.0 / 9.0 cm | 15.8 cm | 14.5 cm |
| -10 ms | 11.4 ms (17 Pro; others alike) | 13.7 / 15.9 cm | 14.1 / 19.0 cm | 22.5 cm | 14.0 cm |

("Shown live" includes the carrying of the next section.)

- The estimate is good where it is trusted: within 2 ms on the three recordings with
  enough rotation. On the five object scans (slow, little rotation, 15 s) it is not
  trusted and nothing changes.
- Measuring in the middle of a recording repairs what is shown, not the result: the
  first 10 s went through the odometry with the wrong delay, and that is where the damage
  is (ADVIO at -10 ms stays at 65-72 cm). Correcting the early frames' times in the fit
  changed nothing (7.0 against 7.1 cm), so the cost of a wrong delay is in the odometry's
  gyro-first rotation, not in the fit against the accelerometer. Measuring after 7 s
  instead of 10: 6.6 and 13.3 cm, within the spread; left at 10 s.
- So the part that counts is the second one: starting with the right delay. That case is
  the row "0". It needs one earlier recording on the same phone with enough rotation.
- First try applied every trusted estimate; a shift of 0.1 ms changed ADVIO from one map
  to 1.8 on average and the SE recording from 12.0 to 14.0 cm. Hence the 3 ms threshold.

Not tested: the remembered value on a phone, and whether the delay of one phone is the
same from recording to recording (exposure time may move it).

### Across a lost map while recording

Live, the position was held while there was no map. It is now carried: from the velocity
the path had over the last 0.3 s before the loss, and the accelerometer since (gravity,
bias and scale from the last fit), for at most 3 s; then held. This only changes what is
shown; the final result bridges gaps in its own fit as before.

Check: of the eight recordings only the 17 Pro one loses its map with the right delay
(three times; 81 frames carried over 0.7-0.8 m). Shown live there: 56.2 -> 48.7 cm; all
others unchanged; results unchanged (5.9 / 6.9 cm).

Still open: most of the 49 cm is not the gap but the scale of the map that starts after
it, which the odometry sets from the speed before the loss and which a fit corrects only
some seconds later. Using the carried distance as that map's baseline would be the next
step. One recording is thin evidence for either.

### README walk-through

`README.md` got a table of three stages (pipeline on a public recording; own recording;
everything on the phone) with what is needed, how long it takes and what should be seen,
and a new section for the app: what it computes, how to build and install it with Xcode
(folder layout, signing, Developer Mode, trusting the developer), the first recording.
The app's own README points there.

### ORB-SLAM3 builds compared again, with the generator fix

The full table was in the README of the C++ build ("Builds compared again"), which is not kept
in the course repositories; the numbers that matter are below. 120 new runs (Mac and
simulator), Docker's 60 from 28 Nov.

- Where the shared random generator was the cause, the fix shows: lego1 and lego2 had
  single runs at 33 and 15 cm, now at most 1.7 cm, and runs within 0.2 cm of each other.
- It is not the whole story: lego3 still varies on the native builds (Mac 0.8 to 31 cm).
  There the IMU initialisation sometimes fails and ORB-SLAM3 starts again, which depends
  on the timing of its threads. Docker repeats on this recording.
- ADVIO (ground truth): Mac 7.0 cm, simulator 6.3 cm, Docker 11.2 cm; the native builds
  are not worse (rank test p = 0.03 and 0.0003 in their favour, ten runs each).
- A mistake in the procedure, kept here for the report: the first pass ran while my own
  evaluations used the same computer. ORB-SLAM3 runs at the recording's pace, so a busy
  computer can change its result. The recording that looked worst (lego3) was repeated on
  the idle computer and showed the same; the others were not repeated.

### LiDAR depth off by default, app icon (30 Nov 2026)

- On a phone with a LiDAR scanner the app recorded depth and confidence images whenever
  it could. New setting "Record LiDAR depth" (information page, shown only on such
  phones), off by default: a recording then holds the same on every iPhone, in line with
  the decision not to use LiDAR. Neither odometry ever read the depth. ARKit's own
  tracking, stored as the reference, may still use the scanner; the app cannot switch
  that off.
- The app icon has an orange background (the logo unchanged), to tell this fork from the
  App Store's Stray Scanner on the home screen.

Built; not run on a phone.
- With "Record LiDAR depth" on, the screen used to show the depth alone, in grey, and a
  tap switched to the camera image. It now shows the camera image with the depth over it
  as colour (red near, through yellow and green to blue at 10 m; same logarithmic scale
  as before, 45 % strength), so one sees what is recorded and how far it is at once. A
  tap still switches to the plain camera image. Shader `depthOverlayFragment`; built, not
  seen on a phone, so strength and colours are a first guess.
- Settings and "About this app" were one page behind the "i". Now two: a gear opens the
  settings (a standard form with one section per stage: while recording, after a
  recording, ORB-SLAM3), the "i" opens the text about the app, which now describes this
  fork and names the licences. Built, not seen on a phone.
- The strength of the depth over the camera image is a slider in the settings, shown
  when "Record LiDAR depth" is on: from the camera image alone (0 %) to the depth alone
  (100 %), 45 % to start with. It only changes what the screen shows, not what is stored.
- Map points in the camera picture. While recording, the tracked points that have a place
  in the map are drawn in green where they are in the picture (`MapPointsView`,
  `LiveOdometry.inMap`); the small map in the corner stays. These are the map's points the
  camera sees right now, at the tracker's own positions, so nothing is projected and
  nothing can be misaligned by a wrong pose. Not drawn: map points the tracker no longer
  follows.
- Appearance in one component. `AppearanceSettings` (map points on or off, strength of
  the depth overlay) is used twice: in the settings under "Recording screen", and on the
  recording screen behind a new "View" button, as a half-height sheet so the picture stays
  visible while changing it. One implementation, the same stored values.
- Known gap: the sheet opens in portrait, also when the phone is held in landscape (the
  screen itself stays in portrait and only turns its controls). How the points sit on the
  picture was derived from the renderer's texture coordinates and not seen on a phone.

### First run of ORB-SLAM3 on the phone: a crash, and its cause (30 Nov 2026)

On the 17 Pro the app crashed three times a few percent into "ORB-SLAM3", always at the
same place. The crash logs, copied from the phone (`devicectl ... --domain-type
systemCrashLogs`), say "Thread stack size exceeded" in
`Tracking::CreateInitialMapMonocular`, called from our dispatch queue.

- Cause: ORB-SLAM3 puts more than 512 kB on the stack when it builds its first map. On
  Linux a thread has 8 MB. On iOS only the main thread has that much (1 MB there); the
  threads of a dispatch queue have 512 kB.
- Why the checks on the Mac and in the simulator did not show it: both tools call
  ORB-SLAM3 from their main thread, which has 8 MB. The app is the first place where
  tracking ran on a small stack. A check that runs the code differently from the app does
  not test the app.
- Fix: the app runs ORB-SLAM3's tracking on a thread of its own with 16 MB of stack.
  ORB-SLAM3's own threads (mapping, loop closing) are untouched; they have 512 kB in the
  simulator as well and ran whole recordings there.

Installed on the 17 Pro; whether it now runs through is not confirmed yet.

## First recordings from the phone, analysed (30 Nov 2026)

Four recordings made with the app on the 17 Pro, copied off the phone with their results
(`data/raw/phone-2026-11-30/`; `devicectl device copy from --domain-type
appDataContainer`). Reference: ARKit's own path in `odometry.csv`, rigid fit, no scale
freed. This is the first data the phone itself produced, and it does not look like the
Mac evaluations.

| Recording | Length | Live (as recorded) | Full pass | ORB-SLAM3 |
|---|---|---|---|---|
| 77140aa721, a loop | 126 s, 21 m | 9.3 cm, 6 maps | 28.1 cm, 17 maps | 7.0 cm, but a path for 63 of 126 s |
| 74f9907916 | 55 s, 12.5 m | 34.3 cm, 8 maps | 70.8 cm, 11 maps, scale 50 % off | 3.8 cm, path for 31 of 55 s |
| 5027634d8d, LiDAR depth on | 46 s, 14 m | 61.1 cm, 13 maps | 4.8 m, 27 maps, 41 % located | a path for 1 s |
| c4f26ee668 | 5 s, 0.2 m | 0.4 cm | 0.4 cm | not run |

**What works.** Everything runs and stores its result. Times on the phone: tracker 7 ms a
frame at 240 rows, odometry step 1 ms (longest 20 ms), live fit up to 0.11 s on its own
queue; full pass 41 s for 126 s of recording (tracking 39 s of it), ORB-SLAM3 34 s. On
the loop the live path ends 0.77 m from its start where ARKit's ends 0.74 m.

**What does not, in the order I would look at it.**

1. *The full pass is worse than the preview*, on every recording long enough to tell, and
   it loses the map two to three times as often. On the Mac's eight recordings it was the
   better one (4.3 against 5.9 cm). Not understood. The recordings are on the Mac now, so
   it can be reproduced with `final_check`.
2. *The live chain gets 14 to 19 frames a second, not 30.* The tracker and the odometry
   together take 8 ms, so they are not the limit; a frame is only taken when the one
   before has been handed back on the main thread, and that thread is busy. The tracker
   was tuned at 30 a second, so this costs points and maps.
3. *Recording with LiDAR depth loses frames:* 25 a second stored instead of 60, with gaps
   of up to 100 ms (480 gaps in 46 s). Without depth: 57 to 59 a second, 3 to 71 gaps of
   up to 67 ms. The recording of 27 Nov, before the live odometry existed, had none.
4. *The delay measured while recording is wrong on the phone:* 0.7 and -1.8 ms where the
   full pass measures 13.3 and 20.7 ms on the same recordings (earlier ones: 16.8 ms). On
   the Mac replay it was within 2 ms. Not understood; one difference is the frame rate of
   point 2. It had been applied and remembered. Switched off in the app for now; only the
   full pass's value is remembered.
5. *ORB-SLAM3 gives a path for half the recording or less.* Where it has one it is the
   most exact of the three (3.8 and 7.0 cm).

**Two crashes of ORB-SLAM3, both found from the phone's crash logs.**

- The stack (previous section).
- A null pointer in `Tracking::PredictStateIMU`. Reproduced on the Mac with recording
  5027634d8d, three runs of three. Cause: with only one IMU sample between two frames
  ORB-SLAM3 prints "Empty IMU measurements vector", skips the preintegration, and later
  reads the object it never made. That happens when two frames are 17 ms apart, which
  they were here: the recording had lost so many frames that its median spacing was 33
  ms, so the app took every frame instead of every second, some of them 17 ms apart.
  Fixed twice over: the app chooses frames by time (at least 27 ms apart, in both
  passes; the same frames as before on a recording without losses), and the C interface
  holds a frame back until two samples are in. After it: no crash in six runs on three
  of the recordings; lego3 still builds its first map of 578 points.
- ORB-SLAM3's own threads now also get 16 MB of stack (`stubs/big_stack.h`), as they
  have 8 MB on Linux.

**Also changed.** A computation asks iOS for time when the app goes to the background.
The line about start and end says so when ORB-SLAM3's path covers less than 90 % of the
recording, instead of calling it drift (3.5 m on the loop above, from a path over half
of it).

**Known and left:** each ORB-SLAM3 run leaves its system in memory (as ORB-SLAM3's own
examples do, it has no working destructor), vocabulary included. Several runs in one
session of the app add up.

### Points in the camera picture from the start (30 Nov 2026)

On the phone, no points were drawn before the recording, and after pressing record it took
several seconds until the first appeared. Both by design: the picture showed only tracks
with a place in the live map, the live odometry runs only while recording (and restarts the
tracker at its start), and a map starts only once two views share 40 tracks with a median
rotation-compensated parallax of 1.5° (`initParallaxDeg`). Standing still, that never
happens; it takes a step sideways.

Now every tracked point is drawn: small and white while it has no place in the map, green
once it has one (`MapPointsView`). The tracker also runs before the recording when the
points are on and the hints off. So the picture shows at once what the tracker holds on to,
and the points turning green show the map starting. The odometry itself is unchanged, and
so is the delay until the map starts. Built; not seen on a phone.

## The phone's recordings: causes and fixes (30 Nov 2026, evening)

Followed up on the list above with the recordings on the Mac (`final_check` and
`orbslam_check` on the folders as the phone stored them; three seeds; error against
ARKit). What the phone logs itself (`camera.csv`, `guidance.csv`, the stored settings)
settled most of it.

**1. Full pass worse than the preview. Three causes, none of them the higher resolution.**

- *Frames taken by counting.* The pass took every second frame. Once a recording has lost
  frames, that is no even spacing any more. With the phone's choice the Mac reproduces the
  phone's log line for line (the loop: 18 maps); choosing by time gives 6 maps, 19.2 ->
  15.7 cm. Fixed (previous section).
- *Darkness.* Mean image value per recording, from `guidance.csv`: the loop 125; the 55 s
  recording 99 but below 20 from second 27 on; the "LiDAR" recording 11, below 20 for 59 %
  of the time. All map losses of the 55 s recording lie in its dark part. On its bright
  first 26 s (7.2 m): preview 9.2 cm, full pass 6.9 cm, ORB-SLAM3 3.0 cm, so the full pass
  is the better one there, as on the Mac's test recordings. The big numbers of the table
  above measure darkness, not the odometry.
- *The lens moved.* The focus lock was set to "Lock off" on the phone (stored setting
  `CameraLock` = 2), so autofocus ran: lens position 0.56 to 0.77, focal length 1333 to
  1368 px within one recording (2.6 %). The preview uses each frame's own intrinsics; the
  full pass used one value for the recording. Now per frame (`perFrameIntrinsics`): 15.7
  -> 14.4 cm, 71.5 -> 59.8 cm, 2.0 -> 1.5 m on the three recordings.
- Tried and dropped: an image pyramid in the tracker (two levels 19.1 cm, three 97 cm on
  the loop, against 15.7 cm): reach is not what is missing.
- Left: on the loop the preview on the phone had 9.3 cm, the full pass on the Mac now has
  14.4 cm (the live settings at 240 rows: 13.9 cm). One recording, one preview run; not
  enough to call either better.

**2. Live chain at 14-19 frames a second.** A frame was only taken once the one before
had reported back on the main thread, which is busy drawing the camera picture 60 times a
second. The flag is now cleared on the tracker's own queue as soon as it is done (8 ms).
The small map draws 1500 points instead of 6000. To be confirmed on the phone:
`guidance.csv` should show about 30 lines a second.

**3. Frames lost with LiDAR depth.** `camera.csv` counts them: 1571 frames left out by the
encoder in that recording, none in the two without depth. Depth and confidence images are
written as PNG files on the video's queue and take longer than a frame lasts. They now
have a queue of their own, four at a time; when it is behind, a depth image is left out,
never a video frame. To be confirmed on the phone (`dropped_frames` in `camera.csv`, and
how many depth files there are).

Not explained: the recordings without depth have 3 to 71 gaps of 50 to 67 ms although the
encoder left nothing out. Those frames never reached the app. The main thread is the
suspect; point 2 takes load off it.

**5. ORB-SLAM3 covers half the recording.** On the loop its path starts at second 63
(phone) or 79 (Mac, five of six runs). Before that it resets 24 to 43 times: "Fail to
track local map! IMU is not or recently initialized. Reseting active map". Only the last
map is written. Giving its mapping threads more time (frames at the recording's pace, or
at half of it, instead of as fast as possible) changes nothing: same start at 79 s, same
7.5 to 8.4 cm. So this is ORB-SLAM3's own behaviour on this motion, as the Mac pipeline
shows on some recordings, not the port or the phone. Not fixed. What could be tried: its
IMU noise settings, more features, a slower start of the recording by the person.

**Brightness for the person recording.** The hints had no message about light; in the dark
they said "nothing to hold on to in view". New: "Too dark here. Go where there is more
light, or switch a light on." below a mean image value of 28 for 0.7 s (tracking held at
90 and above, was patchy at 30-40, gone below 20), and "Tracking lost: too dark" when the
map is gone as well. Codes `warn_dark`, `lost_dark` in `guidance.csv`.

**State.** Built, not installed: another session is changing the same files (recording
before the record button), and one build with both is installed when that is done.

### The odometry starts with the screen, not with the recording (30 Nov 2026)

**Why.** After pressing record it took several seconds until the live odometry had a map
(and about 6 s more until it had a scale): it was started at the press, and a map needs
two views with 1.5° of parallax. The phone is aimed for a while before pressing record
anyway, so that time can build the map. Two conditions from the discussion: the full pass
must never have less to work from than the live one (else the warm-up would make the
preview better than the result that is kept), and what is kept from before the recording
should flow out at the back instead of being restarted.

**What.**
- The live odometry starts when the recording screen opens (`LiveGuidance.startWarmup`).
  Pressing record no longer resets tracker or odometry; it only marks where the result
  starts (`LiveOdometry.markRecordingStart`). The final fit takes the kept part before
  the recording too (more for the scale), the result is cut at the recording's start
  (`VioResult.frames(from:)`), so path, length, start-to-end distance and the ARKit
  comparison refer to the recording alone. The path on screen starts there as well.
- Before the recording, camera frames, their times and the IMU are written in pieces of
  5 s (`PrerollRecorder`, a `DatasetEncoder` per piece): every second frame, video at 480
  rows (the height the full pass tracks at; AVAssetWriter scales the camera image itself,
  checked on the Mac), odometry.csv with the camera's own intrinsics, no depth. About
  1.7 MB per 20 s. At record the pieces still needed move into the recording as
  preroll/000, 001, ... (preroll.partial until written).
- What flows out: anything more than 60 s back, and anything before the frame the
  odometry still builds on (`Odometry.neededFrom`: the frame the current map was started
  from, or without a map the oldest frame a new one could still start from), less 2 s
  for the full pass's tracker. Older frames cannot change the current map; a lost map
  makes everything before its successor's start unneeded.
- The full pass reads the pieces first, then the recording, as one sequence: frames
  chosen by time across the boundaries, the IMU merged, per-frame intrinsics scaled to
  each piece's video. Its result is cut at the recording's start the same way.
  `usePreroll` (final_check `preroll=0`) switches it off.
- Summaries: `preroll_s` (seconds before the recording in the fit), and
  `first_live_scale_s` now counts from the recording's start (negative: known before).

**Checked on the Mac.** Full pass: two phone recordings of 30 Nov split into a part
before (as the pieces the app writes) and the recording, three seeds, ARKit reference,
rigid fit:

| Recording | split at | without the part before | with it |
|---|---|---|---|
| 77140aa721 (loop) | 20 s | 34.9 / 12.0 / 21.2 cm, located 91 % | 13.4 / 13.8 / 18.8 cm, located 99 % |
| 74f9907916 | 15 s | 71.3 / 73.1 / 62.7 cm | 80.8 / 57.8 / 71.9 cm |

The second is the recording where the full pass is broken anyway (11+ maps); no change
there. Live chain (`live_check`, `record=15` against `from=15`, three seeds):

| Recording | starts at record | 15 s warm-up |
|---|---|---|
| 9559250e9a | 5.0 / 6.0 / 5.8 cm, scale 6.0 s after record | 3.9 / 4.0 / 4.2 cm, scale 9.0 s before record |
| 76f5cdbb01 | 3.1 / 3.0 / 3.0 cm, located 96.6 % | 5.5 / 3.1 / 3.0 cm, located 100 % |

**Not yet seen on a phone.** To check there: camera.csv (memory, dropped frames) and the
frame gaps in odometry.csv with the pieces being written; focus is locked only at the
recording's start, so the pieces may have another lens position (their per-frame
intrinsics cover that). Independent of this: the full pass is still worse than the live
one on the phone's own recordings (point 1 of the analysis above).

## A verdict in words, focus lock into the settings (30 Nov 2026)

**Verdict.** The result page showed numbers only; someone who does not know what "located
in 41 % of the frames" means could not tell a good result from a useless one. It now
opens with one of "Good result", "Usable, with weak spots", "Not reliable" (green, yellow,
red), and under it what speaks against the result, each with what to do next time. The
numbers follow, smaller.

- What is looked at (`RecordingQuality`, `Verdict` in MapView.swift): share of the frames
  too dark (from `guidance.csv`; 3 % and more is named, 20 % makes it unreliable), how
  often the map was lost (more than three a minute: unreliable), share of frames located,
  no scale, ORB-SLAM3's path covering less than 90 % of the recording, the lens having
  refocused (focal length changed by 0.5 % or more without the lock), frames lost or late
  (`camera.csv`, `odometry.csv`), a recording under 10 s.
- The limits come from the four recordings of 30 Nov; they are a first setting.
- Drawn in the simulator from two of them: the dark one reads "Not reliable: too dark for
  62 % of the recording, map lost 26 times, located in only 41 %, lens refocused, 1571
  frames lost"; the loop, with the result the phone had stored before the frame choice was
  fixed, also "Not reliable" (16 losses in 126 s).
- Not there yet: whether the person came back to the start (first against last picture).

**Focus lock.** The button on the recording screen is gone. The choice is in the settings
("Focus while recording": locked, locked with exposure, automatic), with locked as the
default and one sentence on why. A phone that had it switched off is put back to locked
once. Reason: on the 17 Pro it was off, most likely by a tap on that button, and the lens
moved through every recording of the day.

Installed on the 17 Pro; not looked at there yet.

### The warm-up, finished: memory, ORB-SLAM3, export, licence text (30 Nov 2026, night)

What was left open after "The odometry starts with the screen" above.

**The live odometry's memory flows out too.** Until now only the stored pieces flowed out
at the back; the live odometry kept every pose, IMU sample and map point from the moment
the screen opened (it only gave up what it had seen in a frame after 30 s). Now, before
the recording, it gives up frames by the same rule as the pieces: more than 60 s back, or
more than 2 s before the frame the current map was started from, but never a frame of the
current map (`LiveOdometryConfig.keepLongest`, `keepMargin`). They go in batches of 150
frames (`Odometry.dropFrames`): every frame index is moved down (poses, keyframes, first
sightings, anchor, map start), points placed before the cut go (they belong to maps that
were lost), the gyro integration drops its old samples (`GyroRotation.drop`), and
LiveOdometry trims its own per-frame arrays and the IMU to a second before the first kept
frame. A scale fit still running when frames are dropped has its frame numbers moved when
it is taken over, and is dropped if its window started before the cut.

On the Mac (`live_check ... loops=N record=S drop=0|1`, 9559250e9a and 76f5cdbb01 played
back and forth into long warm-ups):

| warm-up | recording | peak memory without / with | result |
|---|---|---|---|
| 40 s | 9559250e9a | 65 / 61 MB | identical (largest difference 0.00 cm) |
| 95 s | 9559250e9a | 60 / 50 MB | identical |
| 95 s | 76f5cdbb01 | 55 / 55 MB | identical |
| 600 s | 9559250e9a | 330 / 53 MB | identical |

So a person who aims for ten minutes before recording no longer has the app grow by a
quarter of a gigabyte. The first run of this test found a bug: with all frames of the
final fit kept, `frames(from: 0)` returned the result unchanged, with map segments that no
longer started at 0 after a drop; the fit to the accelerometer then had no scale ("metres
from none"). Segments are now renumbered whenever they do not start at 0.

**"Keep recording: n s more for the scale"** counted all located seconds since the screen
opened, also those the final fit no longer has. `GuidanceMonitor.forget(before:)` now drops
them, with `LiveOdometry.keptSince` (the first frame the final fit would take) as the cut.

**ORB-SLAM3 on the phone reads the pieces too** (`OrbSlamPass.swift`), as the full pass
does: pieces first, then the recording, one IMU sequence, the frame choice by time running
on across the seam (no two frames handed over closer than the spacing the C API needs).
ORB-SLAM3 takes one image size for all frames, so the pieces are now stored at exactly the
size the passes work at: the camera image made smaller by a whole factor to about 480 rows
(640x480 from 1920x1440, 960x540 from 1920x1080), not at 480 rows whatever the shape. A
piece of another size is left out. The path starts with the recording, the map keeps what
was built before it; `orbslam3_summary.json` has `preroll_s`. Built, not run yet (ORB-SLAM3
only runs on the phone).

**Export.** The README.txt of an export describes preroll/ when it is there. The helpers
for the pieces and their IMU (`prerollParts`, `mergedImu` in RecordingPass.swift) are now
shared by both passes; the full pass gives the same path as before on the split loop
recording (difference 0.000 cm).

**Licence text in the app.** The info page said MIT and linked to Stray Robots. It now
says the app is under the GPLv3, links to its source (github.com/BeneJung/scanner; since 1 Dec github.com/BeneJung/phonevio-ios), to the
licence text, Stray Scanner (MIT) and ORB-SLAM3 (GPLv3, with DBoW2 and g2o under BSD).
Open for the App Store: the source behind the link must be the source of the version
published.

**The pieces in the Mac pipeline** (`phonevio run --preroll`, off by default). The
importer reads preroll/ (`Recording.preroll`), the EuRoC export writes the pieces' frames
first (chosen by time, scaled to the export's size, none closer to the recording than the
frame spacing) with their IMU merged in, and records where the recording starts
(`export_info.json`: `preroll_frames`, `recording_from_ns`). Before the evaluation the
trajectory is cut there (`f_own_recording.txt` and the like), also in `repeat`. On the
loop split at 20 s (as for the phone's full pass above), own odometry, five seeds
(`scripts/eval_own_vio.py`): 28.0 cm with the pieces (37/18/24/40/21) against 22.9 cm
without (24/26/18/25/22); the scale came out 11 % short against 10 %. The Swift full pass
gained on the same split (21.2 to 15.3 cm). Why the Python odometry, which puts the IMU
into its bundle adjustment from the start, does worse with the pieces is not looked into;
one recording is too little to judge, and so it is an option, off.

## Full pass against live on the phone's recordings: what differs (30 Nov 2026, night)

The question from the analysis above: on the phone's own recordings the full pass is
worse than the live one (loop 77140aa721: 28.0 against 9.2 cm on the phone; after the
frame choice and per-frame focal length fixes 14.4 cm on the Mac). The two use the same
odometry and the same final fit; they differ in what they feed it:

| | live on the phone | full pass |
|---|---|---|
| tracker | 240 rows, image values as stored | 480 rows, values turned into light (`linear`) |
| frames | as many as it keeps up with: 14 per second on 30 Nov | 30 per second |
| camera delay | fixed, last full pass's value (13.3 ms) | estimated per recording (21 ms) |
| images | the camera's own | the stored HEVC video |

Each difference switched on its own in `final_check` (three seeds, error after rigid
alignment to ARKit, cm; "15 fps" is `fps=14`, which takes every second frame):

| variant | 77140aa721 loop | 74f9907916 dark end | 5027634d8d dark | 9559250e9a | 76f5cdbb01 |
|---|---|---|---|---|---|
| A full pass as it is | 14.4 | 59.8 | 154 | **9.1** | **7.0** |
| B live tracker | 13.6 | | | | |
| C fixed delay | 17.3 | | | | |
| E 15 fps | 16.4 | | | | |
| J no light conversion | 15.5 | 60.0 | 92 | 8.5 | 22.1 |
| G live tracker, fixed delay | 12.8 | | | | |
| H 15 fps, fixed delay | 11.2 | 25.7 | 534 | 16.1 | 18.6 |
| F live tracker, 15 fps | 11.4 | 26.7 | **67** | 11.0 | 11.5 |
| K no conversion, 15 fps | 13.3 | 30.2 | 166 | 15.3 | 18.6 |
| D live tracker, 15 fps, fixed delay (= live) | **9.9** | **25.8** | 85 | 10.9 | 10.2 |
| live on the phone | 9.2 | 34.3 | 62 | | |
| full pass on the phone | 28.0 | 70.9 | 478 | | |

(The first two are recordings of the 17 Pro from 30 Nov, the last two older ones from the
SE and a phone without LiDAR. c4f26ee668 and 1b44435d50 were run too; both stay under
1 cm in every variant and say nothing.)

What this shows:
- The video is not the cause: D, the live settings on the stored video, gives what the
  phone gave live (9.9 against 9.2 cm, 25.8 against 34.3).
- No single difference is. On the phone's recordings every variant with half the frame
  rate is better than every one with all frames (74f9907916: 26-30 against 60 cm); on the
  two older recordings it is the other way round (9.1 and 7.0 at 30 fps, 10-19 at 15). The
  light conversion makes no difference on 74f9907916 (59.8 against 60.0) and is worth
  15 cm on 76f5cdbb01. The delay moves the loop by 2-6 cm either way.
- How often the map was lost does not tell the better run: J lost it 3 times on the loop
  (15.5 cm), F 4 times (11.4 cm); on 5027634d8d J lost it 34 times and was better than A
  with 29. So the pass cannot run two settings and keep the better one by that measure.
- The spread between seeds is up to 7 cm on the loop and over 300 cm on 5027634d8d,
  whose median brightness is 11: there nothing is reliable.

**Not changed.** Taking the live settings for the full pass (D or F) would keep it at or
better than live on the 17 Pro recordings and make it 2-5 cm worse on the two older ones,
which the 480-row settings were chosen on (eight recordings, 28 Nov). That is a choice
between two sets of recordings, five in all; it is left to be decided, and the next
recordings of the 17 Pro (focus locked, frames no longer dropped) are the better data for
it.

## ORB-SLAM3 keeps its young maps (30 Nov 2026, night)

**The problem.** Left open above: on the phone's recordings ORB-SLAM3 had a path only
from second 63-79 of a 126 s recording, after 24-43 new maps. On the Mac, with the pass
of the app (`orbslam_check`), the same: 37 % of the loop 77140aa721 covered, nothing at
all of 74f9907916 and of the older 9559250e9a.

**What was ruled out.** Settings, two runs each on the two 17 Pro recordings: 3000
features instead of 1500, lower FAST thresholds, IMU noise ten times larger and ten times
smaller. None changed the picture (IMU noise ten times larger made it worse: 9 %).
Working at 720 or 360 rows instead of 480 neither.

**The cause.** A log of ORB-SLAM3's state per frame, next to its own messages, shows
what happens: it builds a map, and within 0.1 to 8 s it clears it again and starts over.
Run without the IMU (monocular) on the same recording it holds one map from second 12.5
to 27.9, where with the IMU it starts ten. Two rules of the inertial mode do this:

1. Tracking fails for a single frame before the *second* inertial bundle adjustment
   (15 s of motion after the IMU is initialised): the map is cleared ("IMU is not or
   recently initialized. Reseting active map"). After that point a failure is bridged
   with the IMU instead.
2. The camera moved less than 2 cm between keyframes in the map's first ten seconds of
   motion: the map is cleared ("Not enough motion for initializing").

With a hand-held phone, 10-17 ms exposure and turns of 20-70 deg/s, one failed frame
every few seconds is normal, so rule 1 fires again and again; rule 2 fires whenever the
phone is held still for a moment.

**The change tried.** An option in the C++ build of then (`orbslam3_set_keep_young_maps`,
off by default so that the library is ORB-SLAM3 as published): rule 2 is dropped, and
rule 1 holds only until the *first* inertial bundle adjustment (5 s). Variants compared
with a test build in which each rule could be set from outside (error is rigid
alignment to ARKit, no scale; coverage is the share of the recording's time the path
spans; 4-5 runs each):

| variant | loop 77140aa721 | 74f9907916 (dark from second 27) |
|---|---|---|
| as published | 36-37 %, 6-7 cm | no map in 5 of 5 |
| rule 1 off completely | 37-91 % | 47-51 % |
| rule 2 off | 59 %, 13-106 cm | none |
| both off completely | 100 %, 11-18 cm in 7 runs; 34, 100, 2785 cm in 3 | 76 %, 4-11 cm |
| **rule 2 off, rule 1 until the first BA (taken)** | **100 %, 12-17 cm in 5 of 5** | **76 %, 4-13 cm** |
| the same, and 30 instead of 50 matches needed before the IMU is initialised | 100 %, 4 of 8 runs over 20 cm | 76 %, 2 of 4 over 100 cm |

On the last 37 % of the loop, the part the published rules cover too, the taken variant
has 8-13 cm against 6-7 cm: the map kept from the start is somewhat less exact there
than a fresh one, the price for having the first 80 seconds at all.

**More points** (asked by the user): 3000 features with the rules as published gave 95 %
coverage in 3 of 4 runs on the loop, but 18, 23 and 149 cm, and still nothing on
74f9907916. With the taken variant it changed nothing reliably (one run 138 cm). Not taken.

**What it costs.** A map kept this early can have a wrong scale, and where the picture
is lost ORB-SLAM3 runs on the IMU alone for up to 5 s. On the other recordings, taken
variant, 5 runs: 9559250e9a 10 and 17 cm, 77 cm, twice no map (published: no map at
all); 76f5cdbb01 5-10 cm in 4, 41 cm in 1 (published: 5-33 cm over 16-20 %); the dark
5027634d8d 10 cm to 40 m. So more of every recording is covered, and some runs are
wrong where the published rules gave nothing.

**A check for the worst case.** Over 80 runs the highest speed of the path over half a
second separates the gross failures: every run more than 10 m off has over 17 m/s, and
of the runs under 20 cm one has over 4 m/s. The first limit tried, 2.5 m/s, was the
user's objection: an arm swung fast beats walking speed. The limit is now 4 m/s over
half a second, 2 m of travel, which walking and an arm together do not reach. Above it
the result page says "Not reliable: the path jumps". What it does not catch: a path that
is 50-100 cm off because its scale is wrong (speeds of 2-3.5 m/s there, in reach of an
arm). Nothing detects that yet; comparing with the scale of our own odometry would.

**Crashes found on the way.** With maps kept, ORB-SLAM3 crashed in 10 of 30 runs on the
Mac, and in 2 runs of the published rules too, each time on an empty pointer: a keyframe
without a parent that is removed (`KeyFrame::ChangeParent`) or looked up when the scale
is updated (`Tracking::UpdateFrameIMU`) or when the trajectory is saved, a frame without
preintegrated IMU, no reference keyframe, and an error message that reads the vertices
it has just found missing (`Optimizer::InertialOptimization`). All are checked now
(`prepare_sources.py`); 0 crashes in the 131 runs since. These could have hit the phone
as well.

**Shutdown and memory.** ORB-SLAM3's `Shutdown` asks its threads to stop and returns
without waiting (the wait is commented out upstream), so the map was read while it
could still change. The C interface now waits up to 5 s. `orbslam3_destroy` frees the
vocabulary, the keyframes and the map points when the threads have come to rest: a run
then leaves about 260 MB instead of about 550 MB in the process (Mac, 74f9907916). In
part of the runs the local mapping thread does not come to rest at all, and nothing is
freed; the cause is not found. So several ORB-SLAM3 runs in a row still add up.

**Limits of these numbers.** ORB-SLAM3's result depends on how fast its threads run.
Another evaluation loaded the Mac during part of these runs (load 24 on 10 cores), and
a last pass of the finished build under that load was worse for both variants (loop:
published 9-95 % and 6-45 cm, taken 100 % and 15-30 cm; 9559250e9a: no map in 3 of 4).
The phone is slower again. Whether the change holds there is not known until a
recording is run on it.

**The finished build on the quiet machine (1 Dec 2026, 00:05).** The other evaluation
had ended; `orbslam_check`, 4 runs per recording and setting, coverage / error, "!" where
the speed check fires, "none" where ORB-SLAM3 ended without a map:

| recording | as published (`keep=0`) | young maps kept (`keep=1`) |
|---|---|---|
| 77140aa721 loop | 37 % / 7, 7, 7, 10 cm | 100 % / 13, 17, 19, 43 cm |
| 74f9907916 | none, 4 of 4 | 76 % / 5, 10, 14, 63! cm |
| 9559250e9a | none, 4 of 4 | 93 % / 56 cm, 98 % / 79! cm, none, none |
| 76f5cdbb01 | 5-19 % / 4-19 cm | 76 % / 5 cm; 16 %, 5 %, 3 % / 4-9 cm |
| 5027634d8d dark | 1-7 % / 4, 13 cm; none twice | 35-39 % / 43! cm, 20 m!, 40 m!, 55 m! |
| c4f26ee668 (0.2 m of motion) | 21-30 % / 2-3 cm | 82 % / 1, 1, 2, 24 cm |
| 1b44435d50 (0.2 m of motion) | none, 4 of 4 | 71 % / 1 cm, 4 of 4 |

No crash in 56 runs. This is the pass to quote. It confirms the coverage and is less
even than the test build's 5 of 5 above: on the loop one run in four is at 43 cm, on
9559250e9a the two runs that give a path are wrong in scale (56 and 79 cm), and only
one of those is caught by the speed check. So: with the published rules ORB-SLAM3 gives
little, and what it gives is right; with young maps kept it gives most of every
recording, and about one run in four or five is off by half a metre or more without the
app being able to tell in every case. The scale check against our own odometry (open
item 4) is what would close that.

**In the app.** The speed check: `fastest` in `OrbSlamPass.swift`; `MapSummary.fastest`,
the verdict line and `fastest_m_s` in `summary.json` (`MapView.swift`). Keeping young maps
was an option of the app until 5 Dec and was removed again: the app keeps the plain port,
with the rules as published.

## Full pass against live: where it loses (1 Dec 2026)

Follow-up of "Full pass against live on the phone's recordings" above. There, settings
were compared on the end result; here the error is taken apart step by step, each step a
hypothesis with a test that could refute it. `final_check`, three seeds, cm against ARKit.

**1. Shape or scale?** (`diag.py`: error with and without a free scale, distance ratio
per 10 s). Loop 77140aa721: the overall scale is right in every variant (0.97-1.01); the
full pass is worse in shape (12.2 cm with free scale against 9.0 with the live settings).
74f9907916: the full pass's path shrinks to 20-56 % of its length in the dark last third.
Two different things, taken one at a time.

**2. Tracking or odometry?** The full pass tracked at 30 fps but gave the odometry every
second frame (`odometryEvery=2`, new check option): 13.7 / 61.4 cm on loop / 74f9, as
with all frames (14.4 / 59.8). Twice the keyframe gap (`kfMaxGap=40`): 14.9 / 60.1. The
odometry's frame-counted constants are not the cause; what differs comes in with tracking.

**3. Tracks measured against ARKit** (`trackq.py`, new: each track triangulated with
ARKit's poses, residual of each observation in px at 480 rows, by the track's age; the
tracks from `final_check tracks=`, which now also writes `<file>.frames` with time and
intrinsics per frame; the poses in odometry.csv are already in image axes, x right, y
down, z forward, found by trying all axis conventions). On 74f9 the old tracks are worse
at 30 fps than at 15 (2-4 s old: 4.2 against 3.1 px at 480 rows, 5.7 against 3.6 at 240);
on the loop they are alike (1.8 px).
- *Hypothesis: the error adds up per tracking step (KLT drift).* Test: points followed
  from the image they were anchored in, up to 2, 3, 4 frames back. Old tracks on 74f9
  stay at 4.1 px. **Refuted**; the option was removed again.
- *Hypothesis: better tracks give a better path.* At 15 fps weaker tracks die earlier
  (4658 against 6302 used), so the survivors look better. Test: a stricter forward-
  backward check at 30 fps (`fb=0.5`, `0.3`): tracks clearly better (74f9 old tracks 3.3
  px, loop 1.5 px), paths worse (loop 37.8 and 87.3 cm, 74f9 75 cm): fewer points cost
  more than imprecise ones. **Refuted**: the precision of the tracks is not the limit.

**4. When does it lose?** Error of the 2-s displacement per 5 s on 74f9: the full pass
loses around 5 s, 25-35 s and 45-55 s. Its log: five map losses between 27.5 and 32.2 s
(where it turns dark: brightness 66, 27, 22), the live settings one. But the 480-row
variants at 15 fps spend twice as long without a map (12-15 s against 5.4) and are twice
as good (26-30 cm against 60): not the time without a map counts, but how the path breaks
up. Local scale over 2 s: where the full pass has maps of 1-2 s (28-33 s, 48-52 s) its
path is 50-70 % and 1-37 % of the true length; the other variants bridge a gap there and
go on at 0.9-1.0. From 38 to 48 s (brightness 2-6) every variant is at 10-30 %: that is
the darkness itself.

**5. Cause found: a short map gets an arbitrary scale.** In `inertialAlign` the equations
that fix a map's scale (the accelerometer against the second difference of the path,
`spans` 0.5 and 1 s) need 1 and 2 s of map in a row. A shorter map has none; its scale
rests on one velocity condition at the gap, and nothing ties it to its neighbours, while
the odometry starts every new map at the speed the old one ended with, so that their
scales start alike. Live gets past this because a new map only gets a scale of its own
when a fit for it has enough equations (`minStencils`).

**Fix, as an option:** `InertialAlignConfig.segmentStepSigma`, a prior on the change of
the (log) scale from the last node of one map to the first of the next, and a map without
equations starts from the one before (`final_check segSigma=`; default 0, off):

| | A | tie 0.15 | tie 0.3 | tie 0.5 | live settings (D) |
|---|---|---|---|---|---|
| 77140aa721 loop | 14.4 | 14.2 | 14.3 | 14.3 | 9.9 |
| 74f9907916 | 59.8 | 53.1 | 54.1 | 55.4 | 25.8 |
| 5027634d8d | 154 | 122 | 122 | 121 | 85 |
| 9559250e9a | 9.1 | 9.1 | 9.1 | 9.1 | 10.9 |
| 76f5cdbb01 | 7.0 | 7.0 | 7.0 | 7.0 | 10.2 |

It repairs 28-33 s on 74f9 (scale 0.80-0.90 instead of 0.52-0.76) and costs nothing
where there are few maps. At 48-52 s it cannot help: the map before is the dark one with
a wrong scale, and the tie passes that on.

- *Hypothesis: at 480 rows image noise kills the points in dim light* (at 26-30 s the
  480-row tracker keeps 48-55 points that live 0.5 s or more, the 240-row one 86-155).
  Test: the 480-row image smoothed before tracking (3x3 binomial, once or twice):
  9559250e9a 9 to 20 cm, 76f5cdbb01 7 to 12, 74f9 50 and 67, loop 18 and 20. **Refuted**
  as the whole story; the option was removed again.

**Open.**
- Why 480 rows breaks into short maps in dim light, where 240 rows holds. Noise alone is
  not it (smoothing); next candidates: the corner threshold relative to the strongest
  corner (`quality`), which in a dark image with one bright spot leaves few corners, and
  the light conversion's compression of dark values.
- The loop's slow drift (14 against 10 cm), which has no local spike.
- Whether the tie becomes the default: it also changes the live final fit, which uses the
  same function; to be checked on the eight recordings in `runs/` first.

Tools in the scratchpad of this session: `diag.py`, `rpe.py`, `trackq.py`, `score.py`.

**Follow-up the same night.**
- *Bug found and fixed:* `live_check` without `record=` took the whole run for the
  warm-up, so the new trimming (above) gave up frames all through it: 9559250e9a went to
  602 cm ("metres from none"). Without `record=` the run is now the recording, as in the
  app once record is pressed. The app was not affected. The eight recordings are back at
  5.9 cm in the live chain.
- *The tie on the eight recordings* (live chain, five seeds): 5.8 against 5.9 cm, no
  recording worse (76f5cdbb01 12.0 to 11.5). It is now the default
  (`segmentStepSigma` 0.15), for the live final fit and the full pass alike.
- *The live settings in the full pass* (the question: why not do what live does?), all
  with the tie, three seeds:

  | | full pass now | live tracker, 30 fps (TB) | live tracker, every 2nd frame (TF) | live on the phone |
  |---|---|---|---|---|
  | 77140aa721 loop | 14.2 | 13.9 | 11.3 | 9.2 |
  | 74f9907916 | 53.1 | 39.6 | 27.3 | 34.3 |
  | 5027634d8d | 122 | 99 | 62 | 62 |
  | 9559250e9a | 9.1 | 9.2 | 10.2 | (live chain 12.7) |
  | 76f5cdbb01 | 7.0 | 8.4 | 7.5 | (live chain 11.5) |

  TF reaches live on the phone's recordings. But half the frame rate is not safe in
  general: in the live chain on the eight recordings (`live_check every=2`) advio-15, a
  walk, goes from 14.2 to 36.0 cm, while 9559250e9a (12.7 to 7.6) and 76f5cdbb01 (11.5
  to 5.8) gain; the five object scans stay. advio-15 does not move faster than the
  others (0.40 m/s, 13 deg/s median), so why it suffers is not known. Live itself ran at
  14 frames a second on 30 Nov only because of the busy flag, fixed since; it now runs at
  30, i.e. as TB.
- **Decision (1 Dec, by the user): the full pass takes the live tracker's settings at
  all frames (TB).** `RecordingPassConfig.tracker` is `LiveTrackerConfig()` (240 rows),
  `linear` is off; the delay estimate and the tie stay. Live now runs the same way, so the
  full pass cannot fall behind it by its tracking; it costs 0.1 and 1.4 cm on the two
  bright older recordings and gains 13 and 23 cm on the two dim ones (table above). Every
  second frame (TF) would gain more on the 17 Pro but is left out until it is understood
  why it hurts advio-15. `final_check` with no options now gives TB (checked: identical
  path on 76f5cdbb01). The pieces before the recording stay at 480 rows, for ORB-SLAM3.

## ARKit as a reference (1 Dec 2026)

**Question.** The app records with an ARKit session, so every recording carries ARKit's
pose per frame (`odometry.csv`). Until now it was used on the Mac only, to measure our
results. Two requests: show it in the app as an engine beside ours, since the app is also
meant as a general tool; and use it to pick the best of several runs.

**Reasoning.** ARKit is not always right (dark scenes, fast motion, jumps when it corrects
itself), but it has what we cannot have: Apple's calibration of camera and motion sensors
per device. We do not output it as our result because the project is an odometry of our
own, because it exists on iOS only, and because it is closed. None of that speaks against
showing it. Choosing by it is a different matter: a path chosen for being nearest to ARKit
and then measured against ARKit looks better than the engine is. So the two are kept apart:

- Always, without a setting: a third result page "ARKit" with its path, and on the pages of
  our own odometry and of ORB-SLAM3 one line saying how far that path is from ARKit's. This
  changes no result.
- Only with the switch "Use ARKit as reference" (settings, off by default): an engine is
  run several times, the run nearest to ARKit's path is kept, and its size is set to
  ARKit's. The result is marked "ARKit-assisted" in the title of the page and in
  `summary.json` (`arkit_assisted`, with every run and its distance), and the engine's own
  distance from before stays stored (`arkit`). **Numbers in the report come from runs with
  the switch off.**

**How it is computed** (`Odometry/ArkitReference.swift`, check: `scripts/reference_check`).
ARKit's position is interpolated at the times of the path's poses. The path is laid on
ARKit's by the best turn and shift (Horn's method), once with the size untouched and once
with the best size factor; the root mean square distance of each is kept. The first
reproduces the numbers of the Python evaluation on 20 stored ORB-SLAM3 runs (43.0, 13.4,
17.1, 18.7 cm on the loop, and so on). A run is chosen by the distance after the size
correction plus one metre times the share of the recording it has no path for, so that 5 %
of a recording at 4 cm does not beat 76 % at 5 cm. The size factor is applied only between
0.5 and 2: the ORB-SLAM3 runs that ran off on the motion sensors come out at 0.02 to 0.04,
and that is a failed run, not a wrong size; the page then says so. If ARKit's own path
jumps (more than 4 m/s over half a second), it is not used as the reference and the page
says that too.

**Which runs there are to choose from.** ORB-SLAM3 differs from run to run by itself (its
threads race the frames), so it is simply run up to three times; a further run is skipped
if less than 1.5 GB of memory is free, because each run leaves 260-550 MB behind. Our own
odometry is deterministic for one seed; candidates were measured on the Mac:

| Recording | standard | seed 1 | seed 2 | 480 rows, linear | 360 rows |
|---|---|---|---|---|---|
| loop `77140aa721` | 14.2 | 13.4 | 14.0 | 15.6 | 14.9 |
| `74f9907916` | 41.3 | 40.4 | 37.2 | 62.6 | 43.1 |
| `9559250e9a` | 7.0 | 13.9 | 6.6 | 22.6 | 10.4 |
| `76f5cdbb01` | 8.0 | 10.6 | 6.7 | 6.9 (91 % covered) | 7.2 |
| `5027634d8d` | 98.2 | 102.0 | 96.5 | 5435 | 90.0 |

(cm from ARKit, size untouched.) 480 rows is never the nearest by the score and 360 rows
once by a margin of no weight, so the candidates are three seeds. Each costs a whole pass,
tracking included, although only the odometry differs (open item 12).

**What it gives** (Mac; "by itself" is the first run, as without the switch):

| Recording | Own odometry by itself | assisted | ORB-SLAM3 by itself | assisted |
|---|---|---|---|---|
| loop `77140aa721` | 14.2 cm | 12.3 cm | 43.0 cm | 10.1 cm |
| `74f9907916` | 41.3 | 24.0 | 10.1 (76 % covered) | 4.5 |
| `9559250e9a` | 7.0 | 6.4 | 56.4 | 38.7 |
| `76f5cdbb01` | 8.0 | 6.1 | 5.2 (76 %) | 4.0 |
| `5027634d8d` (dark) | 98.2 | 55.3 | 43.5 (35 %) | 42.2 |

For ORB-SLAM3 the three runs are the first three of the four stored from the quiet machine
("ORB-SLAM3 keeps its young maps"), not new ones. Most of the gain is the size: on
`74f9907916` our own path is 19 to 22 % too small in every seed, and the choice between
seeds adds about a centimetre. The gain of the choice itself is in avoiding a bad run
(seed 1 on `9559250e9a`, the first ORB-SLAM3 run on the loop). Where a run is wrong in
shape and not in size (`5027634d8d`), ARKit does not repair it: 55 and 42 cm remain, and
the verdict on the page says that even the nearest run is that far from ARKit.

**Not done, and why.** Choosing per recording between tracker settings, as first proposed:
the table shows nothing to gain there against the cost of a second tracking. A score that
needs no ARKit (for phones or platforms without it) is not built; the comparison of several
runs with each other would be the place to start.

**Other platforms.** The reference is read from the poses in `odometry.csv`, not from
ARKit's interface. An Android app that writes ARCore's poses into the same file gets the
page, the comparison and the switch as they are.

**State.** Built and installed on the 17 Pro (1 Dec). Checked on the Mac: the comparison,
the choice, the size, and the ARKit page as a picture. Not checked: the runs themselves on
the phone, their time (about three times a single computation), and the memory after three
ORB-SLAM3 runs.

## Refining ARKit's path with our own points (1 Dec 2026)

**Question.** Titus asked for more than a thin layer over ARKit, which leaves room to use
ARKit as one ingredient. ARKit answers live and cannot look ahead; we compute after the
recording. Three ideas: (1) start from ARKit's poses and optimise them with our own tracked
points over the whole recording; (2) take size and gravity from ARKit, the local shape from
our points, place recognition from ORB-SLAM3; (3) where ARKit moves its path at once
(a jump), spread that correction over the time before it.

**Prototype** (`code/experiments/arkit_refine/`, Python, Mac only; tracks from
`final_check ... tracks=<file> height=480 preroll=0`). Every third frame is a pose. One
bundle adjustment over the whole recording: all poses but the first and all points are
free. The costs are the reprojection of our tracks (0.5 px), ARKit's motion between
neighbouring poses (3 mm + 2 % of the step, 0.06 deg) and, weakly, ARKit's absolute pose
(5 cm, 0.6 deg), all with a robust loss. Size and gravity therefore come from ARKit, the
local shape from the points. 1200 poses and 8600 points take 44 s.

**How it is judged without ground truth.** One track in five is held back and never enters
the optimisation. For a given set of poses each held-back track gets its best 3D point with
the poses fixed; what remains of its reprojection error is what the poses cannot explain.

**Finding 1: ARKit's stored poses are not for the moment of the picture.** With ARKit's
poses fixed and read `dt` after the frame's timestamp, the held-back error (median, px at
480 rows) is:

| Recording | -10 ms | 0 | +5 | +10 | +20 | +30 |
|---|---|---|---|---|---|---|
| `76f5cdbb01` | 2.01 | 1.44 | 1.17 | 0.98 | 0.90 | 1.33 |
| `9559250e9a` | 2.46 | 1.77 | 1.41 | 1.07 | 0.90 | 1.50 |
| loop `77140aa721` | 1.80 | 1.38 | 1.18 | 1.01 | 1.01 | 1.39 |

The minimum is near 16 ms, which is the camera delay our own pass measures (13 to 15 ms):
the pose in a frame's row belongs to the frame's timestamp on the IMU clock, and the
picture was taken one camera delay later. Two consequences. The app's comparison with ARKit
had subtracted the delay before looking up ARKit's pose; that was wrong and is removed
(the distances change by under a millimetre at walking speed). And anything that uses
ARKit's poses with the pictures, as this section does, has to read them 16 ms later.
A rolling shutter correction from the gyro was scanned as well (readout -20 to +30 ms): the
best value gains 0.02 px, so it is not what remains.

**Finding 2: the refined poses explain held-back points twice as well.**

| Recording | ARKit at the timestamp | ARKit 16 ms later | refined |
|---|---|---|---|
| `76f5cdbb01` | 1.45 px | 0.88 | 0.36 |
| `9559250e9a` | 1.74 | 0.80 | 0.41 |
| `74f9907916` | 1.79 | not run | 0.53 (from the timestamp) |
| loop `77140aa721` | 1.38 | not run | 0.48 (from the timestamp) |
| `5027634d8d` (dark) | 2.14 | not run | 0.59 (from the timestamp) |

The refined poses lie 2.6 to 3.4 cm (median) from ARKit's and are turned by 0.3 to 0.6 deg.

**What this does not show.** That the refined poses are nearer the truth. A bundle
adjustment lowers the reprojection error by construction, also by absorbing what the camera
model leaves out (lens distortion is not modelled), and held-back points share those model
errors. One independent check was made and speaks against: the rotation between
neighbouring poses agrees with the gyro slightly worse after refining (0.063 to 0.081 and
0.090 to 0.114 deg per 0.1 s). ARKit's rotations are close to the gyro's own. So the claim
"better than ARKit" is open, and needs a measure of truth we do not have: recordings that
start and end on a marked spot, a taped distance, or LiDAR depth in good light (only the
dark recording has depth). ADVIO's ground truth is no help: on sequence 15 ARKit itself is
0.93 m from it.

**Finding 3: ARKit's paths do contain jumps, and repairing them is not solved.** On ARKit's
own poses (every frame) a step that would need more than 40 m/s^2 counts as a jump. The
loop has 25 of 1.1 to 2.7 cm, `9559250e9a` three of 1.2 cm, the dark recording five of 7 to
10 cm within half a second. (A first detector on every third pose with a limit of 3 cm
flagged ordinary fast motion and is discarded.) For the repair a drift growing to 19 cm
and 3 deg followed by a jump back was put into ARKit's poses. The jump is found (18.7 cm).
The repair takes the jump back out of the poses before it, evenly since the last anchor,
and then refines with ARKit's absolute pose counted only in the second after a jump:

| Recording, shape of the drift | refined without handling | with handling |
|---|---|---|
| `9559250e9a`, linear | 4.1 cm | 3.0 |
| `9559250e9a`, quadratic | 3.5 | 1.1 |
| `74f9907916`, linear | 5.2 | 3.1 |
| `74f9907916`, quadratic | 4.1 | 6.1 |
| `76f5cdbb01`, 6 cm, linear | 1.1 | 2.2 |

(cm from the refined path of the unchanged recording.) It helps in three cases and hurts in
two; the small real jumps of the recording are treated as corrections too, which they may
not be. Not good enough to use.

**Not started.** Place recognition from ORB-SLAM3: its interface here gives a path, not
which places it recognised. The port to the app: a bundle adjustment over a whole recording
needs a sparse solver in Swift that the app does not have.

**Decision.** Not in the app. The order from here: first a measure of truth, then the
refinement judged against it, then jumps and the port. Kept from this section in the app:
the corrected lookup of ARKit's pose in the comparison.

## A few settings to choose from (1 Dec 2026)

**Question.** With "Use ARKit as reference" on, our own odometry was run three times with the
same settings and another random draw. The idea behind the switch was a different one: run
a few different settings, each of which is the best on some kind of recording, and keep the
run nearest to ARKit. Which settings are those? And, asked the same day: does a pass that
spends more compute (more points, larger bundle adjustment) come out better?

**Method.** `final_check` got the remaining tracker and odometry settings as options. 55
settings, each changed on its own from the standard, plus four "more of everything"
combinations; three seeds; the seven recordings in the app's format (`76f5cdbb01`,
`1b44435d50`, `9559250e9a`, `c4f26ee668`, `5027634d8d`, `74f9907916`, loop `77140aa721`);
1155 runs, each compared with ARKit by `reference_check`. Then the settings that led, and
four combinations of them, once more with five seeds that had not been used to choose
(3 to 7). A set of settings is judged as the app would use it: each member run once, the
run with the best score kept, its distance from ARKit after the size correction; over the
recordings the geometric mean of the ratio to a single standard run, because the
recordings differ by a factor of 200.

**Finding 1: most of what led in the first round was chance.** The spread between seeds is
1 to 4 cm on most recordings, so among 55 settings some lead on each recording by luck. A
set of three chosen on all seven recordings scored 0.75; chosen on six and judged on the
seventh, 0.85, which is what three draws of the standard give (0.86). On the fresh seeds
`window=11` (first round: chosen third) is worse than the standard (1.04), `quality=0.003`
and `ransac=100` are level with it.

**Finding 2: two settings hold on fresh seeds** (cm from ARKit, as computed | after the
size correction; five seeds):

| | 76f5 | 1b44 | 9559 | c4f2 | 5027 (dark) | 74f9 (dim) | loop | ratio |
|---|---|---|---|---|---|---|---|---|
| standard | 8.5 / 8.0 | 0.8 / 0.8 | 10.3 / 9.2 | 0.3 / 0.2 | 97.2 / 59.6 | 39.9 / 25.2 | 11.4 / 11.2 | 1.00 / 1.00 |
| every second frame (`fps=15`) | 8.4 / 7.1 | 0.8 / 0.8 | 9.8 / 9.4 | 0.5 / 0.2 | 64.4 / 43.9 | 30.9 / 21.9 | 12.2 / 11.6 | 0.96 / 0.93 |
| triangulation angle 2 deg (`triParallax=2`) | 8.0 / 6.5 | 0.6 / 0.6 | 7.4 / 7.0 | 0.2 / 0.2 | 93.7 / 61.0 | 35.8 / 23.2 | 10.9 / 9.1 | 0.87 / 0.86 |
| both | 8.6 / 6.4 | 0.7 / 0.7 | 9.8 / 9.1 | 0.2 / 0.2 | 66.0 / 45.6 | 30.4 / 22.5 | 12.1 / 11.0 | 0.89 / 0.90 |
| `minDistance=5` | 9.8 / 9.3 | 1.1 / 1.1 | 9.4 / 9.0 | 0.5 / 0.2 | 82.0 / 56.7 | 29.5 / 18.7 | 15.9 / 13.9 | 1.10 / 1.05 |
| `minDistance=10` | 6.5 / 6.4 | 0.7 / 0.7 | 8.0 / 7.0 | 0.4 / 0.3 | 98.7 / 61.9 | 51.8 / 31.3 | 12.9 / 12.5 | 0.99 / 0.97 |

Every second frame helps where it is dim, as found before (TF in "Full pass against live");
the wider triangulation angle helps on the bright recordings and costs nothing on the dim
ones. They do not add up in one run ("both"), which is the case for running them apart.
Denser points (`minDistance=5`) help in dim light and hurt on the loop; sparser ones the
reverse.

**Finding 3: sets of settings** (fresh seeds, cm after the size correction):

| Set | 76f5 | 1b44 | 9559 | c4f2 | 5027 | 74f9 | loop | ratio |
|---|---|---|---|---|---|---|---|---|
| standard, once | 8.0 | 0.8 | 9.3 | 0.2 | 59.6 | 25.2 | 11.1 | 1.00 |
| standard, three draws (until now) | 6.7 | 0.6 | 6.5 | 0.2 | 57.4 | 24.5 | 9.6 | 0.87 |
| standard + every second frame | 6.8 | 0.7 | 8.0 | 0.2 | 44.0 | 21.9 | 10.3 | 0.88 |
| **standard + every second frame + angle 2 deg** | 6.2 | 0.6 | 6.7 | 0.2 | 43.9 | 21.5 | 9.1 | 0.80 |
| the same + `minDistance=5` (four runs) | 5.8 | 0.5 | 6.3 | 0.2 | 43.9 | 21.5 | 9.1 | 0.77 |
| every second frame, three draws | 5.9 | 0.6 | 8.7 | 0.2 | 40.1 | 19.7 | 9.9 | 0.83 |

Which member is kept: on the dark recording always every second frame, on the dim one it
and the angle about half each, on the bright ones the angle in 63 to 88 % of the cases.
The gain over three draws is on the dark and the dim recording (57 to 44, 24.5 to 21.5 cm);
elsewhere the two are level. A fourth run adds 0.03, which seven recordings cannot tell
from chance.

**Finding 4: more of everything is worse.** More points (`maxPoints=600 minDistance=5`:
loop 13.9 to 20.9 cm, 76f5 8.5 to 11.8), 480 rows (9559: 9 to 33 cm), a bundle adjustment
that takes steps (`baEvaluations=5`, `12`: worse on six of seven), a longer window with
more RANSAC draws and anchors on top (ratio near 1.5), 480 rows with 1200 points (203 s
instead of 57 s for the seven, 76f5 8.5 to 26.5 cm). A larger window alone (`baWindow=12`,
`16`) and `ransac=100` are level with the standard. So the limit of this odometry is not
compute; a pass that takes longer has to do something else with the time (several runs,
as here, or a bundle adjustment over the whole recording as in "Refining ARKit's path").

**Decision.** `RecordingPassRunner.ownVariants` is now standard, every second frame,
triangulation angle 2 deg, in place of three draws; same number of runs, the second one
cheaper. The standard itself is unchanged, so every number without the switch stands.

**What this does not show.** The settings were chosen by their distance from ARKit on
these seven recordings and judged on the same recordings (with other seeds): the 0.80 is
an upper estimate, and it is a distance from ARKit, not an error. The app's change is not
compiled or run on the phone yet. The eight recordings in `runs/` (advio-15, on which every
second frame was worse in the live chain: 14.2 to 36.0 cm) are not in the app's format and
were not part of this; with ARKit as the judge a worse member is simply not kept, but
advio-15 has no ARKit path from this app to check that with.

**For the report.** The method (a search wide enough that chance wins, caught by holding a
recording out and by fresh seeds) and finding 4 are worth a paragraph each.

Tools and all results: `code/eval/settings_search/` (`settings.txt`, `one.sh`, `analyse.py`,
`portfolio.py`, `res.json`).

## Four improvements (1 Dec 2026)

The four accuracy items of the open list, in the order they were done. Live chain:
`scripts/eval_swift_vio.py --live`, five seeds, the eight recordings in `runs/`, cm against
each recording's reference. Pass: `final_check`, three seeds, the five main phone recordings,
cm from ARKit. Summaries and tools: `code/eval/four_improvements/`.

### 1. Triangulation angle of 2 deg as the default

**Question.** In "A few settings to choose from" a point placed in 3D only once its two
rays open 2 deg (instead of 1) was better or equal on all seven phone recordings. Does it
hold on the eight older recordings and in the live chain, which were not part of that search?

| Live chain | advio-15 | 9559250e9a | 76f5cdbb01 | five object scans | mean | mean of the worst seed |
|---|---|---|---|---|---|---|
| 1 deg | 14.2 | 12.7 | 11.5 | 1.3 to 1.9 | 5.8 | 6.8 |
| 1.5 deg | 11.0 | 8.8 | 8.0 | 1.3 to 1.8 | 4.5 | 5.9 |
| **2 deg** | 10.3 | 7.9 | 9.2 | 1.2 to 2.0 | 4.5 | 5.3 |
| 3 deg | 10.7 | 7.1 | 7.4 | 1.4 to 1.8 | 4.2 | 5.0 |

**Decision.** `OdometryConfig.triParallaxDeg` is 2. 3 deg is a little better here but
breaks `76f5cdbb01` into ten maps instead of four and is worse in the pass on the phone
recordings (ratio 1.12 to the standard), so the value confirmed on both sets is taken.
Reason it helps, as far as understood: a point placed from a 1 deg angle has a depth error
twice as large, and such points pull the pose. The build line in `live_check` was out of
date (it needs `RecordingPass.swift` since the ARKit comparison); corrected.

### 3. Why every second frame hurts advio-15

**Question.** Every second frame helps the dim phone recordings and makes advio-15 three
times worse (10.3 to 33.5 cm, +- 1.0 over seeds, so not chance). Why?

**Where.** Aligned on the first 20 s, the two runs are alike until 36 s (errors of 2 to
8 cm); between 36 and 38 s the run on every second frame moves 80 cm off and stays there.
The distance covered per second stays right throughout, so it is a jump in position, not
a wrong size. A trace of the odometry (`trace=1`, new: tracks, tracks with a point, points
fitting the pose) shows at 35.59 s the points that fit the pose falling from 238 to 135 of
274 in one frame; that frame becomes a keyframe, the bundle adjustment removes the 123
points that do not fit it, and from then on tracked points are no longer placed (295
tracks, 26 with a point at 38 s) until the map is lost at 38.2 s.

**Refuted first** (each 33 to 41 cm, three seeds): no bundle adjustment, fewer keyframes
(`kfParallax=4`), a window of 16, both together, `kfMinShared=0.4`, `reprojPx=3`, the old
angle of 1 deg; tracks do not die younger (alive after 1 s: 140 against 176 of 292); and a
track whose rays stop meeting taken as a new track (built, 32 to 34 cm, removed again).

**Cause, as seen in the picture** (`advio15_35s_dot_wall.png`): at 35 to 37 s the left half
of the image is a wall panel with a regular grid of dots. Between two frames 67 ms apart
the image moves twice as far as between two 33 ms apart, far enough that a point is found
again on the neighbouring dot. Half the points do that together, which is a second set of
points that agree with each other, and the pose follows it. This was seen, not measured on
the tracks (`live_check` does not write them).

**Decision.** It is a risk of halving the rate itself, on any regular pattern (tiles,
fences, perforated panels), so every second frame stays one of the candidates when ARKit
chooses and does not become the standard. A guard is possible (a pose that jumps against
the speed so far is not taken) and not built.

### 2. The size of the path without ARKit

**Question.** On `74f9907916` the path is 19 to 22 % too small in every seed, on the dark
`5027634d8d` about 50 %. Where, and why?

**Where** (`local.py`: path length against ARKit's per 4 s). `74f9907916`: 0.93 to 1.08
up to 28 s, then 0.74, and 0.2 to 0.4 from 36 to 52 s, where the brightness is 2 to 6 of
255. One of the maps there lasts 10 s (seed 1), so this is not the short-map problem of
"Full pass against live".

**Hypothesis 1: the fit pulls the size down where the path is noisy.** The fit compares
size times the path's second difference with the accelerometer and puts all error on the
accelerometer's side. Noise in the path then lowers the size (the regression is diluted).
Test: the same equations divided by the size (`InertialAlignConfig.pathSide` 1), which
puts the error on the path's side. The dark stretch then comes out 1.7 to 2.5 times too
*long*. So the two forms bracket the truth, and where they differ by a factor of six the
data do not fix the size. With both sides alike (`pathSide` 0.5, the size is then the
ratio of the two sides' magnitudes) the stretch is at 0.5 to 0.7.

| Pass, cm from ARKit (size factor) | 74f9 | 5027 | loop | 9559 | 76f5 |
|---|---|---|---|---|---|
| error on the accelerometer's side (standard) | 40.4 (1.22) | 99.9 (1.52) | 12.4 (1.03) | 7.9 (0.96) | 7.5 (0.94) |
| both alike, 0.5 | 37.4 (1.19) | 87.5 (1.38) | 10.6 (1.00) | 8.3 (0.95) | 8.5 (0.92) |
| on the path's side, 1 | 32.3 (1.13) | 77.0 (1.28) | 12.3 (0.99) | 8.9 (0.93) | 11.2 (0.88) |

In the live chain on the eight recordings the mean goes from 4.5 cm (0) to 4.6 (0.3), 4.8
(0.5) and 5.0 (0.7), and `76f5cdbb01` from 6.8 to 10.4 % too large: on bright recordings
the path is already a little too large and this makes it larger. **Partly confirmed, not
adopted**: it trades the dim recordings against the bright ones.

**Hypothesis 2: the size wanders too freely over time.** Test: the allowed change between
two values of the size and between two maps cut from 0.15 to 0.05 and 0.02 (`scaleStep`,
`segSigma`). The dark stretch stays at 0.2 to 0.4 and everything else gets worse (9559:
7.9 to 11.2 cm at 0.02). **Refuted**: with a size held almost constant the stretch is
still short, so the visual path itself is short there, in the odometry's own units.

**State.** Not solved. `pathSide` stays as an option at 0. What would be needed is a fit
that knows how good the vision was in each stretch (the share of points that fit, the
brightness) and weighs the two sides by it; `inertialAlign` gets no such number today.
In near-darkness the honest answer may be that the size is not known, and the verdict
on the result page should say so.

### 4. Loop closing

**Question.** The odometry follows points from picture to picture and knows nothing of a
place it has seen before. Can a place seen twice be recognised and the drift between the
two visits be taken out, with our own means?

**Built** (`Odometry/LoopClosing.swift`, `RecordingPassConfig.loopClosing`, off; `final_check
loop=1`). While tracking, every half second a frame is described: its tracked points and
500 corners found anew, each by 256 brightness comparisons around it (BRIEF, on the
240-row image, 5 x 5 means). After the path is in metres, each described frame B is
compared with up to three earlier ones A that the path puts within 1 m (plus 5 % of the
path between), looking within 40 deg of the same way, at least 15 s earlier. A's points
that have a place in the map are looked for among B's corners, each within 10 deg of where
the path expects it. From the matches B's position is worked out against A's points
(position by RANSAC with the odometry's orientation and a limit of 2 deg, then orientation
and position refined, then a limit of 6 px). A loop needs 20 matches, 15 that fit, half
of the matches, and at most 5 deg of turn. The drifts are spread by least squares over the
described frames: neighbours alike within 2 % of the path between them (more where the
accelerometer carried the position), each loop within 2 cm.

**Steps and what each showed.**
- First version compared the tracked points of A with the tracked points of B: 19 matches
  per pair, 6 of them fitting. On frames 1 s apart it gave 9 loops with a drift of 1 cm,
  so the geometry is right; on frames 4 s apart none. The tracker follows other corners on
  the second visit.
- Looking for A's points among corners found anew in B, near where the path expects them:
  12 to 21 fitting per pair, loops on frames 4 s apart (drift 4 cm).
- The limit of 3 px (at 480 rows) was narrower than the corners are placed (whole pixels
  at 240 rows); with 6 px real revisits are accepted.

**Result** (pass, three seeds; places recognised per seed):

| | 74f9 | 5027 | loop | 9559 | 76f5 |
|---|---|---|---|---|---|
| places recognised | 0, 0, 0 | 0, 0, 0 | 1, 1, 3 | 1, 1, 1 | 0, 0, 0 |
| cm from ARKit without | 40.4 | 99.9 | 12.4 | 7.9 | 7.5 |
| with | 40.4 | 99.9 | 12.9 | 8.1 | 7.5 |

On `9559250e9a` the three seeds measure nearly the same drift (15, 18, 17 cm) and the
correction moves the end of the path away from ARKit's (start to end: ARKit 61 cm, ours 44,
with the correction 33).

**Reading.** The measured drift is repeatable and still not to be trusted as it stands:
B's position is worked out from A's points, which lie about 2 m away, and the map of A's
time has an error in size of 5 % or more (the same recording is 5 % too large in the live
chain), which moves B by 10 cm along the viewing direction. Drift and size error cannot
be told apart from one position. What ORB-SLAM does for a single camera, and what is missing
here, is to estimate the size between the two visits together with the position, from the
points both frames have in 3D. Without a measure of truth it also cannot be said whether
ARKit or the loop is right on `9559250e9a`.

**Decision.** In the code, off by default, not in the app's settings; the app's text that
our own odometry has no loop closing stays true for a user. Cost when on: under a second
on a two-minute recording; memory about 40 kB per described frame (5 MB per minute), not
measured on the phone.

### The candidates behind "Use ARKit as reference", chosen again

With 2 deg as the standard the third candidate of "A few settings to choose from" had
become the standard itself. Ten settings, five seeds, seven recordings under the new
standard (`code/eval/settings_search/res2.json`): every second frame still gains on the
dim recordings (65.0 to 41.8 and 24.4 to 19.9 cm after the size correction); as a third
candidate nine settings give 0.83 to 0.87 of a single run, which is one group. The list is
now standard, every second frame, and the standard with another draw (0.86; three draws
0.92). The gain over a single run is smaller than before because the standard got better.

**For the report.** Item 3 is a complete small investigation (a number, where in time,
seven refuted explanations, the cause in a picture). Item 2 shows a classical effect
(a regression diluted by noise in the regressor) with both bounds measured. Item 4 is an
honest negative result with a named reason.

**Not checked.** Nothing here ran on the phone, and the app was not compiled (the new file
is in the Xcode project; `plutil` accepts the project file). The numbers of earlier
sections were measured with 1 deg and are not repeated with 2.

## Fixing the three (1 Dec 2026)

The three items "Four improvements" left open, taken up again. Two statements of that
section turned out wrong and are corrected here; the section itself is left as written.

### Every second frame: the cause measured, and repaired

**Two predictions of the first explanation failed.** If points hop to the next dot, the
position should jump, and a single point should land far from where it was expected.
A guard against a position more than 1 to 5 usual steps from the one expected at constant
speed never fired at the failing frame (32.7 to 34.3 cm). Giving up points that land 1.5
to 4 px from their expected place changed nothing either (33.7 to 34.7 cm; at 1 px it
removed good points, 130 cm). Both were removed again.

**Measured instead** (`trace=1` now writes, for a frame where under 70 % of the points
fit, where both groups are and how each moved; picture: `advio15_frame534_points.png`).
At frame 534 the 135 points that fit the position all lie in the left part of the dotted
wall (x from -0.54 to -0.18 focal lengths); the 139 that do not are the right part of the
same wall, the cushion and the table, and miss by 7.3 px. The two groups move apart by
about 3 px (at 240 rows) in this one frame, and by about 1 px in the frames around: the
left group does not hop, it creeps, all of it together. A flat wall cannot do that, and
the points off the pattern side with the right group, so the left group is the wrong one.
It is taken because it has a few points more that agree, and with it the bundle
adjustment then removes the right ones.

**Correction of "Four improvements".** The cause named there (the dotted wall) holds; the
mechanism does not: no hop to the next dot and no jump of the position, but a slow common
drift of the points in one region, which wins a vote counted in points.

**Repair.** `locate` judges a position by the points that fit it with at most `perCell`
counted per part of the image (`cellSize` 0.2 focal lengths): many points in one region
no longer outvote fewer spread over the picture. Live chain, five seeds:

| | advio-15, every 2nd frame | advio-15 | 9559 | 76f5 | object scans | mean of the eight | worst seed |
|---|---|---|---|---|---|---|---|
| all points counted (before) | 33.5 | 10.3 | 7.9 | 9.2 | 1.2 to 2.0 | 4.5 | 5.3 |
| 3 per part | 14.6 (one seed of five at 33.2) | 10.5 | 8.0 | 6.9 | 1.3 to 1.8 | 4.2 | 4.8 |
| **2 per part** | 9.9 (9.3 to 11.2; ten seeds: mean 10.5, worst 14.1) | 10.2 | 7.8 | 7.8 | 1.5 to 2.0 | 4.3 | 5.1 |
| 2 per part of 0.15 | | 10.7 | 8.6 | 7.3 | 1.4 to 1.9 | 4.4 | 5.1 |

Pass on the phone recordings (cm from ARKit, three seeds): 74f9 40.4 to 39.0, 5027 99.9 to
95.9, loop 12.4 to 11.0, 9559 7.9 to 7.6, 76f5 7.5 to 8.4.

**Decision.** `OdometryConfig.perCell` is 2 (the value that holds on the wall in every
seed). Every second frame stays a candidate and not the standard for another reason: with
the repair it is still worse on the bright recordings (pass: 9559 7.6 to 10.9, loop 11.0
to 14.5 cm) and better on the dim ones (39.0 to 27.2, 95.9 to 71.5).

### The size in the dark: the cause

**Weighing by the number of fitting points: refuted before it was tried.** The idea was
to use the balanced fit only where vision is weak (`pathSideWeak`, built). But the dark
stretch of `74f9907916` has 52 to 107 points fitting per frame, as many as bright
stretches elsewhere (30 to 60 on parts of the loop). The number of points does not say
that vision is poor there.

**What the points do there** (`final_check tracks=`; image motion over five frames,
against what the gyro says the image moved by turning alone):

| 74f9907916 | by the gyro | median of the tracks | tracks that moved under a quarter of it |
|---|---|---|---|
| 0 to 24 s (bright) | 10 to 23 px | 10 to 31 px | 0 to 4 % |
| 28 to 36 s | 4.5 to 8 px | 3.3 to 6.6 px | 7 to 24 % |
| 36 to 48 s (brightness 2 to 6) | 1.9 to 7.5 px | 0.4 to 1.2 px | 36 to 65 % |
| 48 to 56 s | 5 to 11 px | 5 to 14 px | 2 to 13 % |

In the dark up to two thirds of the tracked points stay where they are in the image while
the camera turns. They are not on the scene but on what the sensor adds itself, which the
brightness normalisation of the tracker lifts to the strength of a real corner. Such
points tell the odometry that the camera stands still, and many of them fit together,
which is why the map holds and the path comes out at 20 to 40 % of its length.

**Repair tried** (`LiveTrackerConfig.stuckBelow`): in a frame darker than a limit, a point
that moved under a quarter of what the gyro moved the image (checked every 2 px of it) is
given up. Only in the dark, because in a bright picture a point that stays in place while
the camera turns is one the camera circles, as in every object scan.

| Pass, cm from ARKit (size factor; after the size correction) | 74f9 | 5027 | loop |
|---|---|---|---|
| off | 37.8 (1.19; 24.5) | 90.3 (1.44; 61.2) | 12.3 |
| below 12 | 52.7 (1.24; 38.2) | 84.7 (1.16; 77.7) | 12.3 |
| below 20 | 46.7 (1.14; 38.8) | 90.3 (1.23; 80.3) | 15.8 |
| below 30 | 43.8 (1.17; 34.9) | 87.2 (1.31; 70.2) | 10.5 |
| in every frame | 43.9 (1.21; 30.1) | 93.8 (1.23; 83.9) | 14.0 |

(measured with 3 points per part.) The size does what the cause predicts on the darkest
recording (44 % too small to 16 %), and the path is farther from ARKit: without those
points the map is lost, and through seconds without a map only the accelerometer carries
the position.

**Decision.** `stuckBelow` stays in the code at 0. What the app does instead: the pass
counts the frames darker than 12 (`RecordingPassResult.darkShare`, `dark_share` in
`summary.json`), and from 5 % on the result page says that this share was too dark, that
the path is too short there and the size not to be trusted (from 30 %: not reliable).
**The size error in the dark is explained, not removed.**

### Loop closing: a fault corrected, a wrong reading withdrawn, a switch

**Fault.** A map point was put in metres from the frame at which it was first placed, with
the size of that moment. Where the size changes over time, such a point does not lie where
frame A, seconds later, sees it. Now every point is put relative to the frame A it is used
with, at A's size. Each loop is also logged with how far B is from A by the odometry and
by the points.

**The reading in "Four improvements" was wrong.** It said a map 5 % wrong in size moves B
by 10 cm. A map wrong in size about A moves B by 5 % of the distance between A and B,
which is a centimetre or two. What moved B was the fault above.

**Against ARKit, per loop** (distance from A to B; ARKit's is the measure here):

| Loop | odometry | by the points | ARKit |
|---|---|---|---|
| loop recording, 20 s to 123 s | 0.435 m | 0.619 | 0.603 |
| loop recording, 21 s to 123 s (another seed) | 0.273 | 0.260 | 0.264 |
| loop recording, 39 s to 54 s (three seeds) | 0.286, 0.300, 0.246 | 0.302, 0.286, 0.272 | 0.269 |
| `9559250e9a`, 3.5 s to 24 s (three seeds) | 0.440, 0.479, 0.508 | 0.374, 0.351, 0.376 | 0.508 |

On the loop recording the points agree with ARKit to 2 or 3 cm, in one case where the
odometry is 17 cm off. On `9559250e9a` they are 13 to 16 cm short in all three seeds; frame
A is 3.5 s into the recording, where the size is least settled, which is the likely reason
and was not checked.

**Whole path** (pass, three seeds, with 2 points per part): 74f9 39.0 to 38.7, 5027
unchanged, loop 11.0 to 12.3, 9559 7.6 to 7.6, 76f5 unchanged. Places recognised per seed:
0 to 2. Neutral within the spread between seeds.

**In the app.** Settings, "Our own odometry", "Loop closing", off by default
(`ResultSettings.ownLoopClosing`); the result page says whether it was on and, if no place
was recognised, that the distance between start and end is then still the drift;
`loop_closing` and `loops` in `summary.json`. Off by default because it shows no gain here
and because the distance between start and end is meant to judge plain odometry.

### State

The app compiles with all of this (`xcodebuild`, unsigned: build succeeded). Nothing ran
on the phone. Tools, summaries and both pictures: `code/eval/four_improvements/`.

**For the report.** The first explanation of item 3 was plausible, written down, and made
two predictions that failed; only the picture of both groups of points showed what
happens. The size in the dark is the same lesson the other way round: the explanation is
confirmed (the size comes right when the points are removed) and the result is still
worse.

## Rolling shutter in the app (1 Dec 2026)

**Question.** The sensor reads a picture row by row, so the rows of one frame are taken at
different times. The Python pipeline can estimate the readout time and correct for it
(`rolling_shutter.py`, `selfcalib`); the app took every frame as one instant. Does that
cost accuracy on the phone's recordings, and what readout time do they have?

**How large it could be.** Turn rate of the recordings (median, 95th percentile) and the
shear across the picture this would give over an assumed readout of 20 ms (px at 480 rows):
`76f5cdbb01` 30 and 60 deg/s, 9.4 px; `9559250e9a` 32 and 76 deg/s, 11.8 px; `74f9907916`
17 and 47 deg/s, 7.2 px; loop `77140aa721` 10 and 28 deg/s, 4.3 px; advio-15 13 and 32 deg/s,
5.0 px. Against a limit of 2 px for a point to fit, that would matter, if the readout
really took 20 ms.

**The readout time from the recordings** (`eval/rolling_shutter/readout.py`: the
self-calibration of the Python pipeline, 120 s of each recording; it fits the time of each
tracked point as the frame's time plus its row times the readout, for a camera that only
turns):

| Recording | readout | direction | gain of the fit |
|---|---|---|---|
| `76f5cdbb01` | 12.3 ms | top to bottom | 0.5 % |
| `9559250e9a` | 8.8 ms | bottom to top | 0.2 % |
| `74f9907916` | 34.7 ms | top to bottom | 1.4 % |
| loop `77140aa721` | 3.0 ms | top to bottom | 0.02 % |

Four recordings, four answers, and none explains more than 1.4 % of the residual (the
estimator's own limit for "observable" is 3 %). The fit assumes far points and a camera
that turns; on the object scans the image motion is mostly the camera moving around a
near object, which the fit cannot tell from a readout time. The loop, with the farthest
scene and the most points, gives 3 ms and next to no gain, which speaks for a short
readout, without being a measurement.

**Correction in the pass** (`RecordingPassConfig.readout`, signed, in seconds;
`readoutAlongColumns`; `final_check readout=<ms>`): every ray is turned by what the gyro
measured between the frame's time and the time of its row, so all rays of a frame refer
to one instant. Rotation only. With 0 the path is identical to before (checked).

| Pass, cm from ARKit, three seeds | 74f9 | 5027 | loop | 9559 | 76f5 |
|---|---|---|---|---|---|
| -30 ms | 44.0 | 88.5 | 15.5 | 17.9 | 9.3 |
| -20 ms | 40.9 | 97.7 | 10.4 | 8.2 | 8.2 |
| -10 ms | 39.2 | 122.2 | 11.4 | 5.5 | 7.1 |
| off | 39.0 | 95.9 | 11.0 | 7.6 | 8.4 |
| +10 ms | 37.0 | 101.5 | 11.7 | 11.2 | 8.5 |
| +20 ms | 37.5 | 95.3 | 10.9 | 14.3 | 11.5 |
| +30 ms | 38.5 | 141.2 | 11.2 | 14.8 | 7.8 |
| +20 ms along columns | 36.0 | 93.1 | 13.2 | 10.8 | 9.2 |
| -20 ms along columns | 51.4 | 96.0 | 14.8 | 10.8 | 9.0 |

No readout time is better on all recordings, and the best per recording differ in sign
(-10 ms on the two object scans, +10 ms on the dim one). 30 ms in either direction is
worse on the object scans, which is the one thing these numbers do say: the readout is
not that long.

**Decision.** The correction is in the app's pass and off. It needs the readout time of
the phone, and that needs a recording made for it: the phone held in one place and turned
fast (well over 100 deg/s, left-right and up-down, 20 s) in front of a far, detailed scene.
That is on the list for the recordings still to be made. If it comes out at a few
milliseconds, as the loop suggests, the correction changes rays by under a pixel at these
turn rates and stays off; the report can then say so with a number.

**Not checked.** The live odometry while recording has no such correction; ORB-SLAM3
has no rolling-shutter model at all (a limit of ORB-SLAM3 the project description asks to
name).

### The readout time from the odometry (1 Dec 2026, later)

**Question.** iOS does not report the readout time, and the estimate above needs fast turns
in front of a far scene. Can the odometry measure it on an ordinary hand-held recording?

**First idea, refuted.** Once path and map exist, a map point seen a share $s$ of the
picture's height below the middle should miss its expected place by readout times $s$
times its image velocity: one unknown, 80 000 observations, least squares in closed form
(sigma 0.03 ms). Test with a known answer: a rolling shutter of +20 ms and of -15 ms put
into the rays of `76f5cdbb01`. Found: +0.5 and -0.5 ms per round, over four rounds 2.1 and
-1.9 ms. Comparing every point with itself across frames (its own mean taken out, so that
what its place in the map took up drops out): 0.7 ms per round. Not the points' places
are the reason but the selection: the odometry rejects observations that miss by more
than 2 px, so those the rolling shutter moved most are neither in the map nor in the
errors. Removed again.

**Second idea, kept** (`Odometry/RollingShutter.swift`, `RecordingPassConfig.estimateReadout`,
`final_check estimateReadout=1 inject=<ms>`). Use the selection itself: correct the rays
for a candidate readout time, run the odometry, count the points that fit the position,
summed over all frames. Fifteen candidates from -30 to +40 ms; a parabola through the
counts within 12 % of the highest gives the peak. Only the odometry is repeated, not the
tracking (9 s for a recording of 25 s, 45 s for two minutes, on the Mac).

**Check by injection** (peak, mean of three seeds, spread between seeds):

| Recording | nothing put in | +20 ms put in | -15 ms put in |
|---|---|---|---|
| `9559250e9a` (17 Pro) | +5.2 (1.1) | +22.6 (0.8): moved by 17.4 | -9.7 (0.8): moved by -14.9 |
| `76f5cdbb01` (SE) | +2.5 (1.7) | +23.0 (10.8; seeds 19, 38, 12) | -11.5 (0.7): moved by -14.0 |
| `74f9907916` (17 Pro) | -0.4 (1.0) | +18.8 (2.7): moved by 19.2 | no clean peak in one seed (others -22, -16) |

What is put in is found again to within 1 to 3 ms where the parabola fits; in two of nine
cases one seed gives no usable peak.

**Measured, nothing put in** (`eval/rolling_shutter/peaks_2026-12-01.txt`): 17 Pro: `9559250e9a`
+5.2, `1b44435d50` +7.3, `74f9907916` -0.4, loop +3.5 (spread 5.6), the dark `5027634d8d`
no peak (and the pass says so and does not use it), the 10 s clip `c4f26ee668` no peak.
SE: +2.5. The recordings of one phone differ by more than the seeds of one recording, so
the number is good to about 3 ms: **about 3 ms on the 17 Pro, about 2 ms on the SE**, read
from the top row down. Both are at the short end of what is reported for phones (5 to
33 ms, `docs/RESEARCH.md`).

**Does correcting for it help?** Pass, three seeds, cm from ARKit:

| | 74f9 | 5027 | loop | 9559 | 76f5 |
|---|---|---|---|---|---|
| off | 39.0 | 95.9 | 11.0 | 7.6 | 8.4 |
| 4 ms | 38.3 | 98.5 | 9.6 | 7.7 | 8.5 |
| measured per run and used | 41.5 | 95.6 | 10.3 | 11.0 | 8.8 |

No. At 3 ms and the turn rates of these recordings (95th percentile 28 to 76 deg/s) the
picture shears by 0.7 to 1.8 px between top and bottom, under the limit of 2 px for a
point to fit. Measuring it per run and using that is worse on `9559250e9a`, because the
measurement itself scatters by a few milliseconds.

**Decision.** Default unchanged: no correction, no measurement. The measurement stays as
an option for a phone not seen before. For the report: the rolling shutter of these phones
was measured without any help from the system, by a method checked against a known
answer, and it is too short to matter at hand-held turn rates. The recording with fast
turns asked for above is no longer needed for the readout time; it would still show
whether the correction helps when the phone is turned fast.

**Not checked.** ADVIO's iPhone 6s, an older and probably slower sensor: the recording is
not in the app's format, and `live_check` has no readout option. ORB-SLAM3 with corrected
images on the phone.

### In the app's settings (1 Dec 2026, evening)

Settings, "Rolling shutter", two switches, both off. "Measure the readout time": the next
computation measures it from the recording (in the first run only, when several runs are
made for ARKit as the reference), the result page shows it with its uncertainty or says
that the recording gave no clear value, and the value is kept for the phone
(`ResultSettings.readout`). "Correct for it": every result is corrected with the value
kept; the result page says with how many milliseconds. `summary.json` holds
`readout_used_s`, `readout_measured_s`, `readout_trusted` and the count per candidate
(`readout_counts`). With both off the path is identical to before (checked on the Mac);
the app builds. Not run on the phone: the time of fifteen runs of the odometry there is
not known.

## With and without loop closing from one recording (1 Dec 2026, evening)

**Question.** The measure for the report is a walk that ends where it started, with the
distance between start and end as the error, loop closing off. To see what loop closing
does, the same walk would have to be judged with it on. Can one recording give both?

**Answer.** For our own odometry yes, from one computation: loop closing is applied to
the finished path, so the pass keeps the positions from before it
(`RecordingPassResult.plain`). The result page shows both distances ("ends 0.44 m from its
start ... without loop closing the same recording ends 0.52 m ..., from the same
computation"), `summary.json` holds `start_to_end_m` and `start_to_end_plain_m`, and the
plain path is stored as `trajectory_plain.txt`. For ORB-SLAM3 loop closing is inside the
system, so it takes two computations; the page keeps the distance of the last one with
the other setting and shows it as "from an earlier computation".

**In the app.** A switch "Loop closing" under the compute button of the result page, for
the engine shown (the same setting as in the settings screen). Switch, then "Compute
again".

**Checked on the Mac** (`final_check loop=1` prints both): `9559250e9a` 0.436 m with and
0.521 m without (one place recognised; ARKit's own path ends 0.613 m from its start, so
this walk did not end on its starting point); loop `77140aa721` 0.654 and 0.645 m, 0.695
and 0.692 m (ARKit 0.744 m). With no place recognised only one distance is shown. The
default path is unchanged. Not run on the phone.

**Note for the recordings.** Neither of these two walks ended where it began, which is
why they cannot serve as the measure. The team's walks have to end on a marked spot.

## Three ideas from the literature (1 Dec 2026, night)

**Question.** Three standard remedies, each aimed at a weakness measured above: modelling
the lens distortion (the suspect for why a converging bundle adjustment hurts, "The
odometry on the phone", 2b); using the moments the phone is held still (zero-velocity
updates, as in pedestrian navigation and OpenVINS's static start); and rejoining the map
from before a loss by the pictures (ORB-SLAM's relocalisation) instead of guessing the
new map's size. Each was built as an option, off, and measured on the five phone recordings
with three seeds against a baseline run the same evening (which reproduces "Fixing the
three": 39.0 / 95.9 / 11.0 / 7.6 / 8.4 cm). Numbers: cm from ARKit after a rigid fit, mean
over the seeds with the lowest and highest seed.

**Result: none helps. The most useful finding is a refutation.**

| | 74f9 (dim) | 5027 (dark) | loop | 9559 | 76f5 (SE) |
|---|---|---|---|---|---|
| standard | 39.0 (35.4-42.0) | 95.9 (91.3-101.6) | 11.0 (10.1-12.5) | 7.6 (7.6-7.7) | 8.4 (7.9-9.0) |
| distortion, k1 0.02 | 38.0 (33.5-40.7) | 93.8 (89.9-97.2) | 11.7 (10.7-13.1) | 9.1 (8.7-9.3) | 9.5 (8.4-11.6) |
| distortion, 17 Pro's fit (k1 0.10, k2 -0.15) | 45.4 (43.1-49.3) | 88.9 (85.3-94.3) | 13.5 (9.3-18.8) | 12.0 (10.0-13.2) | 6.9 (5.5-9.2) |
| distortion, SE's fit (k1 0.05, k2 -0.10) | 41.9 (36.6-44.8) | 94.8 (85.6-100.5) | 11.6 (11.1-12.2) | 12.0 (11.7-12.2) | 6.4 (5.9-7.3) |
| bundle adjustment of 5 steps | 55.9 (46.5-64.5) | 117.2 (107.6-134.0) | 12.3 (10.7-13.7) | 12.8 (11.9-13.4) | 10.1 (9.0-10.8) |
| the same with k1 0.02 | 64.5 (61.5-69.4) | 116.3 (111.2-120.3) | 19.9 (18.7-20.7) | 10.6 (9.7-11.7) | 12.1 (11.8-12.4) |
| still moments, 0.05 m/s | 39.0 | 95.9 | 11.4 (10.5-12.8) | 7.6 | 8.4 |
| rejoining after a loss | 39.0 | 97.1 (91.3-101.6) | 11.0 | 7.6 | 8.4 |

All results and logs: `code/eval/three_improvements/` (`results.txt`); tools in
`code/eval/distortion/radial.py` and `code/eval/still/detector.py`.

### 1. Lens distortion

**Is it there?** ARKit gives no distortion for the back camera (`odometry.csv` has the
columns, empty; the app's `DistortionEncoder` only receives Apple's table with depth from
the front camera, so no recording holds it). Test (`radial.py`): the tracks of the pass
(`final_check tracks=`) triangulated with ARKit's poses, read 16 ms after the timestamp
("Refining ARKit's path"); each residual split into its signed radial part and the rest.
Same shape on two phones: points near the centre seen 0.2 to 0.4 px too close to it,
points at 0.3 to 0.6 focal lengths 0.2 to 0.4 px too far out, back to zero at the edge,
against a residual of 1.0 to 1.3 px. Fitted on even tracks and judged on odd ones: one term
k1 lowers the held-out residual by 1 to 6 %, two terms by 11 % (17 Pro, `9559250e9a`) and 2 %
(SE, `76f5cdbb01`).

**Does it help the path?** (`RecordingPassConfig.distortionK1`, `distortionK2`, applied
where the pass turns pixels into rays; `final_check k1= k2=`.) No. One term moves the dim
recordings a little one way and the bright ones the other, within or near the spread. The
17 Pro's own two-term fit makes three of its four recordings worse (9559 7.6 to 12.0, 74f9
39.0 to 45.4 cm), the very recording it was fitted on included. So the radial pattern on
the 17 Pro is not a lens distortion the odometry suffers from; it comes with ARKit's poses
or the triangulation. The SE's own values do improve its one recording beyond the spread
(8.4 to 6.4 cm); one recording cannot carry that.

**The refutation.** The bundle adjustment that takes steps stays as much worse with the
correction as without it (5 steps: 39.0 to 55.9 cm; with k1 0.02 64.5). Lens distortion is
not why converging makes this odometry worse, which takes the first candidate off the list
in "The odometry on the phone", 2b. The remaining ones there: the time offset, the tracks'
own drift, the rolling shutter (measured short since).

**Decision.** Off (0, 0). If it is ever switched on, the preview (`LiveOdometry.swift`,
where it makes rays) and ORB-SLAM3's settings need it too, or the engines no longer share
one camera model (pointed out by the session doing the app's pages).

### 2. Still moments

**The equation.** In the fit the position is the scaled visual path plus the integrated
accelerometer, linear in time; a velocity of zero at a still frame k, worked out from a
located stretch [i, j] of one map, gives
`s (p_j - p_i) / dt + g (t_k - (t_i + t_j) / 2) + ((B_j - B_i) / dt - VB_k) b = (W_j - W_i) / dt - V_k`.
Inside a map this ties gravity and the bias; next to a map, in a gap, it also ties that
map's size to the accelerometer (the motion before the stop has to explain the stop).
In a gap the position is held through the still stretch instead of being carried by the
accelerometer. (`InertialAlignConfig.zeroVelocity`, `stillFrames`; `final_check
zeroVelocity=`.) The other session checked the equation against `carried`, the stencil and
the gap equation independently, and found a fault in the first version of the gap bridging
(a still, moving, still gap was held throughout), corrected before the numbers above.

**Which frames are still?** (`detector.py`, against ARKit's speed under 3 cm/s.) Hand-held,
rarely and only nearly: at a turn rate under 0.1 rad/s and an accelerometer spread under
0.01 g over 0.4 s, 2 to 6 % of the frames, of which ARKit calls 93 % still on the loop and
28 to 51 % on the others (median ARKit speed in them 0.4 to 4 cm/s). Hence a soft condition
of a few cm/s. (`imu.csv` holds the accelerometer in g, the fit in m/s^2.)

**Why it changes nothing.** Of the 55 losses of the five recordings (seed 0) not one gap
contains a still frame: maps are lost while the phone turns, never while it is held still.
The still frames (62 on the loop, 28 on 9559, none on the others) lie inside maps, where 15
and 5 soft conditions add nothing to thousands of stencils. The loop's 11.0 to 11.4 cm is
within the spread. **Decision:** off.

### 3. Rejoining the map from before a loss

**Built** (`rejoinMaps` in `Odometry/LoopClosing.swift`, `RecordingPassConfig.rejoin`;
`final_check rejoin=1`). After the odometry and before the fit: frames B of the first 4 s of
a new map are located against the points of frames A from the last 3 s of the old map, with
loop closing's descriptions (only old points placed before the loss, since a track that
survives the loss is triangulated again in the new map). Two or more located B give the new
map's size and shift relative to the old one (the orientation is carried across by the gyro);
the new map is then put in the old one's frame and made part of it. Guards: the located B
must spread over 5 % of the distance to their points (15 % with only two, since two say
nothing about the size along the line between them, a point raised in review), the size
within 1/3 to 3, the misfit under 25 % of the spread.

**What happens.** 1 of 179 losses joined (five recordings, three seeds; measured before the
guard for two frames was raised from 5 to 15 %); that one, on the dark recording, made it
worse (95.9 to 97.1 cm). Counted per attempt: the old map has 50 to
260 points per A frame, of which a median of **0 to 9 lie inside the picture of B**. The map
is lost because the phone turns away, so the old map is out of view when the new one starts.
The one loss with points in view (loop, 117.8 s: 64) got 12 matches where 20 are needed,
and on the loop at 23.7 s five B were located but lay at 4.6 % of the distance apart, too
close for a size: the frames after a loss caused by turning on the spot have no baseline
either. **Decision:** off. A map is rejoined when the camera comes back to it, which is loop
closing; what that still lacks for this purpose is estimating the size between the two
visits ("Four improvements", 4).

### For the report

Three remedies that work elsewhere and do nothing here, each with the reason measured:
the distortion fitted from the tracks does not transfer to the path, and it is not why the
bundle adjustment hurts; the phone is never still when a map is lost; and a map lost by
turning cannot be found again in the next frames, because it is behind the camera. All
three say the same about the remaining error: it is in the turns, and in the dark.

## Across a loss, early signs, and settings that follow the conditions (1 Dec 2026, night)

Four pieces of work from the same night, in the order they were done. Unless said otherwise:
full pass (`final_check`), cm from ARKit after a rigid fit, mean over the seeds with the
lowest and highest seed in brackets. The review and the protocol of the last part (what had
to hold at each step, fixed before the runs) came from the session doing the app's pages.
Results and tools: `code/eval/guidance/`, `code/eval/across_loss/`,
`code/eval/triangulation_sweep/`, `code/eval/adaptive/`.

### 1. Do the hints warn before a loss?

**Question (user).** After a computation the result page said the map was lost many
times, and nothing during the recording had said so. Are the hints too lenient?

**Hints against the losses** (`losses_vs_hints.py`, the three recordings of 30 Nov, which
log what the hints showed): 25 of 49 losses of the full pass came with no hint in the 3 s
before; at those moments the tracker's count of "mappable" points was 57 to 206, where a
warning starts below 60. Since 1 Dec the count is also too optimistic by construction: the
tracker calls a point mappable from 1 deg of parallax (`LiveTrackerConfig.parallax`), the
odometry places it only from 2 deg (`triParallaxDeg`, "Four improvements").

**Does anything the phone has per frame warn in time?** Criterion (from the review): a
median lead of at least 0.5 s, at a level that is exceeded at most 15 % of the time without
a loss following. Four candidates, all with the full pass's losses (`trace=1`):

| Signal | Best level | On before | Median lead | On, of the time | Rises without a loss |
|---|---|---|---|---|---|
| points fitting the position (`lead_time.py`, 55 losses) | under 40 | (35 % within 0.1 s) | 0.17 s | 21 % | 77 |
| the same | under 60 | | 0.31 s | 38 % | 132 |
| expected smear, turn rate x focal x exposure (`smear_lead.py`, 49 losses) | 1 px | 69 % | 0.07 s | 23 % | 171 |
| the same | 0.5 px | 92 % | 0.40 s | 53 % | 348 |
| turning without parallax, 5 deg in the last second (`starvation_lead.py`, 159 losses) | parallax under 1 deg | 61 % | 0.13 s | 16 % | 99 |
| the app's own "move sideways" hint (`warn_spot`) | | 4 % | 0 | 5 % | 17 |

All fail. The smear explains little (most losses come at 0.5 to 2 px; blur costs about 2
points of survival, stage 3c), and the losses come from turning without moving sideways
(stage 3d), which the starvation signal measures and still does not foresee by half a
second. **On these recordings the losses are abrupt at the half-second scale, and no quantity
the phone has per frame warns of them.** The breaks they cause are short: median 0.27 s, 68 %
under 0.5 s, 85 % under 1 s, the longest 9.7 s (loop), bridged by the accelerometer in the fit.

**What the app does now** (built by the session doing the app's pages, from these numbers):
the loss is shown when it happens, with its cause and a running count; the reserve bar shows
the points that fit the position (`LiveMapSnapshot.fitting`, `fittingLeast`, added for it);
the result page says the path was carried across N short breaks; `guidance.csv` logs
`fitting`, `fitting_least`, `maps` and `exposure_s`. The yellow "move sideways" hint stays as
advice; it has no measured power to predict.

### 2. Three ways to keep the map across a loss

All three are options in `OdometryConfig`, off; with them off the path is byte-identical to
before (checked on all five recordings and three seeds). Five phone recordings, seeds 0-2:

| | 74f9 (dim) | 5027 (dark) | loop | 9559 | 76f5 (SE) |
|---|---|---|---|---|---|
| standard | 39.0 (35.4-42.0) | 95.9 (91.3-101.6) | 11.0 (10.1-12.5) | 7.6 (7.6-7.7) | 8.4 (7.9-9.0) |
| handover, as one map | 55.8 (32.2-74.3) | 115.5 (108.2-121.7) | 18.2 (15.0-19.9) | 7.6 | 9.5 (8.2-11.2) |
| handover, size only, maps apart in the fit | 43.5 (35.6-47.8) | 100.7 (91.4-105.9) | 8.8 (8.2-9.8) | 7.6 | 8.8 (8.2-9.1) |
| handover, strict (8 points, misfit 5 %) | 39.1 (35.6-42.0) | 94.6 (89.2-101.6) | 11.0 | 7.6 | 8.4 |
| lower angle (1 deg) under 30 fitting points | 45.0 (38.0-50.4) | 92.4 (90.0-94.4) | 10.2 (9.6-10.7) | 10.3 (6.2-18.0) | 9.6 (9.0-10.2) |
| lower angle under 40 | 40.7 (39.5-41.8) | 91.2 (88.9-93.8) | 9.7 (8.1-11.7) | 7.7 (6.5-8.9) | 8.6 (6.2-10.3) |
| turning on the spot, up to 1 s | 45.7 (41.5-49.5) | 94.0 (91.1-97.4) | 10.3 (9.5-11.3) | 6.9 (6.6-7.4) | 6.9 (6.2-7.8) |

**Handover through shared points** (`handover`). The tracker follows points through a loss,
so a track placed in the old map and placed again by the new one is a point seen by both;
their two places give the new map's size and shift. About 40 % of the losses have 6 or more
such points, agreeing to 3 to 10 % of their depth, and the size they imply is 0.28 to 2.3
times the odometry's guess (`shared_points_seed0.txt`). Merging into one map is clearly worse;
correcting only the size helps the loop beyond the spread and costs on the dim recording; the
strict version almost never applies (2 handovers in seed 0). After a review the shared points
are restricted to those that fitted the last located frame (the others are biased towards
wrong places, since the map was lost because too few fitted), the size comes from a
similarity fit, and at least 70 % of the points must agree; this version is in the code and
not measured.

**Turning on the spot** (`rotationOnlyLongest`, after Pirchheim et al. 2013): when a frame
cannot be located but the shared tracks moved by less than 0.5 deg with the gyro's rotation
taken out, the position is held and the map kept. It improves both bright hand-held
recordings beyond the spread (9559 7.6 to 6.9, SE 8.4 to 6.9 cm) and makes the dim one worse
(39.0 to 45.7). Every one of its firings on 74f9 lay in the dim part (26 to 52 s), where points
stuck to the sensor's pattern make movement look like turning. A guard is in the code and
not measured: no holding in frames darker than 28 (`rotationOnlyDimBelow`, brightness handed
over by the pass).

**Lower angle near run-out** (`lowAngleBelow`, stage 3d: "not tried"): fewer breaks (74f9 12 to
7 maps, SE 4 to 1 in seed 0), no clearly better path.

**Decision.** All off. The most promising is turning on the spot with the dim guard; it needs
its own step with a pass criterion fixed beforehand.

### 3. The triangulation angle, finely

**Question (user):** does 2 deg instead of 1 make a difference? Seven phone recordings, five
seeds each; ratio = geometric mean over the recordings of the mean against 2 deg; maps =
median number per run on 74f9 / 5027 / loop (`triangulation_sweep/results.txt`):

| Angle | 0.25 | 0.5 | 1 | 1.5 | **2** | 2.5 | 3 | 4 | 6 | 8 |
|---|---|---|---|---|---|---|---|---|---|---|
| ratio | 2.50 | 1.76 | 1.11 | 1.06 | **1.00** | 1.08 | 1.26 | 1.49 | 2.67 | 2.70 |
| worst recording | x11.2 | x3.6 | x1.40 | x1.90 | | x1.42 | x2.0 | x2.3 | x137 | x115 |
| maps | 9/20/5 | 9/20/5 | 9/24/6 | 10/31/7 | 12/38/7 | 15/46/7 | 21/50/9 | 25/55/13 | 30/63/20 | 36/68/30 |

2 deg is the bottom of a U; 1 against 2 deg is a real, modest difference (11 % on average, up
to 40 % on one recording); 1.5 to 2.5 deg is a plateau. A smaller angle places more points and
breaks the path less often, with worse depth; a larger one breaks it far more often; from
6 deg the dark recording fails completely. The standard's own spread: 74f9 34.7-42.0,
5027 79.6-177.6, loop 10.1-14.1, 9559 7.5-7.7, 76f5 7.5-9.0 cm.

### 4. Settings that follow the conditions

**Question (user):** can the whole computation adapt to the conditions (light and so on)?
Known in parts (to be checked before it is cited): Messikommer et al., "Reinforcement Learning
Meets Visual Odometry" (ECCV 2024) chooses keyframes and grid size per frame inside SVO/DSO;
active exposure control (Zhang, Forster, Scaramuzza, ICRA 2017); learned VIO that chooses per
frame whether to use the picture (Chen et al., CVPR 2019; Yang et al., ECCV 2022); an
image-conditioned, learned online tuning of the front end (arXiv 2603.21785). What is ours to
test: a small set of measured rules in a classical monocular VIO on a phone, and hindsight,
since the pass runs after the recording and may look at what came after a stretch.

**What was required at each step, and whether it was met:**

| Step | Required (fixed before the runs) | Met? |
|---|---|---|
| 1. Does the choice per stretch beat chance? | the best of 5 settings per 4-s window beats the best of 5 seeds of the standard (null oracle) by more than the null's spread, on 3 of 5 recordings | **no** (2 of 5) |
| 2. A rule frame by frame: every second frame while the picture is under brightness 30 | better than the standard on both dim recordings; not worse than every second frame throughout; bright recordings unchanged; the same verdicts at 20 and 45 | **no** (3 of 4 failed) |
| 3. A rule per recording: every second frame throughout if over 20 % of the frames are under 30 | the better rate, or within the spread of it, on all seven; mean better than the standard | **yes**, on the recordings it was formed on |

**Step 1** (`oracle.py`, windows of 4 s on ARKit's clock, error of the 2-s displacement after
each run's own rigid fit; settings: standard, every second frame, turning on the spot,
lower angle under 40, handover size only; mean window error in cm):

| | best single setting | null oracle (5 seeds) | real oracle (5 settings) | |
|---|---|---|---|---|
| 74f9 (dim) | 7.78 (every second frame) | 7.64 (7.60-7.67) | 6.46 (6.22-6.65) | beats chance |
| 5027 (dark) | 23.80 (every second frame) | 25.98 (25.50-26.70) | 21.55 (20.14-23.93) | beats chance |
| loop | 3.03 | 2.45 (2.41-2.51) | 2.45 (2.24-2.58) | no |
| 9559 | 6.20 | 5.67 (5.58-5.72) | 5.94 (5.73-6.10) | no |
| 76f5 | 5.44 | 5.12 (4.50-5.52) | 4.23 (3.63-4.73) | no |

An oracle is never quoted without the null beside it: on the loop the null alone beats the
best single setting (2.45 against 3.03), which is the luck of the pick. With 5 and 6 windows
the two short recordings can neither pass nor fail much; "no gain in bright light" rests
mainly on the loop. Which setting won each window (`winners.py`, the three recordings with
brightness logged): under brightness 30, every second frame 31 of 42 and the standard never;
over 90, spread evenly over all five. By the smear, no setting dominates in any bin. So the
hypothesis was narrowed, after seeing the data: following the brightness helps where the
light is poor. That the smear explains nothing here and the brightness does was not expected.

**Step 2** (`score_step2.py`, fresh seeds 20-24, seven recordings): sanity first, passed
(where the picture never gets that dark the path is byte-identical; advio-15, not in the
app's format, has no frame under 30, so the rule cannot act there).

| | 74f9 | 5027 | loop | 9559 | 76f5 |
|---|---|---|---|---|---|
| standard | 40.3 (35.2-43.5), 13 breaks | 95.4 (88.2-103.7), 39 | 11.4 (10.0-12.8) | 8.1 (7.5-8.8) | 8.1 (6.7-9.2) |
| every second frame throughout | 27.5 (23.2-30.7), 11 | 59.3 (54.2-65.4), 13 | 11.7 (9.3-14.9) | 11.0 (10.1-11.9) | 8.7 (8.0-9.4) |
| rule at 30 | 37.7 (25.9-52.5), 12 | 77.2 (70.1-86.4), 23 | 10.5 (8.9-12.5) | = standard | = standard |
| rule at 20 / 45 | 67.9 / 30.1 | 83.4 / 83.3 | 10.3 / 11.1 | = | = |
| tracking every frame, odometry every second | 44.4 (40.6-48.6), 13 | 89.9 (86.3-93.9), 39 | | | |

Following the brightness frame by frame failed: on the two dim recordings it was worse than
tracking every second frame throughout, and its result depended on the threshold, because
each switch costs the map (at a switch the frame spacing changes under the points the tracker
holds; the rule at 20, with the most switching, is worse than either fixed rate). What the
per-window oracle of step 1 promised was not available to a causal rule that switches.

**Why every second frame helps in the dark** (last row): handing the odometry every second
frame while tracking all of them does nothing, and the breaks do not move. The gain is
entirely in the tracking, so a switch always changes what the tracker sees, which explains
step 2.

**What in the tracking** (`LiveTrackerConfig.stuckCountOnly`, `final_check stuckBelow=30
stuckCount=1`: the stuck test of "The size in the dark" as a count, nothing given up; the path
stays byte-identical; frames under brightness 30, seeds 20-24, seed 20 shown, the others alike):

| | 30 fps | 15 fps |
|---|---|---|
| 5027: stuck points per frame (share of tracked) | 51.9 (30 %) | 4.2 (4 %) |
| 74f9: the same | 34.8 (14 %) | 30.3 (15 %) |
| rejected by the outlier gate, per frame | 0 to 0.09 | 0.04 to 0.08 |

On the dark recording the points stuck to the sensor's pattern nearly vanish at 15 fps. The
first explanation, that the outlier gate rejects them there, is refuted: the gate rejects
almost nothing at either rate. More likely, and not yet tested: KLT starts each point where
the gyro predicts it; a stuck point stays put, and at 30 fps the prediction lies a few pixels
away, inside the window that pulls it back onto the stuck pattern; at 15 fps it lies twice as
far, outside, and the point is lost at KLT or the forward-backward check. On the dim 74f9 the
count barely changes, so the stuck points explain the dark recording's gain and not yet the
dim one's.

**The window explanation, tested and refuted** (`klt_window.py`, seeds 20-24, frames under
brightness 30): on 5027 a smaller KLT window at 30 fps removes few stuck points (window 15, 11,
9: 30, 27, 24 % of the tracked points; paths 95.4, 118.2, 92.0 cm, breaks 39, 45, 40), and a
larger one at 15 fps does not bring them back (window 15 and 21: 4 % both; paths 59.3 and
144.4 cm). The points stuck to the sensor's pattern are not lost at half rate because the search
starts outside the window; the mechanism is elsewhere in the tracker. On 74f9 window 9 at 30 fps
came to 31.6 cm (27.7-37.4) against 40.3 for the standard, its stuck points unchanged; the
ranges overlap and window 11 shows nothing, so a hint at most.

**Where in the tracker, counted** (`LiveTrackerConfig.stuckCountOnly` with stage counters,
`countAbove`; the path stays byte-identical; tracking does not depend on the seed). Per second,
frames under brightness 30 on 5027 and at 15-30 on 74f9:

| | stuck share | stuck points entering / s | leaving at forward-backward / s | new corners failing verification / s |
|---|---|---|---|---|
| 5027, 30 fps | 30 % | 447 | 440 | 2617 |
| 5027, 15 fps | 4 % | 35 | 35 | 2827 |
| 74f9 (15-30), 30 fps | 10 % | 133 | 122 | 1864 |
| 74f9 (15-30), 15 fps | 3 % | 37 | 34 | 1607 |

At both rates stuck points are born young and die at the forward-backward check about as fast
as they enter; at half rate fewer get in, not more are thrown out, and the verification of new
corners rejects about as many per second at both rates. No single stage carries the difference,
so by the rule set before this run the search for a remedy inside the tracker stops here, and
rule L is where it ends until the new recordings. Untested guess: at half rate a point on the
sensor's pattern is lost at its first step, before the stuck test sees 2 px of gyro motion,
while at full rate it survives a frame or two and misleads the odometry before dying. And a
correction: in the band 15-30 the stuck share falls at half rate on 74f9 as well (10 to 3 %);
the unchanged 14-15 % above was dominated by its nearly black frames, so the two dim recordings
show the same effect there, not two different ones.

**One last test, a probation** (a hypothesis formed after the counters; `RecordingPassConfig.probation`,
`probationBelow`, off; the tracker unchanged, only what reaches the odometry). In frames darker
than 30, a track is handed to the odometry only after it has been followed for 0.1 s (0.067 and
0.2 s as a check), since pattern points die within a frame or two. Fixed beforehand: better than
the standard beyond the spread on both dim recordings, at least halfway to half rate (5027 77 cm,
74f9 34 cm), the loop within range, the never-dim recordings byte-identical. Seeds 20-24:
74f9 41.8 (35.0-48.3) at 0.1 s, 41.9 at 0.067, 40.7 at 0.2, against 40.3 for the standard and 27.5
at half rate; 5027 95.2 (90.7-101.4), 96.7, 88.7, against 95.4 and 59.3; the loop 10.7, 9.7, 9.3
(within); the four never-dim recordings byte-identical. **Failed.** It withholds 42 % of the
tracks in 5027's dark frames, and 265 of those 612 frames then have fewer than the 12 fitting
points the odometry needs (74f9: 16 %, 21 frames): withholding young tracks costs the young good
points too. So half rate does more than shorten the life of pattern points, and the cheap remedy
does not reproduce it. The cause is known (pattern points live a frame or two at full rate and
are handed to the odometry meanwhile); the line is closed here, and rule L stands until the
user's lit-to-dim recordings.

The real finding of the step is the middle row: every second frame throughout, a third better
on both dim recordings on fresh seeds and worse on a bright one (9559 8.1 to 11.0), now resting
on eight seeds. Also: the accelerometer fit's residual falls at 15 frames a second whether
the path gets better or worse, so it cannot choose between rates (noted in `PLAN.md`).

**Step 3** (no new runs; `dim_share.py`, `rule_k.py`). The share of frames under brightness
30, read before any error: 5027 53.2 %, 74f9 33.4 %, loop 10.7 % (expected: a few per cent),
the other four 0. F was fixed at 20 %, the geometric middle of the gap between 10.7 and 33.4,
before looking at the outcome. Rule L (every second frame if more than 20 % of the frames are
under 30) picks the better rate on all seven, mean 16.5 cm against the standard's 23.5; with
level 12 and a floor of 1 % (not pre-set) the same choice. Rule K (run both, keep fewer
breaks) is right and stable on six but a coin on 74f9 (every second frame in 3 of 5 seeds,
since its breaks are about equal at both rates): it fails; breaks judge the rate only where
the dark is deep.

**Limits.** Rule L was formed on these seven recordings; its pass only says it is consistent
with them. The threshold sits in a gap of three-fold width (10.7 to 33.4 %) that no recording
tests. Every second frame failed on a regular pattern in bright light (advio-15); nothing here
tests a regular pattern in dim light, where rule L would choose it. And the two dim recordings
show two different pictures (5027: stuck points fall from 30 % to 4 % at 15 fps; 74f9: unchanged
at about 15 %), so "every second frame helps in the dark" may be two effects that point the
same way, and rule L rests on both (revised by the stage counters below: in the band 15-30
both recordings show the same fall in stuck points).

**Which brightness.** Three measures were used: the winner table of step 1 and the level of 30
came from `guidance.csv` (the live tracker's mean per picture it looked at, ARKit's luma plane);
step 2's rule and the probation from the pass's own image mean (the stored video as AVFoundation
decodes it); F = 20 % from `dim_share.py` (OpenCV's decoding of the stored video, every second
frame). They differ: the share under 30 is 63.0 / 25.2 / 5.4 % on 5027 / 74f9 / loop in
`guidance.csv` against 53.2 / 33.4 / 10.7 % from the video (the live tracker looks at fewer
pictures when the phone is busy, which is in the dark; full against video range). The choice
with F = 20 % is the same on all seven either way, but in the app's measure the gap is 5.4 to
25.2 %, with 74f9 close to the limit. **Fixed for (d): `guidance.csv`'s brightness**, which is
what the app's option "frames per second by the light" uses (built by the session doing the
app's pages; it acts on the variant only).

**The test still to be made (d).** For each new recording that goes from a lit room into a dim
one: read the share of frames under 30 from its `guidance.csv` first, write down which rate rule L
chooses, and only then run both rates and compare. Recordings not yet opened:

| Recording | share under 30 | rule L chooses | every frame | every second frame | right? |
|---|---|---|---|---|---|
| `ae44866562` (1 Dec, 149 s, 42 m, held in portrait; bright with a dark stretch of about 15 s around 80-95 s) | 9.8 % (under 12: 6.0 %), from `guidance.csv`, read by the session doing the app's pages before any run | every frame | 29.5 (24.1-38.9), 10 breaks | 35.2 (30.0-41.6), 14 breaks | yes in direction: every frame is better on 4 of 5 seeds (by 5.7 cm on average); the ranges overlap |

Written before any run on `ae44866562` (1 Dec 2026, night): rule L predicts every frame; the
stitched path of step 4b (half rate in the dark stretch, shift joins) is the alternative that
predicts otherwise. Seeds 25-29, both rates and the stitched path; nothing else was run on it.

**Result** (`holdout.py`, `results_holdout_ae44866562.txt`). Per seed 25-29, cm from ARKit: every
frame 28.7, 29.9, 24.1, 38.9, 25.9; every second frame 31.7, 39.8, 30.0, 32.9, 41.6; stitched (every
frame, half rate in the one dark stretch 79.7-94.2 s, shift joins) 22.2, 26.9, 22.2, 23.0, 32.2, mean
25.3 (22.2-32.2). This is the first result of the evening on a recording no rule had seen. Rule L's
choice holds in direction, and the stitched path is better than every frame on 4 of 5 seeds
(stitched minus every frame, per seed: -6.5, -3.0, -1.9, -15.9, +6.3 cm; 4.2 cm on average). It is the
first time the free switch buys something: in step 4b, on recordings a third to a half dim, half
rate throughout won; here the dark is a tenth, and the switch is one stretch with two joins. This is the mixed kind the stitching was meant for: a short dark stretch
(10 % of the frames) in a bright recording. One recording, five seeds, ARKit as the judge (weakest in
the dark stretch), overlapping ranges: a first agreement with both predictions, not proof. More
recordings with marks (a judge without ARKit) decide whether "rule L, plus half rate in the dark
stretches of an otherwise bright recording" holds.

**Decision.** Nothing changes by default. Rule L would come into the app as an advanced switch
("frames per second: by the light"), computed from the brightness the recording already logs,
and becomes a default only if the user decides so after (d).

### 5. Making the switch free (step 4)

**Question (user):** step 2 showed that a switch costs the map; can switching be made
essentially free? And then: can the structure be made flexible enough to unify several runs
instead of breaking them into more pieces?

**What was required at each sub-step, and whether it was met** (seeds 20-24, the seven phone
recordings, both rates; "within" = inside the range of the five unstitched runs of that setting,
on all 14 recording-rate pairs):

| Sub-step | Required | Met? |
|---|---|---|
| 4a: two seeds alternating every 8 s, finished paths joined | within on all 14 | rigid joins: no (9 of 14); shift joins: no, narrowly (12 of 14) |
| 4b: the two rates stitched by brightness (shift joins) | never worse than rule L beyond the spread | no |
| 4c: pieces of two runs assembled before the one fit, each a new map | within on all 14 | no (4 of 14) |
| 4d-1: the same, each piece put into the outgoing unit, same map | within on all 14 | no (4 of 14) |
| Bridgeability (for 4e, one fit over all runs tied where their maps overlap) | at least half the breaks on 74f9 and 5027 bridgeable with 3 runs | no (3-11 %) |
| 4e-0: a covering run's map sizes the new map after a break | its size error at most half the fit's own | no (worse in 54-55 % of breaks) |
| 4f-4: consensus, the median step of several runs | better than the best single run beyond the spread on 3 of 7 | no (the loop only) |

Three of the failed proposals came from the session doing the app's pages (rigid joins, the
single fit over pieces, the 5 % bar that hid the 74f9 picture), and two corrections came from
this side (the shift as the join; taking that bar apart). Everything below is in
`code/eval/adaptive/results_step4.txt`, tools beside it.

**4a, a join between finished paths.** A rigid fit over the poses two runs share within 1 s of a
cut has to estimate a rotation from a short, nearly straight stretch of path, and a rotation
about the direction of travel is barely constrained by that: the join rms is 0.2-0.6 cm, yet
the loop's stitched paths land at 34-117 cm. But all runs of a recording start in the same
first camera frame and take their orientation from the same gyro, so the only freedom between
them is a shift and a size, not a pose. With the join as a shift (the mean offset over the
shared poses): 12 of 14 within; outside, the loop at every frame (13.3-13.9 against 10.0-12.8 cm,
15 joins per path) and one of three paths on 74f9 at half rate (33.0 against 23.2-30.7). A join
costs about 0.1-0.2 cm, and the cost adds up with their number. **The nearly free switch is the
simplest: leave each run untouched, its own fit included, and stitch the finished paths by a
shift.**

**4c and 4d-1, joining inside one fit.** Pieces of two runs assembled before the fit to the
accelerometer (`RecordingPassConfig.stitchSeed`, `stitchEvery`, `stitchJoin`, check-only; with
one piece the path is byte-identical to the run's own). As new map segments (4c), every join
adds a free size, tied to its neighbour only loosely: the loop goes from 6 to 22 segments and
from 11 to 30-34 cm. With each piece put into the outgoing unit and kept in the same segment
(4d-1; the unit ratio from all pairs of shared poses at least 0.5 s apart; cut sliding to the
longest overlap, never across a map break): even where the ratios are tight (9559, 76f5: scatter
1-3 %) paths leave the range, because one fit couples scale over time, gravity and bias over the
whole sequence and a piece from one run pulls the others. A first 4c run was invalid (the second
odometry ran on tracks the pass had already freed); found by the fit bridging whole pieces by the
accelerometer, fixed, and both checks above passed before the numbers here. **Joining earlier,
inside one fit, is worse than joining finished paths.**

**4b, the free switch put to use.** The every-frame and every-second-frame runs of the same
seed, stitched by brightness (under 30 over at least 4 s: every second frame), with shift joins
(one or two per recording; the two rates' time stamps differ by a few ms, since each run
estimates its own camera delay, so frames are matched to the nearest within 10 ms): 74f9 37.6
(32.5-40.8) against 27.5 (23.2-30.7) for every second frame throughout; 5027 78.1 against 59.3.
**Taking each stretch from the rate that suits its light was worse than choosing one rate for the
whole recording: the half-rate run's advantage is in how its maps hold together, which does not
transfer stretch by stretch.** On these recordings, choosing once (rule L) is the best use of
the two rates.

**One structure for all runs (4e), and why it was not built.** The idea: every run measures one
sequence of camera positions, so wherever maps of two runs cover the same two frames they give
an equation between their sizes; one fit over the map segments of all runs, tied that way, would
fix a new map's size by the other runs' maps instead of guessing it. It rests on the maps
agreeing locally, and on the runs not breaking together. Measured first (`bridge.py`, `span.py`,
`why_not.py`; `final_check` now writes `<path>.seg`, per frame: located, map segment, position
from vision): two runs agree locally to 1-3 % per second at any map age (scatter of the ratio
of their displacements: 0.9-2.9 % median by the younger map's age). But breaks bridgeable by
another run (one map across it, agreeing within 5 % on both sides): 3-11 % on the dim
recordings with three runs. Taken apart: on 74f9 the seeds do not break together (another
seed's single map spans 82 % of the breaks), and what fails is the agreement next to a break
(6.8-7.4 % where measurable, unmeasurable in a third of the cases); on 5027 the maps around a
break are mostly too short to compare; on the bright recordings the seeds break together. The
direct test of what 4e would give (4e-0: the size of the new map after each covered break, as
the covering run has it, against ARKit's local size): 54 % off against 39 % for the run's own fit
on 74f9, 78 % against 75 % on 5027. **Ties between runs are tight where maps are stable and
loose exactly at the breaks, where they would be needed.** Whatever helps 5027 has to come from
the tracking.

**Consensus (4f-4)** (`consensus.py`: per frame step the median over the runs of their
displacements, runs located in a map older than 1.5 s first): within the single runs' range
everywhere, better beyond it only on the loop (both rates pooled: 8.5 cm, below every single run).
Seeds share their tracks, so their errors are correlated and their median is a typical run. The
two rates, with different tracks, did cover each other's breaks on the dark recording (39-43 %),
the one place where more than one tracker showed something a single one lacks.

**How far apart are two fits of one recording in size?** (4f-2) The ratio of two runs'
displacements over all stable stretches: 0.99-1.01 on most pairs, up to 0.90-1.07 on the dark
recording. Scaling by it before stitching does not improve on the plain shift (10 of 14), nor
does sliding each cut to where the runs agree best (4f-1, 9 of 14). Not pursued while stitching
has nothing to gain.

**Disagreement between runs as a sign of where to trust the path** (`disagree_vs_error.py`):
the rank correlation between the runs' per-second disagreement and the per-second error of one
of them against ARKit, with two runs: 74f9 +0.33, 9559 +0.49, 76f5 +0.61, loop +0.24, the dark
5027 -0.12 (three runs: up to +0.73, still negative in the dark). It marks the worse seconds in
ordinary recordings and cannot where all runs fail together. Not used in the app for now: it
would double the computing for a mark that is moderately right where results are good anyway
and wrong in the dark, where the result page already warns.

**What step 4 leaves standing.** A switch can be made essentially free (finished paths, shift
joins), and on these recordings it has nothing to switch between that beats choosing once.
Every result points at the tracking in poor light: rule L's gain is in the tracking (step 2's
diagnostic), the two dim recordings gain by two different routes there, and on 74f9 the half-rate
maps hold together better where the light is poor but not gone. A rule that follows the
conditions inside the tracker (its window, its forward-backward check, the interval a point's
motion is tested over) changes no rate and has no switch to pay for; that is the form of the
user's idea the evening leaves open.

### 6. Choosing the best of several runs without ARKit

**Question (user):** run several computations of the same recording and select the best,
without ARKit (`docs/PLAN.md`, "Planned: choosing the best of several runs without ARKit").
Pool per recording: the standard, half rate, turning on the spot 1 s, lower angle under 40 and
the handover (size only, in its reviewed form), five seeds each (20-24), 25 runs; ARKit only
scores the choice afterwards (`select.py`, `learned.py`; results `results_step4.txt` and the
scripts' output). Pass, fixed before: a selector's mean over the seven better than rule L's best
seed mean (15.5 cm), and on no recording worse than the standard's range; a learned one must
also beat the best hand-made selector.

**How much there is to choose.** The best of all 25 runs, chosen with ARKit's help, gives
14.4 cm on average, against 16.5 for rule L alone and 23.5 for always the standard. Choosing the
setting matters (23.5 to 16.5); choosing the draw hardly can (2 cm at most). Within the full-rate
setting no judge tracks the error across seeds (rank correlations near zero); at half rate,
agreement with the pool does (+0.70 median), on five seeds only.

**Hand-made judges** (none uses ARKit): fewest breaks per minute 18.8 cm, most located 23.1,
nearest the pool's consensus 23.0, slowest top speed 21.6, steadiest segment sizes 23.7. Each
picks the wrong rate on one to three of seven and loses to rule L. Rule L for the rate, then the
least fit residual within it: 15.6; then nearest the pool: 15.5. These pick the right rate
everywhere and come closest, but on the loop choose a run outside the standard's range (13.6 and
14.4 against 10.0-12.8). **None passes.**

**Learned judges** (seven folds, one recording left out each time). A ridge model on five
run-level judges: 16.6 cm, its largest weight by far on the dim share (-0.31, the others
0.12-0.16); a depth-2 tree: 18.6, its first split on the dim share. A per-second model of the
local error (6795 run-seconds): it learns which seconds are hard (darkness -0.44, turn rate
+0.32, a young map just after a break), which every run of a recording shares, and picks the
wrong rate on six of seven (23.7). **Learned judges did no better than the hand-made ones: the
run-level models relearnt rule L, and the per-second model learnt which seconds are hard. With
seven scenes and seeds that share their tracks, choosing the rate by the light is all the data
supports.** Cautions that stand: a judge taught by ARKit inherits ARKit's weakness in the dim,
where choosing matters most; and within a setting the seeds' features hardly differ.

**Decision.** Rule L is the chooser; nothing for the app's runner. Two openings remain:
`final_check` now reads `marks.csv` (written by the app since 1 Dec: a tap whenever the person
stands on the marked starting spot again) and prints the path's distance from its first mark at
each later one. That is truth from the floor, without ARKit, and the label a judge could be
taught and tested with once there are recordings with marks. And ADVIO, if converted, would test
scale and drift over long walks; its ground truth is metre-level on short stretches (on
sequence 15 ARKit is 0.93 m from it), so it would be a weak teacher for choices at the centimetre
level.

### 7. One fit over several runs (step 4e, reopened by the user)

The user reopened 4e (one fit over the map segments of several runs, tied where their maps
overlap) against the stop rule set after the bridgeability diagnostic; what had not been tested
was the joint fit itself. Expectation written before the runs: little from seeds, which share
their tracks; the two rates together are the real test.

**Built** (`code/eval/adaptive/joint.py`, Python, with `phonevio.vio.inertial`'s own integrals and
equations; `final_check dumpOdometry=` writes each run's raw odometry and IMU on one clock). Each run
keeps its segments, scale curves, stencils and gap equations, plus the app's 0.15 tie between its
consecutive maps; the accelerometer bias is shared. Ties between runs only where both maps are
older than 1 s, neither run breaks within 1 s, pairs 0.75 s apart, local ratio scatter under 3 %.
**Check:** one run through it gives the app's path to the millimetre (9559250e9a: 8.5 cm, size
0.952 in both), so joint and single fits are compared on the same code.

**Two corrections on the way, each a finding.** (1) The runs of one recording do not share one
orientation frame: between the two rates the orientations drift apart by 1.8 deg (median, 9559),
5.4 (loop), 13.1 (5027), between two seeds by 0.9-10 deg, up to 21 deg at worst; the visual
corrections of the gyro differ between runs, most in the dark. So gravity cannot be shared (each
run's world frame has its own), and ties have to compare the lengths of displacements, not the
vectors. The first version shared gravity and tied vectors, and made every path worse (9559 with
both rates: 8.1 to 21.3 cm). (2) A first two-rate run found no ties at all: pairs 0.75 s apart end
on an odd frame, which the half-rate run does not have; pairs are now chosen among frames both runs
have.

**Result** (`results_joint.txt`; seeds 20-24; each run's path after the joint fit against the same
run fitted alone, cm from ARKit):

| | seeds, K = 3 | two rates: every frame | two rates: every second frame |
|---|---|---|---|
| 74f9 | 39.7 -> 38.5 (better 3 of 3) | 40.3 -> 41.6 (0 of 5) | 27.5 -> 25.6 (5 of 5) |
| 5027 | 96.3 -> 96.6 (3 ties per fit) | 95.4 -> 94.7 | 59.3 -> 62.4 (0 of 5) |
| loop | 9.7 -> 9.0 (3 of 3) | 10.1 -> 9.0 (5 of 5) | 12.3 -> 12.8 |
| 9559 | 8.0 -> 8.0 | 8.1 -> 8.0 | 11.0 -> 10.9 |
| 76f5 | 8.1 -> 8.1 | 8.1 -> 7.4 (4 of 5) | 8.7 -> 12.3 (0 of 5) |

(The Python single fit takes the 126-s loop in one piece where the app fits it in pieces, hence
10.1 against the app's 11.4 there.) **Neither criterion is met:** not better beyond the spread on
5027 and 74f9, and with the two rates several runs end outside their own range on the worse side.
Where maps are long and stable the fit gains about a centimetre, consistently across seeds (loop,
74f9 with seeds); on the dark recording there are almost no trustworthy ties, because its maps are
too short, as the bridgeability diagnostic said; across the rates the fit pulls the two runs
towards each other, which helps one and hurts the other (76f5 at half rate +3.6 cm). The
structure works and is safe where it has something to tie; it does not reach the dark, where the
error is.

### 8. How wrong is the orientation? (measurement; user's go, 1 Dec 2026, night)

**Why.** Part 7 found the runs of one recording up to 13 deg apart in orientation, in the dark; the
session doing the app's pages pointed out that this is a cause in itself: a wrong orientation bends
every step of the path. Expected beforehand: in the dark the visual corrections of the gyro add
error and the gyro alone is closer to ARKit; in the light the corrections help.

**Measured** (`orient.py`, `results_orientation.txt`): per run (seeds 20-24 at both rates; ae44866562
at 25-29) the angle between its orientation and ARKit's per frame, after one constant rotation between
the two world frames; the same for the gyro alone (integrated from the first frame, no bias taken
out: a conservative baseline, since a corrected gyro would only be closer); and split into heading
(about ARKit's up axis) and tilt. Median over located frames:

| | odometry (heading / tilt) | per run, every frame | per run, every second frame | gyro alone (heading / tilt) |
|---|---|---|---|---|
| 5027 (dark) | 7.3 deg (6.1 / 2.6) | 7.5, 7.9, 21.6, 10.6, 9.2 | 1.9, 2.0, 1.6, 1.2, 2.1 | 4.7 (4.4 / 2.5) |
| 74f9 (dim) | 4.9 (3.7 / 2.7) | 6.0, 7.7, 4.8, 5.6, 5.0 | 4.5, 4.2, 3.3, 3.6, 3.2 | 5.1 (4.7 / 2.4) |
| 76f5 (SE) | 2.7 (2.1 / 1.4) | 3.0, 2.0, 2.9, 2.7, 3.1 | 3.3, 2.8, 2.9, 3.1, 2.6 | 1.1 (0.5 / 1.1) |
| 9559 | 1.1 (0.5 / 0.9) | 0.9-1.1 | 1.1-1.3 | 2.4 (2.1 / 1.2) |
| loop, 126 s | 2.3 (1.5 / 1.3) | 1.6-2.7 | 2.0-2.9 | 16.3 (14.9 / 6.3) |
| ae44866562, 149 s | 4.6 (2.9 / 2.7) | 3.5-4.7 | 5.2-6.9 | 13.3 (12.1 / 4.6) |
| c4f2, 1b44 (short) | 0.3-0.5 | | | 0.8-1.0 |

**Reading.** At full rate in the dark the corrections make the orientation worse than the bare gyro
(5027); at half rate they make it far better, which matches the paths (half rate a third better
there). On 74f9 they are about level with the gyro. On the SE they are worse than the gyro even in
good light (its gyro is very good: 0.5 deg of heading over 22 s). On long recordings they are
indispensable: the gyro alone drifts by 13-16 deg. Where the odometry is far off, most of it is
heading, which bends the path; the tilt stays at 1-3 deg. Split by the brightness of the frame
nothing separates, because an orientation error, once made, is carried on. On the held-out
ae44866562 the orientation is better at full rate (3.5-4.7 against 5.2-6.9), as the path was.

**What it means for a remedy.** How far vision may turn a frame's orientation away from the gyro's
is the per-frame prior in `locate`'s refinement, `biasSigma` x frame interval + 1e-4 rad
(`OdometryConfig.biasSigma`, 0.01 rad/s), with `biasGain` (0.02) turning each correction into the gyro
bias; `rotSigmaRad` / `rotSigmaRate` act only inside a bundle adjustment that takes steps, which by
default it does not. Trusting the gyro more should help the dark and the SE and costs where the
gyro's drift has to be taken out (the long recordings); a sweep of `biasSigma` (`final_check
biasSigma=`) measures that trade-off, waiting for the user's go.

### 9. Sweep of the gyro prior, and the gyro with one bias (user's go, 1 Dec 2026, night)

**Set up before the runs** (criteria from the session doing the app's pages): `biasSigma` at x0.25,
x0.5, x1, x2, x4 of 0.01 rad/s (`biasGain` 0.02 kept), seeds 20-24, every recording at the rate rule
L picks (every second frame for 5027 and 74f9, every frame for the others, ae44866562 included),
plus every frame for 5027 and 74f9. A setting counts as better only if it beats x1 beyond the seeds'
spread on 5027 and 74f9 without leaving the standard's range on any bright recording or on the two
long ones (loop, ae44866562); a brightness-dependent prior only if a fixed setting shows an effect
in the dark and a cost elsewhere. Expected (part 8): tighter helps the dark and the SE and costs on
the long ones. Check first: x0.25 and x4 give different poses on 9559 seed 20; an explicit 0.01
is byte-identical to the default. (`gyro_prior.sh`, `gyro_prior_score.py`, `results_gyro_prior.txt`.)

| cm from ARKit, mean (seed range) | x0.25 | x0.5 | x1 (standard) | x2 | x4 |
|---|---|---|---|---|---|
| 5027, every second frame | 77.8 (68-86) | 82.4 | **59.3 (54-65)** | 58.0 (51-71) | 82.5 |
| 74f9, every second frame | **24.4 (20-27)** | 28.6 | 27.5 (23-31) | 32.3 | 35.9 |
| 5027, every frame | 95.2 (90-99) | 122.8 | 95.4 (88-104) | 90.9 | 90.7 |
| 74f9, every frame | 42.2 | 42.2 | 40.3 (35-44) | 42.3 | 44.5 |
| loop, 126 s | **7.0 (5.9-7.9)** | 9.8 | 11.4 (10.0-12.8) | 18.0 | 28.4 |
| ae44866562, 149 s | **14.7 (11.6-16.7)** | 23.9 | 28.6 (25.0-32.0) | 45.8 | 66.8 |
| 9559 | **6.5 (6.4-6.6)** | 8.5 | 8.1 (7.5-8.8) | 17.8 | 15.8 |
| 76f5 (SE) | **4.8 (4.4-5.4)** | 5.4 | 8.1 (6.7-9.2) | 11.6 | 14.2 |
| c4f2 / 1b44 (short) | 0.4 / 0.6 | 0.4 / 0.7 | 0.2 / 0.8 | 0.2 / 0.6 | 0.4 / 0.6 |

Orientation against ARKit follows the paths: at x0.25 the loop 1.3 deg (standard 2.2), ae44866562
2.9 (4.4), the SE 1.1 (2.8), 74f9 at half rate 2.1 (3.6); 5027 at half rate 4.7 (2.0). Breaks
barely change.

**Verdict by the criterion: fails.** It looked for a gain in the dark and found the opposite of
the expectation: on 5027 at half rate a tight prior is worse beyond the spread (77.8 against 59.3),
on 74f9 the gain is inside the spread. But in the light and on the long recordings x0.25 is better
beyond the spread everywhere: the loop by 39 %, ae44866562 by half, 9559 by 20 %, the SE by 41 %; the
curve is still falling at the edge of the sweep. That was not the question fixed beforehand, so it is
not a result yet; it is a hypothesis to be tested with its own criterion fixed now (below).
ae44866562 is no longer unseen.

**The gyro with one bias** (`gyro_selfbias.py`, `results_gyro_selfbias.txt`; the bias fit in
`gyro_prior_score.py`). The gyro alone, integrated with the one constant bias that fits ARKit best
(an oracle, so a lower bound), is within 0.04-0.94 deg of ARKit on every recording, the dark ones
included (5027 0.76, 74f9 0.65, the loop 0.59 over 126 s). So the orientation error of the odometry
is a bias-estimation error: the phone's gyro bias is large (about 0.01 rad/s, 1500-3000 deg/h, the
same size as `biasSigma`) and nearly constant over 2.5 minutes. With the bias fitted, without ARKit,
to the run's own odometry orientation, the gyro is better than the odometry on 15 of 16 runs-by-rate,
by 10-35 % (5027 every frame 8.9 -> 6.6, ae44866562 4.1 -> 2.7, the loop 2.2 -> 1.4), still far from
the oracle. This explains the sweep: a tight prior keeps the orientation on the gyro, which is right
once the bias is known; in the dark, where vision cannot teach the bias early, a tight prior keeps
the wrong one (5027).

**Next, proposed, not run:** (1) the bias first, then a tight prior: estimate one gyro bias per
recording before the pass (from vision's rotations between frames over the whole recording, which
carry no accumulated drift, or a first pass), start the pass with it and a tight prior. (2) Extend the
sweep below x0.25. Criterion to fix before either: better than x1 beyond the spread on the loop, 9559
and the SE, and not worse beyond the spread on any recording, 5027 at half rate included; then confirmed
on recordings none of this has seen.

### 10. The bias first: the gate (step A, 1 Dec 2026, night)

**Set up before** (with the session doing the app's pages): one constant gyro bias per recording,
in the camera axes of the dumps, by three routes, each against the oracle bias of part 9: (a) the
gyro's mean over still moments (no vision, so it works in the dark); (b) vision's rotations between
frames 66 ms apart (`selfcalib.gyro_visual`'s 2-point rotation RANSAC) against the gyro over the same
interval, axes by the nearest signed permutation, clock offset searched, robust mean; (c) the fit to a
first pass's orientation (seeds 20-24, median). (a) and (b) also from the first 5 s and 10 s alone.
Gate: within about 300 deg/h of the oracle on every recording, 5027 and 74f9 included, not to be
tuned. Check on the oracle: fitted on each half alone, and the vectors side by side per phone. Note:
ae44866562 is no longer unseen (parts 8-10 used it). (`bias_gate.py`, `bias_device.py`,
`results_bias_gate.txt`.)

| deg/h off the oracle | length | oracle's halves differ | still s | (a) | (b) 5 s | (b) 10 s | (b) all | (c) |
|---|---|---|---|---|---|---|---|---|
| 5027 | 46.5 s | 822 | 0.0 | - | 14705 | 14705 | 751 | 2174 |
| 74f9 | 54.9 s | 517 | 0.9 | 2199 | 3187 | 2137 | 2294 | 1792 |
| loop | 125.9 s | 178 | 4.4 | 1636 | 12975 | 10150 | 728 | 277 |
| ae44866562 | 157.6 s | 328 | 0.8 | 4778 | - | 3854 | 1587 | 561 |
| 9559 | 25.7 s | 1541 | 1.5 | 4745 | 2776 | 2612 | 1093 | 432 |
| 76f5 | 21.9 s | 2303 | 0.0 | - | 2097 | 3941 | 2199 | 1906 |
| c4f2, 1b44 | 4.8, 7.4 s | 250, 837 | 0, 1.6 | -, 3822 | 5521, 1353 | | 5521, 1754 | 1051, 1092 |

**No route passes.** (a) The phone is hardly ever still in a hand-held walk (0-4.4 s of 0.4-s
windows), and in those windows the hand still turns: 1600-4800 off. (b) Vision is far off in the
first seconds (2000-15000) and still 700-2300 over whole recordings; the rotation-only model takes
sideways motion for rotation, and over 66 ms the bias (0.01 rad/s, 0.04 deg) is below the noise of one
pair. (c) is the best (277 on the loop, 432-561 on 9559 and ae44866562) and worst in the dark (5027
2174, 74f9 1792), exactly where it would be needed.

**The gate asks more than the reference can give.** The oracle fitted on each half of a recording
alone differs by 178 (the loop) to 2303 deg/h (the SE, 22 s); only on the loop is it fixed to better
than 300. On short recordings the bias hardly shows in the orientation, so ARKit cannot pin it either
(which is also why a wrong bias costs little there).

**But the bias belongs to the phone.** Side by side (deg/h, camera axes): our phone (the five
phone-2026 recordings) -1470..-1800 / 700..1970 / 700..1310; the no-LiDAR phone -1452 / 119 / 504 and
-1387 / 73 / 643; the SE 319 / -38 / -410. A fourth route follows, not in the gate's list and so only
reported: (d) the bias carried over from the same phone's other recordings, leave-one-out. With their
oracle biases (ARKit used once per phone, as a calibration) 159-1017 off (5027 283, the loop 363, 74f9
688, ae44866562 791); with their first-pass fits (no ARKit) 317-1075. Better than (a)-(c) in the dark
(5027 283 against 2174), but it fails the gate too: from one recording to the next, our phone's bias
moves by 300-800 deg/h, mostly in its second axis.

**Closed (negative).** Step B does not start; no ceiling run, no initial-bias option (decided with
the user, who asked for focus). The sweep of part 9 stays a hypothesis; `final_check biasSigma=` and
`biasGain=` remain as check-only options, defaults unchanged.

**Default changed by the user's decision (1 Dec 2026, late):** the recording pass now uses
`biasSigma` 0.0025 (x0.25), the best setting of part 9 on six of eight rows; the cost is the dark
5027634d8d at half rate (59.3 -> 77.8 cm). The live odometry during recording keeps 0.01. In the app
it is the Advanced setting "How far pictures may turn the gyro" (Path). `final_check`'s standard
now gives the x0.25 rows of part 9 byte for byte; results before this point used 0.01.

### For the report

Four statements with numbers: adaptation frame by frame failed, because a switch costs the
map; adaptation per recording, in hindsight, is consistent with everything measured and costs
nothing; the cause is in the tracking, not the odometry; and four candidate early signs of a
loss (two point counts, the smear, turning without parallax) all fail, as does the app's own
hint. And from step 4: switching between untouched runs is nearly free when finished paths are
joined by a shift (all runs share the gyro's orientation), every deeper join is worse, and on
these recordings the free switch buys nothing over choosing one rate per recording. On the method: each step had its pass criterion fixed before its runs, and an oracle
was only read against a null oracle of the same size.

## One page per recording (1 Dec 2026, night)

Branch `ui-refresh` of the app, built for the simulator and looked at there with three of
the recordings of 30 Nov; **not yet tried on a phone**.

**Why.** A tap on a recording opened a page with the video, "Export", "Delete" and two
buttons, "Path and map on this phone" and "ORB-SLAM3 on this phone". Both buttons opened
the same result view, only on a different tab, and the same view came a third way, over
the recording screen after a recording. The video on the first page lay on its side.

**What there is now.** One page, `RecordingPage` in `Views/SessionDetail.swift`, opened
from the list and put over the recording screen when a recording stops. From the top: the
engine (own odometry, ORB-SLAM3, ARKit), the map with the path, four numbers (path,
duration, map points, start to end), the verdict with its reasons, the state of the
computation with its button and the loop closing switch, "All numbers" folded away, the
video, and what the recording is (duration, frame rate, size, how it was held, focus,
frames lost). Export and delete are icons in the bar at the top; delete asks first.

- The map is the first thing because it is what a recording is opened for; the video is
  further down. The map is under half the screen high, so the page can always be moved by
  what is below it: a finger on the map turns the map.
- Opening a recording computes nothing. Turning to an engine that has no result starts
  it. Right after a recording the two switches under "After a recording" still decide: an
  engine that is switched off there waits for its button.
- The old result view (`MapResultView`, UIKit) is gone. What it showed per engine is now
  `ResultModel`; `ResultCoordinator` talks to it through the small protocol
  `ResultDisplay` and is otherwise unchanged, as are the computations.

**The video on its side.** `rgb.mp4` holds the picture as the sensor delivers it: upright
with the phone in landscape, top to the left, on its side in portrait. The file carries no
rotation, and that stays so: the pass on the phone, ORB-SLAM3 and `phonevio run` read the
frames in the sensor's orientation, and OpenCV applies a rotation flag in a file by itself,
which would turn the frames under the intrinsics. So the picture is turned only where it
is shown (`Helpers/UprightVideo.swift`): the hold that `guidance.csv` has for most rows
decides (a quarter turn for portrait, none for landscape, half a turn for landscape
flipped; portrait where the file is missing), and the video is played through a
composition that carries that turn. This also rights the recordings already made. The
list's small pictures are made the same way and kept in the caches folder, not in the
recording's, which is exported as it is.

**The rest.** The list has a picture and the duration as minutes and seconds; a swipe
deletes, with the same question. (A mark per engine that has a result was tried in the
list and taken out again the same evening: the user found it not needed there.) Settings: the two
switches called "Loop closing" now say whose, ORB-SLAM3's two switches share a section,
the LiDAR switch is under "Camera", and the texts under the sections are cut to two or
three sentences. The page behind the "i" no longer speaks of iTunes and a lightning cable.

**Stop.** While an engine computes or waits, a "Stop" button stands beside the line that
says so. It ends what runs and drops what waits, on every engine, since they run one after
the other; before, a computation could only be ended by leaving the page.

**Names.** A recording can be given a name: by a tap on the title of its page (a small
pencil beside it says so), or from the list by a long press, which also offers export and
delete. The name is kept in the field `name` of the app's own list of recordings, which so
far held "Recording 7" by number and was shown nowhere; a name of that form counts as none,
and the recording goes by its date as before. An empty name takes a name away. The folder
and the export are not renamed.

**The record button waits for the map.** Asked for by the user: a recording should be
startable only once everything is ready, so that what is saved works from its first frame.
The odometry already runs from the moment the recording screen opens, and what its map was
built from goes into the recording (`preroll/`). What was missing was the button: it could
be pressed before there was a map, and the recording then began blind. Now
`LiveGuidance` reports `ready` once the camera has been located in a map for 10 frames in a
row (a third of a second), and takes it back after 20 frames without (a short loss does not
lock the button again). Until then the record button is dimmed and a tap does nothing; the
place where the scale's progress stands while recording says "Move sideways to build the
map. Hold the button to record anyway.", then "Ready to record" in green. Holding the
button for 0.8 s starts a recording regardless: in the dark or facing a blank wall no map
comes, and such recordings are still wanted, as the failures to measure. Where the tracker
cannot keep up (an unoptimised build) nothing is judged and nothing held back. The scale is
not waited for: the full pass fits it over the whole recording afterwards, so a path that
has a map from the first frame is in metres from the first frame. Stopping always takes a
plain tap. On the way `RecordButton` stopped adding its layers and its tap recogniser again
on every layout. Not tried on a phone at the time of writing.

*A fault in it, found in the first recording made with it (ae44866562, 1 Dec, 18:01) and
repaired the same evening:* the button could never become ready. The odometry gives a
picture of its map every 0.2 s, on about every sixth frame, and `ready` counted frames in a
row: a frame without a picture counted as "no map", so ten in a row never came, and the
recording had to be started by holding the button. It showed in the recording's own log:
the three new columns were zero on five rows of six, never two filled rows in a row. Now the
count runs over pictures of the map (ready after 2, lost after 4), the bar and the log carry
the newest picture's numbers on the frames between two, and rows of `guidance.csv` before
this repair have `fitting`, `fitting_least` and `maps` filled on every sixth row only.

**Advanced settings and the variant.** Asked for by the user, so that people can play with
the pipeline and learn what its parts do: a page "Advanced" (from the settings, and from a
recording's page by "Try other settings") lists 26 values of our own odometry in five
groups (pictures, points, path, bundle adjustment, lens), each with a sentence on what it
does. Where a value is known to make results worse it may still be set, and a line in orange
says what was measured: the ratios of `eval/settings_search` (seven phone recordings) and
the numbers of this log. Four of them are against the standard of 1 Dec (`res2.json`, five
draws); the rest are from the first round against the standard before it, and say so. The list and its texts are `Guidance/Tuning.swift`.

- The standard result is never touched. With a value changed, a recording's page gets a
  fourth tab, "Variant": our own odometry once more with the changed values, stored beside
  the standard as `phone_vio/variant_trajectory.txt`, `variant_map.ply` and
  `variant_summary.json`. Its page shows the two side by side (path, start to end, distance
  from ARKit's path, map points, share located, maps lost, time), names what was changed,
  and says so when the settings have changed since it was computed.
- `variant_summary.json` records what was changed: `settings` by the names in the code,
  `settings_changed` in words. The standard's summary needs none: it is the standard.
- A variant is computed once and alone: ARKit neither chooses it nor sets its size, and it
  does not overwrite what the phone remembers about itself (camera delay, readout time). Its
  loop closing is the advanced page's switch, not the one beside the compute button.
- Left out, and why: values for checks only (injected rolling shutter, dumps); weights
  without a visible meaning; the fit's values, which are globals shared with the odometry
  while recording; loop closing's own values (tuned together, fragile); and still moments,
  rejoining and stuck points, which the measurements of 1 Dec showed to do nothing or harm
  ("Three ideas from the literature"). Kept with a warning although they measured
  worse, because seeing that is the lesson: 480 rows, brightness as light, more optimiser
  steps, pyramid levels, lens distortion.
- Random search over settings stays on the Mac (`eval/settings_search`): on the phone a run
  takes about as long as the recording, and the only yardstick there is ARKit.
- The variant is part of the export (`variant_...` beside the standard's files, named in the
  export's README), and its path is drawn into the same map as the others (below).
- The angle before a point gets a place can be set from 0.25 to 8 deg in steps of 0.25, as
  the user asked, and its warnings quote the sweep of 1 Dec (`eval/triangulation_sweep`,
  ten values, seven recordings, five draws): 2 deg is the bottom of a U, 1.5 to 2.5 is a
  plateau within the spread between runs, 1 deg is 11 % farther off, under 1 and over 3 it
  is clearly worse, and from 6 deg the dark recording fails altogether.
- "Frames per second by the light" (advanced, off): the one way of following the conditions
  that held up in the evening's tests (the other session's section, part 4, rule L), in the
  app so that new recordings can be tried with it: the rate is chosen once for the recording,
  every second picture if more than a fifth of its pictures are under a brightness of 30. The
  share is read from `guidance.csv`, the tracker's own brightness per picture, which costs
  nothing. That is not quite the measure the rule was formed with (luma of the stored video
  at 240 rows): on the three recordings of 30 Nov it gives 63.0 / 25.2 / 5.4 % against
  53.2 / 33.4 / 10.7 %. The choice is the same on all seven, but 74f9907916 at 25 % is near
  the limit of 20 %, so the limit is less safe in this measure than the gap of the other one
  suggests. It acts on the variant only; the result's page names the share and the rate used.
- "Start from" on the advanced page: eight sets of values, each showing one thing (another
  random draw, every second picture, a bundle adjustment run to the end, none at all, 480
  rows, 100 points, points placed after half a degree, loop closing).

Checked in the simulator: a variant with 200 points and 5 optimiser steps computed on
c4f26ee668 and shown beside the standard. Not tried on a phone.

**Paths together, the video tied to the path, points on the video.** Three things on a
recording's page that make it something to explore, each with a switch in the settings
("A recording's page") and on by default:

- *Other paths in the map.* The paths of the other engines are laid over the one shown:
  own odometry orange, variant pink, ORB-SLAM3 teal, ARKit blue, with a row under the map
  that says which is whose; a tap there takes a path out or puts it back. Each is read with
  its times from what is stored (`PathTrack`), paired with the path shown where both have a
  pose within 50 ms, and turned and moved to fit it (`fitSimilarity`, without scale): the
  size is left alone on purpose, so a path that is too large or too small shows as such.
- *The video follows the path.* A yellow mark on the path is where the camera was at the
  moment the video shows (ten times a second), and a tap on the path moves the video there.
  The video's time is the frame's time minus the first frame's: the encoder stamps frames
  by ARKit's count at 60 a second, which on the recordings checked is the time that passed
  (45.35 s of video for 46.4 s of time stamps on 5027634d8d, which lost frames).
- *Map points on the video.* The map's points of the engine shown are put through the
  camera's pose and focal length of the moment (`q^-1 (X - p)`, camera x right, y down, z
  forward, intrinsics of that frame from `odometry.csv`) and drawn green on the upright
  video. Points behind a wall are drawn too: the map does not know what hides what. In the
  simulator they lie on the shelf, the door frame and the window of the recordings looked at.

**Recording screen and name.** The three text buttons in a typewriter face are now the frame
rate in the system's digits, a lamp for the hints (lit, struck through, faint where they
cannot be given) and sliders for the view; the time uses the same digits. The app is called
"phonevio" on the phone and in the Files app (`CFBundleDisplayName`; "phonevio Debug" for
the debug target).

**Longest exposure.** A setting under "Camera": automatic (the default), 1/60, 1/120 or
1/250 s, set as the camera's `activeMaxExposureDuration` when the recording screen opens, so
that the pictures from before the recording are taken the same way, and taken back when it
closes. In dim light the camera lengthens the exposure and the hand smears every picture;
the limit trades that for noise. It changes what is recorded, so it is a setting of the
camera and not of the advanced page, and it stays automatic until measured: no recording
has been made with it.

**Hints from the odometry itself.** Measured by the odometry's session on the recordings of
30 Nov (`eval/guidance/`): 25 of 49 losses of the map came with no hint in the 3 s before,
while the tracker counted 57 to 206 points that could go into a map; and the odometry's own
count of points fitting a position does not warn earlier either (below 20: 0.04 s before the
loss at the median; below 40: 0.17 s, and under 40 for a fifth of the time without a loss).
The map goes within tenths of a second. So no count gives an early warning, and the app
stops pretending one does:

- A loss is said when it happens: "Map lost: turned too fast. Move sideways slowly: a new one
  starts." in red for 3 s, the cause taken from the monitor's last warning of the 2 s before
  (turned too fast, too dark, nothing to hold on to, turned on the spot); then "A new map has
  started. Lost 3 times in this recording." The count after the recording is then no surprise.
- The bar along the top of the picture shows what the odometry has: the fewest points that
  fitted a position since the last look (`LiveMapSnapshot.fittingLeast`, full at 120; red
  under 20, yellow under 40). Before there is a map it shows the tracker's count as before.
- The yellow hints stay as they are: they are advice, not a forecast. The tracker still
  counts a point as usable after 1 deg where the odometry asks for 2 since 1 Dec; its limits
  (60 / 25 / 40) were set at 1 deg and are left alone until recordings can check them.
- A result's page says "The path is carried across 11 short breaks in the map by the motion
  sensors (typically 0.3 s, the longest 9.7 s)" instead of "The map was lost 11 times": the
  lengths are read from the fit's lines in the log (`breakLengths`), where a result has them.
  The limit behind the verdict (more than 3 a minute: not reliable) is unchanged.
- `guidance.csv` has four more columns: `fitting`, `fitting_least` and `maps`, so the next
  recordings can check the limits of the bar and the message, and `exposure_s`, how long the
  camera exposed the picture (ARKit's value for the frame; `camera.csv` has it once a second
  only). With the turn rate and the focal length it gives the smear in pixels, the signal
  the work on settings that follow the conditions starts from. None of it is tried on a phone.

**Back at the mark: truth from the floor.** The evening's work on choosing between runs kept
meeting the same wall: nothing trustworthy to judge by. ARKit is weakest in the dim, where
the choice matters; ADVIO's truth is good to a metre; none of the seven recordings is known
to end where it began. The app can collect that truth while recording. Beside the record
button, while recording, is a flag: the person starts on a marked spot and taps it each time
they stand on the spot again. Each tap goes into `marks.csv` in the recording (first line the
start itself, then one time per tap, on the frames' clock). A recording's page then shows, for
the engine chosen, "Back at the mark: after 2:05 and 20.5 m, 1.82 m off (8.8 %)": how far
from its start the path has the camera at a moment the camera was at the start. That is the
return-to-start measure of the project description, made exact (the moment is known, not
assumed to be the end), repeatable within one recording, and free of ARKit. Every such
recording is also a labelled example for a judge of runs, on our own phones and in the
conditions people record in. Checked in the simulator with made-up marks on 77140aa721;
no recording with real marks exists yet.

**Two rates joined by the light, in the app (1 Dec 2026, late).** The user asked for the one
switch that had cost nothing, several complete runs joined afterwards, as an option in the app.
It is the Advanced setting "Two rates joined by the light" (preset "Joined by the light"), for the
variant only; the standard result is untouched. The pass runs with every picture; if the recording
has dim stretches (`guidance.csv` brightness averaged over 1 s under 30 for at least 4 s) and is
not dim as a whole, it runs a second time with every second picture, and `Tuning.join` takes the
dim stretches from that run. A join is a shift: the mean offset between the two paths over the
second before the cut (at least 15 pictures both have, else the cut moves on by up to 2 s, else
last place to first place). The half-rate run is put on the other's pictures first (nearest within
10 ms, since each run measures its own camera delay; between its two neighbours for the pictures
it left out). More than a fifth dim: every second picture throughout and no join, as step 4b found
that better there. The map points, the map count and the breaks shown are those of the run with
every picture; the summary says what was done and, with ARKit recorded, both distances.
Check on the Mac (the app's own `Tuning.join`, compiled with the pass; `ae44866562`, seeds 25-27):
every picture 28.7, 29.9, 24.1 cm; every second 31.7, 39.8, 30.0; joined 22.2, 27.3, 22.6, with the
same stretch (79.7-94.2 s) and two joins as `holdout.py`, which gave 22.2, 26.9, 22.2. The evidence
for the method is still that one recording; the setting's warning says so.

**Made the default (same night, on the user's word).** The standard own-odometry result now does
this too: Settings > Own odometry > "Two rates joined by the light", on unless switched off
(`ResultSettings.joinRates`); the Advanced toggle is on as standard as well, so a variant with it
off shows the difference, and a variant that sets the rate itself keeps its rate. With it, a
recording more than a fifth dim is computed with every second picture throughout (rule L, until
now an option only). Checked first on the other recording with a dim stretch under a fifth, the
loop `77140aa721` (5 % dim, 65-78 s), seeds 20-24: every picture 11.6, 10.0, 11.2, 12.8, 11.5 (mean
11.4); joined 12.7, 7.6, 12.1, 9.7, 10.5 (mean 10.5; nearer on 3 of 5). Of the recordings with a
brightness log, `5027` (63 % dim) and `74f9` (25 %) get every second picture throughout, `c4f2` has
no dim stretch and is unchanged, and recordings without the log are unchanged. What was done is
stored as `rates` in summary.json and shown under "All numbers".

**The join with the gyro default of x0.25 (same night).** The other session then made
`biasSigma` 0.0025 the pass's default on the user's word, so the check above was repeated with it
(the app's `Tuning.join`, same seeds). `ae44866562`, seeds 25-29: every picture 21.1, 22.4, 13.5,
10.4, 17.8 (mean 17.0); every second 26.3, 20.7, 23.4, 30.6, 23.1 (24.8); joined 15.0, 16.2, 16.7,
12.5, 14.7 (15.0; nearer on 3 of 5). Loop `77140aa721`, seeds 20-24: every picture 7.9, 7.9, 5.9,
7.1, 6.4 (7.0); every second 10.8, 13.9, 12.0, 11.5, 11.2 (11.9); joined 8.0, 8.1, 6.5, 9.8, 7.4
(8.0; farther on 5 of 5). With the tighter gyro the every-picture run gains far more than the
half-rate run, and the join's advantage is gone: 2 cm nearer on one recording, 1 cm farther on
the other, for twice the time. The mostly-dim case (every second picture throughout) still holds
with x0.25 by the sweep (5027: 77.8 against 95.2; 74f9: 24.4 against 42.2).

**Pictures weighed by their light (same night; the user asked for it as a toggle).** The idea:
no switching at all, one run, and each measurement counts by how good it is. First version, per
picture: a frame darker than a mean of 60 counts as noisier by sqrt(60 / brightness), up to three
times, in the fit of its position and orientation (`RecordingPassConfig.weighByLight`,
`Odometry.rayNoise`, used as the ray sigma in `refinePose`; off by default). Within one frame all
rays share the factor, so what it changes is the balance against the gyro prior (and the Huber
limit): a brightness-dependent `biasSigma`. Seeds 20-24, cm from ARKit, off | on, at the default
x0.25: `ae44866562` 14.7 | 14.3 (16.5 15.4 13.3 11.6 16.7 | 13.9 13.4 14.3 16.2 13.7); loop
`77140aa721` 7.0 | 8.9 (worse on 5 of 5); `74f9` every second frame 24.4 | 29.8; `5027` every
second frame 77.8 | 79.3; `5027` every frame 95.2 | 91.2. **No gain: level on two, worse on two.**
It agrees with the sweep: in the dark, leaning on the gyro does not help, because the gyro's bias
is not known well there. Kept as the Advanced toggle "Pictures weighed by their light", with these
numbers as its warning. Not done: a weight per point (the tracker would have to hand on how well
each point matched), which could also change the position and not only the balance with the gyro.

**To check on the phone:** a recording from start to finish (the page after stopping, also
held in landscape, where it is turned by hand as the old view was); that turning the map
and moving the page do not get in each other's way; the upright video for a recording held
in landscape flipped (none of the three in the simulator was); whether the points stay on
the scene while the video plays, and a tap on the path; the longest exposure in a dim room;
the recording screen's new buttons in landscape; the long press in the list
and renaming, which the simulator could not be made to do from here.

### For the report

What the app's side of the evening shows, in the order a reader meets it:

- *One screen for one thing.* The two pages and the overlay for a result became one page;
  the measure is the number of taps from the list to a path (one, before two) and that the
  same page is what a recording ends in.
- *The recording is not touched for the sake of the picture.* The video is turned where it
  is shown, by how the phone was held; the file keeps the sensor's orientation the three
  pipelines read. The same reasoning keeps the camera's settings (longest exposure) apart
  from the values that can be replayed on a stored recording.
- *A result that starts at its first frame.* The record button waits until the camera is
  located in a map, and the pictures the map was built from are in the recording.
- *The pipeline as something to try.* 26 values, each with a sentence and a measured
  warning; a variant beside the standard; the paths of all engines in one map; the video
  tied to the path; the map's points on the video. The warnings are the settings search
  and the sweep of the triangulation angle, said to the person who moves the value.
- *Honest hints.* Measured: no count of points warns of a loss in time. The app now says
  a loss when it happens and counts them, and the result page calls them what they are,
  short breaks carried by the motion sensors.
- *Two sessions, checked against each other.* The odometry's changes of the evening were
  read by the session doing the app before they were measured or kept: a bug in the
  bridging of still moments was found that way (motion between two still phases was held
  still), the zero-velocity equation was derived again and found right, and the guards of
  rejoining and of the handover were questioned before any of it became a default.

None of the app's side has been tried on a phone at the time of writing.

## One fit over the whole recording; LiDAR as the judge (1 Dec 2026, late night)

**Question (user).** Improve the odometry as far as possible, considering a wholly new way of
computing it, flexible enough that every frame can have its own settings; and use LiDAR
(recordings made with depth on, compared with ARKit) as the information to tune it with.

**Reasoning.** Yesterday's "Settings that follow the conditions" ended on: a setting that
changes frame by frame costs the map at every switch, and the form left open is one where
nothing has to be restarted. The app's pass builds the path frame by frame; a frame is either
located in the map or not, a map that runs out of points is lost, and metres come afterwards
from the accelerometer, per map. Computing after the recording, none of that is forced on us.
If every frame has a pose and a velocity, every track a point, and consecutive frames are tied
by the integrated gyro and accelerometer, all of it can be fitted at once. Then (1) there is no
map to lose: where the pictures say little, the IMU carries, inside the same fit; (2) the size
is one quantity of the fit instead of a value per map; (3) what a frame is trusted with is a
weight on its measurements, which can differ for every frame and costs nothing to change; and
(4) LiDAR depth, where a recording has it, is one more kind of measurement in the same fit, so
the fit with depth could serve as the reference for the fit without. This is the standard
visual-inertial bundle adjustment over a whole sequence (as the back ends of VINS-Mono, OKVIS
or Basalt do in a window). Stages 3b to 3f tried the accelerometer in a window of 8 keyframes
(about 1 s) and found it too short to fix the size; over the whole recording that objection
does not hold.

**Built** (`code/experiments/batch/batch_vio.py`, Python with GTSAM 4.3 in its own
environment, not in `pyproject.toml`; a prototype on the Mac, nothing in the app). Input: the
pass's tracks (`final_check tracks=`), its IMU and frame times (`dumpOdometry=`), and the
app's finished path as the start. Per frame a pose and a velocity; one gyro and one
accelerometer bias for the recording; a point per track of at least 4 frames whose rays open
1 deg; the tracked positions with 0.5 px and a Huber loss at 1.5 sigma; the IMU integrated
between consecutive frames (GTSAM's preintegration, camera and IMU taken as one place);
gravity 9.81 along the world's z, the start turned so that the mean accelerometer points up.
Levenberg-Marquardt, in rounds: after each round the tracks are chosen and placed again with
the new poses. `every=3` uses every third frame (the IMU is integrated across), which is what
all numbers below use unless said. `score.py` gives the distance from ARKit after a rigid fit
(the same number as `eval/full_vs_live/tools/ate.py`), with the size freed, and per window.

**What had to be found on the way** (all in `code/eval/batch/results.txt`, tag in brackets):

1. *The start does not matter in ordinary light.* Started from ARKit's path instead of the
   app's, the fit ends at the same place (loop 33.1 against 33.0 cm, 9559 7.7 and 7.7;
   `fromarkit3`, `v0e3`). So a bad result is the model's, not the start's.
2. *The IMU has to be trusted far more than first assumed.* With 0.1 m/s^2 and 0.005 rad/s per
   sample the local size on the loop wandered between 0.5 and 1.2 of ARKit's (33 cm). Accelerometer
   0.03: 14.9; 0.01: 12.6; 0.003: 11.9. Gyro 0.001 on top: 10.0; 0.0003: 9.5. Pixels at 1.5
   instead of 0.5 px: 20.3 (at accel 0.1), 11.9 (at 0.01). A bias that may drift (new one every
   5 s): no gain (38.0, 16.4). Taken: accelerometer 0.01, gyro 0.001. These were tuned on the loop,
   against ARKit; the other five recordings did not take part in that choice.
3. *Fitted with the final weights from the first round, long recordings stop in a wrong place*
   (ae44866562 117 cm, gyro bias far from the phone's, `s1`). Loosening the IMU by 10, then 3,
   then 1 over the rounds (`loosen`) and allowing 100 iterations instead of 30 brings it to
   10.7 cm (`it100`; a slower schedule 10.9). The iteration limit also moved 74f9 (11.5 at 30,
   16.6 at 100): the 11.5 was not a converged result and is not quoted.

**Result** (`s3`: every third frame, 4 rounds, the settings above; cm from ARKit, rigid fit;
app = the standard pass, its three seeds 20 to 22; the fit started from each of them):

| | app's pass (seeds 20, 21, 22) | whole-recording fit (same three starts) | time for the fit |
|---|---|---|---|
| 74f9907916 (dim) | 45.8, 36.9, 44.0 | **16.6, 16.6, 17.4** | 47 s |
| ae44866562 (149 s, dark stretch) | 16.5 | **10.7** (one start) | 573 s |
| 5027634d8d (dark) | 94.8, 99.2, 94.7 | 26.2, 43.9, 111.0 | 11 s |
| 77140aa721 (loop, 126 s) | 8.0, 7.9, 5.9 | 10.0, 10.0, 10.0 | 80 s |
| 9559250e9a | 6.5, 6.4, 6.4 | 7.4, 7.4, 7.4 (all frames: 7.1) | 8 s |
| 76f5cdbb01 (SE) | 5.1, 4.2, 4.5 | 5.2, 5.2, 5.2 (all frames: 4.8) | 7 s |

**Reading.** On the dim recording the fit is 2.5 times nearer to ARKit than the app's pass and
clearly better than the best the app had (every second frame, 24 to 27 cm), from all three
starts. On the long recording with a dark stretch it is a third better (one start). On the three
bright ones it is level or slightly worse (the loop by 2 to 4 cm) and the same from every start.
On the dark recording it depends on the start (26 to 111 cm): there the problem has several
minima, as every other method found. The gyro bias comes out of the fit by itself: on 9559
(-0.0078, 0.0009, 0.0025) rad/s against the ARKit-fitted (-0.0070, 0.0006, 0.0024) of "The bias
first", i.e. within about 170 deg/h, inside the gate of 300 that none of yesterday's four routes
passed; on our phone's recordings the values lie in the range found there.

**Per-frame weights, first try** (`wl`): the pixel sigma of a frame times sqrt(60 / brightness),
between 1 and 3 (`weights=`, brightness from `guidance.csv`). 74f9: 16.6, unchanged; 5027:
123 cm from the start that gave 26.2. No gain. The mechanism is in place (`frame_sigma`), a rule
for it is not.

**LiDAR as the judge, first tries** (`code/eval/lidar/`). Only one recording has depth:
5027634d8d, the dark one (1150 depth pictures of 256 x 192, confidence beside them).
`depth_truth.py` looks up the depth at every tracked point (four neighbours of the highest
confidence, within 5 % of each other, 0.3 to 5 m; 50 % of the observations qualify) and
computes the camera's motion between two frames from the points of one frame with their depth,
seen in the other, both ways.

- With rotation and translation both from the points (`gyro_ref.py`): the turn over 0.1 s
  differs from the gyro's by 0.38 deg in the median, where ARKit's differs by 0.05 deg. So this
  motion is worse than ARKit's, not a truth.
- With the rotation held to the gyro (`imu=`) and only the translation from the points
  (`tr_ref.py`, `by_bright.py`): against ARKit's step over 0.1 s, 0.83 cm apart in the median in
  frames brighter than 60 (step 4.3 cm), 3.2 cm in frames darker than 12 (step 3.1 cm). Over
  0.5 s: 1.9 cm of 21 cm in the bright frames.
- As measurements in the whole-recording fit (`depth=`, 14000 depths on 32000 observations,
  `lidar`): the path's local size agrees with ARKit's (0.92 to 1.13 in 9 of 10 windows; the
  plain fit 0.50 to 1.49), but the path is 105 cm from ARKit's against 26 cm without depth, and the
  IMU terms are strained ten times more.

**Reading.** In the dark the tracked points are the weak part (up to two thirds sit on the
sensor's pattern, "The size in the dark"), and a depth attached to a point that is not a point
of the scene does harm. Pair by pair the LiDAR motion is good to about 0.8 cm at best, too
coarse to judge a path at the level of 5 cm by adding steps up. So nothing here shows LiDAR to
be a better judge than ARKit, and nothing shows the opposite: the one recording with depth is
the one where our tracks are worst. **Not checked:** LiDAR depth in good light; the depth
pictures aligned to each other directly (their geometry does not depend on the light or on our
tracks), which is the way to a judge in the dark.

**What is not done, plainly.** The fit runs in Python on the Mac, started from the app's
result; it is not in the app. The IMU weights were tuned on one recording against ARKit and
tested on five; the schedule and the iteration limit were chosen after seeing all six, so no
recording is unseen any more. One start on ae44866562. No seeds beyond three. The camera delay,
the focal length and the rolling shutter are taken as the pass has them, not fitted. The time
(10 min for 150 s in this prototype) is the Python construction of the problem and a solver that
converges slowly along the gyro bias; not optimised.

**Decision.** None for the app yet. Next, in this order: (1) recordings with LiDAR on in good
light, several, each ending on the marked spot with the mark tapped (`marks.csv`), some passing
from a lit room into a dim one: they test the fit on recordings it has not seen, test LiDAR as a
judge where the tracks are good, and give truth from the floor; (2) with those, the LiDAR-assisted
fit as the reference and the weight per frame learned from it (what the tracked positions are
worth as a function of brightness, turn rate times exposure, a track's age); (3) the dark: the
tracks, and depth pictures aligned directly; (4) only if (1) confirms the gain: the fit in the
app (GTSAM built for iOS as ORB-SLAM3 was, or the solver written in Swift).

### For the report

A path fitted over the whole recording at once, with the IMU inside the fit, removes the map
losses as a concept and makes per-frame adaptation a matter of weights. Against ARKit it is 2.5
times nearer than the frame-by-frame pass in dim light and level in good light; it finds the gyro
bias that four dedicated routes could not; and it showed how strongly the result depends on the
relative trust in IMU and pixels (33 to 10 cm on one recording). The method note: the fit's
result was the same from two very different starts in good light, which separated "wrong model"
from "wrong start" before any tuning.

## The whole-recording fit in Swift, in the app's pass (2 Dec 2026)

**Decision (user, 2 Dec).** The fit goes into the app, with a solver of our own in Swift and
not GTSAM built for iOS, and without waiting for the recordings that would confirm the gain on
unseen data. The reason for our own solver: the report's claim is an odometry written from
scratch with nothing beyond the system's linear algebra.

**What was built.** `app/PhoneVIO/PhoneVIO/OurVIO/WholeFit.swift` (in `Odometry/` until 5 Dec):

- *The model* is the prototype's, term for term: a pose and a velocity per frame, a point per
  track, one accelerometer and gyro bias, the IMU integrated between consecutive frames
  (Forster et al. 2017: change of orientation, velocity and position, its 9 x 9 covariance
  propagated sample by sample, and its first-order dependence on the bias), every observation
  with a Huber loss of 1.5 sigma at 0.5 px, the first pose held in heading and position (tilt
  free), the bias held loosely at zero. Same weights, same rounds, same loose-to-tight schedule.
- *The solver.* Levenberg-Marquardt. The points are eliminated first (Schur complement, a 3 x 3
  inverse per point), which leaves 9 unknowns per frame and 6 for the bias. A track has no gaps
  (checked on the six recordings: none), so two frames share an entry exactly when one track
  reaches from one to the other. The matrix is therefore a band of varying width with the bias
  as a border, and a Cholesky factor fills nothing outside that shape: a row-profile ("skyline")
  Cholesky of about 40 lines does it, with `vDSP_dotprD` for the inner products. Size on the
  loop (1200 frames, tracks up to 199 frames long): 61 MB.
- *Derivatives.* Analytic for the observations (there are 300 000 of them); by central
  differences for the IMU terms (24 columns, 1500 terms: negligible time, and no room for a
  sign error in the hardest formulas).
- *In the pass* (`RecordingPassConfig.wholeFit`, off; `wholeFitEvery` 3): after the fit to the
  accelerometer, `refineWithWholeFit` takes the tracks and rays the pass already holds, runs
  the fit on every third frame and gives the frames between the change of their neighbours
  (shift interpolated, rotation by slerp), so the result keeps every frame. The map becomes the
  fit's points. Loop closing is skipped when the fit ran.
- *In the app:* Advanced settings, "One fit over the whole recording" (group Bundle
  adjustment), and a preset "Whole fit", so it can be computed as the variant beside the
  standard. Mac tools: `scripts/whole_fit` (the fit alone, from dumps) and `final_check
  wholeFit=1`.

**Is it the same computation as the prototype?** Checked on the dumps the prototype read, same
starts, every third frame (`eval/batch/results.txt`). On the SE's recording the first round
starts at an error of 113751 (GTSAM 113773), ends at 35797 (35815), takes 16 iterations (16)
and finds the same biases to the printed digit. Distance from ARKit: 5.2, 7.4, 10.0 cm on the
three bright recordings in both.

**One real difference, found by the long recording.** With the first damping rule (divide by 10
after a good step, multiply by 10 after a bad one) `ae44866562` ended at 127 cm against GTSAM's
10.7. The trace showed why: every second step was thrown away (damping lowered, step fails,
damping raised, step works, lowered again), so the 100 allowed steps bought 50. With the damping
following the ratio of achieved to predicted gain (Nielsen's rule) it ends at 10.9 cm. The cost
still falls by only 0.1 to 0.3 % per step in the first two rounds there, in both solvers: that
is the Huber loss far from the solution, not the solver.

**The dark recording is not a difference between the solvers.** `5027634d8d` gives 110.8 cm
from all three starts in Swift, where GTSAM gave 26, 44 and 111. In its first round the Swift
solver reaches a much lower cost (74 000 against 203 000): GTSAM's 26 cm was a fit stopped
early, not a better one. Run to the end, the fit's own best path in the dark is no nearer to
ARKit than the pass. Yesterday's "26 to 111 by the start" was therefore already "no result",
and is now "no gain".

**Result inside the pass** (`final_check wholeFit=1`, all frames, cm from ARKit, seeds 20 / 21 / 22;
the pass alone in brackets):

| Recording | with the fit | pass alone | time of the fit (Mac) |
|---|---|---|---|
| `74f9907916` (dim) | 13.6 / 15.4 / 12.1 | 45.8 / 36.9 / 44.0 | 13 s |
| `ae44866562` (149 s) | 11.1 / 11.0 / 11.1 | 16.5 (five seeds: 14.7) | 34-38 s |
| loop `77140aa721` | 9.1 / 9.1 / 9.1 | 8.0 / 7.9 / 5.9 | 62-65 s |
| `9559250e9a` | 7.0 / 7.0 / 7.0 | 6.5 / 6.4 / 6.4 | 3 s |
| `76f5cdbb01` (SE) | 4.9 / 4.9 / 4.9 | 5.1 / 4.2 / 4.5 | 2 s |
| `5027634d8d` (dark) | 98.4 / 38.4 / 96.4 | 94.8 / 99.2 / 94.7 | 4 s |

The pass hands the fit fewer tracks than the dump holds (only those given to the odometry), so
these are not the standalone numbers; they are slightly better on the dim and the bright
recordings. In good light the result no longer depends on the seed at all. The loop is the one
recording where the fit is clearly worse than the pass (9.1 against 5.9 to 8.0).

**Caveats.** All of yesterday's stand: weights tuned against ARKit on these six recordings,
none unseen. New: nothing here ran on a phone (the app builds for the simulator, arm64); time
and memory there are not known. The loop's 62 s on a Mac is one thread. The fit is off by default.

**Next.** (1) Run it on the phone as the variant, on a new recording: time, memory, result.
(2) The recordings asked for yesterday (LiDAR on, good light, ending on the marked spot) as the
unseen test. (3) Speed: the elimination of the points is the largest part and can run on
several threads; the loop's long tracks (up to 199 frames) set the band's width. (4) Why the
loop is worse with the fit. (5) Only then: on by default, and the per-frame weights.

### For the report

The prototype with a library became 600 lines of our own Swift that give the same numbers, and
the port paid for itself twice: it is 1 to 5 times faster, and by converging further it showed
that the prototype's best number in the dark was an artefact of stopping early. The structure
that makes a small solver enough is specific to tracked points: tracks without gaps make the
reduced matrix a band, and a band needs no sparse library.

## Loops, ARKit and LiDAR in the whole fit; comparing runs in the app (2 Dec 2026, later)

**Asked for.** After the port the user asked what was still not in the app, and decided: add
loop closing inside the fit and the ARKit refinement now; and, instead of a LiDAR comparison
of its own, a "Compare" button on the page with the map, to compute a recording with other
settings (the example given: with or without the LiDAR's information) and compare the runs
directly, with a well made page.

**One mechanism for two of them: a tie between two frames** (`WholeFitTie`). Frame b as seen
from frame a: its position in a's axes and, if known, its turn against a, each with a sigma,
optionally robust. Written in a's axes it says nothing about where a is, so it holds
whatever the fit does to the path before a. In the band matrix a tie makes the nine rows of
frame b reach back to frame a; nothing else fills, so a handful of loops cost nothing.
Derivatives by differences, as for the IMU.

**1. A place seen again.** First try: the loops `closeLoops` finds on the pass's path, as
ties at its sigma of 2 cm, robust at 1.5 sigma. On the loop recording 77140aa721: 9.1 cm with
and without, the path moved by 3 mm at most. Reading: 237 000 observations at half a pixel
claim far more than they know (their errors are not independent: drift is common to them),
and two ties at 2 cm are outvoted. Tighter and not robust: 1 cm gives 8.3, 2 mm gives 7.0 cm.
So the sigma is 2 mm, which is not the accuracy of the measurement but what it takes to be
heard. Second finding: in dim light (74f9907916) the ties made it worse, 13.6/15.4/12.1 to
18.8/18.1/18.6 cm, and the pass's path there is 45 cm off with a wrong size, which goes into
the tie. So the loops are now looked for on the fitted path with the fit's own points (in
metres, no size per frame), and go into a second fit of two rounds. cm from ARKit, seeds
20/21/22, on the Mac:

| Recording | Fit alone | Fit, then loops, then fit | Pass with loop closing | Places |
|---|---|---|---|---|
| `77140aa721` (loop) | 9.1 / 9.1 / 9.1 | 6.8 / 6.8 / 6.8 | 8.5 / 8.2 / 7.6 | 7 |
| `ae44866562` (149 s) | 11.1 / 11.0 / 11.1 | 8.0 / 8.0 / 8.3 | 10.7 / 9.5 / 10.7 | 17 |
| `9559250e9a` | 7.0 / 7.0 / 7.0 | 6.5 / 6.5 / 6.5 | 6.5 / 6.4 / 6.0 | 1 |
| `76f5cdbb01` (SE) | 4.9 | 4.9 | 5.1 / 4.2 / 4.5 | 0 |
| `74f9907916` (dim) | 13.6 / 15.4 / 12.1 | 18.1 / 18.1 / 17.6 | 45.2 / 36.2 / 42.7 | 1 |
| `5027634d8d` (dark) | 98.4 / 38.4 / 96.4 | the same | 94.8 / 99.2 / 94.7 | 0 |

Better on the two walks that come back often, level on one, worse in dim light, where the one
place found shows a drift of 17.5 cm and closing it moves the path away from ARKit by 4 cm.
Whether the loop or ARKit is right there cannot be told without a measure of truth (the same
question as on 9559250e9a on 1 Dec). **Decision:** with the whole fit and loop closing both
on, the loops go into the fit (`wholeFitLoops`, on); both stay off by default.

**2. ARKit refinement** (`wholeFitArkit`, off). First try: our path as the start, ARKit's
motion between neighbouring fitted frames as ties (3 mm + 2 % of the step, 0.06 deg, robust,
the prototype's values). Nothing changed, to the millimetre: over 1200 steps such ties allow
10 cm of wander, more than the two paths differ. So the fit now starts from ARKit's path (our
own poses carried over for the frames from before the recording, which ARKit has none for)
and keeps the ties. cm from ARKit, seed 20: 9.0 (loop), 7.0, 4.9 (SE), 11.1 (long walk), the
same as from our own start; dim 16.4 (13.6 from our start), dark 36.6 (98.4).
**Reading.** In good light the fit has one answer whatever it starts from, and that answer is
5 to 11 cm from ARKit. The distance to ARKit is therefore not a matter of a poor start or of
a local minimum but of what our terms prefer: something our model leaves out (the lever arm
between camera and IMU, the remaining clock offset, the lens) or ARKit's own error. In the
dark the start matters. What it is as a product: ARKit's path with our points and IMU fitted
to it; it cannot be judged against ARKit. Loops are not added to it (ARKit closes its own).

**3. LiDAR distance** (`wholeFitDepth`, off; `LidarDepth` in `WholeFit.swift`). The
prototype's term, ported: for an observation whose four depth pixels around it have the
highest confidence, lie within 5 % of each other and between 0.3 and 5 m, the distance from
the camera to the point, sigma 1 cm + 2 %, robust. It is a third row of the observation that
does not depend on how the camera is turned, so it goes through the same elimination of the
points. On the one recording with depth (5027634d8d, nearly dark; 10 000 of 24 000
observations get a distance): 26.7 / 65.8 / 33.8 cm from ARKit against 98.4 / 38.4 / 96.4
without; started from ARKit's path 21.8 against 36.6. The prototype had 105 cm with depth on
this recording; as with its 26 cm without, that was a fit stopped early. Still one recording,
the worst one for our tracks, and judged against ARKit. A result with this term is
LiDAR-assisted and named so.

**4. Comparing runs in the app** (`Views/CompareView.swift`). Until now a recording had one
"Variant", replaced by the next. Now every variant computed is also kept under
`phone_vio/runs/<time>/` (path, numbers, name). The button "Compare runs" under the map opens
a page with: all paths in one top view, laid on ARKit's (turned and moved, size untouched;
pinch to zoom); a chip per run to hide it, touch and hold to delete a kept one; a table with
one column per run (path, start to end, back at the mark, from ARKit, size against ARKit,
located, map lost, places seen again, points, time), the best of a row in green where less is
better; the distance from ARKit over the recording as a chart; and a list of setups to
compute as one more run (whole fit; with closed loop; with LiDAR, only where the recording
has depth; ARKit refined; closed loop; another draw; other settings). Checked in the
simulator on a folder with four paths of ae44866562 (a hook for that, simulator only:
`P2V_PREVIEW_COMPARE=<folder>`); the build is installed on the iPhone 17 Pro.

**Not checked.** Nothing of this ran on a phone: time and memory of two fits in a row, and of
reading a thousand depth pictures. The page was looked at in the simulator only, not used by
hand (computing from it, deleting, zooming). The loop sigma and the choice to find loops
after the fit were made on these six recordings against ARKit. The fit is single-threaded:
the loop recording takes about 65 s for the first fit and about half of that again for the
second, on a Mac.

**For the report.** A constraint between two far-apart frames costs nothing in a band solver,
but it has to be given far more weight than its accuracy deserves, because the reprojection
terms are overconfident; and it has to be measured on a path that is already good. Starting
the same fit from ARKit's path gives the same result as starting from ours in good light:
the remaining 5 to 11 cm to ARKit is in the model, not in the start.

## Per-frame weights in the whole fit (2 Dec 2026, evening)

**Question (user).** Each frame could get its own settings in the fit (how much its picture
measurements count), chosen from what the frame looks like: blur, brightness, number and spread
of the tracked points, turn rate, track length. First as a diagnosis: do the picture misfits
left by the fit depend on such properties at all? If not, stop. If so, a weight derived from
them, off by default, measured on the six recordings with seeds 20 to 22 against a null in
which the same weights are dealt to the frames at random.

**Tried before.** Once, in the Python prototype (`wl`, "One fit over the whole recording"):
pixel sigma times sqrt(60 / brightness), 1 to 3. 74f9 unchanged, 5027 worse from one start.
No diagnosis behind it, no null, one start.

**Reasoning.** Two things pointed at the picture weights: loop ties were only heard at 2 mm,
and the fit is worst and seed-dependent in dim and dark light. A weight per frame is the
right tool only if the *noise* of the tracked positions differs between frames in a way a
property can predict. That is measurable: after the fit every observation has a misfit, and
its spread per frame can be set against the frame's properties. What it cannot show is
whether a larger misfit is noisier tracking or a path that is wrong there; both raise it.

**Built for the diagnosis.** `WholeFitConfig.residualDump` (`final_check residuals=<file>`):
per observation of the last round the fitted frame, track, image position, misfit in pixels
and depth; per fitted frame the mean turn rate, brightness and a sharpness (mean absolute
difference of neighbouring pixels of the tracker's image; computed in the pass only when the
fit is on). `code/experiments/batch/residual_diag.py` reads them. Spread = sigma per image axis
from the median of the squared misfit (robust; the rms is twice as large because of the tails).
Blur = image motion of the points between fitted frames times exposure / interval, where
`camera.csv` has the exposure. The dump changes nothing in the fit: with it the six recordings
give the numbers of this morning to the digit (9.1, 11.1, 7.0, 4.9; 13.6 / 15.4 / 12.1;
98.4 / 38.4 / 96.4).

**Criterion for "depends"**, set before the diagnosis ran (in the session, written down only
here): the same sign of the rank correlation between a frame's spread and the property, at
least 0.2 in size, and a spread differing by a quarter between the frames of the lowest and the
highest fifth, in five of six recordings.

**Diagnosis** (seed 20; `eval/batch/residual_diag_seed20.txt`; seeds 21 and 22 on dim and dark
give the same picture):

| Recording | sigma all obs. [px] | rms | over 3 px | a point's misfit against the fitted frame before (correlation) | frame mean against independent errors |
|---|---|---|---|---|---|
| `76f5cdbb01` (SE) | 0.49 | 1.08 | 4.9 % | 0.73 | 1.9 |
| `9559250e9a` | 0.52 | 1.18 | 5.3 % | 0.76 | 2.1 |
| `77140aa721` (loop) | 0.67 | 1.47 | 9.0 % | 0.89 | 1.2 |
| `ae44866562` (149 s) | 0.69 | 1.45 | 9.5 % | 0.85 | 1.4 |
| `74f9907916` (dim) | 0.62 | 1.51 | 9.5 % | 0.80 | 1.8 |
| `5027634d8d` (dark) | 1.49 | 2.44 | 27 % | 0.38 | 4.3 |

Spread of the observations in the frames of the lowest fifth -> highest fifth of a property
(rank correlation of the frame's spread with the property in brackets):

| Property | SE | 9559 | loop | 149 s | dim | dark |
|---|---|---|---|---|---|---|
| brightness | 0.53 -> 0.48 (-0.29) | 0.60 -> 0.49 (-0.16) | 0.91 -> 0.56 (-0.44) | 0.91 -> 0.56 (-0.28) | 1.45 -> 0.49 (-0.69) | 1.61 -> 1.23 (-0.01) |
| observations in the frame | 0.57 -> 0.47 (-0.35) | 0.62 -> 0.54 (-0.25) | 0.74 -> 0.58 (-0.23) | 0.95 -> 0.55 (-0.58) | 1.33 -> 0.50 (-0.68) | 2.14 -> 1.20 (-0.26) |
| sharpness | 0.54 -> 0.61 (+0.05) | 0.53 -> 0.46 (-0.29) | 0.95 -> 0.62 (-0.37) | 0.84 -> 0.56 (-0.46) | 1.31 -> 0.59 (-0.60) | 1.58 -> 1.34 (-0.01) |
| turn rate | 0.48 -> 0.52 (-0.06) | 0.45 -> 0.55 (+0.26) | 0.59 -> 0.74 (+0.26) | 0.74 -> 0.71 (-0.08) | 0.75 -> 0.58 (-0.34) | 1.02 -> 2.84 (+0.43) |
| blur (motion x exposure) | no exposure | no exposure | 0.61 -> 0.67 (+0.16) | 0.73 -> 0.68 (-0.18) | 0.88 -> 0.55 (-0.45) | 1.10 -> 2.59 (+0.39) |
| spread of the points | 0.48 -> 0.52 | 0.61 -> 0.56 | 0.63 -> 0.71 | 0.71 -> 0.75 | 0.61 -> 0.68 | 1.82 -> 1.12 |
| median age of the tracks | 0.49 -> 0.47 | 0.51 -> 0.49 | 0.62 -> 0.66 | 0.69 -> 0.73 | 0.59 -> 0.69 | 1.54 -> 1.72 |

Per observation, by the length of its track in fitted frames (4-5, 6-9, 10-19, 20-39, 40 and
more): SE 0.44, 0.47, 0.49, 0.59; 9559 0.43, 0.49, 0.54, 0.64, 0.46; loop 0.39, 0.43, 0.52,
0.65, 0.78; 149 s 0.49, 0.52, 0.57, 0.74, 0.98; dim 0.44, 0.51, 0.57, 0.84, 0.81; dark 1.32,
1.35, 1.49, 1.70, 1.55. By position in the image and by depth: nothing consistent.

**Reading.**

1. *The 0.5 px is right for the core.* In good light the median misfit is 0.5 to 0.7 px. The
   overconfidence is not a wrong sigma.
2. *It is that the errors are not independent.* A point's misfit correlates 0.73 to 0.89 with
   its own misfit a tenth of a second earlier (good and dim light). An error that stays with
   the point for a second counts as ten measurements in the fit and is one. This is the
   measured form of "237 000 observations claim more than they know", and a weight per frame
   does not touch it: it would need errors modelled as common along a track.
3. *The spread does depend on the frame, where a recording has dim stretches:* on brightness
   and on the number of observations, which go together (dim frames keep few points). By
   brightness of the frame: 0.5 to 0.64 px at 100 and above, 0.6 to 0.7 at 50 to 100, about 1.0
   at 6 to 50, 2.0 below 6 (dim recording). Factors of 1.6 (loop, long walk) to 3 (dim). In the two short
   bright recordings the brightness never falls below 85 and there is little to see. Against
   the strict criterion: the number of observations has the sign and size of the correlation
   in six of six and the quarter in four of six; brightness four and four. Not five of six,
   because two recordings have no dim frames; taken as "depends" on that ground, which is a
   judgement and is said here.
4. *Not on turn rate, blur, spread of the points or their age*, except in the dark recording,
   where the fit itself is 1 m off and the misfit shows the wrong path rather than the frames.
5. *Longer tracks misfit more, in all six.* Part of it is arithmetic (a track of 4
   observations has 8 numbers and 3 are spent on its point, which shrinks its misfit by a
   fifth), the rest, a factor of about 1.4, is the tracker's drift along a long track.

So there was something to derive a weight from, and step 2 was built.

**Built** (`WholeFitConfig.frameWeight`, 0 = off, the default; `final_check frameWeight=`).
The factors are read off the tables above, not tuned on the distance from ARKit:

- 1: pixel sigma of a frame times sqrt(100 / brightness), between 1 and 4.
- 2: times the larger of that and sqrt(200 / observations of the frame in the fit), 1 to 4.
- 3: per track, times the cube root of (length in fitted frames / 10), between 1 and 2.
- `frameWeightShuffle` (for checks): the same factors dealt to the frames (rule 3: to the
  tracks) at random. This is the null.

**Pass criterion, fixed before the first weighted run:** (1) dim 74f9 below 13.6 / 15.4 / 12.1
and dark 5027 below 98.4 / 38.4 / 96.4 on each of the three seeds; (2) none of the four
good-light recordings worse by more than 0.3 cm; (3) on dim and dark better than the shuffled
null on all three seeds. Rule 3 was added after rules 1 and 2 had failed, with the same
criterion and its factor fixed before its run.

**Result** (cm from ARKit, rigid fit, seeds 20 / 21 / 22; one number where the three agree):

| | dim `74f9` | dark `5027` | loop | 149 s | 9559 | SE |
|---|---|---|---|---|---|---|
| no weights (today's fit) | 13.6 / 15.4 / 12.1 | 98.4 / 38.4 / 96.4 | 9.1 | 11.1 | 7.0 | 4.9 |
| 1: brightness | 17.0 / 17.0 / 17.0 | 56.4 / 117.6 / 61.8 | 9.4 | 11.0 | 7.0 | 4.9 |
| 1, shuffled | 14.4 / 15.6 / 10.6 | 102.1 / 48.7 / 45.4 | | | | |
| 2: brightness or count | 16.9 / 17.0 / 16.9 | 59.4 / 60.5 / 111.1 | 9.4 | 10.9 | 7.1 | 5.0 |
| 2, shuffled | 15.3 / 15.6 / 10.7 | 46.6 / 58.6 / 54.1 | 8.9 | 11.0 | 7.1 | 4.9 |
| 2, shuffled, another deal | 15.5 / 16.5 / 17.8 | 49.9 / 35.9 / 92.2 | | | | |
| every frame 0.8 px | 15.9 / 16.5 / 16.2 | 89.7 / 89.7 / 45.7 | | | | |
| every frame 1.5 px | 16.9 / 17.1 / 17.1 | 37.7 / 96.8 / 46.2 | | | | |
| 3: track length | 15.5 / 17.0 / 12.3 | 101.8 / 101.3 / 97.3 | 8.7 | 11.0 | 7.0 | 5.0 |
| 3, shuffled | 13.5 / 16.2 / 10.6 | 100.5 / 49.1 / 89.3 | 9.2 / 9.1 / 9.1 | 11.0 | 7.0 | 5.0 |

(Shuffled runs of rules 1 and 2 on the good-light recordings: seed 20 only for rule 2, none
for rule 1.)

**Reading.** All three rules fail the criterion.

- *Dim:* with weights by brightness the result is worse on every seed (17.0 against 13.6 /
  15.4 / 12.1) and no better than the same factors on random frames (10.6 to 17.8) or than
  every frame at 1.5 px (17). The extra error sits where the weights act: in the frames
  darker than 25 the distance goes from 17.8 to 22.5 cm (seed 20), in the bright ones from 5.7
  to 6.7. So in the dim stretch the pictures, noisier as they are, still hold the path better
  than the IMU does when they are turned down. The larger misfit there is real, the
  conclusion "trust them less" does not follow from it.
- *Dark:* 36 to 118 cm under every variant including the nulls, with no order in it. This
  recording cannot measure an effect of this size; the earlier findings stand (points on the
  sensor's pattern, several minima).
- *Good light:* level within 0.3 cm, as expected where the factors are near 1. Rule 3 moves
  the loop from 9.1 to 8.7 on all seeds where its null gives 9.1 to 9.2: a real effect of
  0.4 cm on one recording, too small to keep a setting for.
- *The null earned its place:* on the dim recording a shuffled run gave 10.6 cm, the best
  number of the day. Without it, a rule landing there would have been read as a success.

**Negative results, plainly.** A weight per frame from brightness, from brightness and number
of points, and a weight per track from its length: none improves dim or dark light, the first
two make dim light worse. Turn rate, blur, spread and age gave no dependence to build on. The
dim recording's 12 to 15 cm and 17 cm look like two resting places of the same fit (five
different settings end at 16.9 to 17.1), so differences of 3 cm there are not evidence either
way.

**Limits.** Six recordings, one dim and one dark; every number is a distance from ARKit, not
from truth. The factors were read off the same six recordings. The misfit after the fit
mixes tracking noise with model error. Sharpness is a crude measure and follows brightness.
Three rules and two uniform values were run; no factor was adjusted after seeing a result.

**Decision.** `frameWeight` stays in the code, off, as the instrument (with
`frameWeightShuffle` and `residualDump`); no rule is recommended, nothing changes in the app's
behaviour. What the diagnosis points to instead is item 2 above: errors that stay with a point
over many frames. Candidates, not tried: fewer observations of a long track (every n-th), or a
slowly changing offset per track; either would also lower what the loop ties have to shout
against. To be measured with the same null.

### For the report

The picture misfits after the whole-recording fit have the assumed size (0.5 to 0.7 px) but are
0.7 to 0.9 correlated from one fitted frame to the next: the overconfidence of the
reprojection terms is correlation, not a wrong sigma. Their spread does grow in dim frames (up
to threefold), yet weighting frames by it made the dim recording worse and did no better than
the same weights on random frames. Method note: the shuffled null produced the best single
number of the series, which is what it was there to expose.

## Every picture one frame late: the first video frame is lost (2 Dec 2026, night)

**How it came up.** While a paper was being drafted, the finding "ARKit's stored poses are
16 ms ahead of the pictures" ("Refining ARKit's path with our own points") was checked before
it would be claimed. 16 ms is one frame at 60 per second (16.7 ms). Suspicion: the pictures
and the rows of `odometry.csv` are paired one frame apart.

**Cause, in the recorder** (`Helpers/DatasetEncoder.swift`, the same in upstream Stray
Scanner since commit 9e470db, 15 Feb 2022). `currentFrame` starts at -1, and the video frame is
written with `currentFrame: totalFrames`, the counter *before* it is increased. The first
ARFrame therefore gets the presentation time -1/60 s; the writer session starts at 0. Pose,
intrinsics, depth and confidence are numbered by `savedFrames`, from 0. Picture and pose of
one row do come from the same ARFrame.

**Measured** (four recordings: 77140aa721, 76f5cdbb01, 9559250e9a, ae44866562):
- ffprobe counts as many packets as there are rows in `odometry.csv` (1307 and 1307 on
  76f5cdbb01; the same on the other three), the first packet at -0.016667 s.
- Decoded, there is one frame fewer. AVAssetReader on the Mac, all four: 1306 of 1307,
  7173 of 7174, 1540 of 1541, 8919 of 8920, the first at 0 s. On 76f5cdbb01 also ffprobe
  `-count_frames` 1306 and OpenCV 1306 (first frame at 0 ms). The frame before the start of
  the session is dropped by every decoder tried.
- Every reader of ours pairs the k-th decoded frame with the k-th row: the Python pipeline
  (`video.probe` counts packets, so `checks` reports "Every video frame has a timestamp", and
  `export/euroc.py` stamps the images in order), and both passes in the app
  (`RecordingPass.swift`, `OrbSlamPass.swift`: `frameT[index]` for the index-th sample).

So every picture carries the timestamp (and the ARKit pose) of the frame before it: the
picture is 16.7 ms later than its stamp says.

**What it explains.**
- ARKit's poses fit the pictures best when read 16 ms "later" ("Refining ARKit's path",
  finding 1): that is this frame, not a property of ARKit. **Withdrawn as a finding about
  ARKit.**
- The camera delay measured on the Stray-format recordings, 13 to 21 ms (17 Pro 15.1, 16.8,
  13.3, 20.7; SE 18.8, 20.3), contains this 16.7 ms. What is left for the phones themselves
  is about -3 to +4 ms: by this arithmetic, not yet measured.
- The pipeline worked anyway because the delay estimate absorbs any constant offset: the
  15 ms assumed by the app and the per-recording estimate both stood in for the lost frame.
  Where the estimate is not trusted (object scans, little rotation), the assumed 15 ms was
  1.7 ms short of it.
- Not affected: ADVIO (its own format, the 317 ms there is another matter), the MARS and
  Spectacular AI importers, and the rolling shutter measurements of 1 Dec as far as they
  compare candidates against each other on the same frames (to be confirmed after the fix).
- Affected beyond us, by the same reasoning, not checked against Stray's own tools: every
  Stray Scanner recording read frame by frame pairs a colour picture with the depth picture
  and the pose of the frame before.

**Decision.** None yet, it is the user's: (1) fix in the recorder (first frame at time 0);
(2) fix in the readers for recordings already made (if the first packet has a negative time,
skip the first row); (3) then measure the camera delay again; it should come out near zero;
(4) report it to Stray Scanner upstream, text shown to the user first. Nothing changed in the
code tonight.

**Decided and done (user, 2 Dec, later the same night): fix it in our code.**

*Checked first, independently of the session that found it.* On all six recordings of the
whole-fit series, the dim and dark ones included: one row more than AVAssetReader returns
pictures, and the track's edit list begins 1/60 s into the media (`elst` media time 1 at a
timescale of 60; AVFoundation: the first segment's source start).

*A complication found while fixing: whether the frame is lost depends on the decoder.* The
pieces from before the recording are written at 30 per second. Their first frame runs from
-1/60 to +1/60 s, across the start. ffmpeg and OpenCV drop it (149 pictures for 150 rows,
110 for 111), AVAssetReader returns it (150 of 150, 111 of 111). So the Python reader and
the app's passes need different tests, and a single rule "skip the first row" would have put a
new one-frame error into the app's warm-up. A first version of the Swift test (edit list
starts after 0) had exactly this fault and was caught by counting the pieces' pictures.

*The fix.*
- Recorder (`Helpers/DatasetEncoder.swift`): the video frame's number is the counter after it
  is raised; the first frame is at time 0. New recordings lose nothing.
- App readers (`RecordingPass.swift`, used by `OrbSlamPass.swift` too): `firstVideoFrameLost`
  is true when the edit list starts at or after the end of the first frame (its start against
  the track's shortest frame duration); `RecordingPart.pairedWithPictures` then leaves the
  first row out of everything that is per picture (time, intrinsics, depth number). Per part,
  so the recording and each piece are judged on their own. The pass's log says so.
- Python (`video.first_frame_lost`, read from the file's boxes, no ffprobe needed): true when
  the edit list starts after the time the first frame is shown (`ctts` taken into account, so
  an ordinary video with reordered frames is not affected). `importers/stray.py` leaves the
  first row out of the frame times, the per-frame intrinsics and the exposure, for the
  recording and for each piece; ARKit's poses keep every row, they carry their own times.
  `video.probe` counts one frame fewer, so `checks` and `export/euroc.py` see equal counts.
  Agrees with ffprobe's "first packet before 0" on all ten videos at hand; false on a
  simulated recording. `tests/test_first_frame.py`.
- The assumed camera delay is 0 instead of 15 ms everywhere (`RecordingPassConfig`,
  `LiveTrackerConfig`, `LiveOdometryConfig`, `runOrbSlamPass`, `orbslam_check`). The delay a
  pass measured is stored for the phone under a new key and may be negative: the value stored
  until now contained the lost frame and was handed to the *live* tracker, whose pictures
  come straight from the camera and never lost a frame. This is very likely the "live camera
  delay estimate about 14 ms off" of the list of smaller faults (the live estimate right, its
  starting value wrong by a frame); not confirmed on the phone.

*Measured after the fix* (the pass on the Mac; delay = picture against gyroscope, as before;
the last column needs no picture: ARKit's turn between consecutive rows of `odometry.csv`
against the gyroscope's turn over the same interval, the shift with the least misfit,
`eval/batch/arkit_gyro.py`):

| Recording | delay before | delay after | rows against gyro, no pictures |
|---|---|---|---|
| `77140aa721` | 21.1 ms | 4.3 ms | +5.3 ms |
| `9559250e9a` | 16.8 | 0.2 | -0.3 |
| `76f5cdbb01` (SE) | 19.1 | 2.3 | +2.5 |
| `ae44866562` | 17.6 | 1.7 | +2.5 |
| `74f9907916` (dim) | 14.1 | -2.6 | 0.0 |
| `5027634d8d` (dark, estimate not trusted) | 39.1 | 1.0 | +5.5 |

Every trusted delay fell by 16.4 to 16.9 ms, one frame. And the third column is the check
that was missing last night: it reads no video, so it cannot share the fault, and it agrees
with the delay after the fix to 0.2 to 2.6 ms recording by recording. The camera delay of
these phones is a few milliseconds either way, not 13 to 22.

*Do the paths change?* cm from ARKit, seeds 20 / 21 / 22, each run compared at the delay it
used (`eval/batch/results.txt`):

| | whole fit before | whole fit after | pass alone before | pass alone after |
|---|---|---|---|---|
| `77140aa721` (loop) | 9.1 | 9.4 / 9.4 / 9.3 | 8.0 / 7.9 / 5.9 | 9.3 / 8.7 / 9.6 |
| `ae44866562` (149 s) | 11.1 | 11.2 | 16.5 / 15.4 / 13.4 | 20.1 / 28.5 / 16.4 |
| `9559250e9a` | 7.0 | 7.0 | 6.5 / 6.4 / 6.4 | 6.5 / 6.6 / 7.5 |
| `76f5cdbb01` (SE) | 4.9 | 5.0 | 5.1 / 4.2 / 4.5 | 5.0 / 4.4 / 4.4 |
| `74f9907916` (dim) | 13.6 / 15.4 / 12.1 | 14.4 / 12.9 / 13.2 | 45.8 / 36.9 / 44.0 | 31.6 / 31.1 / 35.2 |
| `5027634d8d` (dark) | 98.4 / 38.4 / 96.4 | 20.0 / 24.0 / 30.5 | 94.8 / 99.2 / 94.7 | 62.5 / 59.6 / 60.0 |

The whole fit, which has one answer in good light, is level (within 0.3 cm). The pass alone
is worse on the loop and the long walk, and that had to be looked at: seven seeds give 7.2 cm
before and 9.3 after on the loop, 16.8 and 20.6 on the long walk. It is not the fix: the
*old* reader with 14 instead of 15 ms assumed gives 8.9 cm on the loop (four seeds), with
16 ms 8.2; the fixed one with 4 ms assumed 8.5, with 1 ms 9.6. The pass on this recording
moves by 2 cm when its input moves by a millisecond, and 15 ms was a lucky value. This was
to be expected: with the delay estimated, the old reader put every picture at nearly the
right moment on the IMU clock already (stamp of the row before plus 17 ms); what was wrong
by a frame was everything read *by row*: the time compared with ARKit, the intrinsics and
the depth picture of the frame. The dark recording is better with the fit on all three seeds
(20 to 30 cm against 38 to 98); the frames the fit takes are now other ones (every third,
counted from one later) and one recording that scattered between 36 and 118 this evening
does not carry a claim.

*What this changes in earlier text.* "ARKit's poses are 16 ms ahead" stays withdrawn; the
rows' times are on the IMU clock to a few milliseconds. The camera delays of 13 to 22 ms in
earlier sections are this frame plus -3 to +4 ms. All distances from ARKit in earlier
sections were compared one frame off (about 8 mm at walking pace, less after the rigid
fit); the tables are not recomputed. The per-recording delays in the helper scripts
(`passall.sh`: 0.01411 and so on) belong to the old reader; `passall_wf.sh NEWDELAY=1`
takes the delay from the run's own log.

*Not done, not checked.* Nothing ran on a phone: the recorder's fix is two lines, compiled
(the app builds for the simulator), not recorded with; the first new recording should show
as many pictures as rows and a first packet at 0. The LiDAR distance in the whole fit and
the rolling shutter measurement were not run again with the corrected rows. A recording made
at 30 per second with the old recorder behaves like the pieces (lost for ffmpeg, kept by
AVFoundation); covered by the tests above, no such recording at hand. The mark on the path
that follows the video in the app is one frame off on old recordings, left as it is. Other
scripts under `eval/` and `experiments/` that read `rgb.mp4` with OpenCV by order were not
touched. Upstream Stray Scanner is not told yet; the text would be shown to the user first.

**For the report.** Two methods that agreed (the camera delay from gyro against image
rotation, and ARKit's poses against held-back points) were not independent: both read
pictures through the same lost frame. A calibration that estimates a time offset will absorb
an error of the data path and report it as a property of the phone. How it was found: a
number about to be claimed (16 ms) was recognised as one frame at 60 per second, and then
rows, packets and decoded pictures were counted. How it was confirmed: by a comparison that
reads no picture at all (ARKit's rows against the gyroscope), which the fix then matched to
1 to 3 ms per recording. And the fix itself needed the same counting once more: at 30
frames per second two decoders disagree about the same file.

## Every n-th observation of a long track (2 Dec 2026, late night)

**Question (user).** The candidate left by "Per-frame weights": a point's misfit stays with it
along its track, so let a long track go into the whole fit with every n-th observation only.
Same null as before.

**Diagnosis first: how long does a misfit stay?** (`eval/batch/misfit_lag.py` on the dumps of
the fit as it is after the frame fix, seed 20.) Correlation of a point's misfit with its own k
fitted frames (k tenths of a second) earlier:

| | k = 1 | 2 | 3 | 5 | 10 | observations in tracks of 10 or more |
|---|---|---|---|---|---|---|
| SE | 0.71 | 0.39 | 0.14 | -0.15 | -0.24 | 60 % |
| 9559 | 0.76 | 0.47 | 0.26 | 0.04 | -0.11 | 67 % |
| dim | 0.79 | 0.54 | 0.32 | 0.03 | -0.15 | 78 % |
| 149 s | 0.87 | 0.73 | 0.60 | 0.38 | 0.02 | 87 % |
| loop | 0.91 | 0.82 | 0.73 | 0.56 | 0.24 | 92 % |

It decays: gone after 3 to 5 fitted frames in the short recordings, after 10 in the two long
ones (the negative values further out are what is left when each point's own mean is taken up
by its place in the map). So n was fixed from this table, before any path number: **n = 3 and
n = 5**, a track counting as long from 10 fitted frames (the reference length of rule 3).
Nothing else was varied.

**Built** (`WholeFitConfig.trackEvery`, 0 = off, the default; `trackEveryFrom` 10;
`final_check trackEvery=`). A long track keeps its observations 0, n, 2n, ... and its last;
which tracks get a point is still decided on all observations. The null
(`trackEveryShuffle`): as many observations are left out, drawn at random from all tracks,
every track keeping at least two. It asks whether it matters that the ones left out are the
repeats of long tracks. Off, the new build gives the numbers after the fix to the digit.

**Criterion, fixed before the first thinned run:** as for the weights. (1) dim and dark below
the base on each of seeds 20 / 21 / 22; (2) no good-light recording worse by more than 0.3 cm;
(3) on dim and dark better than the null on all three seeds. Secondary, not a pass: if all is
level and the fit's time at least halves on the two long recordings, keep it to make the fit
cheaper.

**Result** (cm from ARKit, seeds 20 / 21 / 22; one number where the three agree):

| | dim | dark | loop | 149 s | 9559 | SE | observations kept (loop) |
|---|---|---|---|---|---|---|---|
| all observations | 14.4 / 12.9 / 13.2 | 20.0 / 24.0 / 30.5 | 9.4 | 11.2 | 7.0 | 5.0 | 236 000 |
| every 3rd | 15.9 / 18.5 / 16.7 | 39.4 / 28.0 / 21.9 | 8.9 | 10.5 | 7.0 | 5.2 to 5.3 | 98 000 |
| as many, at random | 6.5 / 14.0 / 14.8 | 27.8 / 28.9 / 41.1 | 8.9 / 9.2 / 9.0 | 10.5 / 10.7 / 11.5 | 7.1 | 5.1 | |
| the same, another deal | 14.0 / 18.8 / 14.7 | 48.3 / 21.1 / 44.2 | | | | | |
| every 5th | 17.1 / 17.2 / 17.1 | 24.8 / 40.7 / 30.6 | 8.5 | 10.2 | 7.0 | 5.3 | 70 000 |
| as many, at random | 10.8 / 7.6 / 10.6 | 19.4 / 18.8 / 15.1 | 8.8 / 9.2 / 8.9 | 10.6 / 10.9 / 10.7 | 7.1 to 7.2 | 5.1 to 5.3 | |
| second and third deal | 8.7 / 15.2 / 16.7 and 11.9 / 6.3 / 14.0 | 16.9 / 20.3 / 16.4 and 29.2 / 19.3 / 15.4 | | | | | |

**Reading.** Fails (1) and (3).

- *Dim:* worse on every seed with both n, and it ends at the 17 cm where five settings of the
  weights ended too. The random draws give 6 to 19 cm. Nine random draws at the count of n = 5
  average 11.3 cm against the base's 13.5; the base's three values lie inside their range, so
  this is not a finding, only a reason not to read anything into single numbers there.
- *Dark:* 15 to 48 cm under everything, no order.
- *Good light:* the two long recordings gain 0.5 to 1.0 cm (loop 9.4 to 8.5, long walk 11.2 to
  10.2 at n = 5), on every seed. Random thinning gets about half of that (8.8 to 9.2, 10.6 to
  10.9), so part is "fewer observations against the same IMU" and part is which ones. The SE
  loses 0.3 cm, at the limit of (2). The same size and sign as rule 3 of the weights, which
  is the same idea by other means.
- *Time:* not shorter. The loop's fit alone on the machine: 66 s with all observations, 60 s
  (n = 3), 67 s (n = 5). The time goes into the frames' matrix (61 MB, unchanged, since thinned
  tracks still connect the same frames), not into the observations.

**Negative result, plainly.** Thinning long tracks does not help dim or dark light and does not
make the fit cheaper. It moves the two long good-light recordings by under 1 cm towards ARKit,
half of which random thinning does as well. That the misfits are correlated is measured; that
the correlation is what costs accuracy is not shown by this, the third attempt on it (weights
per frame, weights per track, thinning).

**Limits.** Six recordings, distances from ARKit, n chosen from the same six (from the lag
table, not from distances). Regular against random spacing within the same track was not
separated. The slowly changing offset per track, the other candidate, is not built.

**Decision.** `trackEvery` stays in the code, off, with its null. Not recommended.

### For the report

How long a tracked point's error stays with it was measured (correlation gone after 0.3 to
1 s) and the fit was given only every third or fifth observation of long tracks. Dim light got
worse, good light gained under 1 cm on two of four recordings, and random thinning of the same
amount gained half of that. One sentence at most: three different ways of discounting
correlated observations all left the result where it was.

## Fitting points against misfit: delay, readout time, distortion (2 Dec 2026, late night)

**Question (user).** The readout time was measured on 1 Dec by counting the points that fit
(consensus), after reading it off the misfits had failed. Make the same comparison for the
camera delay and the lens distortion.

**What the comparison of 1 Dec was, and what it could not show.** The misfit reading that
failed then was one least-squares step with path and map held fixed, on observations the
odometry had already selected. Since then there is a fit that takes every tracked observation
(Huber, no cut at 2 px) and solves for the path again: the whole fit. So the misfit reading
can be made properly: run the whole fit at each candidate and take the candidate where what
it leaves is smallest. Both readings then come from the same runs.

The check of 1 Dec, putting a known readout time in, is not repeated as a proof. Correcting by
c what was put in as x is by construction the same as correcting by c - x, so every reading
that scans candidates moves by x. It showed that a peak can be located, not that it sits at
the truth. A test of that needs a parameter whose value is known another way, and since the
frame fix the camera delay is one: the estimate from tracks against the gyro, and ARKit's rows
against the gyro, which reads no picture, agree to 3 ms on five recordings. **The delay is
therefore the test of the two readings; readout time and distortion are what they are then
used for.**

**Rules, fixed before the scans** (the file is kept as written,
`eval/batch/consensus_vs_misfit_rules.txt`). Counting: fitting points summed over frames,
parabola through the candidates within 12 % of the highest (as on 1 Dec). Misfit: half the
picture error per observation times the mean number of observations, plus the IMU's part of
the fit's error; parabola through the lowest candidate and two neighbours each side. Delay:
-30 to +30 ms in steps of 5 around what the pass found (`delayOffset`, added after the
estimate so that the tracking is identical); readout -30 to +40 ms; k1 -0.12 to +0.12 in
steps of 0.02. A reading passes on the delay if it is within 3 ms of 0 on four of the five
recordings with a trusted delay. Three seeds; on the two long recordings the whole fit ran on
seed 20 only (it does not depend on the seed in good light). 738 runs
(`eval/batch/scan_all.sh`, `consensus_vs_misfit.py`, table in
`consensus_vs_misfit_2026-12-02.txt`).

**The delay, where the answer is known (0, good to 3 ms):**

| | fitting points: peak per seed | whole fit's misfit: lowest | fit's error at -10 / +10 ms |
|---|---|---|---|
| SE | none (the count is highest at +20) | -0.1 | +36 % / +37 % |
| 9559 | +10.1 / +10.4 / +10.0 | +0.2 | +51 % / +48 % |
| loop | -2.8 / +1.0 / -1.3 | -0.1 | +10 % / +10 % |
| 149 s | +1.4 / +2.2 / +0.6 | 0.0 | +21 % / +21 % |
| dim | +2.5 / +3.6 / -1.1 | +1.4 / +0.3 / +4.9 | +20 % / +12 % |
| dark (delay not trusted) | +23.4 / +21.2 / +18.2 | +5.8 / +4.9 / none | |

The misfit reading passes: five of five within 3 ms, four within 0.2 ms. The counting fails:
three of five. Its failure is not noise. On `9559250e9a` the three seeds agree to 0.4 ms and
are 10 ms off; a spread between seeds says nothing about where the peak sits. The count
varies by 2 to 19 % over the whole range where the fit's error doubles or triples.

(The distance from ARKit as a third reading is lowest anywhere between -20 and +30 ms: no
judge for this.)

**The readout time, read both ways:**

| | fitting points (1 Dec, before the frame fix) | fitting points (now) | whole fit's misfit |
|---|---|---|---|
| SE | +2.5 | +1.7 / +1.9 / +2.0 | +5.4 |
| 9559 | +5.2 | -5.9 / -3.5 / -4.0 | +2.0 |
| loop | +3.5 (spread 5.6) | +4.1 / +3.0 / +6.4 | +2.9 |
| 149 s | | +2.8 / +2.8 / +2.4 | +2.9 |
| dim | -0.4 | +2.4 / +3.4 / -0.5 | -7.7 / +12.2 / -6.2: no use |
| dark | no peak | +2.2 / +5.2 / -1.0 | +9.7 / none / none |

On `9559250e9a` the count's peak moved from +5.2 to -4.4 ms between yesterday and today, the
recording where it is 10 ms off on the delay as well. The misfit gives +2.0, +2.9 and +2.9 ms
on the three good-light recordings of the 17 Pro, within 1 ms of each other, and +5.4 ms on
the SE's one. The fit's error at 0 is 0 to 1.7 % above its lowest, so the conclusion of 1 Dec
holds whichever number is right: too short to matter here.

**Distortion (k1), read both ways:**

| | fitting points | whole fit's misfit | cm from ARKit at 0 / at 0.02 (whole fit) |
|---|---|---|---|
| SE | +0.007 / +0.002 / +0.003 | +0.008 | 5.0 / 5.2 |
| 9559 | +0.036 / +0.032 / +0.031 | +0.016 | 7.0 / 6.6 |
| loop | +0.038 / +0.022 / +0.018 | +0.007 | 9.4 / 8.2 |
| 149 s | +0.016 / +0.017 / +0.015 | +0.017 | 11.2 / 10.8 |
| dim | +0.010 / -0.015 / +0.004 | +0.003 / +0.012 / +0.008 | 14.4 12.9 13.2 / 13.5 13.6 14.8 |
| dark | +0.015 / +0.016 / +0.012 | +0.031 / +0.034 / +0.006 | |

Both readings say small and positive; they agree within the 0.02 set beforehand, which was
generous. The misfit puts the 17 Pro at 0.007 to 0.017 and the SE at 0.008: at 0.5 focal
lengths from the centre that is a quarter of a pixel, the size `radial.py` saw with ARKit's
poses on 1 Dec. The fit's error at 0 is at most 1.2 % above its lowest. The last column is
from the scan, not a declared test: at k1 = 0.02 the three good-light recordings of the 17 Pro
are nearer to ARKit (by 0.4, 1.2 and 0.4 cm), the SE is further. On 1 Dec, with the pass alone,
0.02 moved them both ways.

**Reading.**

1. Of the two readings only the misfit of the whole fit found the one value that is known.
   Counting fitting points is the weaker instrument: flat, and biased by up to 10 ms where its
   seeds agree.
2. The readout time of 1 Dec ("about 3 ms on the 17 Pro, about 2 ms on the SE, good to
   3 ms") was measured with the counting and checked in a way that could not show a bias.
   The better reading gives 2 to 3 ms on the 17 Pro, so that number stands, with a better
   reason. For the SE it gives 5 ms, from one recording. "Too short to matter" stands.
3. k1 is about 0.01 on both phones, by a reading independent of ARKit. The sign and size
   match what was seen with ARKit's poses, which on 1 Dec was put down to ARKit or the
   triangulation; it is more likely a real, small distortion.

**Limits.** The misfit reading and the known delay are not fully independent: both set
pictures against the gyro (the check without pictures is). One recording of the SE. The misfit
reading fails in dim and dark light (it follows the fit, which is unsteady there). The number
of observations changes a little between candidates (by 1 to 20 %), which the rule levels
only by using the error per observation. Nothing was put in at a known value this time.

**Decision.** Nothing changes in the app's behaviour: delay as estimated, no readout
correction, no distortion. `delayOffset` and the misfit summary in the fit's log stay as
instruments. When the readout correction is on, the whole fit now gets the corrected rays as
the odometry does (before, only the odometry did; off by default, so no number moves).

**Not done.** A declared test of k1 = 0.01 on the 17 Pro with the whole fit (criterion and
null first), which the last column invites and does not replace. The consensus scan in the
app (`estimateReadout`) still counts points; it is off by default and was left as it is.
ADVIO. The report's sentences on the readout time (the user's to change).

### For the report

The sentence "the count peaks at the true value" and the check by putting a known readout in
do not hold as written: that check cannot show a bias, and on the camera delay, whose value is
known, the count missed by 10 ms on one recording and had no peak on another, while the
misfit of the whole-recording fit found it to 0.2 ms on four recordings and 2 ms on the
fifth. The same misfit gives a readout time of 2 to 3 ms on the iPhone 17 Pro (three
recordings within 1 ms) and 5 ms on the SE (one recording), and a radial distortion k1 of
about 0.01 on both. Method note worth a line: an estimator was tested on a parameter with a
known value before being trusted on two without.

## Readout time and distortion from the fit itself; the distortion tested; settings (3 Dec 2026)

**Question (user).** Do what "Fitting points against misfit" left open: a declared test of the
small distortion, and the app's readout measurement on the better reading. And a setting in
the app for everything built since 2 Dec, to switch it off or compare it.

**The two numbers as unknowns of the fit.** Scanning candidates with the whole fit costs a fit
per candidate, too much for the phone. First try, cheap: after every round, with path and
points held, the readout time and k1 that the misfits ask for, added and the observations
corrected. Too slow: on `9559250e9a` 1.5 ms and 0.004 after twelve rounds, steps still
shrinking, where the scan says 2.0 ms and 0.016. Path and points take most of it up in every
round, the effect of 1 Dec in a milder form. Removed.

Kept (`WholeFitConfig.estimateCamera`, off; `final_check estimateCamera=1`): readout time and
k1 are two more unknowns of the same system, next to the two biases. Per observation, what a
millisecond of readout moves it by is its share of the picture's height times the image motion
from turning (gyro around the frame's time); what k1 moves it by is -r^2 (x, y). Both enter
linearly, are eliminated against the points like the frames, and cost no measurable time. Off,
the fit is what it was, to the digit on all six recordings.

| | readout, in the fit | readout, scan of 2 Dec | k1, in the fit | k1, scan |
|---|---|---|---|---|
| 9559 | 2.0 ms | 2.0 | 0.015 | 0.016 |
| loop | 2.2 | 2.9 | 0.005 | 0.007 |
| 149 s | 2.4 | 2.9 | 0.013 | 0.017 |
| SE | 3.8 (seeds 3.8 to 4.0) | 5.4 | 0.006 | 0.008 |
| dim | 1.1 to 1.3 | no use | 0.022 | 0.003 to 0.012 |
| dark | 3.8 to 5.1 | none | 0.008 | untrusted |

The scan took each alone, the fit both together; they agree to 0.7 ms and 0.004 on the 17 Pro
in good light and to 1.6 ms on the SE. **iPhone 17 Pro: 2.0 to 2.4 ms and about 0.01; iPhone
SE: about 4 ms and 0.006, one recording.**

**Test of the distortion.** Criterion written before the first run (`eval/batch/k1_criterion.txt`,
kept as written, with what had been seen by then). A: k1 fixed at 0.012 on the 17 Pro (the
mean of the scan's misfit reading), 0.008 on the SE; null: the same size with the wrong sign.
B: `estimateCamera`. Pass: (1) no good-light recording worse by more than 0.3 cm; (2) at least
three of four good-light recordings of the 17 Pro better by more than 0.3 cm on every seed;
(3) A better than the wrong sign there. Dim and dark reported, not judged. The fourth
recording was to be the held-out `1b44435d50`; it turned out to be 7 s with 32 cm of motion
(0.1 cm from ARKit under everything) and tests nothing. (2) is therefore read as all three
of the remaining ones.

| cm from ARKit, whole fit, seeds 20 / 21 / 22 | 9559 | loop | 149 s | SE | dim | dark |
|---|---|---|---|---|---|---|
| without | 7.0 | 9.4 / 9.4 / 9.3 | 11.2 | 5.0 | 14.4 / 12.9 / 13.2 | 20.0 / 24.0 / 30.5 |
| A: k1 +0.012 (SE +0.008) | 6.7 | 8.6 / 8.6 / 8.7 | 10.8 | 5.1 | 13.5 / 13.7 / 13.0 | 18.0 / 21.2 / 18.0 |
| null: k1 -0.012 (SE -0.008) | 7.4 | 10.5 / 10.4 / 10.4 | 12.3 | 5.0 (4.9 at -0.012) | 12.9 / 14.2 / 12.8 | 17.4 / 24.2 / 21.6 |
| B: both found by the fit | 6.6 | 9.1 | 10.4 | 5.5 | 13.8 / 12.6 / 13.3 | 19.7 / 21.0 / 15.9 |

**Reading.**

- *A passes (1) and (3) and misses (2) by the rounding:* better by 0.3, 0.7 to 0.8 and 0.4 cm,
  where "more than 0.3" was asked of all three. The sign is not in doubt: the wrong sign is
  worse than nothing on all three (by 0.4, 1.1 and 1.1 cm) and worse than the right sign by
  0.7 to 1.9 cm. So the 17 Pro has a real distortion of about 0.01, and correcting it is worth
  0.3 to 0.8 cm of 7 to 11.
- *The SE is level under both signs* (5.0 to 5.1): its 0.008 does nothing measurable on its
  one recording.
- *B fails (1):* the SE is 0.5 cm worse with both found by the fit, though its fixed k1 alone
  is level; the difference is the readout time of 4 ms. On the 17 Pro B gains 0.4, 0.3 and
  0.8 cm, the long walk more than with k1 alone. Not separated: readout alone in the fit.
- *Dim and dark:* inside the spread under everything.

**Limits.** k1 was read from the same recordings it is tested on (by misfit, not by distance
from ARKit); there is no held-out walk of the 17 Pro. Three recordings, one phone. Distances
from ARKit, whose own camera model we do not know: if ARKit's poses carry the same lens, a
correction could move us towards ARKit without moving us towards the truth.

**Decision.** Defaults unchanged: no distortion, no readout correction, `estimateCamera` off.
The app's readout scan (`estimateReadout`, counting points) is left in place and marked rough
in its file; the better measurement is now the fit's. A value of 0.012 for the 17 Pro is the
first candidate for the standard once a recording exists that the value was not read from;
the preview and ORB-SLAM3 would need it too.

**Settings in the app** (Settings > Advanced, each changes only the variant shown beside the
standard result):

| Setting | Group | What it switches |
|---|---|---|
| Whole fit: weight by what a picture looks like (0 to 3) | Bundle adjustment | `frameWeight`, the three rules of 2 Dec |
| Whole fit: every n-th sighting of a long track (0 to 6) | Bundle adjustment | `trackEvery` |
| Whole fit: find readout time and lens distortion | Bundle adjustment | `estimateCamera`; the two numbers appear with the result and in its summary file |
| Lens distortion, first term | Lens | now in steps of 0.002, text and warnings from these measurements |
| Leave out the row of the unreadable first picture | Pictures | on: the fix of 2 Dec; off: the old pairing, to compare (`dropRowOfLostFrame`) |
| Camera delay assumed (0 to 20 ms) | Pictures | `assumedDelay`; 15 was the value until 2 Dec |

Presets: "Whole fit, lens of the 17 Pro", "Whole fit finds the camera", "As before 2 Dec" (old
pairing with 15 ms assumed; on the SE recording it gives the old delay of 19.1 ms again).
Every setting carries what was measured, the failed ones as warnings. Not given a setting: the
shuffled nulls, the misfit dump and the delay offset (instruments of the checks, as the file's
head says of such values). The app builds for the simulator; nothing was tried on a phone.

**Not done.** A held-out recording of the 17 Pro for k1. Readout alone as an unknown. The
recorder's own setting for the first frame (new recordings have no lost frame, so the switch
does nothing on them). The report.

### For the report

The whole-recording fit can carry the sensor's readout time and one radial distortion term as
two extra unknowns at no cost; on the iPhone 17 Pro it finds 2.0 to 2.4 ms and k1 of about
0.01, matching a scan of candidates to 0.7 ms and 0.004. A fixed k1 of 0.012 moved its three
good-light recordings 0.3 to 0.8 cm nearer to ARKit while the same value with the wrong sign
moved them 0.4 to 1.1 cm away: a null by sign, which a small real effect survives and a tuning
artefact would not. It stays off, because the value was read from the recordings it was
tested on.

## The app restructured: a recording's page, Experiments, the values of the pipeline (3 Dec 2026)

**Question (user).** Structure the app better, above all the advanced settings and the page
after a recording; make it clearer and easier. Planned first, decided with the user: one
Experiments screen instead of three places, short rows with details on a tap, the page
ordered for someone new to it, everything in one go.

**What was wrong** (read off the code before changing it). A result with changed settings
lived in three places that behaved differently: a "Variant" tab, a "Compare runs" sheet and
the Advanced list. Closing Advanced computed from one of them and not from the other, a
Compare preset overwrote all Advanced values without a word, and tapping a tab started a
heavy computation. The Advanced list had 59 rows with a paragraph under each and showed no
dependencies (five values do nothing without the whole fit). Two switches had twins in the
main settings that stored separately. On the page the same four numbers stood four times,
and what a reader needs (ARKit-assisted or not, the camera delay, what was changed) sat in
a collapsed list of up to 15 sentences.

**What it is now.** Nothing that is computed changed, with one exception named below.

- *A recording's page* (`Views/SessionDetail.swift`): tabs for the results as they stand (own
  odometry, ORB-SLAM3, ARKit); the verdict with the one reason that weighs most, the others
  behind "n more reasons"; the map, with a legend that also says what start, end and the
  video mark are; four tiles (path, duration, start to end, distance from ARKit, the last two
  with a word on how to read them); one line of status with one button; "Try other
  settings"; then Details in four groups (path, camera and computation, against ARKit,
  settings used), each a card of names and values instead of sentences
  (`MapSummary.sections`). Looking at a tab no longer computes. A recording whose full result
  was never computed shows the preview stored while recording.
- *Experiments* (`Views/ExperimentsView.swift`, from the Compare sheet): the next run on top
  (a set to start from, the values, what is changed and its warnings, one Run button), under
  it all runs in one top view and one table. A tap on a run opens it by itself with its
  verdict and details. Closing the values never computes; a set that replaces changed values
  says so.
- *Values of the pipeline* (`Guidance/Tuning.swift`, `Views/InformationView.swift`): what is
  changed is listed first, each with its own way back; the 18 sets are one menu; six groups
  by stage of the pipeline, closed until tapped, the whole fit a group of its own. A row is
  one line with a word for what the measurements found (helps, standard is best, no clear
  effect, depends, failed its test, to compare, little tested); the full text with the
  numbers opens on the "i". A value that needs another is indented under it and disabled
  while that is off. A search field finds a value by name.
- *Settings*: the same switches, in the order recording, results, experiments, with shorter
  texts.
- *Shared pieces* (`Views/Components.swift`): the card, tile, row of name and value, warning,
  verdict and details, so the pages cannot drift apart again.

**The one change in what is computed.** A run with changed settings now starts from what the
standard result runs with: loop closing and the joined rates follow their switches in the
settings unless changed for the run, and the delay assumed shows the one kept for the phone.
Before, a run always had loop closing off whatever the settings said. A run from before reads
as before; a new one with loop closing on in the settings differs from an old one.

**Checked.** The app builds for the simulator. Looked at in the simulator on a copy of
`74f9907916` (pictures in `docs/img/app_2026-12-03/`): the page in light and dark, its
details, Experiments, the values with a group open and with two values changed, the
settings. Two things corrected from the pictures: the legend was cut off beside the marks
(now two rows) and the tiles had different heights.

**Not checked.** Nothing on a phone. Nothing was tapped: starting a run from Experiments, the
menu of sets, the "i" sheet, a run's own page and the search are built and compiled but not
operated, since the simulator was driven by launch options only. The page laid over the
camera right after a recording (turned by hand to follow the phone). Landscape. Recordings
with kept runs from before.

## ORB-SLAM3 ported to Swift (3 Dec 2026)

**State since 5-6 Dec.** The app keeps the plain 1:1 port of upstream ORB-SLAM3 as the
comparison method. Options and speed-ups of our own that interim versions of the port had
(ORB-SLAM2's values, fast modes, keeping young maps, the
9559250e9a options, the ORB-SLAM3 rows in the settings) were removed again; the guards that
act only where upstream crashes, hangs or is undefined stay ("The plain port in the app").
Threads mode (E9) stays in the port, off, for comparisons with the threaded C++; the app
never turns it on. The text below is the history. The staging folder `PhoneVIO/OrbSlamSwiftStaging/`
and its patches, and the port's notes `EXTENSIONS.md`, `PORT_STATUS.md` and `PLAIN_PORT.md`,
were removed with the plain port; what still holds is in the app's
`PhoneVIO/OrbSlamSwift/README.md` (scope, deviations, guards, checks, results) and
`PORTING.md` (translation rules; part "Extensions" for E1 to E21). Paths to the removed files
below are historical.

**Question (user).** Our own odometry lacks most of what ORB-SLAM3 does (list in
`docs/ORBSLAM3_GAPS.md`). Take it over by porting ORB-SLAM3's C++ directly to Swift,
everything in Swift, no C++ wrapper, as a research project. Publishing: on GitHub under the
GPLv3 at most; anything in the App Store only after a lawyer has looked at it (the linked
C++ ORB-SLAM3 already has the same licence question today).

**Decided with the user.**

- *Everything is ported unless it has no use at all.* Left out (now in
  `app/PhoneVIO/PhoneVIO/OrbSlamSwift/README.md`, "Left out for good"): the OpenGL drawing of Viewer,
  FrameDrawer and MapDrawer (what they show is kept and comes into the app, E13), the
  step-by-step wait, the settings readers before format 1.0, `ComputeKeyPointsOld`, the Boost
  machinery (saving maps is kept, in a format of our own), the RealSense drivers, the ROS 1
  nodes (replaced by a ROS 2 bridge, E18), `Examples_old` apart from the AR demo.
- *Translated automatically, checked against the C++.* Multi-agent workflows translate file
  by file in dependency order; every unit is compared with the original C++ on real data
  ("oracle" programs linking the C++ library) and is called bit-exact, within tolerance
  (with the reason and the largest difference) or failed. Sequential first: no threads, each
  frame runs Tracking, then Local Mapping, then Loop Closing; threads come later as a mode
  (E9). g2o is replaced by a small solver of our own with the same residuals and
  Jacobians, on Accelerate. Containers whose order matters are ordered (Swift's Set and
  Dictionary are not).
- *ORB-SLAM2 is not ported.* Compared without cloning it (its code read online, the
  ORB-SLAM3 paper): ORB-SLAM3 contains all of it and changes only values and the loop
  detector, whose old form (agreement of three consecutive keyframes, adaptive minimum score)
  only delays detection; the paper replaced it for recall. ORB-SLAM2's values become switches
  instead (E16): homography choice `RH > 0.40` (ORB-SLAM3 0.50), 100 tracked points to accept
  an initialisation (50), 2x features in the initialisation extractor (5x), a loop check at
  most every 10 keyframes, the `minScore` filter.
- *A ROS 2 bridge* (E18), since ORB-SLAM3's ROS nodes are ROS 1 (end of life): the phone
  streams to a laptop on the same Wi-Fi, and a recording can be exported as a ROS 2 bag.
- *All the viewer's functions in the app* (E13b): camera picture with points coloured by
  map point / VO only, status line, keyframes as frusta per map, the graph layers
  (covisibility, spanning tree, loops, inertial chain, last local BA), follow camera, views,
  localisation mode, reset, step through a replay.
- *No C, C++ or Objective-C left in the app in the end* apart from the Metal shaders (E19 to
  E21): OpenCV's four image functions in Swift, the app switched from the C++ ORB-SLAM3 to
  the port once it holds (the 50 MB framework goes; the vocabulary file stays), the depth
  PNG through ImageIO instead of lodepng, the empty CocoaPods setup removed. The reference
  for ORB-SLAM3 in the app is then the port with every switch of its group off (since 5-6 Dec
  the plain port, "The plain port in the app"): a faithful
  translation checked to the bit against the C++; the original C++ stays outside the app
  (a C++ build on the Mac) as the yardstick of the checks.
- *Speed-ups:* a change proven to leave every result byte-identical goes in directly;
  anything that can change a result is a switch, off by default, one per method (groups
  "Own method" and "ORB-SLAM3" in the settings), so that each method's best can be found.
  Since 5-6 Dec this holds for Our VIO only; the ORB-SLAM3 group is gone and the app runs the
  plain port ("The plain port in the app").

**Where.** In the app repository: `PhoneVIO/OrbSlamSwift/` (the port; `PORTING.md` the
rules and the map from C++ files to Swift files, and in its part "Extensions" the design of E1
to E21; `README.md` the scope, deviations, guards and results),
`PhoneVIO/OrbSlamSwiftStaging/` (verified building blocks waiting to be wired in),
`PhoneVIO/ROSBridge/`, `scripts/*_check/` (one comparison tool per unit). Beside the
C++ build (outside the repositories): `api/orbcv.cpp` (OpenCV's functions and ORB-SLAM3's extractor behind the C
interface, for the comparisons) and `tools/reference/` (ORB-SLAM3's example programs built
headless for the Mac, and the scorer). None of it is in the Xcode project yet.

### Step 1: the ORB extractor

`OrbSlamSwift/ORBExtractor.swift`, translated by hand-checked agents and compared with
ORB-SLAM3's `ORBextractor` on 16 frames of four recordings at 1500 and 7500 features and with
the lapping area: **158,192 keypoints, every one identical** (position, angle, octave,
response, size, 32-byte descriptor, order). What it took to be identical:

- libc++'s `std::sort` is not stable, and the order of equal keys decides which keypoints
  survive: its introsort (with the heap-sort fallback) is ported as it is.
- The descriptor's rotation uses fused multiply-adds where clang emits them
  (`fma(x, b, y*a)`), and `__sincosf_stret` instead of separate `cosf` and `sinf`.
- `cvRound` rounds half to even; C++'s float-to-int conversion truncates.
- The lapping area (0, 1000) that a monocular frame passes reverses the keypoint order.

Speed on the Mac: 6.2 ms per frame in Swift against 10.0 ms in C++ (1500 features). An
unoptimised Debug build takes 420 ms, so the port has to be compiled optimised in the app
even in Debug.

### Step 2: the core, first workflow (finished 4 Dec)

52 agents, about 11 million tokens, 14 h 15 min. Layers, each translated in parallel, compiled,
then checked unit by unit against the C++:

| Layer | Units | Result against the C++ |
|---|---|---|
| 0 | maths (Eigen types, dense matrices, ordered containers), Lie groups (Sophus, Sim3), solver, camera and IMU, DBoW2 | Lie groups, camera/IMU, DBoW2 bit-exact; maths and solver within tolerance (linear algebra in another order) |
| 1 | Frame, KeyFrame and its database, MapPoint/Map/Atlas, ORB matcher, geometry solvers (two-view reconstruction, MLPnP, Sim3), g2o error terms | all six bit-exact |
| 2 | optimiser: visual (BA, pose, local BA, Sim3), inertial, pose graph | visual and graph within tolerance; inertial partly verified |
| 3 | Tracking, LocalMapping, LoopClosing, System | Tracking, LocalMapping, LoopClosing within tolerance; System partly verified (below) |

Found on the way to layer 2: Eigen sums a product in a different order depending on the
matrix size and whether it is a temporary (vectorised reduction tree versus a fused chain);
the solver's quadratic form follows those rules now and matches to the bit for 2, 3, 6 and 7
dimensions. The pose graph could not be checked on real loops, since the C++ found none in 21
runs of our recordings: loop and merge cases were built on real maps instead (51 cases).

**End to end** (mono-inertial, the app's mode), the Swift port against the C++ on our eight
recordings; C++: 10 paced runs per recording (5 fast runs for 9559250e9a and 76f5cdbb01), since
the C++ differs from run to run. Accepted if the port lies within the C++'s spread. Coverage is
the share of frames with a pose; error against the reference trajectory, in cm.

| Recording | C++ coverage min / median | C++ error min / median / max | Swift coverage | Swift error |
|---|---|---|---|---|
| advio-15 | 0.698 / 0.763 | 4.3 / 7.0 / 13.7 | 0.756 | 4.2 |
| iphone-lego1 | 0.860 / 0.860 | 1.2 / 1.2 / 1.7 | 0.860 | 1.0 |
| iphone-lego2 | 0.945 / 0.945 | 0.6 / 0.6 / 0.8 | 0.945 | 0.6 |
| iphone-lego3 | 0.020 / 0.937 | 0.8 / 1.6 / 31.0 | 0.937 | 4.3 |
| iphone-pots1 | 0.883 / 0.980 | 1.2 / 1.6 / 2.2 | 0.885 | 1.0 |
| iphone-pots2 | 0.939 / 0.939 | 0.8 / 0.8 / 1.2 | 0.939 | 0.8 |
| 9559250e9a | 0 / 0 | none | 0 | none |
| 76f5cdbb01 | 0.026 / 0.171 | 2.6 / 8.0 / 17.3 | 0.157 | 3.7 |

All 8 accepted; no crash in 32 Swift runs; two full passes give byte-identical results in
16 of 16 runs (the port is deterministic: one run is the result, unlike the C++). Monocular
alone (for information): the port covers as much as the C++ and lands in its error range
after a Sim(3) alignment, e.g. lego2 0.6 cm, pots1 1.2 cm, advio-15 20.9 cm. Remarks:
- 9559250e9a says nothing: the C++ and the port both reset the map again and again (9 to 21
  times) and end without a map. Probably the recording or its settings (IMU noise,
  calibration), not the port; not checked.
- pots1 coverage 0.885 against a median of 0.980: the first map fails at 1.6 s with too few
  inliers before the IMU is initialised. The C++ does the same in 2 of 5 paced and all 5
  sequential runs: it depends on how busy the mapper thread is.
- The per-frame dumps of Tracking are identical to the C++ on 30 of 32 recording/mode pairs;
  the other two stall in relocalisation (an uncapped RANSAC over all candidate keyframes,
  faithful, the C++ does the same) and are identical up to that point.

**Review per area** (optimiser, data structures, mapping, tracking, loops and merging): one
real difference found and fixed. The port keeps the mapper's "bad IMU" flag until Tracking
has seen it (it stands in for the thread timing of the C++); a reset requested by Tracking or
System did not clear it, while in the C++ that reset always clears it. Checked against the C++
with the real `LocalMapping::Run` in a thread; fixed; no effect on the 16 runs.

**Where the port knowingly differs from the C++** (now in `OrbSlamSwift/README.md`,
"Deviations"):
- Threads are sequential: tracking, mapping, loop closing and the global BA run one after
  another; a fixed latency model (the mapper is 2 frames behind) stands in for the mapper's
  busy time. In mono the port makes keyframe counts at the upper end of the C++'s.
- `std::set` and `std::map` over pointers iterate by address in the C++, by id in the port.
  That makes the port deterministic and changes tie choices (edge order in BAs, which
  duplicate a fusion keeps).
- Undefined behaviour in the C++ gets a defined value (uninitialised members are 0, a
  homography initialisation without points counts as failed).
- Linear algebra with LAPACK and sums without FMA where Eigen does otherwise: the inertial
  BAs agree to rounding (up to 1e-4 in ill-conditioned initialisations, where the C++ itself
  moves as much under a 1-ulp change of one input).
- Speed: one thread, 1.5 to 2 times the C++'s time per frame (Swift 9.6 to 13.2 ms against 6.0 to
  7.4 ms; 19 to 27 ms on the iphone recordings); a whole mono-inertial run takes 1.2 to 2 times
  the recording's length, long mono runs up to 4 times.

**Checked by the main session.** Built the runner from the final sources: lego2, pots2 and
76f5cdbb01 in both modes give byte-identical files to the workflow's runs.

**Next (started 4 Dec, early morning), in two parts.** (1) Everything beyond the monocular core
inside `OrbSlamSwift` (items E1 to E17, E19, E22, E23 of the port's design): stereo, RGB-D, fisheye, atlas
files, localisation-only, threads as a mode, ORB-SLAM2's values and the fast modes as options
(all off = the faithful port), savers, dataset modes, the viewer's data; the staged blocks are
wired in, and OrbCV replaces the last C++ calls, so the port is pure Swift. Same pattern as the
core (translate, compile, check against the C++ per unit, end to end per sensor mode against
the C++ reference runs, review). Rule for every step: the 16 mono and mono-inertial runs must
stay identical to the byte. (2) The app phase (viewer in the app E13b, the app runs the port and
the C++ leaves it E20, the options in the settings) after the semi-live workflow, which edits
the same app files and runs at the same time.

### Second workflow: what did not touch the core (finished)

11 agents, about 2.0 million tokens, 1 h 45 min; every part was built by one agent and checked
by a second that tried to break it.

- *Reference runs of the C++ on public datasets.* ORB-SLAM3's own example programs, built for
  the Mac without the viewer, 5 runs per mode and sequence (70 runs), scored like ORB-SLAM3's
  evaluation (ATE after Sim3 alignment for pure monocular, SE3 for the rest). Results in
  the C++ work folder on the Mac, outside the repositories (`summary.json`, `README.md`). An independent re-run of one per
  mode landed within the spread in 7 of 10 cases and at most 1.1 mm better in the rest.

  | Mode | EuRoC MH_01 | EuRoC V1_01 | TUM-VI room1 | TUM RGB-D fr1_desk / fr3_office |
  |---|---|---|---|---|
  | mono | 1.7 cm | 3.3 cm | 32.7 cm (4 to 73, unstable) | |
  | mono-inertial | 7.1 cm, 75 % of frames | 3.5 cm | 3.9 cm | |
  | stereo | 4.3 cm | 3.5 cm | 0.9 cm | |
  | stereo-inertial | 4.0 cm | 3.9 cm | 1.0 cm | |
  | RGB-D | | | | 1.8 / 1.1 cm |

  Median ATE of 5 runs. Found: the original C++ aborts now and then in stereo on TUM-VI
  (`Sophus SO3::exp failed: omega nan`, 2 of 10 runs, only with other runs beside it);
  mono-inertial covers only 75 % of MH_01 because ORB-SLAM3 throws its first map away ("not
  enough motion"), the case the keep-young-maps option of the earlier build was made for; stereo paths come out
  0.6 to 0.9 % short on both stereo datasets, not a timing or scorer error, probably the
  calibration. The paper's numbers in that README are from memory and not yet checked
  against the paper.
- *E19, OpenCV's four functions in Swift* (`OrbSlamSwiftStaging/OrbCV.swift`): FAST with
  non-maximum suppression, resize INTER_LINEAR (both OpenCV's own path and the Carotene path
  it takes on the Mac), the 7x7 Gaussian blur, fastAtan2. Bit-exact on the Mac and in the
  simulator over the 16 frames on every pyramid level, random sizes from 1x1 up and about
  9,000 edge cases (971,365 FAST keypoints, 15.4 million fastAtan2 values). The check found
  one difference: fastAtan2 gave a NaN of the other sign for NaN input (ORB-SLAM3 never
  passes NaN); fixed. The C++ extractor itself crashes at some unusual pyramid settings
  (scale 1.5 with 6 levels, 2.0 with 4 or 5), so those could not be compared.
- *E5, the fisheye model KannalaBrandt8* (`OrbSlamSwiftStaging/KannalaBrandt8.swift`): bit-exact
  with the C++ on the TUM-VI calibration and random ones, including points behind the camera,
  the Newton iteration failing, subnormals, NaN and points at 90 deg; no fault found.
- *E18, ROS 2 bridge* (`PhoneVIO/ROSBridge/`): ROS 2 messages (CDR), an MCAP writer, an
  exporter (recording plus trajectory to a bag; Mac tool `scripts/ros_export`), a Foxglove
  WebSocket server and a rosbridge client for live use. Every message read back by ROS 2
  Humble's own types gives the same bytes; the MCAP files pass a check against the
  specification and the reference reader. The check fixed four faults in the live part
  (dead connections kept, a second subscription sent everything twice, a refused handshake
  counted as connected, a memory leak). Not tried: real ROS 2, the Foxglove app, an iPhone.
- *E21a, depth PNG through ImageIO* (in `Helpers/DepthEncoder.swift`): the same pixel values
  as lodepng in all decoders tried (ImageIO, PIL, OpenCV), 2.8 ms per frame against 3.7, files
  24 % larger. Two differences on purpose: the file is always 16-bit (lodepng chose 1-bit or a
  palette by itself when all values were multiples of 257) and values out of range are
  clamped instead of wrapping around.

### Third workflow: building blocks for stereo, RGB-D and more (finished)

Started once layer 2 was through; 10 agents, about 2.5 million tokens, 1 h 40 min. Each block
is a staged Swift file in `OrbSlamSwiftStaging/`, written against layers 0 to 2 and checked
against the C++ by a builder and then by a second agent that counted which branches the tests
reach and added cases for the ones they did not. Wiring them into Frame, Tracking and the
optimiser waits for the first workflow; each check's report lists what the core classes need.

| Block | File | Result |
|---|---|---|
| stereo, fisheye-stereo and RGB-D association of `Frame` (E1 to E5) | `FrameStereo.swift` | bit-identical on 827 cases (EuRoC, TUM-VI, TUM RGB-D frames and targeted ones); every reachable exit of `ComputeStereoMatches` reached |
| optimiser error terms for stereo and two cameras (E1, E2) | `G2oStereoTypes.swift` | bit-identical: 3000 random cases per edge, 12,000 two-camera poses; small bundle adjustments bit-identical, the largest (SE3 through the Schur complement) to 2e-8 in poses, about what a 1-ulp change of one input gives |
| settings of the second camera and RGB-D, rectification (E11) | `SettingsStereo.swift`, `CVStereoRectify.swift` | bit-identical: OpenCV's `stereoRectify`, `initUndistortRectifyMap` and `remap` in Swift, every pixel of 2 x 100 EuRoC stereo pairs |
| AR plane (E14) | `ARPlane.swift` | bit-identical (RANSAC with the same random numbers, the SVD refit, `Recompute`) |
| inverse-depth points (E15) | `G2oInvDepth.swift` | the translated part bit-identical; the edges are our own (ORB-SLAM3 has none) and are checked against numeric derivatives and against the XYZ form of the same bundle adjustment |

Found in ORB-SLAM3 itself on the way: the stereo `Frame` constructor calls
`ComputeStereoMatches` before it sets the baseline `mb`, so the search limit `maxD = mbf / mb`
is computed from whatever value that memory held; on a frame built anew 2 to 5 of 5 EuRoC
frames differed (up to 901 of 1204 depths). In Tracking the memory happens to hold the right
value from the previous frame. The port takes the intended value (`mbf / fx`) as an argument.
Also: TUM-VI's lapping area covers the whole image, so an index offset for partial lapping
areas was never exercised by real data (now by targeted cases); RGB-D frames are never
undistorted by ORB-SLAM3's settings reader; the C++ throws or reads undefined memory in a few
corner cases (empty right side, patch outside a pyramid level at scale factors above about
2.1); there the port does what was clearly intended and says so.

### Data

Downloaded to a datasets folder on the Mac, outside the repositories (8 GB unpacked; the archives are deleted): EuRoC
MH_01_easy and V1_01_easy (https://projects.asl.ethz.ch/datasets/euroc-mav/; taken out of
ETH's 12.7 GB and 6 GB packages with range requests, since single sequences are no longer
offered), TUM-VI room1 at 512 px (https://cvg.cit.tum.de/data/datasets/visual-inertial-dataset,
`dataset-room1_512_16`), TUM RGB-D fr1_desk and fr3_long_office_household. KITTI (22 GB) not
downloaded.

### Speed: blur and resize (3 Dec, late)

**Measured** (one 640x480 frame, Mac): FAST 0.27 ms in Swift against 0.33 in OpenCV, the blur
0.22 against 0.14, resize 0.21 against 0.06. In the extractor, blur and resize together cost
about 0.5 ms more per frame of about 6.

**Why.** The OpenCV of the C++ build is built with GCD as its parallel framework, so
`GaussianBlur` and `resize` split the image into bands of rows over several cores; FAST and
fastAtan2 run on one core there too, and there Swift is as fast or faster. Per core the
Swift versions are about level.

**What is being done** (both keep the output bit-exact):

1. *Resize per core.* The horizontal pass fetches every source pixel one by one through an
   index table that is built again on every call; the pyramid's sizes are fixed per camera,
   so the tables can be kept, and at scale 1.2 five output pixels always come from six input
   pixels, a pattern that vector shuffles can do instead of single loads.
2. *Blur per core.* The vertical pass leaves sums up to 255 x 256 = 65,280, which fit 16 bits;
   the horizontal pass gives sums up to about 16.7 million, which need 32. The code widened
   every 16-bit value to 32 bits first and then multiplied and added at four numbers per
   instruction (a vector register holds 128 bits: 16 x 8, 8 x 16 or 4 x 32 bits). ARM's
   widening multiplies (`umull`, `umlal`) take 16-bit inputs and give the 32-bit product or
   sum in one instruction, so the separate widening goes; one rounding narrowing shift
   (`rshrn #16`) does the final "+32768, >> 16, to 8 bits"; two 16-bit registers per loop give
   exactly one register of 16 output pixels. Same integer arithmetic, so the same pixels.
   Adding mirrored pairs first (the kernel is symmetric) does not fit 16 bits (a pair reaches
   130,560). Whether Swift's compiler emits these instructions is checked in the machine
   code, not assumed. (As done, it went further: see the result below; the half kernel makes
   the pairs fit, and the rounding comes free without `rshrn`.)

Rejected: Apple's vImage. Much faster, but it rounds differently from OpenCV, so the keypoints
would no longer be those of the C++ and every comparison with ORB-SLAM3 would be lost. Splitting rows over cores as OpenCV does is
left out: on the phone the cores are shared with tracking, mapping and loop closing.

**Result, blur and resize per core** (`OrbSlamSwift/OrbCV.swift`). Both about three times
faster on one core and still identical to OpenCV (check: Mac three times, iPhone simulator
three times, an address-sanitizer build, and once more by the main session); one 640x480
frame, 2000 calls, fastest of three runs:

| | before | after | OpenCV, several cores |
|---|---|---|---|
| blur 7x7 | 0.216 ms | 0.068 ms | 0.13 to 0.16 ms |
| resize to 533x400, Carotene path (Mac) | 0.207 ms | 0.069 ms | 0.063 ms |
| resize, OpenCV's own path (iOS) | 0.200 ms | 0.070 ms | not measured |

What did it, in the blur: (a) Swift does not inline its 16-lane integer conversions
(`SIMD16<UInt16>(truncatingIfNeeded: SIMD16<UInt8>)` is a function call per vector); widening
as two 8-lane halves alone took the blur from 0.216 to 0.077 ms. Checked by the main session
on a two-line example (Swift 6.4.2, `-O`): the 16-lane conversion compiles to a branch into
the standard library's specialised `truncatingIfNeeded`, whose body is the same two
instructions (`ushll`, `ushll2`: widen the lower and the upper 8 bytes) that the two-halves
version has inline. So the work per vector is the same; what costs is the call: a call and
return per converted vector (seven per 16 pixels in the vertical pass, more in the
horizontal), vector registers that the calling convention does not keep across a call
(ARM keeps only the lower 64 bits of v8 to v15) saved to memory and loaded again around each
call, and no chance for the compiler to merge the widening into the multiply that follows
(`umull` takes the narrow values directly) or to interleave the loads of the next pixels.
Why the compiler inlines the 8-lane conversion and not the 16-lane one is its inlining
heuristic for the generic standard-library code, not documented; the fix holds as long as
the 8-lane one stays inline, which the check's timings would show. (b) The kernel's weights are
all even, so the vertical pass uses half of it (9 17 24 28 24 17 9): its sums stay at or below
32,640, so the mirrored pairs can be added in 16 bits after all (with the full kernel they
cannot, 130,560), leaving four widening multiply-adds (`umull`, `umlal` and their upper-half
forms) per pixel. (c) Rounding for free: the vertical pass stores each sum plus 64 and the
horizontal weights are 36 68 96 112, so the 32-bit total is OpenCV's sum plus 2^15 and its
`(sum + 2^15) >> 16` is simply the upper half of each lane (`uzp2`), no add, no shift. (d) No
heap allocation in the row loop; the last vector step moves back to end at the edge instead
of a scalar tail. In the resize: (a) the column and row tables are built once per size and
kept (an immutable plan, a lock-protected cache of at most 32); (b) the vector shuffle
(`tbl`) planned for the gather does not work from Swift: a dynamic swizzle compiles to 16
single moves through the stack, and calling the instruction directly crashes the compiler;
instead 16 source rows are transposed in 16x16-byte blocks, so each output column's two
source pixels are two whole vector loads, and the result is transposed back; (c) each 11-bit
weight is split into 16 x high + low, so all is 8 x 8 to 16-bit multiply-adds and one
shift-add, the same integers as before. Checked in the machine code (`swiftc -emit-assembly`).
Thread-safe: buffers per call, plans never changed once published; a
test runs both functions 450 times at once against the single-threaded output under Thread
Sanitizer (`scripts/orbcv_check/thread_check.swift`), and reports races when the lock is
taken out. The Mac was very loaded (load average 300 to 460) and the system often put the
test on an efficiency core; the fastest-of numbers above agree over three runs. Left: about
0.01 ms in the resize's vertical pass.

Measured on the Mac only; the phone may differ, measured there once the port is in the app
(E20).

### The app faster, and switches per method (3 to 4 Dec, night)

**State since 5-6 Dec.** The ORB-SLAM3 settings named in this section (the key
`OrbSlam3ArkitReference`) were removed with the plain port ("The plain port in the app"). Our VIO's keys
(`OwnScaledDecode`, `OwnTrackerVImage`, `OwnTrackerGPU`) and `RecordDepthCompressed` are still
in the app.

**Question (user).** Make the app faster. A change that is proven to leave every result
byte-identical may go in; anything that can change a result becomes a switch, off by
default, one per method, so each method's best can be found. Built by a workflow (4 agents:
builder and checker for the pass, then for the tracker; about 0.9 million tokens, 2 h 55 min),
checked again by the main session.

**Settings.** Two groups, "Own method" and "ORB-SLAM3" (each title one constant in
`ResultSettings`, `Guidance/MapView.swift`, for the rename to PhoneVIO), every switch with a
short row and an "i" text with what was measured. "ARKit as reference" is now one switch per
method: the own method keeps the key `ArkitReference`, ORB-SLAM3 gets `OrbSlam3ArkitReference`,
which takes the old value the first time it is read, so a phone computes as before. New keys,
all off: `OwnScaledDecode`, `OwnTrackerVImage`, `OwnTrackerGPU`,
`RecordDepthCompressed`. No existing key changed.

**Exact, no switch: decode once, variants at the same time** (`Guidance/RecordingPass.swift`:
`trackRecording`, `finishRecordingPass`). The video is decoded once per size; runs whose
tracker settings are the same (`trackingKey`, checked field by field) share one tracking; the
variants for "ARKit as reference", the joined rates and the 15 readout candidates are
finished at the same time. ORB-SLAM3 decodes on its own (480 rows, after the own pass, with
its measured delay), so it cannot share. Proof: 20 runs on 8 recordings (ARKit on and off,
joined rates, readout measured and corrected, loop closing, two whole fits from Experiments,
one with 7,501 LiDAR observations), built from the old and the new sources: `map.ply`,
`trajectory*.txt`, `variant_*` identical bytes, `summary.json` identical except its timing
fields; done by the builder, again by the checker from clean folders, a second copy running
at the same time as a test for races, and by the main session on two recordings. Time of
the own pass with ARKit as reference (Mac, one at a time): 9559250e9a 18.2 to 6.9 s,
76f5cdbb01 13.9 to 5.4 s, 74f9907916 25.9 to 11.4 s, 5027634d8d 16.9 to 8.2 s (main session:
15.1 to 5.4 and 12.1 to 4.3 s). Cost: memory at the peak up to 1.9 times higher with ARKit as
reference (e.g. 96 to 193 MB), since the runs now overlap; at most as many at once as cores.

**Time markers** (preparation for measuring on the phone). `os_signpost` intervals,
subsystem `io.github.benejung.phonevio`, categories "pass" (decode, working image, tracker
frame, readout candidate, odometry, whole fit, loop closing, writing, ORB-SLAM3 pass, frame
and shutdown, export) and "live" (tracker and odometry per frame, an event per dropped
frame, per depth frame written). Per pass a `timing.json` (also `variant_timing.json`,
`orbslam3_timing.json`): total and per stage, frames, thermal state at start and end, low
power mode, device, system, cores, which tracker path ran; one line per stage on the
recording's page under "Camera and computation". How to profile on the iPhone:
`app/PhoneVIO/scripts/profiling/README.md`; `timing_table.py` makes one table of many.

**Switch: small pictures from the decoder** (`OwnScaledDecode`, own method). The decoder delivers the frame at the working size instead of the
full one reduced on the processor. Found on the way: the decoder's small pixels are not at
the centres of the blocks they stand for but 0.35 to 0.41 working pixels off ((f - 1) / (2f));
with the switch on, the principal point and the look-up into the LiDAR depth are corrected
for it. Own method, 8 recordings:
the working image 0.3 to 0.57 to 0.08 to 0.15 ms per frame, decoding 0.07 to 0.13, the pass 1
to 7 % shorter; distance to ARKit nearer on 3, farther on 4, the same on 1 (e.g. 5027634d8d
43.8 to 37.7 cm, 76f5cdbb01 4.3 to 6.0 cm): depends.

**Switch (recording): depth as compressed numbers** (`RecordDepthCompressed`). Format
`depth/NNNNNN.d16z` (`enum DepthFile` in `Odometry/WholeFit.swift`): a 20-byte header
("P2VD", version, packing LZ4, filter, bytes per value, width, height, packed size), then per
row each value minus its left neighbour, high bytes then low bytes, packed with LZ4. LZ4
rather than LZFSE because Python reads it without a package (LZFSE: 23 kB, but 2.3 ms to
write). Read by the app (`LidarDepth`, both formats) and by the Python importer
(`read_depth_mm`, `depth_frames` in `importers/stray.py`; test `tests/test_depth_files.py`,
one sample written by the app's encoder). Values identical to the PNGs on 1,150 real depth
pictures in Swift and Python, on 200 made-up ones (NaN, infinities, negative, beyond 65.535 m,
padded rows) and at 80,759 looked-up distances. Per frame (256 x 192, Mac): writing 0.33 ms
against 2.21, reading in Swift 0.12 against 1.72, in Python 8.6 against 1.6 ms; 39.6 kB
against 28.1 kB (the phone's own PNGs: 22.7 kB). A damaged header can no longer make the
reader reserve gigabytes.

**Switch: the tracker with vImage** (`OwnTrackerVImage`, `Guidance/LiveTracker.swift`). The
gain normalisation with vImage's box sums (single precision; the old sums are exact, so 28 to
43 % of the normalised pixels differ, by at most 9.2e-5 of 255), the halving with vDSP in the
same order (identical), corner scores with vImage (the corner list identical in 99.1 % of
pictures). Tracker 3.4 to 3.9 ms per frame on the processor, 2.7 to 3.3 with vImage (16 to
19 % less); whole pass 11 to 13 % shorter (2 recordings). Distance to ARKit nearer on 5,
farther on 1 (ae44866562 14.2 to 20.4 cm), the same on 2. Read as chance: small changes grow
through the odometry.

**Switch: the tracker on the GPU** (`OwnTrackerGPU`; kernels `klt_rows`, `klt_gain`,
`klt_halve`, `klt_follow` in `Shaders/Shaders.metal`, host code `TrackerGPU` in
`LiveTracker.swift`). Pyramid and following the points there and back in one GPU pass, one
threadgroup per point, a tree sum; new corners checked in a second pass; the processor
computes the corner scores meanwhile. Same window, levels, iterations, stop rule, rejections
and both directions as on the processor; compiled with safe maths and no contraction (holds
under the app's fast-maths setting). Falls back to the processor without a word when there
is no device, the kernels are missing or the GPU fails mid-run, and says so in
`timing.json`; command buffers are released per frame (they had piled up over a pass).
Against the processor, step by step on 8 recordings: level 0 of the pyramid identical, 97.8 %
of 3.4 million points on exactly the same position, the rest a median of 7.6e-6 px apart
(the largest 14.8 px, one point that diverged), 126 of 3.7 million keep-or-drop decisions
different; two GPU runs give identical bytes. Tracker 2.2 to 2.3 ms per frame (35 to 40 %
less), whole pass 3.7 to 2.8 s and 19.1 to 14.0 s. Distance to ARKit: nearer on 5 (77140aa721
8.9 to 7.4 cm), the same on 3. On the Mac's GPU, not the phone's.

**Not checked.** Nothing on a phone: no timings there, no Instruments trace, no live markers
seen, no recording with compressed depth, the GPU's thread groups and safe maths on an A-series
chip, the settings sheets not tapped. ORB-SLAM3 not run against the old code (its runs differ
each time; its changes are timers around the same calls, read only). Leaving the app during a
pass: iOS takes the GPU away in the background, so the tracker would switch to the processor
from that frame on and a GPU result would depend on when the app was left (not tried).

**Open for the user.** (1) With the GPU on, checking new corners on the GPU costs a second
round trip (0.5 ms against 0.2 to 0.3 ms on the processor); doing it on the processor with the
GPU's pyramid (identical to the processor's) would save about 0.3 ms per frame. (2) The
working image is made smaller by plain loops (`GrayImage(luma:)`); a vImage switch for that
step is possible. (3) Noticed: in Experiments, loop
closing comes only from the Experiments record, not from the setting; and the own method
averages every second pixel of a 6 x 6 block while the principal point assumes the block's
centre (about 0.08 working pixels off).

### Idea (user, 3 Dec, late): compute during the recording, keep only what needs the end

**The idea.** Compute as much as possible live or semi-live, time-shifted in blocks for which
everything needed is already there, so that after the recording only the steps that need
the whole recording are left.

**Assessment.** It is the principle ORB-SLAM3 itself is built on (tracking live, local
mapping a little behind, loop closing and global BA later) and what estimation calls
fixed-lag smoothing against a full batch. For the own method it fits the cost: the tracker
is nearly all of the pass (12 to 15 ms per frame on the Mac, about 10 s for a 25 s recording)
and it is causal, while odometry and fit together take about 0.4 s. Sorted by what they need:

| Step | Needs | When |
|---|---|---|
| decoding, tracker (480 rows, light conversion), brightness and dim stretches | the frame and the gyro up to it | live or in blocks behind |
| ORB-SLAM3 tracking and local mapping | frames in order | live or in blocks behind (threads, E9) |
| camera delay | a stretch with enough turning | once such a stretch has been seen |
| readout time (15 odometry runs) | the tracks of a long stretch | in blocks, settled at the end |
| odometry, fit in pieces | tracks, delay | in blocks; cheap enough to run again at the end |
| whole-recording fit, loop closing over all, choosing a variant by ARKit or LiDAR, export | everything | only at the end |

**Catches.** (1) The tracker predicts with the gyro and so needs the camera delay; tracked
before the delay is known, it uses an assumed one, and if the estimate then differs the
tracks are not those of the pass after the recording. Ways: estimate the delay from the
first stretch with enough turning and track from there, or keep the delay out of the
expensive part. (2) Frames from the camera are not the pixels of the stored HEVC video, so a
live tracker gives other results than the pass over the video. Identical results need the
same pixels: the video written in pieces of a few seconds (a recording is one `rgb.mp4`
today, readable only once it is closed), each piece tracked once it is closed; that changes
the recording format, and pieces start each with a key frame, so they decode slightly
differently from one long file. (3) The recording must never suffer: the live preview
already kept up with only 14 frames per second on 30 Nov; the work has to run at low
priority, fall behind when the phone is busy, and go on after the end with whatever is
left. Battery and heat unknown. (4) The variants of the pass that change the tracker
(frame rate, light) would each need their own tracker during the recording.

**Plan (the user's yes, 3 Dec, late).** A switch per method, off by default ("compute during
recording"), built once the running workflows are through (it needs "decode once" and the
time markers from the app workflow, and must not collide with the files they edit). Built
with both inputs as switches, so the phone can decide: live frames (results differ from
the pass over the video) and the video written in pieces of a few seconds, each tracked
once it is closed (same pixels as the pass; at the stop the pieces may be joined into one
`rgb.mp4` without re-encoding, so the recording format stays). The delay from the first
stretch with enough turning; tracker variants stay after the recording. Checked on the Mac
by replaying recordings at the camera's pace: pieces against the pass byte for byte, live
frames by how much they differ, the backlog at the stop. Then measured on the phone with the
time markers: time from stop to result, frames dropped, battery and heat; only then is one
of the two inputs chosen.

### Compute during the recording: built (4 Dec)

The user's idea, built by a workflow (design, own method, ORB-SLAM3, adversarial check; 4 agents,
about 0.8 million tokens, 4 h 55 min), checked again by the main session. Everything behind
switches, all off; off = today's path (21 of 21 own runs and 12 ORB-SLAM3 call logs identical).

**What the code showed in the design.** Catch 1 does not exist for our own tracker: the pass
tracks with the delay kept on the phone, and this recording's own delay is estimated only at
the end and only feeds the odometry. So the tracker can run during the recording with the kept
delay and give exactly the pass's tracks; if the kept delay changes before the stop, the
work is not used. ORB-SLAM3 does need the delay before its first frame: it starts once our
own tracker's estimate is trusted twice in a row, 2 s apart (after 14 to 16 s on our
recordings, 0.2 to 1.9 ms from the final value), otherwise after 20 s with the kept value; if the
final delay differs by more than 2 ms it is run again after the stop. Its intrinsics are the
median of the rows so far (up to 0.7 % off the whole recording's with pieces).

**Settings (new keys, all off).** `OwnDuringRecording` and `OrbSlam3DuringRecording` (one per
method); `RecordVideoPieces` ("Video in pieces", input B) and `DuringRecordingCameraFrames`
("Camera frames while recording", input A). With both inputs on, (B) gives the result and (A)
is written beside it (`camera_frames_*`) to compare them on one phone recording.

**How.** The video is written in pieces of 2 s (`rgb.parts/`, `index.csv`), one AVAssetWriter
per piece, the next one made ahead. A piece is tracked once it is closed and the CSV files
(read while they grow, with the pass's own parser, so the numbers are the same bits) reach past
it. At the stop the pieces are joined without re-encoding into `rgb.mp4`, checked sample by
sample, and only then deleted, so the recording format and every reader stay as they are.
Workers run at low priority, pause when the recorder drops frames, its writer waits or the
phone is hot, and are raised at the stop. Camera frames: at most one in flight, at most 150
held for ORB-SLAM3 (46 MB). timing.json gets a `during_recording` block (blocks done before the
stop, backlog, stop to result, frames dropped, writer waits, pauses, thermal state, join).
Mac check: `app/PhoneVIO/scripts/semilive_check/` replays a stored recording at the
camera's pace through the app's own VideoEncoder and workers.

**Own method, results (Mac, camera pace).**
- (B) pieces: the result is byte-identical to the pass after the recording on 8 of 8
  recordings and in every edge case: stop in the middle of a piece, stop at 1.5 s before the
  first piece closes, extra load, pieces of 1 s, fed as fast as possible with 1,426 frames
  left out, a preroll with dropped frames, the delay changed at the stop (correctly not used).
  Main session: 76f5cdbb01 and 9559250e9a again identical.
- Time from stop to result: 0.4 to 0.9 s against 0.7 to 3.9 s for the pass after the recording
  (recordings of 5 to 26 s). On the two long dim recordings most time stays after the stop
  (11.8 against 19.1 s, 31.8 against 45.0 s): the half-rate run of "two rates joined by the light"
  (on by default) is still done after the stop; a late half-rate lane was tried and taken out.
- The join: every picture identical to the pieces' at full size, 480 and 240 rows, ffmpeg frame
  hashes identical, the Python importer reads every frame; the file is 2 to 4 % larger; 0.03 to
  0.8 s (up to 9 s under load).
- (A) camera frames differ (on the Mac the "camera" is the decoded video, so this is only the
  order of size): distance to ARKit moves by -1.3 to +0.9 cm, paths 0.04 to 4.8 cm apart.

**ORB-SLAM3, results.** With pieces, ORB-SLAM3 gets exactly the calls of the pass started the
same way (call logs identical on 6 recordings). The C++ framework still gives a different path
each time (its mapping threads race the frames; at camera pace 76f5cdbb01 makes 21 to 148
keyframes, fed as fast as possible 5 to 6), so the switch changes results. The Swift port gives
the same path to the bit, but only with its per-process state set back before each run (random
seed once per process, ids counting on, Frame's intrinsics set by the first run only): E20 must
do that. Stop to result: 76f5cdbb01 1.9 to 3.2 s against 8.1 to 9.1 s; 77140aa721 12.8 to 19.1 s
against 35 to 106 s; ae44866562 28 s against 57 to 69 s (shared Mac, load 4 to 100). A recording
stopped before about 15 s is computed after the stop as before.

**Found on the way.**
- In the C++ the camera intrinsics of `Frame` are static and set only by the first ORB-SLAM3
  run of an app session; loop closing projects with them. A second recording in the same
  session (76f5cdbb01 has fx 1582, the others 1335 to 1355) is computed with the first one's
  intrinsics. Fixed on 4 Dec with the user's yes: `orbslam3_create` sets
  `Frame::mbInitialComputations` back to true, the framework rebuilt for all three platforms.
  Checked with two recordings in one process: iphone-lego2 after 76f5cdbb01 ran with fx 527.2
  (76f5cdbb01's) before the fix and 447.4 (its own) after. The effect on that pair was small
  (coverage 0.89 to 0.97 and 0.6 to 0.9 cm before, 0.91 to 0.97 and 1.0 to 1.3 cm after, alone
  0.945 and 0.6 cm; 3 runs each, the C++ varies), since poses come from the camera object, which
  is per system; the statics feed the image grid and some projections. The Swift port (E20) has
  to set this state per run as well.
- One ORB-SLAM3 segfault in 33 runs on the Mac (loop closing). During a recording that ends
  the app; with pieces the closed pieces are joined when the recording is opened again, with
  one file the video is lost. Not guarded.
- The checker fixed 12 faults, among them: a crash with fewer than 10 IMU rows, workers not
  stopped when the recording screen is left, delay estimates repeated for the whole recording
  when none is trusted, the video twice in the export zip, a writer that cannot start hanging
  the stop, the pieces' queue at too low a priority. The builder fixed a race that could delete
  a real piece.

**Not checked.** Nothing on a phone: ARKit, the record button, the camera tap, the hardware
encoder and decoder sharing the media engine at 1440p and 60 fps, heat, battery, memory (own
lane about 90 to 100 MB, estimated), ORB-SLAM3's memory next to ARKit (it starts only with 1.5 GB
free). The app going to the background mid-recording (reasoning: frames lost by the encoder
would leave their rows, the join fails and keeps the pieces). No reader in the app or in Python
reads `rgb.parts` if a join fails for good. The 1 GB disk gate may be too small (the join needs
the video's size once more, about 0.7 to 1.5 GB for 10 minutes).

**Open for the user.** Whether (A) and (B) at once is offered or only kept for measuring; the
half-rate lane during the recording; when to measure on the phone (time markers are in).

### Rule for open points (user, 4 Dec)

"Every bug we should fix, every byte identical optimization implement and every non identical
optimization we can add + its setting to turn it on or off." Applied to the five open
decisions and to every bug the workflows noted. (1) Experiments ignoring the loop-closing
setting: a bug, fixed. (2) The half-rate lane during the recording: identical, built in.
(3) GPU tracker checking new corners on the processor: changes GPU results, a switch.
(4) vImage for the working image: built in if identical, else a switch per method. (5) Camera
frames and pieces at once: already two switches that can both be on. Also queued: the own
method's principal point against its block average, GPU fallback when the app goes to the
background, the recorder's file and wrap-up races, readers for `rgb.parts`, the disk gate,
pictures and rows when the app goes to the background while recording, ORB-SLAM3 results kept
on disk, why 9559250e9a builds no map in ORB-SLAM3, and a profile of the pass for more exact
speed-ups. A workflow does these in the app's files now (the extensions workflow works in the
port only); the app phase follows, with the port's speed-ups (E22, identical only) and a switch
for ORB-SLAM3's intrinsics from the first seconds (so pieces can equal the pass after the
recording).

### Bugs fixed (4 Dec, afternoon)

First stage of the workflow for the user's rule (bugs fixed, exact speed-ups built in, the rest
switches). All six bugs confirmed; five fixed; the sixth is not ours. Proof: the 24-run matrix
(8 recordings x settings) with only bug 2's shift forced to 0 gives identical trajectories and
maps to the code before; semi-live with pieces still equals the pass after the recording on 8 of
8; simulator build, 44 Python tests.

1. Experiments: loop closing was reported "off" in summary.json when it came from the setting; the
   computation was always right. Now the value the run used is reported.
2. Own method: the working image averages pixels 0, 2, 4 of a 6-pixel block (mean 2) while the
   principal point assumed the block's centre (2.5): 1/12 working pixel off in x and y. The live
   tracker was 0.33 working pixels off, and the live odometry used yet another value. Fixed in one
   place (`GrayImage.sampleShift`), shared by the pass, the live tracker and the live odometry;
   ORB-SLAM3 (factor 3) unchanged. Effect on the distance to ARKit (cm, before / after / the same
   shift the other way as a test of sensitivity): c4f26ee668 0.27 / 0.26 / 0.26; 1b44435d50 0.59 /
   0.58 / 0.58; 9559250e9a 7.78 / 6.69 / 6.83; 76f5cdbb01 4.87 / 5.08 / 4.77; 5027634d8d 43.8 /
   54.2 / 46.6; 74f9907916 30.0 / 32.4 / 31.8; 77140aa721 8.89 / 8.23 / 9.92; ae44866562 14.2 / 25.4 /
   12.9. **Finding for the report:** short recordings move by 0.05 cm or less, long ones by up to
   11 cm in either direction, and the shift in the opposite direction moves them about as much: on
   long recordings our result is chaotic in a 0.08-pixel change. Differences of that size between
   two settings on single long recordings are therefore noise, not an effect. The fix is kept
   because the geometry is now right.
3. GPU tracker in the background: the GPU calls now wait for the foreground and redo a failed
   buffer, so the result no longer depends on when the app was left (checked with injected
   failures: identical to a run without; the waits go to timing.json).
4. Recorder: the passes now start only after the recording is wrapped up (they could read the CSV
   files before their last rows); the IMU file cannot be written after it is closed; a failed video
   is no longer reported as fine (the status was overwritten line by line); counters read under
   locks.
5. Semi-live: `rgb.parts` is read by every reader when the join failed (app: own pass, ORB-SLAM3,
   upright video, export; Python: `video.py`, `stray.py`, new test); the disk gate from the measured
   rate (1.17 to 1.26 MB/s at 1920 x 1440 and 60 fps) with a fallback to one file when space runs low;
   rows are written only for pictures the encoder took, so pictures and rows stay paired when the
   app goes to the background; the ORB-SLAM3 result from the recording kept on disk; the
   `during_recording` block written also when ORB-SLAM3 fails; progress monotonic. A crash while
   recording lost the whole video (no moov atom) and the recording never appeared in the list:
   now, when a method computes during the recording, one-file video is written in 2-second
   fragments (pictures identical; a crash at 10 s leaves 474 of 593 pictures readable), and an
   unsaved folder is listed as "Recording N (recovered)". Without a computing method the video is
   written exactly as before.
6. 9559250e9a builds no ORB-SLAM3 map: not ours. IMU at 100 Hz without gaps, |a| = 1.000 g, gyro in
   rad/s, video without gaps; a self-calibration from gyro and images finds the camera-IMU rotation
   0.2 deg from ours and a time offset of -1.6 ms (within ORB-SLAM3's tolerance); noise x5 or x0.2 and
   3000 features do not help. ORB-SLAM3 loses tracking on this content before its IMU is
   initialised. With the app's default (young maps kept) it keeps a map but at the wrong scale (21 to
   85 m of path against 9.66 m).

Not checked (needs a phone): a real background switch, a full disk, the recovery into the list.

### Faster again, all identical (4 Dec, afternoon)

Second and third stages of the workflow for the user's rule. All built in without a switch,
proven identical (32 runs; the checker 180 runs over four builds, plus semi-live replays), except
one new switch.
- Half-rate lane during the recording (with pieces): with ARKit as reference it starts with the
  recording; with "two rates joined by the light" when the light log shows a dim stretch, and a
  late lane re-reads from the first piece until it has caught up (the tracker carries history:
  point ids, the gyro buffer, dim mode, so it cannot start in the middle). Stop to result at camera
  pace (checker): ae44866562 4.7 s against 19.9 s for the pass after the recording, 77140aa721 3.3
  against 15.3 s, 5027634d8d 2.5 against 6.4 s, 76f5cdbb01 1.5 against 3.2 s. Known limit: on a
  dim recording under heavy load a late lane may not catch up by the stop (74f9907916: 7.6 s
  against 4.4 s for the plain pass).
- Working image with vDSP (integer sums below 2^24 are exact in any order):
  0.6 to 0.3 ms per frame. Corner scores through pointers, the
  Lucas-Kanade scratch on the stack: tracker 3.4 to 2.8-3.0 ms per frame on one core. In the pass the
  tracker now follows points on all cores, results taken in the same order.
- Odometry: `condition(A) > 1e6` for two rays in the RANSAC of `locate` (47 % of the odometry's
  busy time) replaced by the closed form of the 2 x 2 eigenvalues, with the old Jacobi sweeps
  deciding near the limit: 0 different decisions in 3 million pairs, 5.9 us to 3 ns. `symmetricEigen`
  on stack scratch: identical on 6 million matrices, 5.1 to 4.0 us.
- Pass time (loaded Mac): 77140aa721 with ARKit 46.5 to 26.7 s, without 30.2 to 20.8 s; ae44866562
  48.3 to 26.3 s; 74f9907916 17.8 to 9.9 s.
- New switch `OwnTrackerGPUCheckOnProcessor` (off): with the GPU tracker, new corners are checked
  on the processor with the GPU's pyramid read back: tracker 7 to 14 % faster, pass 2 to 8 %;
  identical on 4 of 8 recordings, the others differ by chance (74f9907916 30.9 to 22.4 cm,
  ae44866562 17.3 to 30.2 cm).
- Rejected: pipelining decode (0.05 ms a frame to gain).
- The checker corrected settings texts that predated the bug fixes and re-measured the
  distances in them. Still open, as bugs for the app phase: the end-of-recording status does
  not see a failure of the last piece or of the join; leaving the recording screen early leaves
  a "(recovered)" entry whose video cannot be read when no method computed during the
  recording.

### The optimizer adds in the C++ order (user decision, 4 Dec, afternoon)

The layer-2 gate of the extensions workflow found that the port's G2oOptimizer.swift forms its
Schur products in a different order than Eigen in the C++. A patch
(app/PhoneVIO/scripts/oss_check/optimizer/schur_eigen_order.patch) puts them in Eigen's order:
then all 411 optimizer calls of the check (FullInertialBA included) and all 19 loop-closing cases
on the EuRoC room1 split are bit-identical to the C++, while 8 of the 16 mono / mono-inertial
regression runs change, toward the C++. Decision (user): adopt it and renew the regression
baseline (baseline_4dec), since the reference is the C++. Order after the extensions workflow:
this patch and the new baseline first, then the relocalisation fix, then the 9559250e9a switches
(off by default), each with its regression.

Also measured (the user asked whether checks are faster now): with the speed rules the full
16-run regression takes about 5 min, the quick one 3 to 4 min, the whole layer-2 gate 19 min
(a check took about 25 min before). The slow part left is the thread-sanitizer check of the
threaded stereo runs (5 to 15 times slower by nature, capped at 15 min a run).

### Why ORB-SLAM3 fails on 9559250e9a (4 Dec, afternoon)

The user asked whether we can fix 9559250e9a although the cause is not ours. Diagnosis on an
instrumented copy of the port (as published: 12 resets, no map at the end):
- Two real losses of a healthy map: frame 183 (6.1 s, motion blur on a near object, inliers 135
  to 14) and frame 310 (10.3 s, the camera turns to the window, local-map matches 256 to 24). Our
  own method loses tracking at the same two moments. ORB-SLAM3 clears both maps because their
  second inertial BA (after 15 s) has not run yet, although the IMU initialisation was good
  (scale 0.98, 0.7 cm against ARKit).
- Nine fresh maps cleared after 0.03 to 2 s: 35 to 49 inliers, while mono-inertial asks for 50
  before IMU initialisation (pure mono asks for 30). One "not enough motion" reset (held still
  at 19.1 s). Not the cause: rotation speed, rolling shutter (1 to 2.5 px), walking speed.
- Why the scale is wrong with young maps kept (the app's default then): the map coasts on the IMU for
  193 frames after the window, flips back to tracked 25 times with about 14 inliers (so the 5 s
  lost limit never hits), about 28 keyframes come from IMU-only poses (20 m of path against
  2.4 m), and the second BA fits the scale to them (0.815): 104 m against 2.55 m in the end.

ORB-SLAM3 as published on the test set (the port, mono-inertial, 5 runs each with the IMU
times shifted by 100 to 400 ns, since the port is chaotic; median coverage / error against each
recording's reference, "Test set"):

| Recording | Coverage / error |
|---|---|
| 9559250e9a | no map |
| 76f5cdbb01 | 0.157 / 3.7 cm |
| iphone-pots1 | 0.885 / 1.0 cm |
| advio-15 | 0.860 / 9.0 cm |

lego1 to lego3 and pots2 were run as well; in the benchmark of 5 Dec their coverage is 0.860,
0.945, 0.937 and 0.939 (all eight recordings: "The plain port in the app"). The advio-15 row is for the config of then (no lens distortion, camera and IMU at one point;
"ADVIO's lens"); with ADVIO's Kalibr calibration its coverage is 0.785 ("The plain port in the
app").

Two inputs were tried on 9559250e9a and 76f5cdbb01 in the same runs (5 each, inputs made with
our own exporter, 100 Hz IMU unchanged). At 60 fps instead of 30 the port does worse in every
configuration it ran in, the plain one included (76f5cdbb01 0.034 / 6.1 cm, 9559250e9a still
no map); the cause was not analysed. Images corrected for the rolling shutter (5 ms readout)
are within the spread of the runs: the shear at the failing frames of 9559250e9a is 1 to
2.5 px, below ORB-SLAM3's matching tolerance.

Options against it were tried in an interim version of the port and removed again; the app
keeps the plain port, which builds no map on this recording.

### Where the port crashes and the C++ does not (4 Dec, evening)

A review found a crash in the port: in Tracking.PreintegrateIMU, when every queued IMU
sample is older than the previous frame, the list is empty, `n = -1`, and Swift's `0..<n` traps,
while the C++ loop simply does not run. An audit of the whole port for this class followed (six
reviewers, every function against the C++: 1,250 ranges, 813 force unwraps, about 450 integer
conversions). Found: that one trap on an input where the C++ is well defined (reachable on a phone
when IMU data arrive late or in bursts), one unreachable container case, and 22 places where the
C++ itself reads or writes past the end; 4 of those got guards that keep every defined C++ result
(timing statistics files, a merge in threads mode with a keyframe id above the map's maximum, a
damaged atlas file now rejected as corrupt), the other 18 are unreachable or have no defined C++
value. Proofs: one patch (5 files), quick and full regression identical; a reproducer through the
public API (iphone-pots1, mono-inertial, frame 1 given only stale IMU samples): the port before
traps, the C++ and the fixed port run through with identical tracking states on all 443 frames;
unit reproducers for the other four trap before and run through after. Applied as the first step
after the extensions workflow. Two things the app must respect: a frame with exactly one IMU sample
in its window crashes the C++ and the port alike after IMU initialisation (the C bridge and the Mac
runner hold such frames back; the app's feed must too), and with stale samples after IMU
initialisation the C++ aborts in Sophus while the port loses tracking and resets (the port leaves
out Sophus's abort by design). Notes: scratchpad/traps/NOTES.md.

### ORB-SLAM3 as the judge of ADVIO's lens (4 Dec, night)

Question (`OPEN_ITEMS.md`, "ADVIO's lens"): our own method moves away from ARKit as ADVIO's
lens correction grows. ORB-SLAM3 undistorts every keypoint itself, so it decides whether ARKit as
the judge or our pipeline is at fault. Faithful Swift port, advio-15-odometry
(old: no distortion, no lever arm) against advio-15-lens-odometry (ADVIO's Kalibr distortion and
T_cam_imu), mono-inertial, loop closing off, 5 runs each (IMU times shifted), median (range):

| Config | Coverage | cm from ARKit (SE3) | Sim3 cm | Scale ARKit/est | cm from ADVIO ground truth |
|---|---|---|---|---|---|
| old | 0.760 | 4.5 (4.2-5.7) | 4.3 | 1.000 (0.987-1.023) | 63.7 |
| ADVIO lens | 0.790 | 7.9 (6.2-10.6) | 3.8 | 1.043 (1.030-1.061) | 64.2 |
| old yaml on the lens export | 0.760 | 4.6 | 4.4 | 0.993 | 63.7 |
| lens without the lever arm | 0.790 | 7.1 (one run 112) | 3.9 | 1.036 | 64.2 |

ORB-SLAM3 reacts like our method: with the lens the path is about 4 % shorter than ARKit's (all 13
good lens runs 2.3 to 6.1 % short, all 10 old runs -1.3 to +2.4 %), while the shape gets slightly
better (Sim3 4.3 to 3.8 cm). The cause is the distortion, not the lever arm and not the export's
time offset. So our pipeline is not at fault. ADVIO's ground truth cannot decide at the cm level on
this sequence: it is 63 to 92 cm from ARKit (scale 0.938 over the whole sequence), while ARKit,
ORB-SLAM3 and our method agree within 4 to 10 cm; its weak scale hints lean towards the old config
(GT/est 0.993 old vs 1.036 lens on the common span). Mono (only the lens differs): no measurable
effect, 2 of 3 runs good in each. Loop closing on: the lens run closes no loop (identical to loop
off). No run stalled. Open: whether the Kalibr distortion suits these exported frames at all.
Results: `results/advio_lens_orbslam3_2026-12-04/` (beside the repositories).

### The plain port in the app (5-6 Dec)

An interim version of the port had extra options; they were removed again, and the app keeps
the plain 1:1 port of upstream ORB-SLAM3 (`PhoneVIO/OrbSlamSwift/README.md` in the app,
sections "Deviations" and "Guards"). Kept are
the guards that act only where upstream crashes, hangs or is undefined; two came in on 6 Dec
(a rotation made orthogonal again where Sophus would abort in the local inertial BA, and a
Sim3 with zero rotation that computed 0/0), regression identical over 16 runs.

How the strip itself was checked (5-6 Dec): the 16 regression runs (our 8 recordings, mono
and mono-inertial) identical to the state before it, with every option off; Swift against
C++ bit-identical in the unit checks orb, orbcv, math, lie, solver, ldlt, camera-imu, dbow2,
keyframe, map, orbmatcher, geometry-solvers, g2o-types, frame, the visual, inertial and graph
optimizer, tracking (all modes) and the local-mapping replay; the map-serialization round
trip passed; a Release build was installed on the 17 Pro on 6 Dec. The checks of the removed
features were removed with them, and every remaining check builds. Checks that failed
before the strip fail as before: local-mapping end to end and system on statistical criteria
against the threaded C++, atlas-files where upstream deadlocks. Details in the app's `PhoneVIO/OrbSlamSwift/README.md` ("How the port is checked",
"Results") and `CHECK_RESULTS.md`.

**ORB-SLAM3 as published, on ground truth** (benchmark of 5 Dec: the port with every option
off, which is what the plain port computes, before the optimizer's sums were put in the C++
order; SE3 ATE in cm, median (range) over the seeds, IMU times shifted per seed):

| Sequence, mode | ATE cm | Coverage |
|---|---|---|
| EuRoC MH_01 mono-inertial (3 seeds) | 4.25 (3.75-6.60), 8 map resets | 0.974 |
| EuRoC V1_01 mono-inertial (3) | 7.02 (4.12-9.26) | 0.962 |
| EuRoC MH_01 mono (Sim3, 3) | 2.46 (1.52-2.46) | 0.999 |
| EuRoC V1_01 mono (Sim3, 1) | 3.22 (3.20-3.24) | 0.962 |
| TUM-VI room1 mono-inertial (5) | 1.75; after the start 0.61 (0.60-0.81) | 0.963 |
| TUM-VI room1 stereo-inertial (5) | 1.11 (0.97-1.14) | |
| TUM RGB-D fr1_desk (5) | 1.74 (1.73-1.76); after the start 0.88 (0.86-0.91) | 0.850 (0.850-1.000) |
| TUM RGB-D fr3_office (5) | 1.12 (0.99-1.12) | |

On our recordings in the same benchmark (coverage; ADVIO with its Kalibr calibration):
mono-inertial advio-15 0.785, iphone-lego1 0.860, iphone-lego2 0.945, iphone-lego3 0.937,
iphone-pots1 0.885, iphone-pots2 0.939, 76f5cdbb01 0.157, 9559250e9a no map; mono (one run
each) 9559250e9a 0.421, 76f5cdbb01 0.142, advio-15 0.988, the five object scans 0.853 to 0.980.
The port is chaotic, so single runs differ: the app's port README has one unshifted run of
MH_01 mono-inertial at coverage 0.743 and 12.9 cm.

**Threaded C++ against the sequential port.** Upstream's threaded example program on MH_01
mono-inertial, 3 runs: 8.43, 10.87 and 15.62 cm, coverage 0.69 to 0.75, 124, 60 and 44 map
resets; the sequential port: 4.25 cm, coverage 0.974, 8 resets. The threaded C++ loses the
stationary start (about a quarter of the sequence) in endless "not enough motion" resets,
which depends on the timing of its threads; the port's fixed mapper latency does not. The two
are not directly comparable (threaded and paced against sequential); the comparison for the
report uses the port (`OPEN_ITEMS.md`, "The comparison for the report").

### The app runs ORB-SLAM3 as the Swift port; no C++ left (5 Dec)

User decision of 3-4 Dec (no C++ in the app; the reference inside the app is the faithful port).
App commit dbd0d82.
- Engine: `OrbSlamPort` in Guidance/OrbSlamPass.swift replaces the C++ framework. Before each run
  `OrbSlamProcess.reset()` puts back what the port keeps per process (random seed, id counters, Frame's
  static intrinsics, sort-tie counter): three recordings in any order in one process give the bytes of
  fresh processes. Frames whose IMU window has fewer than two samples are held back (they crash ORB-SLAM3,
  C++ and port). After each run the reference cycles are cut (`releaseCycles`): without it every run
  kept 70-100 MB alive (the C++ leaks too: Map::clear never deletes, deletes commented out).
- Project: the 60 port files in both targets; ORBSLAM3.xcframework, CocoaPods and the unused C code
  group removed. The binary has no C++ symbols and no libc++; 27 % smaller (15.8 to 11.5 MB).
- Settings: new switch "intrinsics from the first seconds": the result during the recording is then
  byte-identical to the pass after (shown on 76f5cdbb01 and 77140aa721). An interim table of
  further ORB-SLAM3 options was removed again with the plain port.
- "ARKit as reference" ran ORB-SLAM3 three times; the port is deterministic, so once (unless threads).
- ORB-SLAM3's viewer in the app: the picture with its status line, the 3D map (keyframes, points,
  covisibility, spanning tree, loops, inertial chain, last local BA), replay with play/step, localisation
  mode and reset; a view while recording when ORB-SLAM3 computes during it. Results unchanged with it.
- Proofs: app pass = the port's runner byte for byte; own method 20 of 20 results identical; port
  regression identical (16 runs); Python tests pass.
- Time, Mac, sequential port against the threaded C++: 1.09, 1.66 and 1.92 times as long on three
  recordings (5.9, 16.8, 127.6 s). Byte-identical speed-ups gave 3-6 % per frame.
- Keeping young maps is off from here on (it was on), as published: no effect on ground truth; on
  9559250e9a it had turned no result into a 71 cm one at scale 0.42. Nothing ran on a phone yet.

### ORB-SLAM3 port: extensions finished, the four staging patches in (5 Dec, early morning)

The extensions workflow (stereo, RGB-D, fisheye, atlas files, localisation only, threads, ORB-SLAM2
values, fast modes, savers, viewer data) ran end-to-end rounds 1 and 2, then was stopped before a third
round (the user asked why it took so long): what was left could not pass under its own rules.
- Round 1 found no translation error. Round 2 fixed two places where the C++ reads memory it never set:
  the first stereo frame reads `mb` before assigning it (behaves as 0), and KeyFrameCulling reads past
  the end of `mvDepth` for two-camera keyframes (now 0, as the C++ garbage is in 80-99 % of 60 runs).
- Accepted deviations, documented, not looped on: mono MH_01, mono-inertial MH_01 and V1_01 were frozen
  by the rule that mono results must not change (the optimizer order below resolves the cause); RGB-D
  fr1_desk coverage and stereo MH_01 come from the mapper schedule (on the C++'s own --sync schedule the
  port is identical frame for frame); stereo TUM-VI after frame 624 is the C++ reading past an array.
- Review then found and fixed 7 issues, none changing a mono result: a crash on a fisheye frame with
  no keypoints; loading an atlas into a running System (camera ids, database not cleared); backups not
  released; threads mode: UpdateFrameIMU and the timing arrays without the C++'s locks (Swift frees
  memory where C++ only reads stale values), the random generator without the C++'s mutex; and the
  mono EuRoC runner converting time as t/1e9 where mono_euroc.cc uses t*1e-9 (256 ns in a third of the
  saved time stamps; poses unchanged).
- Final table: 9 of 14 sequence/mode cases inside the C++ range, the other 5 the deviations above.
- Then the four patches from the staging copy went onto the finished port: Swift trap fixes, the
  optimizer's Schur products in Eigen's order (user: adopt, renew the baseline), the MLPnPsolver fix
  for the relocalisation stall, and the three 9559250e9a options (off). Full check against the staging
  baseline: identical in all 16 runs. The trap patch's KeyFrame guard had already come in from the
  review, as the same fix.
App commits 29eb88e and f97d136.

### Recorder status, leaving mid-recording, names in one place (4 Dec, late evening)

The port-independent part of the app phase, run early so the Mac is used while the extensions
workflow runs (the user asked to run things in parallel).
- The end-of-recording status now waits for the video: the one file's finish (a failed finish
  counted as fine before), the last piece and the join. A failed join keeps the pieces as the video,
  with its own status, an alert and recorder.json keys `video_join_failed` and `video_in_pieces`.
  Mac replays of 1b44435d50 stopped mid-piece with injected failures: last piece fails, no room to
  join, one-file finish fails: each was "fine" before and is reported now; the pass still reads the
  pieces left.
- Leaving the recording screen mid-recording now finishes the files as the stop does and lists the
  recording as an ordinary one (chosen over hiding it: hiding leaves an invisible folder or deletes a
  recording without asking). Replay left at 5.29 s: one file without a computing method was
  unreadable before, 318 of 318 pictures now; with fragments or pieces 240 of 318 before, 318 now.
  Still open: a crash while recording leaves "(recovered)" with an unreadable single file.
- `MethodNames` (Odometry/ResultExport.swift): the own method's display name is a placeholder,
  "Own method", until the name is decided (the app stays PhoneVIO); the name for ORB-SLAM3 is
  defined there too. Keys and values the Python reads are unchanged.
- User decision: loop closing and the whole fit of our own method are on by
  default, "as good as possible": on EuRoC against real ground truth 8.5 / 3.9 cm (MH_01 / V1_01,
  5 runs) instead of 26.6 / 17.0 cm; settings and Experiments texts say so. Note for the report:
  the distance between start and end judges plain odometry only with loop closing off.
Proofs: simulator build without new warnings; Mac harness identical on 3 recordings before the
defaults changed; screenshots in portrait and landscape. Not checked on a phone. Notes:
scratchpad/appprep/NOTES.md.

### The relocalisation stall is a bug in ORB-SLAM3 (4 Dec, afternoon)

The user: "if there is a bug where they stall we should fix that of course". An agent
instrumented the C++ and the port. Cause: `MLPnPsolver.cpp`, line 115, `while(mnIterations <
mRansacMaxIts || nCurrentIterations < nIterations)`; `Sim3Solver.cc`, by the same authors, has
`&&` in the same place (checked by the main session). With `||`, every call after the RANSAC
budget is used up still runs up to 5 more rounds; a round whose model passes `Refine` returns
without setting "no more", and relocalisation drops a candidate only on "no more". If pose
optimisation keeps finding fewer than 50 good matches, the same candidate is retried until by
chance 5 rounds in a row find no model, which can take an hour or never happen. Measured:
9559250e9a frame 383, one candidate, 545,885 calls in 260 s, never dropped; advio-15 frame 1159
ended by chance after 219,134 calls (C++ and port with the same counts); frame 1164 816,877
calls in 340 s, not ended. Expected 0.5 to 4 million calls per frame. Why it never showed in
the full system: mono-inertial never calls relocalisation in SLAM mode, and where mono did
(99 and 138 calls on two recordings) all candidates were dropped at once; the isolated replays
build keyframes with a few dozen consistent matches but fewer than 50 reachable points.
Where it could hit the app: localisation-only mode calls relocalisation every frame while lost,
with no time limit: a freeze.

Guard in the port where upstream hangs (always on, no option): the loop is `while mnIterations < mRansacMaxIts`; below
the budget every round is the C++'s round, a call at the budget sets "no more" and returns the
best model once more, so at most budget + 1 calls per candidate. Not `&&`, which would change
every relocalisation taking more than 5 rounds. Results: the 16 mono and mono-inertial runs
byte-identical; the tracking check in mono+ on all 8 recordings passes in full (advio-15 34 s
C++ / 24 s Swift, 9559250e9a 14 s / 14 s; before, neither ended), with the C++ oracle carrying
the same one-line fix; 36 of 36 extension checks identical (21 of them relocalise, including
localisation-only); the longest relocalisation now 40 ms. The check tools got time limits and
compare up to a stop. The patch is applied once the extensions workflow is through (it edits
the same folder). Not checked: a freeze in localisation mode on a real sparse map (from reading
the code).

### Faster checks (user, 4 Dec, midday)

The user found the workflows slow: a single check ran ORB-SLAM3 for 25 to 30 minutes. Cause:
the tracking checker replayed advio-15 in mono+ mode, a case already known not to end
(relocalisation's uncapped RANSAC over all candidate keyframes, in the C++ too), on a Mac loaded
2 times over (load 22 on 10 cores, two workflows). The user: "either we speed it up or we run
multiple checks in one go". Both, for every agent from now on: C++ oracle outputs cached once
and shared (the C++ does not change); one Swift run per sequence and mode writing every dump the
checks need; unit checks on excerpts, whole sequences only end to end; a time limit on every
run and the known stall cases compared up to the stall; a quick regression (4 runs, 1.5 min)
while iterating and the full 16 runs once at the end; at most 4 heavy processes per agent. The
stalled replay was stopped by hand.

### Not checked

Nothing of the port has run on a phone or in the app. The end-to-end comparison holds (8 of
8 recordings, 4 Dec); the C++ stays the app's engine until the port replaces it (E20), then
the port with every ORB-SLAM3 switch off is the reference (then; since 5-6 Dec the plain
port is the reference, "The plain port in the app").

### For the report

- A direct port can be checked to the bit: the extractor and all of layer 1 are identical to
  the C++, and where they are not (linear algebra, optimiser) the reason is known.
- What decides bit-exactness in practice is not the algorithm but the libraries: libc++'s
  sort order, FMA contraction, Eigen's summation order, OpenCV's fixed-point arithmetic.
- ORB-SLAM3 itself is not deterministic (threads): the reference is a spread over 5 runs, not
  one number; its mono runs on TUM-VI range from 4 to 73 cm.
- OpenCV's speed partly comes from using several cores; a fair comparison states the cores.
- A sequential port is deterministic: one run is the result, where the C++ needs a spread
  over 5 to 10 runs. The price is a model of the thread timing (the mapper's latency), which
  is a choice and is stated.

## Every screen turns with the phone; iPhone Duo (4 Dec 2026)

**Question.** The user: no page may depend on being portrait, the recording screen included;
landscape recording might even be better. Prompted by the foldable iPhone Duo, whose screens
change size while an app runs: iOS 27 resizes a scene there whatever the app declares.

**What was checked first.** Xcode 27 ships Apple's own agent skill for this
(`app-resizability`, exported with `xcrun agent skills export --output-dir <dir>`). Its checks on
the app: a launch screen is declared; `UIRequiresFullScreen` is not set (so the app was already
resizable on iOS 27); the scene lifecycle is in place; no `UIScreen.main`, interface orientation
or idiom in the code. The one place laid out by hand was the recording screen, which was locked
to portrait and turned its texts by gravity (section "Recording in landscape", 27 Nov).

**Reasoning.** The stored data do not depend on how the screen is turned: ARKit hands out the
picture as the sensor sees it and the IMU in the phone's axes, whatever the screen does (27 Nov).
So turning the screen is a matter of the screen alone. The layout follows the window's shape, not
its orientation, as Apple's skill asks: on iPad and on iPhone Duo a landscape window can be taller
than wide. Nothing is special-cased for the Duo (the user: Apple takes care of its screens as long
as the app is written in the ordinary way).

**What was built.**
- Info.plist (and Info-debug.plist): portrait and both landscapes on iPhone, all four on iPad.
- `CameraRenderer`: the picture is turned by ARKit's `displayTransform` for the screen's
  orientation and the view's size, instead of the fixed quarter turn in `vertexData` (which is
  what the transform gives in portrait, so the portrait picture is as before). The texture
  coordinates go with each draw (`setVertexBytes`), so a frame still on the GPU never reads
  changed coordinates.
- `RecordSessionViewController`: two arrangements. A window taller than wide keeps the xib's
  layout (controls below the picture); a wider one has a column on the right (time and fps at
  the top, record button in the middle, the hints and appearance buttons side by side at the
  foot, the flag left of the record button). The picture is placed by hand in the room the controls leave,
  in its shape as shown: across that room, reaching past the screen at the other sides as the
  portrait screen always did (12 % of the width on a 6.1-inch iPhone), unless more than a quarter
  would be cut off; then all of it is shown.
- The gravity turn of 27 Nov stays, for what the system did not turn: with the rotation lock on
  (or a screen that does not turn), the texts still face the person. When the system has turned
  the screen it knows how the phone is held, and nothing more is turned; gravity is used only
  while the screen stays in portrait.
- Unchanged: `LiveGuidance.swift` (how the hold is detected, the `orientation` column of
  `guidance.csv`), every recording and export format, every settings key. The recorded data are
  the same byte for byte.

**Checked.** Builds for the simulator. In the simulator ARKit does not run, so the layouts were
checked without a camera picture, through Xcode's device-interaction tools (Xcode's MCP service,
`xcrun mcpbridge`): on iPhone 18 Pro the list, the recording screen (portrait, both landscapes, back to portrait; leaving the app and coming back in landscape), Settings and About all laid out correctly, texts upright, nothing under the bars or outside the safe area; on iPad (where the debug build runs as an iPhone app in a tall window) the tall arrangement in all four orientations. A first version compared gravity's hold with the screen's turn and turned the texts sideways wherever gravity had not decided (the simulator has none); now the system's turn is trusted when it turned the screen. The first wide column was too crowded on a phone in landscape (hints button over the record button) and was rearranged. Found on the way and fixed: in the simulator ARKit's video format
is 0 x 0, which gave the picture a position that is not a number and brought the app down on a
turn (`CALayerInvalidGeometry`); the size now falls back to 1920 x 1440 and a frame that is not
finite is refused. The folded Duo's outer screen did not turn at all in the simulator, for any
app; left to the system.

**Not verified.** On a phone: the picture's turn in both landscapes (follows from ARKit's
transform, not seen with a camera), and whether the gravity turn flickers for a moment while the
system turns the screen.

**Open.** Whether to record in landscape: still to be decided from paired recordings (27 Nov),
now possible with the screen turned. Multi-camera capture (wide + ultrawide, or the raw fisheye)
is designed but not built: ARKit owns the camera and cannot be combined with a second capture
session, so it needs a recording mode without ARKit (`AVCaptureMultiCamSession`), a switch, its
own file format and import path, and a calibration of camera to camera and camera to IMU.

## ADVIO's lens (4 Dec 2026, night)

**Question.** The VIO survey found that ADVIO's own calibration (lens distortion, camera 7.6 cm
from the IMU) was used nowhere: every ADVIO number of ours and of ORB-SLAM3 was computed with
an uncorrected lens. The user: fix that first.

**What was done.**
- `importers/advio.py` reads ADVIO's Kalibr calibration per batch of sequences (iphone-02 for
  1-12, -03 for 13-17, -01 for 18-19, -04 for 20-23; the sequence number from the folder
  name), turned into the sensor orientation the frames are processed in: the radial terms
  stay, p1 = -p2 and p2 = p1 of the upright image, the two focal lengths swap (1084.4 /
  1082.4 instead of 1083.4 for both). Camera-IMU rotation and translation from `T_cam_imu`.
  An unknown sequence keeps the old values and gives a warning. `Recording` carries the new
  fields, `calib.default_calibration` uses them, and the self-calibration does not replace
  them. Test: `tests/test_advio_calibration.py` (turned model moves the same pixels; mounting
  within 1 deg of the nominal one; batch by name; lens and lever arm reach the ORB-SLAM3
  config). iphone-01.yaml has cy 619.31 where ADVIO's README says 639.31; the file is used.
- New exports `runs/advio-15-lens` and `runs/advio-15-lens-odometry`; `runs/advio-15*` of
  before stay as they were (the ORB-SLAM3 regression checks the port against them).
- `app/scripts/live_check` and `vio_check` undistort the tracked points with the lens of
  `calibration.json` when given `lens=1` (the tracker still works on the image as it is).
  Their build lines were out of date (RecordingPass.swift now needs Tuning.swift,
  VideoEncoder.swift and a stand-in for the app's settings and ORB-SLAM3 pass,
  `app/scripts/CheckStubs.swift`).

**Result** (`live_check`, five seeds, cm from ARKit; `eval/advio_lens/`):

| advio-15 | cm from ARKit | scale | points |
|---|---|---|---|
| old export | 10.6 +- 1.7 | +1.4 % | |
| new export, no lens | 9.9 +- 0.8 | +0.2 % | about 3770 |
| half of ADVIO's lens | 9.7 +- 1.7 | -1.3 % | about 3690 |
| ADVIO's lens | 15.4 +- 2.9 | -4.1 % | about 3660 |
| the self-calibration's k1 0.106 | 19.9 +- 2.6 | -5.8 % | about 3620 |

The lens is real and the model points the right way: on the 276 rotation-only frame pairs
the gyro's prediction misses by 1.79 px in the outer 30 % of the image without lens, 1.66 px
with ADVIO's, 1.61 with the self-calibration's, 2.02 with ADVIO's of the wrong sign; a free
fit gives k1 0.13, k2 -0.055. (The self-calibration finds it as well, k1 0.106, but does not use
it because its two halves disagree.) Yet our method moves away from ARKit, shrinks the path and
keeps fewer points the more the lens is corrected.

**Reading.** Two explanations are left. Either a part of our pipeline still works in the
uncorrected image and disagrees with the corrected rays (the tracker's gyro prediction and
its 10 px median gate, the rolling-shutter row, the grid of the point count), or ARKit as the
judge on ADVIO is itself off in a way the old geometry happened to share. ORB-SLAM3, which
undistorts every keypoint itself, decides between them: run with `runs/advio-15-lens*` and
compared with `runs/advio-15*` against ARKit. Until then the lens is off by default in the
checks (`lens=1` turns it on) and ADVIO numbers for the report wait.


## Our own method against real ground truth (4 Dec 2026, night)

**Question.** The user set a new criterion (4 Dec, about 21:00): our method and ORB-SLAM3 were better than ARKit on the latest recordings, so we
optimise for accuracy against real ground truth (EuRoC, TUM-VI, TUM RGB-D), precision (spread
over seeds), the return-to-start error and logical/mathematical correctness; ARKit only as
information. Every candidate number so far (incl. 4.36 to 4.07 cm) was against ARKit, or
against ORB-SLAM3 for the object scans.

**How.** `code/eval/ground_truth/`: EuRoC MH_01 and V1_01 (downloaded as in "Data"; the
scripts take the sequence folder as their argument, `eval/ground_truth/README.md`) turned into
our export, cam0's lens and mounting from its
`sensor.yaml`, ground truth moved to the camera centre; ATE after SE3 alignment, 5 seeds, as
ORB-SLAM3's own evaluation of its inertial modes. TUM-VI needs the fisheye model in the
checks, TUM RGB-D has no IMU; not yet.

**Result** (live chain, `lens=1`, SE3 ATE, median of 5 seeds and range):

> **Corrected 22 Dec 2026:** the live rows were run with wrongly turned gyro axes in the
> tracker and are the path with the scale fitted at the stop, not the one known live. Void as live
> numbers; the ORB-SLAM3 row and the full pass below stand. See "Live numbers on datasets corrected (22 Dec 2026)".

| setting | MH_01 | V1_01 |
|---|---|---|
| standard | 37.4 cm (27.0-42.0) | 20.4 cm (16.4-24.1) |
| 480 rows | 45.5 (38.1-47.5) | 34.0 (31.8-39.3) |
| stencils weighted by noise | 34.5 (24.2-39.2) | 20.8 (17.0-25.0) |
| ORB-SLAM3 C++ mono-inertial | 7.1 (6.9-9.6), 75 % of frames | 3.5 (3.3-4.2) |

- Our method is five to six times farther off than ORB-SLAM3 on EuRoC. Without the lens
  model it fails (2-3 m): EuRoC's k1 is -0.28.
- The error is drift, not local: windows of 10 s aligned on their own are 4.3 / 3.3 cm off,
  30 s windows 10.1 / 8.3 cm, the scale wanders +-4 % between windows; Sim3 is barely below
  SE3. ORB-SLAM3 keeps drift down here by seeing old map points again (the drone crosses
  the same room repeatedly, and ORB-SLAM3 closed no loop in these runs); our tracker never
  finds a lost point again, and our loop closing is off by default.
- The noise weighting of the stencils, the one candidate that helped against ARKit, is within
  the seeds' spread here. Against ground truth no candidate of this night is shown to help.
- 480 rows is worse here too, as on the phones (1 Dec).

**The full pass.** The live chain has neither loop closing nor the whole fit. The app's pass
after a recording has both, behind switches; `make_recording.py` turns EuRoC into an app
recording for it (no pose columns, so the ground truth cannot reach the pass as ARKit's path;
IMU in a phone's axes and units; lever arm and tangential lens left out). 5 seeds, SE3:

| full pass | MH_01 | V1_01 |
|---|---|---|
| standard | 26.6 cm (25.0-29.7) | 17.0 (15.0-21.1) |
| loop closing | 20.1 (15.8-20.6), Sim3 7.1 | 9.3 (7.8-9.7), Sim3 6.9 |
| whole fit | 27.4 (27.0-27.8) | 4.8 (4.8-4.8) |
| loop closing + whole fit with loops | **8.5 (7.9-8.9)**, Sim3 4.0 | **3.9 (3.7-3.9)**, Sim3 3.4 |
| ORB-SLAM3 C++ mono-inertial | 7.1 (6.9-9.6), 75 % of frames | 3.5 (3.3-4.2), 96 % |

With loop closing and the whole fit together our method is as accurate as ORB-SLAM3
mono-inertial on EuRoC, over every frame, and steadier between seeds (sd 0.4 / 0.1 cm). Loop
closing fixes the shape, the whole fit the scale; MH_01 needs both. Both are off by default
(in the app: the loop-closing switch and the whole fit's).

**Decision (user, 4 Dec 2026, late): "the default should be such that it's as good as
possible".** Loop closing and the whole fit (with the loops in it) are on by default from now
on: `RecordingPassConfig.loopClosing` and `wholeFit` true; the app's setting for loop closing
is on when nothing is stored, and the settings' rows show both as standard (`ui-refresh`
b2d0e07). Until now both were off for being neutral against ARKit, worse
in dim light on 74f9 (14 to 18 cm), where ARKit itself is not to be trusted. Cost: the full
pass on MH_01 (184 s of video) took 320 s on the Mac alone, 77140aa721 (3600 frames) 279 s;
the app gives the whole fit its own progress, cancellable.

**TUM-VI room1** (fisheye model added to the pass for it, `fisheye1..4`, points within 60 deg
of the axis): standard 7.33 cm (7.29-7.37), without loops and whole fit 61.4; ORB-SLAM3
mono-inertial 3.85. Most of the error is scale, 4.4 % short; EuRoC also came out short (1.8
and 1.0 %), always the same way: the lever arm left out by the adapters is the first suspect.

**Map reuse in the live chain (survey candidate 11, night to 5 Dec 2026): measured, level,
off.** Before a frame is tracked, the odometry says where the points of its current map that
the tracker no longer follows should now be seen (`Odometry.lostPointsSeen`: newest located
pose turned by the gyro to the frame's time; only points seen within 35 deg of the direction
they were placed from, at a distance within a factor 2, and within about 63 deg of the axis,
OKVIS2's gate). The tracker keeps a 9x9 patch of every point at its last sighting and searches
each hint within `refindRadius` px by normalised correlation (at least 0.85, and 0.05 above the
second-best place); a point found continues under its old id, so `localise` ties the frame to
its old place. Variant: a young track (under 1 s) sitting on the found place takes the old id
(`refindRelabelAge`). The map's prediction is good: on followed points 1.95 px median, 2.9 px at
the 90th percentile (V1_01, 240 rows).

EuRoC, live chain, SE3 ATE in cm, median of 5 seeds (range):

> **Corrected 22 Dec 2026:** void, wrongly turned gyro axes in the tracker and the scale fitted
> at the stop. The comparison between the rows was not repeated. See "Live numbers on datasets corrected (22 Dec 2026)".

| setting | MH_01 | V1_01 | found per run |
|---|---|---|---|
| off (standard) | 37.4 (27.0-42.0) | 20.4 (16.4-24.1) | |
| radius 6 px | 35.8 (32.8-36.7) | 25.3 (15.2-28.9) | 0.7 / 0.6 % of hints |
| radius 10 px | 33.1 (31.2-35.2) | 23.0 (18.8-30.3) | 0.7 / 0.5 % |
| radius 10 px, young tracks relabelled | 34.4 (23.9-46.6) | 21.0 (18.0-29.0) | 0.7 / 0.6 % |

All inside the spread of off; better on MH_01, worse on V1_01. Only about 1.6 points a frame
come back (6000 of 830000 hints on MH_01); the tracker takes 1-2 ms more a frame (8.1 to 10.2
ms on MH_01). Why so few: a point the KLT tracker lost is mostly one that changed in look
(view, light, blur), and a patch from its last sighting does not match it either; ORB-SLAM3
finds map points again with descriptors over scale levels, which a 9x9 patch is not. So the
switch stays off (rule: defaults as good as possible), with the code kept and byte-identical
when off (MH_01 seed 0). Not taken further: a descriptor for each point, the same as the
loop closing's, would be the next try; the full pass (loop closing and whole fit) already
removes most drift from what is stored.

**The lever arm is most of what is left (5 Dec 2026).** TUM-VI's 4.4 % short scale pointed
at the camera-IMU lever arm the adapters leave out. Estimating it in the alignment (`lever=1`,
candidate 3) changes nothing (room1 7.30 cm): the whole fit sets the final path and has none.
The direct test: the same data with the accelerometer moved to the camera centre
(`make_recording.py --imu-at-camera`, f_cam = f_imu + alpha x r + w x (w x r)). Full pass,
standard, 5 seeds: MH_01 8.5 to **6.01 cm**, V1_01 3.9 to **3.62**, room1 7.33 to **4.32**
(scale 1.044 to 0.999). ORB-SLAM3 mono-inertial: 7.1 (75 % of frames), 3.5, 3.85 (96 %).
So with the lever arm accounted for, our pass is as good as ORB-SLAM3 on all three, over every
frame. Phones have a lever arm too (ADVIO's iPhone 6s 7.6 cm by Kalibr; our alignment
estimated 8.4 cm). Proposed: the lever arm in the pass; the user: "ok if you recommend, do so;
make sure everything is well documented, and what needs a setting has one".

**The lever arm in the pass (5 Dec 2026).** The accelerometer is moved to the camera centre,
f_cam = f - alpha x r - w x (w x r), r = the accelerometer from the camera centre in camera
axes (x right, y down, z forward in the picture), alpha the gyro's derivative by central
differences, smoothed over 5 samples (`accelMovedToCamera`, Odometry/Pipeline.swift; the
same as `make_recording.py --imu-at-camera`). Where r comes from:

- *Known* (`RecordingPassConfig.leverArm`, settings "Motion sensors", three values in cm; all
  0 = not given): the accelerometer is moved at load, before the alignment and the whole fit.
  For the datasets `make_recording.py` writes `lever_arm.txt` (r = -R_bc^T t_bc from their
  calibration) with the `final_check` options `leverX/Y/Z`.
- *Estimated* (`estimateLeverArm`, settings "Estimate where the motion sensor sits"; used only
  when none is given): the alignment has r as three more unknowns (candidate 3's code, prior
  0.1 m about zero); a recording longer than 90 s is aligned in pieces of about 60 s, and the
  pieces' estimates are combined by the median of each axis (single pieces scatter from 3 to
  10 cm on MH_01). The whole fit then gets the accelerometer moved by the estimate; an estimate
  over `leverArmLimit` (25 cm) is not used. The log says which r was used and from where.
- Neither: as until 5 Dec; byte-identical to before (room1, seed 0).

Full pass, standard otherwise (loop closing and whole fit), SE3 ATE in cm, 5 seeds:

| | left out | known | estimated | estimate (cm, median of seeds) | calibration (cm) |
|---|---|---|---|---|---|
| EuRoC MH_01 | 8.5 | **6.01** | 6.28 | 6.5, -1.5, 0.1 | 6.5, -2.1, -0.8 |
| EuRoC V1_01 | 3.9 | **3.62** | 4.59 | 5.9, -0.4, 1.7 | 6.5, -2.1, -0.8 |
| TUM-VI room1 | 7.33 | **4.32** | **4.31** | 4.6, -5.4, -6.5 | 4.7, -4.7, -6.8 |

Known is best on all three and matches the test on moved data exactly (6.01, 3.62, 4.32). The
estimate is good on MH_01 and room1 (within 1 cm of the calibration) and 2.6 cm off on V1_01,
where it is 0.7 cm worse than leaving the lever arm out; together 19.7 cm left out against
15.2 estimated. Seeds agree within 1 cm.

Phones (no ground truth; ARKit as information, 3 seeds): the estimate is not yet steady. Three
recordings of one iPhone 17 Pro gave (3.2, -0.4, -1.8), (7.8, -0.5, -3.0) and (2.4, 0.3, -2.1)
cm; 9559 (model not stored) (2.5, -0.4, -1.6); the iPhone SE 76f5 (6.6, -1.1, 2.7). From ARKit,
left out against estimated: 74f9 17.5 / 16.5, 5027 16.6 / 19.7, 7714 5.9 / 5.8, 9559 6.6 / 7.2,
76f5 5.2 / 4.5 cm (mean 10.4 / 10.7). ARKit itself models its lever arm.

**Decision.** By the user's rule (defaults as good as measured against real ground truth),
`estimateLeverArm` is on by default; the setting's finding says "depends", and its text gives
the numbers above, the V1_01 loss and the unsteady phone estimate. A known offset, where there
is one, is better still: for a phone model it could come from the median of the estimates of
many recordings (the three 17 Pro ones: 3.2, -0.4, -2.1 cm), or from a calibration (Kalibr).
Not done: the lever arm in the live chain (the preview's alignment and odometry), and r as
unknowns of the whole fit itself, which sees the whole recording at once and may estimate it
better than the 60 s pieces.

**Consequence.** The drift of the live chain is answered by what the pass already has. Next:
whether loop closing and the whole fit become the standard of the pass (user's decision; on
the phones the whole fit was judged against ARKit until now), the same on TUM-VI once the
checks have the fisheye model, and map reuse in the live chain (survey candidate 11).

## The survey's cheap candidates, measured (4 Dec 2026, night)

**Question.** The user asked to build the five cheap candidates of `OWN_VIO_SURVEY.md`
after fixing ADVIO's lens: a geometric gate in the tracker, points accepted by depth
uncertainty, the camera-IMU lever arm, accelerometer equations weighted by their noise with
shorter spans, and a camera delay that depends on exposure. Each became a switch, off by
default, measured on the usual 13 recordings (live chain 8 x 5 seeds, full pass 5 x 3 seeds).
With every switch off, the outputs are the same to the byte as before on all 13.

**What was built.**
- *Geometric gate* (`LiveTracker.geometricGate`, px at 240 rows; 0 off). After the median
  gate, the rays of a point in two frames, with the turn from the gyro, span a plane that
  must contain the direction of motion; two points give that direction (2-point RANSAC, 40
  draws, as VINS, OpenVINS and Kimera do). Points farther than the threshold from the best
  plane are dropped; nothing if fewer than 8 points or the best plane holds under half.
- *Point by depth uncertainty* (`OdometryConfig.triUncertaintyPx`; 0 off). Instead of the
  2 deg angle, a triangulated point is kept when 3 / sqrt(lambda_min(H)) < 0.85 x its
  smallest depth, H = sum (I - d d^T) / (z^2 sigma^2) over its rays (OKVIS2). For two rays
  that is about five sigma of angle: 3.5 px is 2 deg, 2.6 px 1.5 deg.
- *Lever arm* (`InertialAlignConfig.leverArm`). The accelerometer sits r from the camera, so
  it moves by R(t) r more. r enters the alignment's stencils as three linear unknowns with
  the second difference of the known rotations as coefficient, also in the gap-velocity and
  still equations, under a prior of 10 cm about zero; paths carried by the accelerometer
  through a gap are turned back to the camera. Not in the whole fit: there r would enter
  every preintegrated factor and its derivatives (well over 100 lines in the solver), which
  the alignment's result does not justify yet.
- *Accelerometer equations* (`InertialAlignConfig.shortSpan`, `stencilVisualSigma`). An
  extra stencil of half-width 0.25 s, so a map of half a second gets scale equations of its
  own (on ADVIO 443 to 1203 stencils); and each stencil weighted by
  sigma^2 = visual^2 + n^2 x 2/3 x T^3 (the second difference of twice-integrated white
  accelerometer noise n = 0.016 m/s^2/sqrt(Hz) over half-width T) instead of 1 cm for all.
- *Camera delay by exposure*: tested on existing recordings first (`eval/exposure_delay`).
  The one usable pair goes the other way from the model and lies within its uncertainty;
  not built.

**Result** (`eval/survey_candidates/`; chance is about +-0.2 cm live, +-0.6 cm full pass,
from the spread of the three gate thresholds):

| switch | live chain mean / worst seed, cm | full pass, cm |
|---|---|---|
| all off | 4.36 / 5.31 | 23.27 |
| geometric gate 0.5 / 1 / 2 px | 4.23 / 4.76, 4.55 / 5.59, 4.23 / 5.26 | 23.78, 22.97, 23.90 |
| depth uncertainty 3.5 / 2.6 px | 4.30 / 5.02, 4.33 / 5.02 | 23.27, 23.86 |
| lever arm | 4.37 / 5.33 | 23.89 |
| extra 0.25 s stencil | 4.25 / 5.37 | 25.26 |
| weighted stencils 10 / 5 / 2.5 / 1 mm | 4.23 / 5.11, 4.14 / 4.98, 4.09 / 4.92, 4.07 / 4.90 | 23.48, 23.25, 23.25, 23.27 |
| both, 5 mm | 4.17 / 5.29 | 26.85 |

- Gate and depth uncertainty: within chance, no trend with the threshold. Our median gate
  with the gyro prediction already removes what the plane test would; the 2 deg angle and
  its uncertainty form keep nearly the same points (U-shaped optimum of 1 Dec).
- The shorter stencil hurts the full pass (two dim recordings 9.5 to 11.9 and 37 to 43 cm):
  stencils of half a second are dominated by the visual noise of the positions and pull
  the scale with it.
- Weighting by the accelerometer noise is the one that helps. The live chain improves steadily
  as the visual part shrinks and levels off below 2.5 mm (4.36 to 4.07 cm, worst seed 5.31 to
  4.90); with a small visual part the weight goes as T^-1.5, so the 0.5 s stencils count 2.8
  times the 1 s ones. Checked on five new seeds (5-9) of the three long recordings: 8.83 to
  8.10 cm; ADVIO 15 and 76f5 better in all five paired seeds, 9559 the same; the object scans
  do not change. Full pass level (23.27 both): 74f9 37.2 to 35.4, 77140 9.5 to 10.6 cm. Stays
  off by default; the first candidate for the live chain's standard.

**The lever arm measures itself.** The path does not get better, but the estimate is
right: on ADVIO 15 the fit gives (0.082, 0.021, 0.000) m, 8.4 cm (seed spread 0.4-0.7 cm),
and ADVIO's Kalibr file puts the IMU at (0.076, 0.009, -0.006) m, 7.6 cm, in the same frame;
1.5 cm apart, without the calibration being given. On the phone recordings it comes out at
3 to 11 cm, steady across seeds within one recording but different between recordings, so
there it also takes up other errors. For the report: the accelerometer equations are
consistent enough to recover a 7.6 cm offset, and the 5-11 cm the whole fit stays from ARKit
are not explained by the missing lever arm in the alignment.

**Candidate 6, a test before a scale is trusted** (`LiveOdometryConfig.scaleCertainty`; 0
off). The alignment now reports how sure the motion makes each map's scale: the standard
deviation of its first, linear fit's constant scale, relative to the value (diagonal of H^-1
times the misfit per row; Cerezo, Lee & Civera 2025 do it by singular values). Reported only,
so every result stays the same. With the switch on, the live chain fits after 1.5 s of located
path instead of 4 s, needs 10 equations instead of 40, and takes a scale only when it is known
to the threshold. Over all accepted live fits the uncertainty tracks the error against the
final scale, loosely (under 1 %: median error 2.4 %; 3-5 %: 6.2 %). On the eight recordings,
5 seeds (the stored path is the same to the byte in all 40 runs: it comes from the final fit,
so only what is shown while recording changes):

| threshold | first scale, median | live scales against the final one, median / p90 | first scale's error, median / p90 | runs without a scale |
|---|---|---|---|---|
| off | 6.0 s | 2.8 / 8.2 % | 2.4 / 16.6 % | 0 |
| 5 % | 3.5 s | 2.8 / 8.5 % | 4.1 / 20.3 % | 0 |
| 3 % | 3.5 s | 2.5 / 7.9 % | 4.1 / 12.2 % | 0 |
| 2 % | 3.5 s | 2.0 / 6.6 % | 3.1 / 8.4 % | 4 of 40 |

At 3 % the scale appears 2.5 s earlier at about the same quality; at 2 % some recordings
never get one. Off by default; a candidate for the live display, judged against our own final
scale (no ground truth for the live scale on these recordings).

**Settings.** Gate and depth uncertainty have a row each in the app's settings (Points,
Path) with what was measured; the alignment's switches are reachable in the Mac checks
(`lever=1`, `shortSpan=`, `stencilVis=`) and not in the app, since the alignment's
configuration is not part of the recording pass's.

## The whole fit's progress line and Stop (5 Dec 2026)

Asked for by the app phase. The page's progress stood still at
the end of a run while the whole fit ran, which is most of the time after the tracking (phone
recording 74f9907916 on the Mac: 19.1 s of 19.9 s; TUM-VI room1 with its fisheye lens: 46 s of
54 s; a simulator run of 77140aa721: 88.9 s of 647.7 s, of which the
video decoding in software took 553.6 s, and 52.6 s on the Mac). Stop did not reach the fit.

What changed:

- `WholeFitConfig.onRound` (Odometry/WholeFit.swift): called before each round with the round
  and the number of rounds; false ends the fit there, with no result
  (`WholeFitResult.stopped`, and `refineWithWholeFit` returns nil).
- `finishRecordingPass` / `runRecordingPass` take a `stage` line: "fitting the whole recording,
  round k of 4", then, if loop closing found places seen twice, "fitting again with the places
  seen twice, round k of 2"; nil when the fit is over. A Stop during the fit ends the pass with
  `RecordingPassError.stopped` at the next round (a round takes about 1 to 10 s on the Mac).
- The run's share after the tracking follows the time: readout scan 0.90-0.91, odometry to
  0.92, the fit's rounds 0.92-1 (the loop fit's 2 rounds counted when it may come). Until
  then the scan and odometry went to 0.94/0.98 and the fit had none.
- The page (Views/SessionDetail.swift, through `ResultDisplay.show(stage:engine:)` and
  `RecordingPassRunner.start(stage:)` in Guidance/MapView.swift) shows "Computing the full
  result: 97 %, fitting the whole recording, round 3 of 4." for the first run; the runs beside
  it (second frame rate, variants) give no line.

Checks: `final_check` before and after on room1 (fisheye, with the loop fit), EuRoC MH_01 and
74f9907916: trajectories byte-identical, logs differ only in the timings. A test caller
(scratch) printed the lines and shares on room1 and stopped once at round 3 of the first fit
and once at round 1 of the second; both ended in `stopped` at that round. PhoneVIO simulator
build succeeded.

Not done: running the fit at a lower priority (`.utility`), which was
suggested to keep the screen and a following ORB-SLAM3 run responsive. The screen's main
thread already outranks the pass's `.userInitiated` queue, the result page runs one engine
after the other, and on the iPhone `.utility` work tends to go to the efficiency cores, which
would make the person wait longer for the result they are watching. Measure on the phone first
if it is wanted.

## What other VIO systems and papers do that ours does not (4 Dec 2026, night)

**Question.** The user decided on 4 Dec that the app keeps the name PhoneVIO and our own
odometry gets a name of its own, and asked first to look through the other implementations
and the papers for what our method has not taken into account.

**How.** The pipeline was split into twelve building blocks with their defaults and the list
of what had already failed with its measured reason (`results/vio_survey_2026-12-04/BRIEFING.md`).
Seven agents read code at fixed commits (VINS-Mono/Fusion/Mobile; OpenVINS, MSCKF-VIO, R-VIO,
LARVIO; Basalt, OKVIS2, Kimera; HybVIO, DM-VIO, SVO Pro, ROVIO) or papers on three topics
(sensors and timing; initialisation, scale and IMU; front end, low light, losses and loops).
Each claim carries a file and line or an arXiv id/DOI; numbers only from text read. Merged
list: `OWN_VIO_SURVEY.md`; the reports in `results/vio_survey_2026-12-04/` (outside git).

**Result.** 24 candidates, nothing built. Two findings were checked against the sources
because they touch numbers we already have:
- ADVIO's own calibration has k1 0.0366, k2 0.0803 (sequences 13-17): 24.6 px at a corner of
  the 1280 x 720 frame, 8.2 px at our 240 rows, against an inlier limit of 1 px. Our importer
  and the ORB-SLAM3 configs for advio-15 use no distortion. Every ADVIO number so far was
  computed with an uncorrected lens (`OPEN_ITEMS.md`, "ADVIO's lens"). "Lens distortion did not help"
  (1 Dec night) was measured on the 17 Pro and the SE, where it is about 2 px.
- The same file puts the camera 7.6 cm from the IMU. Our model has no lever arm, the term
  named on 2 Dec as a suspect for the 5-11 cm the whole fit stays from ARKit.

Three ideas came from several sources independently: a geometric gate in the Swift tracker
(five sources; our median gate was never compared with one); accepting a point by its depth
uncertainty instead of the fixed 2 deg (OKVIS2, SVO), aimed at the 280 tracks just short of
the angle at the 17 Pro loss; and weights in the whole fit from the misfit reached rather than
from assumed noise (DM-VIO, Ovrén & Forssén), a different angle from the per-frame weights by
brightness that failed on 2 Dec.

**For the report.** The literature supports loose coupling (He et al. CVPR 2023: loose 0.15
against tight 0.23 scale RMSE; ORB-SLAM3 refines scale separately every 10 s). No surveyed
system does more on loss of tracking than ours; Basalt, OKVIS2 and Kimera never lose a map
only because the accelerometer is in the window, and all three initialise from rest. Our
camera delay (0.2 ms) is as accurate as the best published online methods, and our readout
of 2-4 ms is about a tenth of the classic rolling-shutter phones', which explains why the
correction changes nothing. VINS's paper and code differ in six places; cite with care.


## Renamed to PocketVIO (4 Dec 2026)

*Since 7 Dec 2026 the name is PhoneVIO, everywhere ("Project structure cleaned up"); below, the
names are written as they are today, the step itself was to PocketVIO.*

Decided (user, 3 Dec 2026): the name "PocketVIO" for the app and the repositories (and, until
5 Dec, for our own method; "The method's name"). "ORB-SLAM4" was ruled out: not ours to claim,
our tracker is Lucas-Kanade, and loop closing was off by default then. Planned (3 Dec): the repositories, the command and the Python package from `phone2vio` to the
new name (done 7 Dec as `phonevio`). The keys of stored settings and results stay as they are.

Changed on 4 Dec (user): the bundle identifier changes too, to `io.github.benejung.phonevio`
(`io.github.benejung.phonevio.debug` for the debug target). The phone therefore sees a new
app: the recordings of the old app stay in the old app, so export them before deleting it.

Step 1, done on 4 Dec: display name, icon (Icon Composer file), bundle identifiers, Xcode
target, scheme, product and module `PhoneVIO`, the settings group and every text naming our
own method, the time markers and the ROS 2 bridge's names; results identical. Step 2 (folders,
project and workspace files, script paths, then repositories, command and package):
`OPEN_ITEMS.md`, "The app's name inside its repository".

## The method's name (5 Dec 2026)

Question: what our own method is called, now that the app's name (then PocketVIO) is the app's alone.

Decided (user, 5 Dec 2026): the method is called **Our VIO** (in code the
prefix `OurVIO`). In the app: `MethodNames.own` (Odometry/ResultExport.swift) is "Our VIO";
UserDefaults keys, file names and the values the Python reads (timing.json's "engine": "own",
summary.json keys) do not change.

Later the same day (user): the app
kept "PocketVIO" although an unrelated Android VIO project uses the name on GitHub
(`Artemarius/pocketvio-app`, 1.0.0 of 10 Nov 2026); no registered mark found. Considered and
not taken for the app: TascaVIO, PouchVIO, HandyVIO, VIOnow, PicoVIO (close to the VR brand
PICO, registered in class 9).

## Recording without ARKit (5 Dec 2026)

**Question.** The user, 5 Dec: the app must be able to record without ARKit, so that the
pipeline can later be carried to other languages (and phones) without ARKit's help. Decided in
the same conversation:
- ARKit is kept, as an option, and stays the default. Its recordings must stay byte-identical to
  today's: same files, same columns, same values, no new files.
- One camera first (the rear wide camera) and a probe page that lists what the phone's cameras
  can do. Recording with several cameras ("Multi-camera recording: design" below) comes only after the probe page has run
  on the user's phone.
- The test phone is an iPhone Pro with LiDAR.
- The new Swift files may be added to `project.pbxproj` by a script. This is the second exception
  to "the Xcode project is not edited", after the one of 4 Dec for the app phase. As there: a
  backup copy first, proven by a build.

**What was checked first.** Which files touch ARKit, outside OrbSlamSwift*: the recording screen
(it owned the `ARSession`), `DatasetEncoder`, `OdometryEncoder`, `DistortionEncoder`, `IMUEncoder`
(only the import), `PrerollRecorder`, `CameraRenderer`, `CameraControl`, `LiveGuidance` (with
the camera tap) and the settings page. `DepthEncoder`, `ConfidenceEncoder`, `VideoEncoder` and
`UprightVideo` take pixel buffers and did not. Readers of a recording:
- Every reader in the app takes `odometry.csv` by column name (`readNumberTable`,
  `GrowingTable`). The tracker, both passes and the during-recording trackers use only
  `timestamp, frame, fx, fy, cx, cy`.
- ARKit's poses are read in one place (`readArkitPath`), which already returned nil without the
  columns.
- The whole fit's LiDAR term needs depth and confidence pictures.
- `ResultEngine.available` always offered the ARKit engine.
- In Python, `load_stray` read `x … qw` unconditionally (a KeyError without them).
- A folder with `frames.csv` and `imu.csv` is claimed by the MARS importer, so a recording
  without ARKit must never contain `frames.csv`.

**Reasoning.**
- *One interface of buffers, not of ARFrames.* Everything downstream gets a `CameraFrame` and
  keeps only pixel buffers. ARKit's pose rides along in it as the same `simd_float4x4`, so the
  text written in ARKit mode comes from the same value through the same expression.
- *The recording format is the contract.* An implementation in another language reads or writes
  files, not ARKit. So the new mode writes the same files wherever it can, and states what is
  missing instead of filling it in. Above all, it writes **no pose of any kind**: an identity or
  zero pose would sooner or later be read as a reference. Python's `ref_poses` is None, the app
  shows no ARKit path, and options that need one say that they need a recording made with ARKit.
- *Clock.* `ARFrame.timestamp` and Core Motion are both host-clock seconds. A sample buffer's
  presentation time is on the capture session's `synchronizationClock`. It is converted to the
  host clock (`FrameDisplay.hostSeconds`, `CMSyncConvertTime`), so `imu.csv` is unchanged and
  rows still pair with IMU samples as before.
- *Picture.* The buffers are in sensor orientation (landscape, no rotation, no mirroring), as
  ARKit's `capturedImage` is, so the upright video, the intrinsics and the renderer's turn stay
  valid. Video stabilisation is off, because it crops and warps every frame (`RECORDING.md`).
  The default format is the one closest to ARKit's 1920 x 1440 at 60, so the video size, the
  tracker's rows and the preroll pieces stay the same.
- *Video times.* They stay "camera frame counter / 60 s" in both modes (same `VideoEncoder`); the
  true times are in `odometry.csv`. At 30 frames a second a camera-only video therefore plays at
  twice the speed. Readers convert with 60/rate (the review found the result page's
  video-to-map link did not; fixed).

What ARKit gives that the camera-only mode does not have:
1. **Its pose of every frame.** It is the reference for the ARKit page, "Against ARKit", "ARKit
   as reference" (own and ORB-SLAM3) and the whole fit's ARKit start. A camera-only recording
   can be judged only by ground truth or the return to the start, which is the judge preferred
   since 4 Dec anyway.
2. **Fused depth.** ARKit's `sceneDepth` combines LiDAR and camera: 256 x 192, one per frame, at
   the frame rate, with a confidence of 0 to 2 for each pixel. The camera-only mode gets the raw
   LiDAR depth from the LiDAR depth camera (`AVCaptureDepthDataOutput`, filtering off, so holes
   stay holes). It comes in the size of the depth format, possibly at a lower rate than the
   video, so some frames have no depth. It has only flags for the whole picture (accuracy,
   quality, filtered) and no confidence per pixel. So `confidence/` is not written (none is made
   up), and the whole fit's LiDAR term, which needs confidence, is not offered for such a
   recording.
3. **ARKit's internal camera-IMU handling.** ARKit applies the factory rotation, lever arm and
   time offset between camera and IMU inside its tracking. It also runs the camera itself (its
   own formats, autofocus and auto exposure unless configured). Our pipeline never read any of
   this (it estimates its own camera delay and works without a calibration step), so nothing
   downstream loses an input. Whether the converted presentation times sit as close to the IMU
   as `ARFrame.timestamp` does (a few ms since 2 Dec) is the first thing to measure.

In exchange, the camera-only mode can do what ARKit does not offer:
- focus fixed at a lens position from the first frame;
- a manual shutter time and ISO, and exposure compensation;
- white balance held;
- any format and frame rate the camera lists;
- exposure, ISO and lens position written for every frame;
- every chosen and applied setting written into the recording.

**What was built** (a workflow: design, five units on separate files, integration, a review, the
fixes; design and unit results in `results/capture_without_arkit_2026-12-05/`, outside git):
- **Interface** (`Helpers/FrameSource.swift`):
  - `FrameSource`: kind, delegate, isAvailable, format, captureDevice, start, stop,
    displayTransform, captureInfo.
  - `CameraFrame`: a 420f image in sensor orientation; the host-clock time; intrinsics in pixels
    of the image; exposure, ISO and lens position when known; depth; the ARKit pose (ARKit only);
    the distortion centre and lookup table.
  - `FrameDepth` and `FrameSourceFormat`.
  - `FrameSourceDelegate`, always called on the main thread.
  - `CaptureSourceKind` (key `"CaptureSource"`; missing or unknown means ARKit).
  - `FrameDisplay`: the picture's turn without ARKit, and the clock conversion.
- **ARKit source** (`Helpers/ArkitFrameSource.swift`): the only file on the recording path that
  imports ARKit. It delivers the same frames in the same order on the main thread.
- **Camera-only source** (`Helpers/DirectFrameSource.swift`, `Helpers/DirectCameraSettings.swift`):
  - `AVCaptureSession` with the `.inputPriority` preset on the rear wide camera, or on the LiDAR
    depth camera when depth is on. Without LiDAR, or when the LiDAR camera has no 420f format
    with depth, it falls back to the wide camera without depth and adds a note.
  - Format rule: exact size, else the same aspect ratio and then the nearest pixel count; then a
    range containing the chosen rate, not binned, the higher top rate.
  - The connection is set up after the format: stabilisation off, rotation 0, mirroring off,
    intrinsic-matrix delivery on.
  - Intrinsics come from the buffer's attachment, else from the depth calibration (scaled as a
    centred crop), else from the field of view. Exposure and ISO come from Exif, else from the
    device. Each source used is counted.
  - Depth is synchronised with the video (`AVCaptureDataOutputSynchronizer`) and converted to
    Float32 metres.
  - At most two frames are in flight to the main thread; drops are counted.
  - A runtime error restarts the session once. Interruptions (with their reason) and thermal
    pressure changes are written as notes; the frame rate stays fixed.
- **Downstream:** the encoders, the preroll, the renderer, live guidance, the camera tap and
  `CameraControl` take `CameraFrame`, and none of them imports ARKit. In camera-only mode
  `CameraControl` holds focus and/or white balance at the record button if so chosen, never
  exposure.
- **Settings:** a first section "Camera" with "Recorded with" (ARKit / Camera only).
  - With ARKit, the old section is shown unchanged.
  - With Camera only, the rows format, frame rate, focus (held at the record button / automatic /
    fixed lens position), exposure (automatic / automatic, limited / manual shutter and ISO, plus
    compensation), white balance (automatic / held at the record button) and LiDAR depth.
  - New keys: `DirectFocusMode`, `DirectLensPosition`, `DirectExposureMode`,
    `DirectExposureDuration`, `DirectISO`, `DirectExposureBias`, `DirectWhiteBalanceMode`,
    `DirectFormatWidth`, `DirectFormatHeight`, `DirectFrameRate`.
  - Reused with their meaning unchanged: `RecordLidarDepth`, `RecordDepthCompressed`,
    `MaxExposure`.
- **Probe page:** Settings, Experiments, "Cameras of this phone" (`Views/CameraProbeView.swift`).
  - Every capture device, front and back, with all its formats: size, rate ranges, depth
    formats, HDR, exposure and ISO ranges, custom lens position, field of view, binning,
    stabilisation modes.
  - The multi-camera sets, with `hardwareCost` and `systemPressureCost` on a button (it
    configures the cameras but never starts them).
  - The factory extrinsics between cameras.
  - ARKit's video formats with their camera type, and whether there is LiDAR.
  - What the camera-only mode would choose now.
  - Everything as JSON to share or copy.
- **Readers:** `RecordingCapture` and `ResultEngine.available(for:)`.
  - Without an ARKit path, no ARKit engine is offered, and the row "ARKit as reference: not
    possible" appears.
  - Labels say "needs a recording made with ARKit" or "needs LiDAR depth recorded with ARKit".
  - The recording card says "Recorded with: Camera only (no ARKit path)".
  - The export README describes each mode.
  - The video-to-map link works at rates other than 60.
- **Python:**
  - `load_stray` reads both modes. `source` is `"phonevio-direct"`, `ref_poses` is None, and
    exposure and ISO are read per frame.
  - `capture.json` goes into the notes; dropped frames become import warnings.
  - Six tests in `tests/test_direct_capture.py`.
  - `docs/RECORDING_FORMAT.md` describes both modes, language-neutrally.
- **Xcode project:** five files added to the targets `PhoneVIO` and `PhoneVIO debug`
  (`FrameSource.swift` had not been in the project either), by script, +30 lines. Backup in
  `results/capture_without_arkit_2026-12-05/project.pbxproj.backup`.

**The format** (details in `RECORDING_FORMAT.md`).
- **Telling the modes apart:** ARKit poses exist only if `odometry.csv` has all of
  `x y z qx qy qz qw` and there is no `capture.json` with `"source": "direct"`.
- **ARKit mode:** as before, with no `capture.json` and no `depth.csv`.
- **Camera-only mode:**
  - `odometry.csv` with the header `timestamp, frame, fx, fy, cx, cy, distortion_center_x,
    distortion_center_y, exposure_s, iso, lens_position`. There are no pose columns, and unknown
    cells are left empty.
  - `capture.json` holds the source, device, format, chosen `settings`, `applied` values,
    per-frame sources, counts, notes and the recording's video size and frames. It is written at
    the start and again at the end.
  - With depth: `depth/` with raw LiDAR depth, and `depth.csv` (`frame, timestamp,
    depth_timestamp, accuracy_absolute, quality_high, filtered`).
  - `distortion/` and the distortion centre only on frames that have a depth picture of their
    own.
  - Never `confidence/` and never `frames.csv`.
  - `imu.csv`, `camera_matrix.csv`, `camera.csv`, `guidance.csv`, `marks.csv` and the preroll
    keep their format.

**Review** (capture with AVFoundation, readers and format, settings and probe page): 14
findings, all fixed, none rejected.
- **Two bugs.** The video-to-map link was wrong away from 60 frames a second. The preset labels
  in the advanced settings still used the old wording.
- **The risks:**
  - the connection was set up before the format;
  - intrinsics of a 16:9 picture were scaled as a stretch instead of a crop;
  - a LiDAR camera without a 420f depth format would have blocked recording;
  - the thermal state was not visible;
  - the final `capture.json` was lost when the screen was left during the wrap-up;
  - the chosen rate ranked below "not binned".
- **Smaller ones:** a false range note from a Float round trip; limits not refreshed on a rate
  change; the shutter list built for the stored rate rather than the real one; the LiDAR check
  ran on every redraw.

**Checked.**
- **Builds:** the simulator (Debug and Release) and the device (Debug, unsigned) built, with no
  errors and no warnings in the new files. Simulator and device built again after the fixes.
- **Typecheck:** each unit typechecked the whole module against the real files of the others.
- **Readers:** a Mac harness on fixture folders passed 47 checks (camera-only with and without
  depth, ARKit with and without depth, pose columns together with "direct", neither). The
  export README of an ARKit recording is byte-identical to before (`cmp`).
- **Python:** 55 tests pass (6 new) and ruff is clean. ARKit recordings import exactly as
  before: the old and the new `stray.py` side by side on 1b44435d50, 9559250e9a, ae44866562
  (with its two preroll pieces) and 77140aa721 gave every field of the `Recording` equal.
- **ARKit byte identity, argued from the code file by file:** every value comes from the same
  ARFrame property through the same expression, in the same order, on the same thread. The one
  difference is in no file: a new ARSession is made each time the recording screen opens,
  instead of the same one being run again.
- **ARKit imports:** outside OrbSlamSwift*, ARKit is imported only by `ArkitFrameSource.swift`,
  the settings page (the device check for scene depth) and the probe page (ARKit's format
  list).

**Not verified.** The simulator has no camera and no ARKit, so nothing was recorded. What is
untested:
- ARKit-mode byte identity on a real recording;
- the whole camera-only capture: the clock conversion, the intrinsics attachment being present,
  Exif exposure, the depth rate and synchronisation, focus and white balance held, the
  connection after the format, the thermal notes.

The formula given for the lens distortion lookup table in `RECORDING_FORMAT.md` was written from
Apple's sample code as remembered and is to be checked against the documentation. The checklist
for the phone is `results/capture_without_arkit_2026-12-05/PHONE_TEST.md`.

**Open.**
- **Optical stabilisation.** `preferredVideoStabilizationMode = .off` switches off the
  electronic stabilisation of the video connection (cropping and warping). Whether the wide
  camera's optical stabilisation keeps moving the lens or the sensor during video is unknown.
  - No switch for video was found in AVFoundation's public API; the stabilisation switches that
    exist concern still photos.
  - Apple does not say whether optical stabilisation is active in video with stabilisation off,
    nor whether the per-frame intrinsic matrix follows the shift.
  - ARKit recordings have the same unknown.
  - If it moves, the principal point moves with the hand by some pixels against the gyro, and
    our model has no term for that.
  - To look at on the phone: whether `cx`, `cy` in `odometry.csv` move from frame to frame, and
    the whole fit's misfit on paired recordings.
- **Mac check scripts.** `Odometry/ArkitReference.swift`, `MapView.swift` and `RecordingPass.swift`
  now use types from `Helpers/FrameSource.swift`, so the Mac check scripts that compile them must
  add that file:
  - `orbslam_check/build.sh`;
  - `semilive_check/build.sh` and `build_digest.sh`;
  - the build lines of live_check, vio_check, whole_fit, final_check, reference_check,
    depth_d16z_check and map_render.

  `export_check` is not affected. Not changed here.
- **Info.plist.** `UIRequiredDeviceCapabilities` still lists `arkit`, so a phone without ARKit
  cannot install the app even though the camera-only mode would run on it. Left as it is; still to be decided.
- **Format rule.** The format rule (the rate before binning) and the default format are to be
  checked against the probe page's JSON from the iPhone Pro.
- **Small options.** Two optional changes in the recording screen: the half-rate lane by
  source, and the engines of the recording. Both are harmless as they are.
- **Rename.** The rename of folders and the Xcode project (step 2) has to take into account
  that `project.pbxproj` changed (five files added).
- **Multi-camera recording** (`OPEN_ITEMS.md`, "Recording with several cameras"; design below),
  after the probe page's JSON.

### Multi-camera recording: design (4-5 Dec)

Asked for by the user on 4 Dec: wide + ultrawide ("stereo"), all three rear cameras ("trio"),
or the raw ultrawide as a fisheye. Designed, not built; the single-camera mode and the probe
page above are its first step.

**Why not with ARKit.** World tracking cannot be given a camera and never offers the ultrawide
as a video format; recording the ultrawide next to ARKit "is not possible at this time" (Apple
engineer), and a second capture session beside ARKit gives errors, dropped frames and frozen
video (developer reports). Apple developer forum threads 831657, 719837, 712533.

**Design.** A recording mode of its own on `AVCaptureMultiCamSession`, behind a switch:
- the constituent cameras of `.builtInDualWideCamera` (wide + ultrawide) or
  `.builtInTripleCamera` (+ telephoto); which sets a phone allows from
  `supportedMultiCamDeviceSets`, within `hardwareCost` <= 1 (each extra camera costs resolution
  or frame rate);
- the raw ultrawide (about 120 deg) with `isGeometricDistortionCorrectionEnabled = false`, for
  the KannalaBrandt8 fisheye model;
- intrinsics per frame (`isCameraIntrinsicMatrixDeliveryEnabled`); camera-to-camera extrinsics
  from the factory (`AVCaptureDevice.extrinsicMatrix(from:to:)`), and properly with Kalibr
  (camera to camera, camera to IMU, distortion);
- cameras and Core Motion on the same host clock. Remembered, not verified: Apple said the
  constituent cameras of one virtual device are taken in sync; the first recording checks this
  from the timestamps (the probe page cannot, it never starts a session);
- odometry: ORB-SLAM3 stereo-inertial with wide + ultrawide, or the ultrawide alone + IMU as a
  cheap first test.

The frame-source interface is where such a source plugs in. Its `CameraFrame` carries one
picture, so a second camera needs a second picture (and its intrinsics) in the frame, or a
second stream. A second camera adds its own files to the recording format; existing formats and
keys stay as they are.

**Costs.** The baseline is only 1-2 cm, so stereo depth is weak beyond arm's length; the gain is
expected mostly from the wide field of view (more points, steadier in turns). The mode has no
ARKit path to compare with and no LiDAR depth, so for evaluation the same route is recorded in
both modes. Without ARKit the camera-to-IMU calibration that ARKit holds internally is ours to
measure (Kalibr, time offset, readout time).

**Not usable.** The two front cameras of iPhone Duo lie on the two halves of the hinge, so their
distance changes with the fold (Apple tech talk "Build a great camera experience for iPhone
Duo"; its camera APIs, `AVCaptureDeviceDirectionCoordinator` and the virtual front camera,
concern the front cameras, not ARKit). Its rear cameras are not documented yet.

**Odometry side, ready.** The ORB-SLAM3 port has the stereo, stereo-inertial and two-fisheye
paths (KannalaBrandt8 with lapping areas, rectification; items E1 to E5 and E11 of the app's
`PhoneVIO/OrbSlamSwift/README.md`), checked against the C++ ("How the port is checked"
there).

**Next.** Run the probe page on an iPhone Pro with LiDAR (measure the hardware cost), share the
JSON into `results/capture_without_arkit_2026-12-05/`; from it: which sets the phone allows, at
what cost, resolution and rate, whether the ultrawide gives a raw format, whether the default
format rule holds. Then decide on stereo or trio and build the source; its first recording
measures the timestamp spread between the cameras.

### Could our pipeline do without ARKit? (4 Dec)

The user's question, asked with the multi-camera one; answered from what is known, nothing
measured for it.
- *Not ARKit's alone:* per-frame intrinsics (`isCameraIntrinsicMatrixDeliveryEnabled`), LiDAR
  depth (`.builtInLiDARDepthCamera`, iOS 15.4 on), a lens model with the depth data
  (`AVCameraCalibrationData.lensDistortionLookupTable`), the IMU from Core Motion on the same
  clock: a recording mode on AVFoundation keeps all of these.
- *ARKit's alone:* its tracking (Apple's tuned visual-inertial fusion, with LiDAR on the Pro
  phones), the factory camera-IMU rotation, lever arm and time offset, relocalisation and the
  world map. These we must estimate ourselves; we already do for the delay (0.2 ms, as good as
  the best published online methods, `OWN_VIO_SURVEY.md`), the lever arm comes out right on
  ADVIO (8.4 against 7.6 cm, "ADVIO's lens"), and since 5 Dec the camera-IMU rotation can be
  estimated from the recording too ("Our VIO's Swift code in the app ..." below; not yet trusted
  on any hand-held recording).
- *Where we stand:* ORB-SLAM3 and Our VIO stay 4-10 cm from ARKit in good light and are far off
  in the dark (37-58 cm on 74f9 and 5027), so not as good live in general. Better is possible
  where ARKit cannot go: a fit over the whole recording uses later frames (ARKit is causal), and
  a recording mode of our own can use the ultrawide (above) or fix the exposure. Whether we are
  better anywhere cannot be shown while ARKit is the only judge (`OPEN_ITEMS.md`, "Refining
  ARKit's path"); the judge since 4 Dec is real ground truth and the return to the start.

## Our VIO's Swift code in the app, and the camera's rotation from the recording (5 Dec 2026)

- **Where the code is.** The app's Our VIO Swift code (tracker, odometry, alignment, live
  odometry, loop closing, whole fit, the pass) is in `app/PhoneVIO/PhoneVIO/OurVIO/` and
  compiled into the app target; the tracker's Metal kernel is in the app target as before. The
  code is copied in from its own source by `app/PhoneVIO/scripts/import_our_vio.sh <source
  folder>`; a change to the method is made there and copied in again. What reads the recording,
  the settings pages and their keys, the result pages and export stay in the app.
- **The camera-IMU rotation from the recording.** Until now it came from the iPhone's known
  build. The app can now estimate it from the gyro against the pictures' rotation, with gates on
  its quality (enough pairs of frames, turns about two axes, both halves agreeing, residual), and
  logs its angle to the nominal mounting. It is used only behind a switch per method, off by
  default: "Camera turn from the recording" for Our VIO and for ORB-SLAM3. On EuRoC, where the
  truth is known, it is found to a fraction of a degree; on none of the hand-held iPhone
  recordings is it trusted yet ("Open items", 21).
- **Python.** `src/phonevio/vio/` stays the prototype of 27 Nov (`phonevio run --engine own`)
  and is not developed further here (closed 5 Dec: Python is the prototype of 27 Nov).

## Checks of the plain port against upstream ORB-SLAM3 (7 Dec 2026)

**Question (user).** The app's checks of ORB-SLAM3 (our plain 1:1 Swift port) compared it with an
older C++ build of ORB-SLAM3 that also had guards at the places where the port has its guards. So
where a guard acted, they showed agreement with that build, not with ORB-SLAM3 as published. The
checks must compare with normal upstream ORB-SLAM3 4452a3c.

**What was done.**
- A self-contained build recipe in the app repository, `app/PhoneVIO/scripts/orbslam3_upstream/`
  (README.md there): fetch upstream 4452a3c, copy its sources with only the changes a headless Mac
  build needs (viewer stubs, no atlas save / load because it needs Boost and OpenSSL, glibc's
  `rand()` for DBoW2's RANSAC samples, zero start values for eight `Tracking` members its constructor
  leaves unset, 16 MB thread stacks, the binary vocabulary loader, a C interface for the checks),
  OpenCV 4.10 for macOS, the runner and the 9 example programs for the reference runs. No guards and
  no fixes: where upstream crashes, hangs or reads undefined memory, this build does the same.
- Built into `~/.orbslam3-upstream` (env `ORBSLAM3_UPSTREAM_WORK`), library in 105 s; all checks
  point there by default (`ORBSLAM3_UPSTREAM_WORK` replaced the old variable in 68 files).
- 70 new C++ reference runs (14 mode / sequence pairs x 5, paced, one at a time), all exit 0, and
  every check of `scripts/oss_check` run once except `atlas-files` (the run was stopped there, the user's decision), at most two heavy jobs at a time, with empty C++
  result caches.
- The eight recordings of `runs/` were not on disk that day (not found anywhere on the machine). The
  checks that need them ran on substitutes in the same layout made from EuRoC MH_01 / V1_01 (C++
  trajectories from the plain build, EuRoC's ground truth), 16 EuRoC frames instead of the 16
  recording frames, and 16 TUM fr3 frames for the map check.

**Measured.** Table per check: `app/PhoneVIO/scripts/oss_check/RESULTS_UPSTREAM_2026-12-07.md`.
- Wherever upstream's result is defined it is the same as before: every unit check bit-identical
  or within its stated tolerance (math, lie with 4.07 M values, camera-imu, dbow2, frame,
  keyframe, map, orbmatcher, the geometry solvers, g2o types, the optimizer checks with every one of
  1668 optimizer-visual cases bit-identical, loop closing on 100 dataset cases, the savers, 52,532
  ORB keypoints and 1.69 M FAST keypoints). `system/exact` is identical over whole sequences: RGB-D
  fr1_desk 573 frames, stereo MH_01 3682 frames with byte-identical trajectory files, stereo and
  stereo-inertial V1_01 1000 frames.
- Every difference is a place where a guard or a listed deviation of the port acts:
  - upstream crashes in `Tracking::UpdateFrameIMU` (NULL last keyframe), in the tracking check's
    imu+ mode and in every IMU-initialisation replay of the local-mapping check (with the old build
    those replays crashed only "now and then"), and in `KeyFrame::ChangeParent(NULL)` in one replay;
    the port's guards skip there;
  - undefined reads give upstream values the port replaces by defined ones: the first stereo frame
    reads `mb` before it is set (the tracking check's V1_01 frame 0, 545 against 544 stereo points;
    listed as an open result since before the plain port, now explained: the C++ gives this frame
    different results in different processes), FrameDrawer's unset `N`, and the two-camera reads past
    the end (stereo TUM-VI identical to frame 794; with map dumps written, the C++ itself parts at
    frame 625, so its result depends on what else the process allocates).
- Not explained by a guard: a Swift-only round trip of the atlas files in threads mode (982 words of
  the rebuilt keyframe database differ, every keyframe and map point identical), and a rule of the
  loop-closing check's threads replay that upstream breaks in the same way. Both open.

**Decided.** The checks compare with plain upstream from now on; results before 7 Dec 2026 are
marked as made against the older build (port README, "How the port is checked"). No change to the
port.

**Not checked.** The eight recordings themselves: the two known relocalisation stalls (advio-15
mono+ frame 1164, 9559250e9a mono+ frame 383), the 16-run regression, the semi-live check and the
local-mapping end-to-end check. Not run either: the threads, TSan and locreset phases of
`system/e2e` (Swift only), its RGB-D-inertial case (synthetic data not on disk), the iOS-simulator
part of the OpenCV check (the recipe builds macOS only), `orbslam_check` (not built since 4 Dec).

## Project structure cleaned up (7 Dec 2026)

**Question (user).** Clean up the project: a clear structure, clean CLAUDE.md files and docs, a clean
commit history, and clear what is part of the course project.

**Done.**
- The app's repository folder is `app/PhoneVIO`; inside it the sources are `PhoneVIO/`, the tests
  `PhoneVIOTests/`, the project `PhoneVIO.xcodeproj` (renamed from the Stray Scanner fork's names).
  The workspace is gone (it only wrapped the project once CocoaPods had left); Xcode's unused
  template test is gone. The Core Data model keeps its name `Stray_Scanner`, so the recordings on the
  phones stay readable. Simulator build and test build succeed.
- The remotes of the app: `origin` = BeneJung/phonevio-ios, `upstream` = StrayRobots/scanner.
- The unpushed commits since `origin/main` were rebuilt as themed commits in both repositories
  (code: 5 + this log; app: 6 + the rename); the final trees are unchanged by the rebuild.
- `OPEN_ITEMS.md` rewritten as the current to-do list; `CLAUDE.md` of the app added; stray logs,
  an old patch and a merged worktree removed; old notes moved to `archiv/` in the project folder.
- Checks of the plain port against plain upstream C++: section "Checks of the plain port against
  upstream ORB-SLAM3 (7 Dec 2026)".

- Name: the project is **PhoneVIO** everywhere since 7 Dec: the app (display name, bundle
  identifiers `io.github.benejung.phonevio`, Xcode project and targets, folders), the Python package
  and command `phonevio`, the repositories (renamed on GitHub by the user). PocketVIO was dropped
  because a released Android VIO app has the same name (`Artemarius/pocketvio-app`); "phonevio" was
  free on the App Store, PyPI, npm and crates.io and as a GitHub name (two empty early repos
  "PhoneVIO-V1/V2" exist). Docker image tag and cache folder follow the package name.

**Not checked.** The app was not run on a phone after the rename (OPEN_ITEMS 1). `code/runs` was
already missing before the clean-up (OPEN_ITEMS 4).

## App Store build without ORB-SLAM3 (10 Dec 2026)

The authors of ORB-SLAM3 did not agree to its use in the App Store, so the store upload must not
contain ORB-SLAM3 (our plain 1:1 Swift port) or ORBvoc.bin. Decided on 10 Dec: the code stays
in the app repository, local builds keep ORB-SLAM3, and only the archive for the store leaves it out.
The app has a build configuration Store (copy of Release, `STORE_BUILD`, port files and vocabulary
excluded); the shared scheme archives with it. Calls into the port from outside it are in
`#if !STORE_BUILD`. Both the Store and the normal build compile for the simulator; the Store app
holds no port code and no vocabulary (18 MB). Details: app `docs/APP_STORE.md`, commit cc439b0.
Published under Benedikt's personal Apple Developer account.

## Comparing methods on one recording; the lean app checked (17 Dec 2026)

**Question (user):** a simple local way to compare a recording's result across methods (Our VIO,
ORB-SLAM3, ARKit or ground truth), that keeps working once ORB-SLAM3 leaves the app; and is
the lean app (branch `oscar/app-cleanup` of the app) really bit-identical to the full one?

**Built:** `phonevio compare <recording>` (`src/phonevio/compare.py`, README "Compare methods on
one recording"): runs Our VIO's pass (`final_check`) and upstream C++ ORB-SLAM3 mono-inertial
(native build in `~/.orbslam3-upstream/reference/bin`, else Docker), loads any other
trajectory (`--load name=file`), aligns all to `reference_tum.txt` (ground truth, or ARKit for
phones) and writes one table: SE3/Sim3 ATE, scale, tracked share, maps, runtime. It is
`phonevio bench` for one sequence.

**Measured** (one run each):

| recording | reference | Our VIO pass SE3 / Sim3 [cm], tracked | ORB-SLAM3 C++ SE3 / Sim3 [cm], tracked |
|---|---|---|---|
| EuRoC MH_01 | ground truth | 6.0 / 4.0, 100 % | 9.7 / 3.4, 70 % |
| 77140aa721 | ARKit | 5.8 / 5.8, 100 % | 5.8 / 5.3, 9 % |
| 74f9907916 (dim) | ARKit | 11.9 / 10.9, 100 % | lost from the start, aborts at shutdown (exit -6) |

**The lean app.** `final_check` built from the full app (tag `full-1.0.1-b5`) and from the lean
branch, seed 0, on the 8 phone recordings of `data/raw`: the trajectories are byte-identical on
all 8 once the lean branch's new default `lowAngleBelow = 40` is set back to 0 and the full one
runs with pre-roll off (only ae44866562 has pre-roll). With the lean defaults, against ARKit
(SE3 cm, full → lean): 74f9 11.9 → 19.1, ae44 8.9 → 7.3 (pre-roll and low angle together),
the other six within 0.5. In the app, the lean branch also drops "two rates joined by the light"
(on by default in the full app), which changes the result of recordings with dim stretches that
are less than 20 % dim (77140aa721, ae44866562).

**Decision (user, 17 Dec).** For the submission the lean app, but with the full app's results:
pre-roll and "two rates joined by the light" stay in, `lowAngleBelow` back at 0. Done on the app
branch `lean-submission` (Oscar's `oscar/app-cleanup` with `main` merged in, then those three
put back). Its `final_check` is byte-identical to the full one's on all 8 recordings with the
default settings, pre-roll included; with `join=1` (the pass as the app runs it) it equals the
full app's join on 77140aa721 and ae44866562 and its 15 fps run on 5027634d8d and 74f9907916.
Without a live map before the record button (the lean app starts it with the recording), the
pre-roll keeps the last 10 s; the full app kept what its map built on (8.7 s on ae44866562).
The full app stays as tag `full-1.0.1-b5` and branch `full` of the app repository; the
comparison with ORB-SLAM3 is made locally with `phonevio compare` or `phonevio bench`.

**Pre-roll and the join measured** (5 seeds, SE3 ATE against ARKit, cm, mean and range; ARKit
is not ground truth):

| recording | neither | join only | pre-roll only | both (full app) |
|---|---|---|---|---|
| 77140aa721 (no pre-roll) | 5.84 (5.82-5.87) | 6.69 (6.34-7.00) | | |
| ae44866562 | 7.33 (7.27-7.38) | 7.35 (7.08-7.86) | 8.90 (8.87-8.95) | 8.52 (8.16-9.07) |

Against ARKit both are about 1 cm worse here, and the join spreads more over the seeds. Two
recordings and an ARKit reference are too little to remove them: kept, as decided, and to be
measured against ground truth.

## Lean app: live map from the camera screen, computing during the recording (18 Dec 2026)

**Decision (user, 18 Dec).** Computing during the recording goes back in and is on by default
(in the full app it was a setting, off). The live map runs from when the camera opens, as in
the full app, but is shown only once recording starts, and then only with the points the
recording sees again.

**Built** (app, branch `lean-submission`, commits c769464 and fd143e4):
- Live map: the live odometry starts with the camera screen again. `LiveOdometry.snapshot`
  shows only map points observed in a frame from the record button on. The pre-roll keeps what
  the map was built on (instead of a fixed 10 s without a map).
- During the recording: the video in pieces of 2 s, one lane at every picture, and a lane at
  every second picture once guidance.csv calls for the joined rates. At the stop the join, the
  checks (IMU bit for bit, pre-roll, intrinsics, settings), and the pass from the lanes.
  Without room for the pieces twice, the video is one file as before. The full app's camera-frame
  input, ORB-SLAM3 during the recording and the delay estimates are not taken over.

**Checks (Mac).**
- `final_check` byte-identical to the full app on all 8 recordings after both commits;
  `live_check` without a warm-up byte-identical on 3.
- `scripts/during_check` replays a stored recording at its own pace through the app's encoder
  and tracker. The pass from the lanes equals the pass after the recording (same bytes) on
  76f5cdbb01, 9559250e9a, 77140aa721 (half-rate lane from 69 s) and ae44866562 (pre-roll,
  half-rate lane from 84 s). Stop to tracked 0.2 to 5.6 s.
- Found: on 9559250e9a and ae44866562 the Mac's encoder switched a piece to the HEVC High tier
  in a busy scene (hvcC 104 to 114 bytes); the join, which required one format, failed. Pinning
  `Main_AutoLevel` or a bit rate did not stop it on ae44866562. The join now keeps each piece's
  parameter sets (two sample descriptions in rgb.mp4). Every one of 8,919 frames decodes as
  from the pieces, in AVFoundation and in ffmpeg (frame hashes). The phone's recordings so far
  are all Main tier.
- Time: from the lanes 66 s against 85 s after the recording (ae44866562), 188 s against 216 s
  (77140aa721). The fit over the whole recording takes most of it; "0.4 to 0.9 s" (4 Dec) is
  from before the fit was on by default. Speeding up the fit is noted for after the hand-in.

**Not checked.** Nothing on a phone: the hardware encoder with tracking beside it at 60 fps,
heat, memory. On the Mac the encoder could not keep up, so the tracker paused most of the time
(writer waited).

## Ground-truth gaps left out of the scores (21 Dec 2026)

Oscar found that the scores drew a straight line across gaps in the ground truth: `score_run`
(`bench.py`), `eval/ground_truth/score.py` and `evaluate.py` interpolated the reference at
every pose inside its first and last time. TUM-VI's motion capture loses the body now and
then: room1 has 26 gaps longer than 3 samples (3.4 s of 141 s, the longest 1.06 s); EuRoC
MH_01 and V1_01 have none. Across a gap the line is not where the camera was, and the
difference counted as the method's error (Oscar, room2: 10.5 cm with the line, 2.35 without).

Now only poses with a real reference sample within 2.5 of its periods (21 ms on TUM-VI, 12.5 ms
on EuRoC) are scored (`evaluate.near_reference`; test `test_score_leaves_out_gaps_in_the_reference`).
That leaves out 1.7 % of room1's poses. The runs of 16 Dec, scored again (SE3 ATE in cm,
median (min-max) of 5 seeds; ORB-SLAM3 (our plain 1:1 Swift port), one run):

| | Our VIO, before | after | ORB-SLAM3, before | after |
|---|---|---|---|---|
| EuRoC MH_01 | 6.3 (6.0-6.6) | 6.3 (6.0-6.6) | 5.9 | 5.9 |
| EuRoC V1_01 | 4.6 (4.3-4.7) | 4.6 (4.3-4.7) | 4.2 | 4.2 |
| TUM-VI room1 | 4.3 (4.3-4.3) | **2.0 (1.9-2.0)** | 4.3 | **1.9** |

The result does not depend on the tolerance between 12 and 100 ms (2.0 / 1.9 cm); from about
0.5 s on, the gaps are bridged again and it is back at 4.2. The room1 run with the lever arm
from the calibration (5 seeds, `leverX/Y/Z` of `lever_arm.txt`): 1.91 cm (1.89-1.92), before
4.32. Sim3 on room1: 1.9 / 1.7 cm. The conclusion stays: Our VIO is within 0.4 cm of ORB-SLAM3
on each sequence (room1 now 0.1 cm apart instead of equal). Report: Table 2's room1 row, the
figure (`report/fig_traj_scores.md`), the abstract's range and the lever-arm sentence. Scores
of ARKit comparisons (phone recordings) change only where ARKit's reference has gaps; not checked.

## The RPG toolbox's scores beside ours (21 Dec 2026)

The user: our numbers should be the ones the RPG toolbox (rpg_trajectory_evaluation; Zhang
and Scaramuzza 2018, "A Tutorial on Quantitative Trajectory Evaluation for Visual(-Inertial)
Odometry") computes, as VIO papers report them, and not only the SE3 ATE and the drift at one
point. Both are now in `phonevio bench` (`bench.score_run`), beside the old scores, which stay
as they were (the gate still uses the SE3 ATE). Tests: `tests/test_vio_metrics.py`.

- **4-DoF ATE** (`ate4`, cm): ATE RMSE after aligning only yaw and translation
  (`evaluate.align_4dof`, the toolbox's `posyaw`). A VIO observes gravity, so a tilted path is
  an error that SE3 alignment hides. It needs the up direction in both frames. Reference: z for
  EuRoC and TUM-VI, y for ARKit (`bench.REFERENCE_UP`, `up:` in `sets.yaml`). EuRoC's ground
  truth is level: its own orientation and bias with the accelerometer give up within 0.002 deg
  (MH_01) and 0.07 deg (V1_01) of z. Trajectory: ORB-SLAM3 writes its poses relative to the
  first keyframe of its map, which is not level (MH_01: z tilted 132 deg against the ground
  truth's), so its gravity is lost. `evaluate.gravity_up` fits it back from the trajectory's
  poses and the export's accelerometer: per window of +-0.5 s, the second difference of the IMU
  positions equals the triangle-weighted integral of R f, linear in scale, bias and gravity;
  least squares, then again without windows above 3x the median residual. Same procedure for
  every method. Checks: on EuRoC's ground truth it finds gravity within 0.002 deg and the ground
  truth's own bias (MH_01: -0.029 0.137 0.078 against -0.026 0.137 0.076 m/s^2); on Our VIO's
  pass, which writes a level frame, within 0.02-0.03 deg of its own z; for the port it gives
  the same tilt as the SE3 alignment with the ground truth (132.4 against 132.6 deg). The mean
  of R f alone (no bias) was 0.7 and 1.8 deg off on MH_01 and V1_01. Camera paths are moved to
  the IMU with the lever arm first (without: room1 |g| 10.0, scale 0.93; with: 9.85, 1.00).
  Where no plausible gravity comes out (|g| more than 0.5 m/s^2 off), there is no 4-DoF ATE:
  the live chain on V1_01 (|g| 4, 9 maps in one file) and on 76f5cdbb01 (|g| 8.2-9.3).
- **Relative error** (`rpe`, %): the toolbox's `compute_relative_error`. For every pose i, the
  pose j where the reference has gone d further along its path (at most 0.2 d more), the
  translation error of the relative pose, |t(T_gt_ij^-1 T_est_ij)|, in % of d; mean over i.
  d = 10, 20, 30, 40, 50 % of the reference's path (taken at 20 Hz against motion-capture
  jitter), floored to whole metres as the toolbox (to 0.1 m under 10 m: phones). The score is
  the mean over the five lengths, and none if a length has no pair, so that it means the same
  for every method. It needs the reference's orientation: `eval/ground_truth/make_export.py`
  now writes the camera's (R_wc = R_wb R_bc) after the position; the three references in
  `code/runs` (MH_01, V1_01, room1) were rewritten, positions byte-identical. The phone exports
  already had ARKit's. Check of the conventions: the relative rotation over 1 s between every
  method's camera and the reference's is 0.05-0.8 deg (median), on all five sequences.

Old runs scored again (16 Dec for MH_01, V1_01, room1 pass and port; 10 Dec for live and the
phones; median of 5 seeds; port one run; phones against ARKit, not the truth):

| sequence | method | SE3 ATE cm | 4-DoF ATE cm | rel. error % | lengths m |
|---|---|---|---|---|---|
| MH_01 | Our VIO live | 37.4 | 37.1 (4 of 5 runs) | 2.25 | 8, 16, 24, 32, 40 |
| MH_01 | Our VIO pass | 6.3 | 7.1 | 0.78 | 8, 16, 24, 32, 40 |
| MH_01 | ORB-SLAM3 port | 5.9 | 6.0 | 0.65 | 8, 16, 24, 32, 40 |
| V1_01 | Our VIO live | 20.4 | – | 2.69 | 5, 11, 17, 23, 29 |
| V1_01 | Our VIO pass | 4.6 | 4.6 | 1.98 | 5, 11, 17, 23, 29 |
| V1_01 | ORB-SLAM3 port | 4.2 | 4.2 | 1.95 | 5, 11, 17, 23, 29 |
| room1 | Our VIO pass | 2.0 | 2.0 | 0.08 | 15, 30, 46, 61, 77 |
| room1 | ORB-SLAM3 port | 1.9 | 1.9 | 0.05 | 15, 30, 46, 61, 77 |
| 76f5cdbb01 | Our VIO live | 8.6 | – | 5.88 | 0.6-3.1 |
| 76f5cdbb01 | Our VIO pass | 4.5 | 4.8 | 3.03 | 0.6-3.1 |
| 9559250e9a | Our VIO live | 8.1 | 8.2 | 4.13 | 0.9-4.7 |
| 9559250e9a | Our VIO pass | 7.1 | 7.2 | 3.80 | 0.9-4.7 |

What it says: the ranking does not change. The pass loses most on MH_01 (6.3 to 7.1 cm), so
its gravity there is about as far off as a 0.8 cm ATE; elsewhere SE3 and 4-DoF agree within
0.3 cm, i.e. the tilt of the pass and the port is right. The relative error of the pass is
within 0.1 points of the port's on EuRoC and room1. On the phones the relative error is over
short stretches (under 5 m) and against ARKit; ORB-SLAM3's runs there cover too little for it.

**The app's ARKit comparison, the same way** (user, 21 Dec: the comparison against ARKit
must use these measures too). App branch `arkit-rpg-metrics`: `compareToArkit`
(`OurVIO/ArkitReference.swift`) also gives the 4-DoF ATE (our `up`, ARKit's y up;
`fit4DoF`) and the relative error (`relativeError`, `relativeErrorLengths`,
`sampledLength`, the definitions above). The "vs. ARKit" tile and "Distance to ARKit's path"
show the 4-DoF ATE where our up direction is known; a new row "Drift per metre walked" shows
the relative error. Check: the Swift code, compiled on the Mac, and `bench.score_run` with the
same up give the same numbers on the pass of 76f5cdbb01 (SE3 4.48, 4-DoF 4.76 cm, 3.021 %) and
9559250e9a (7.38, 7.42 cm, 3.996 %). Unit test `testArkitComparisonGivesRpgScores`. Stored
results from before are compared again from their trajectory when opened.

**Hilti handheld data (backlog E1), checked, not downloaded.** ROS1 bags (Sevensense
Alphasense Core: 5 global-shutter 0.4 MP cameras, IMU, Hesai lidar), Kalibr-like calibration,
CC BY-NC-SA 3.0, direct downloads from Hugging Face. Most sequences have only sparse 3-DoF
ground truth (surveyed points, the device held still there), which the ATE could use but not
the relative error or the drift windows; dense 6-DoF exists only for 2022 Exp14 Basement 2
(6 GB), Exp16 Attic to Upper Gallery 2 (15 GB), Exp18 Corridor Lower Gallery 2 (8 GB), and
2021 UZH Tracking Area Run 2 (5 GB) and LAB Survey 2 (8 GB). What it takes: a bag importer
writing our EuRoC export (one camera, its IMU, `rosbags` is already an optional dependency),
the Kalibr calibration read into `calibration.json`, and the lens: if it is fisheye
(equidistant), the live chain cannot run it, as on TUM-VI. Bags are 5-80 GB each. To be
decided by the user before anything is downloaded.

## Hilti handheld sequences, first runs (21 Dec 2026, evening)

The user said yes to the download. Two sequences with dense 6-DoF ground truth (IMU pose): 2022
exp14 Basement 2 (6.3 GB bag, 74 s, cam0 720x540 at 40 Hz, IMU 400 Hz, ground truth 10 Hz) and
2021 UZH Tracking Area Run 2 (5.3 GB, 89 s, cam0 1440x1080 at 10 Hz, halved to 720x540, IMU
200 Hz, motion capture 100 Hz). Bags in `data/hilti/`, ASL folders in `data/hilti/asl/`,
sequences `code/runs/hilti-*` (set `hilti`, run as TUM-VI: fisheye). Both ground truths are level
with z up: their orientation with the accelerometer gives up within 0.08 and 0.2 deg of z. The
camera calibration holds: Our VIO's pass tracks exp14 with 4 cm. ORB-SLAM3's settings are the
TUM-VI example's with Hilti's camera, rates and T_b_c; its IMU noise stays TUM-VI's (no BMI085
values at hand), which may matter for its result below.

Our VIO pass, 5 seeds (median, min-max); ORB-SLAM3 (our plain 1:1 Swift port), one run; port
binary of 16 Dec (the lean app no longer has `oss_run`):

| sequence | method | SE3 ATE cm | 4-DoF ATE cm | rel. error % | losses / maps | coverage |
|---|---|---|---|---|---|---|
| exp14 | Our VIO pass | 4.1 (3.7-4.7) | 5.5 | 1.04 | 36 / 41 | every 2nd frame, whole 74 s |
| exp14 | ORB-SLAM3 port | – | – | – | – | none: 55 map resets, the IMU never initialised |
| UZH 2 | Our VIO pass | 117.5 (117.1-121.9) | 118.5 | 6.08 | 210 / 213 | 100 % |
| UZH 2 | ORB-SLAM3 port | 15.1 | 16.8 | 1.89 | 0 / 0 | 81 % |

Stretch lengths: exp14 3, 6, 9, 13, 16 m; UZH 2 7, 15, 23, 30, 38 m. Reading: on exp14 (40 Hz,
basement) ours tracks and ORB-SLAM3 does not get its IMU initialised; on UZH 2 ours loses the
map 210 times and ends 1.2 m off, while ORB-SLAM3 holds one map. The likely cause there is the
10 Hz camera: the KLT tracker follows points between frames, and at 10 Hz handheld motion moves
them far further than at 20-60 Hz. Not tested yet: ours on UZH 2 with every frame of a 20 Hz
sequence, ORB-SLAM3 with BMI085 noise values, the C++ ORB-SLAM3.

## Live numbers on datasets corrected (22 Dec 2026)

**Question.** The user asked whether Our VIO is honestly a VIO when the good result only comes
after the recording. So: how good is the live path, counting only what is known at each frame?

**Two errors in how it was measured.**
1. *Gyro axes.* `live_check` gave the camera mounting of `calibration.json` to the odometry but not
   to the tracker, which kept the iPhone's. On EuRoC that is 178.5 deg off, on TUM-VI 122 deg, on
   Hilti 180 (exp14) and 90 deg (UZH). The tracker then predicts the points in a wrong direction. On
   the eight phone recordings the mounting is exactly the iPhone's, so nothing changes there. The app
   and the pass after a recording are not affected.
2. *Scale at the stop.* `live_check` writes `<out>.txt` with the scale fitted once more over the whole
   run, and `<out>.txt.live` with each position at the scale known when its frame came in. The bench's
   `live` column, described as causal, scored the first.

**Result** (SE3 ATE in cm, median of 3 seeds, Mac; pass: front-end runs of 21/22 Dec on the
corrected videos, app `main` before the local map):

| sequence | as known live, wrong axes | as known live | with the scale fit at the stop, wrong axes | with the scale fit at the stop | pass |
|---|---|---|---|---|---|
| EuRoC MH_01 | 198.3 | 50.1 | 40.0 | 37.8 | 6.5 |
| EuRoC V1_01 | 22.4 | 21.3 | 24.2 | 23.4 | 4.0 |
| TUM-VI room1 | 354.3 | 105.8 | 197.3 | 53.9 | 2.1 |
| Hilti exp14 | 178.7 | 68.1 | 45.6 | 47.7 | 4.6 |
| Hilti UZH area 2 | 712.2 | 316.8 | 439.9 | 101.4 | 42.6 |

"As known live" is each frame's step as worked out when it came in (`.causal` of the experiment
build below, which also has the fisheye lens that room1 and Hilti need). The bench's `.live` uses
the steps as they stand at the end, at the scale known then: 50.1 / 21.3 / 107.5 / 67.9 / 300.2 cm.

**Reading.** The 37.4 / 20.4 cm logged on 4 Dec for MH_01 / V1_01 are close to what the right axes
give with the scale fitted at the stop, but they are not the live error: on MH_01 that is about
50 cm. Every number has to say whether it is live or after the recording.

**Changed.** `live_check` hands the mounting to the tracker (app branch `fix/live-check-gyro-axes`);
two phone recordings came out byte-identical. The bench scores `<out>.txt.live` and keeps the other
value as `se3_at_stop` in `scores.json`. Marked above: the two EuRoC tables of 4/5 Dec; also the
live columns of `eval/bench/baseline_2026-12-10`. ADVIO's live numbers were not checked: its
exports are not on this Mac.

**Tried, not in the app.** A joint fit of camera and IMU over the last 6 s, once a second, carried on
to the current frame: 34.2 / 12.5 / 52.6 / 27.1 / 59.3 cm strictly live, in the order of the table;
0.04 to 0.16 s median per fit on the Mac, not tried on a phone. Code: app branch
`experiment/live-window-fit`.

**Still to run:** 5 seeds per sequence with the corrected tools, and the unit tests of the bench
change.

## State at the end of 1 Dec 2026

**On the iPhone 17 Pro:** the build of midday, with everything up to "Fixing the three"
(angle of 2 deg, the vote by spread, the dark warning, the loop closing switch, the three
candidate runs). Not on the phone: the rolling shutter (correction, measurement, switches)
and the link to the new repository. Nothing built since 30 Nov has been tried in a
recording on the phone, nor has the one page per recording (branch `ui-refresh`). The iPhone SE
has the build of 30 Nov.

**Repositories** (decided and done on 1 Dec): `phonevio` (this one, private, `main`
protected, changes through pull requests), `phonevio-ios` (the app, public, with Stray
Scanner's history; the GitHub fork is deleted and the pull request to StrayRobots for
LiDAR-optional closed). On 3 Dec `phonevio-ios` (and the C++ ORB-SLAM3 repository the app
linked then) were set to private and the three teammates invited. ORB-SLAM3 was then built as a C++ library for iOS in a folder beside
`code` and `app` (GPLv3); the app linked it until 5 Dec and now runs the Swift port. All
earlier work is merged into `main` of each repository.

**Report:** the draft is in `report/` beside the repositories (`report.tex`). Updated on
2 Dec with the night of 1 Dec (the gyro bias, losses without warning, settings that follow
the conditions, the three remedies) and the whole-recording fit: five of eight pages,
twelve places marked as missing, the return-to-start table first among them.

