# Own visual-inertial odometry: development log

This is the record of how the own pipeline in `src/phone2vio/vio/` was built: for every step
the question, the reasoning from first principles, what was measured, and what was decided.
Negative results are kept, because they explain why the code looks the way it does.

Goal: the best odometry we can build ourselves that runs as our own app on an iPhone.
Fixed decisions: no LiDAR, no Kalibr, no mandatory calibration step, no lookup table of
per-device constants. ORB-SLAM3 stays the reference pipeline until the own one beats it.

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
