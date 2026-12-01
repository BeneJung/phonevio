# Own visual-inertial odometry: development log

This is the record of how the own pipeline in `src/phone2vio/vio/` was built: for every step
the question, the reasoning from first principles, what was measured, and what was decided.
Negative results are kept, because they explain why the code looks the way it does.

Goal: the best odometry we can build ourselves that runs as our own app on an iPhone.
Fixed decisions: no LiDAR, no Kalibr, no mandatory calibration step, no lookup table of
per-device constants. ORB-SLAM3 stays the reference pipeline until the own one beats it.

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
| 28 Nov | ORB-SLAM3 on the phone | the reference pipeline next to ours, on the same recording | iOS build (`orbslam3-ios`), both engines after a recording |
| 28-29 Nov | ORB-SLAM3: Docker against native builds | runs of the same build differed | cause found (shared random generator), fixed |
| 30 Nov | Five additions before the phone tests | open points from the plan: stored results, return-to-start error, camera delay live, bridging gaps, comparison rerun | all in; live delay estimate later switched off |
| 30 Nov | First run of ORB-SLAM3 on the phone: a crash | it crashed at 10-20 % | two causes (stack size, one IMU sample between frames), both fixed |
| 30 Nov | First recordings from the phone, analysed | first real data from the app itself | four problems named |
| 30 Nov, evening | The phone's recordings: causes and fixes | each of the four investigated | frame choice by time, per-frame focal length, frame rate, dropped frames fixed; ORB-SLAM3's half coverage left open |
| 30 Nov | The odometry starts with the screen, not with the recording | the scale needs seconds of motion that the user otherwise has to record | warm-up before the recording, pre-recording |
| 30 Nov | A verdict in words, focus lock into the settings | numbers alone do not tell a user whether to trust a result | verdict on the result page |
| 30 Nov, night | Full pass against live on the phone's recordings | the full pass was worse than live | no single cause; defaults unchanged, decision waits for new recordings |
| 30 Nov, night | ORB-SLAM3 keeps its young maps | it had a path for only a third of a recording, or none | coverage 37 to 100 % on the loop; crashes in ORB-SLAM3 guarded; plausibility check |
| 30 Nov, night | The warm-up, finished: memory, ORB-SLAM3, export, licence text | the live odometry kept everything since the screen opened; ORB-SLAM3 and the Mac pipeline ignored the pieces | 330 to 53 MB after 10 min, same path; ORB-SLAM3 reads the pieces; Mac pipeline with `--preroll` (off: worse there) |
| 1 Dec | Full pass against live: where it loses | find the mechanism instead of comparing settings | short maps got a free scale: tie across maps (default); full pass now with the live tracker settings (74f9 60 to 40, 5027 154 to 99 cm); four hypotheses refuted |
| 1 Dec | ARKit as a result page and as an optional reference | the app is also meant as a general tool, and ARKit's path is in every recording anyway | third page "ARKit"; every result says how far it is from ARKit; switch "Use ARKit as reference" (off by default): several runs, the nearest kept, its size set to ARKit's, marked ARKit-assisted |
| 1 Dec | Refining ARKit's path with our own points (Mac prototype) | computing after the recording, we can look at the whole video, which ARKit cannot | ARKit's stored poses are 16 ms ahead of the pictures (the camera delay); refined poses fit held-back points twice as well, but nothing here proves they are nearer the truth; jump repair unreliable; not in the app |
| 1 Dec | A few settings to choose from | the switch ran one setting three times; the idea was different settings, each good somewhere | 55 settings, seven recordings: two hold on fresh seeds (every second frame, triangulation angle 2 deg); the switch now runs standard + these two (0.80 of a single run against 0.87 for three draws); "more of everything" was worse |
| 1 Dec | Four improvements: triangulation angle, size, every second frame, loop closing | the four accuracy items of the open list | angle 2 deg is the default (live chain 5.8 to 4.5 cm); every second frame fails on a regular pattern (cause seen, stays a candidate); the size in near-darkness is not solved (fit made balanced as an option, costs on bright recordings); loop closing built, off by default: recognises few places and does not bring the path nearer to ARKit |
| 1 Dec | Fixing the three | items 2 to 4 were left unsolved | every second frame: repaired at its cause (a position is judged by how widely its points are spread; advio-15 33.5 to 9.9 cm, the eight 4.5 to 4.3 cm), now the default; size in the dark: cause found (points stuck to the sensor's pattern), no fix that is nearer to ARKit, the result page now warns; loop closing: a fault in it corrected, neutral against ARKit, a switch in the app, off by default |

## Open items (as of 1 Dec 2026)

Kept current: an item is struck from here when it is solved, with the section that solved it.

**Built, to be confirmed by a recording on the phone** (none was made with the builds since the fixes):
- Live frame rate back at about 30 per second (`guidance.csv`).
- No video frames dropped with LiDAR depth on (`camera.csv`, `dropped_frames`).
- Verdict on the result page, focus setting, map points in the camera view, depth overlay.
- Warm-up and pre-recording: their cost in memory and frame gaps on the phone.
- ORB-SLAM3 with young maps kept: coverage and error on the phone, where its threads run slower than on the Mac.
- ARKit page, the line "Against ARKit" on both result pages, and the switch "Use ARKit as reference": built and checked on the Mac only up to the choice and the size ("ARKit as a reference", 1 Dec); the runs on the phone, their time and the memory of three ORB-SLAM3 runs are not confirmed.

**Not solved:**
1. Full pass against live on the 17 Pro recordings ("Full pass against live: where it loses", 1 Dec). Found: in dim light the 480-row full pass broke into maps of 1-2 s, and a map that short got an arbitrary scale. Done: scale tie across maps (`segmentStepSigma` 0.15, default; neutral on the eight recordings), and the full pass now tracks with the live settings (74f9 60 to 40, 5027 154 to 99 cm). Open: confirm on new 17 Pro recordings against live at 30 fps; why 480 rows breaks up in dim light (noise refuted); why every second frame helps the 17 Pro but hurts advio-15; the loop's remaining gap (13.9 against 9.2 cm live at 14 fps).
2. The live camera delay estimate is about 14 ms off on the phone (switched off; the full pass's value is used).
3. Frame gaps in recordings without depth (3-71 per recording): cause not shown, main thread suspected.
4. ORB-SLAM3 with young maps kept: about one run in four or five is off by half a metre or more (wrong scale), and only the gross cases are detected; comparing with the scale of our own odometry would detect the rest. With "Use ARKit as reference" on, the size is set from ARKit and a run that is far off is named (1 Dec); without it the item stands.
5. ORB-SLAM3 memory: 260-550 MB stay per run; its local mapping thread sometimes does not stop.
6. The limits behind the verdict (good / usable / not reliable) are first settings, to be tuned on real recordings.

**Not started:**
7. Loop closing for our own odometry.
8. Closed-loop check: first against last picture, to say whether the walk ended where it began.
9. UI refinement of the app.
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

**Decided on 1 Dec:** everything is committed; three repositories: `phone2vio` (this one), `phone2vio-ios` (the app, its own repository with Stray Scanner's history, no longer a GitHub fork; the fork `scanner` stays only for the pull request to StrayRobots) and `orbslam3-ios`. **Waiting for a decision:** which engine is the result of the project.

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

**What was built** (`app/StrayScanner/StrayScanner/Guidance/`)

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
`phone2vio.vio.pipeline.run_euroc(<run>/euroc)` gives the trajectory of one recording.
The live guidance is checked with `app/StrayScanner/scripts/guidance_check` (build line in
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

**The own odometry was not reachable.** `phone2vio run` meant ORB-SLAM3 in Docker (image
build of 20-25 minutes); the own pipeline existed as a function and an evaluation script.
Now `phone2vio run <recording> --engine own` (also `receive --engine own`) goes from the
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
- `webrec/server.py`, `index.html`, `cli.py`: `phone2vio receive` serves the viewer of a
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

**2b. The odometry in Swift.** `app/StrayScanner/StrayScanner/Odometry/`: `Maths.swift`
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
   `phone2vio run` on the same recording gives the Mac's result to compare with.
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

**Where.** A folder of its own, `orbslam3-ios` (beside `code` and `app`), meant to become
a repository of its own: ORB-SLAM3 is under the GPLv3, and whatever links it is too. Its
README has the build, the list of changes to upstream and the measurements.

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
- The app is now GPLv3 when built with the framework. Without `orbslam3-ios/dist` the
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

Details and tables: `orbslam3-ios/README.md`, sections "Builds compared" and "Why runs
differed"; raw numbers in `orbslam3-ios/results/`.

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

Table: `orbslam3-ios/README.md`, "Builds compared again"; raw numbers in
`orbslam3-ios/results/compare_builds_2026-11-30.*`. 120 new runs (Mac and simulator),
Docker's 60 from 28 Nov.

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
says the app is under the GPLv3, links to its source (github.com/BeneJung/scanner; since 1 Dec github.com/BeneJung/phone2vio-ios), to the
licence text, Stray Scanner (MIT) and ORB-SLAM3 (GPLv3, with DBoW2 and g2o under BSD).
Open for the App Store: the source behind the link must be the source of the version
published, including what builds the ORB-SLAM3 framework (orbslam3-ios/, which is in no
repository yet).

**The pieces in the Mac pipeline** (`phone2vio run --preroll`, off by default). The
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

**The change.** A switch in our build (`orbslam3_set_keep_young_maps`, off by default so
that the library is ORB-SLAM3 as published; the app turns it on): rule 2 is dropped, and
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
recording is run on it; the switch is in the settings ("Keep a map once started").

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

**In the app.** `OrbSlamPass.swift`: `keepYoungMaps` (default on), `fastest`.
`MapView.swift`: `MapSummary.fastest`, the verdict line, `fastest_m_s` and
`keep_young_maps` in `summary.json`. Settings: the toggle, under ORB-SLAM3.
`scripts/orbslam_check`: `keep=0|1`, `repeat=n` (memory per run).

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
