# Open items of the course project

Rewritten 7 Dec 2026 as the one to-do list of the course project. The reasoning and numbers
behind each item are in `OWN_VIO.md` (section named in quotes); other files cite an item by its
title, since the numbers change when an item is removed. An item is removed when it is done,
with the section that did it.

**Dates.** Report draft by Fri 18 Dec. Hand-in target Wed 23 Dec; official deadline Mon 4 Jan
2027, 23:59. Exam 7 Jan 2027.

## A. Towards the hand-in (in this order)

1. **Test the current build on the phone.** A recording in the ARKit mode; the ORB-SLAM3 pass
   (our plain 1:1 Swift port); Our VIO's preview, full pass and whole fit; export. Then the
   camera-only mode with its checklist (`results/capture_without_arkit_2026-12-05/PHONE_TEST.md`)
   and the probe page's JSON ("Recording without ARKit"). Nothing built since 30 Nov has been
   confirmed by a recording on the phone (list in group C).
2. **Recordings by the teammates**, as Titus described: loop closing off, a walk that ends on
   the marked spot it started from, the distance between start and end as the error. On every
   phone the team has, in good light, several walks each. Optional: one recording per phone
   with fast turns (well over 100 deg/s), for the rolling-shutter correction and the readout
   time on more phones.
3. **The comparison for the report:** ORB-SLAM3 (our plain 1:1 Swift port) against Our VIO,
   both against ground truth on EuRoC (MH_01, V1_01), TUM-VI (room1) and ADVIO (advio-15), plus
   the teammates' walks (return-to-start error). Tools: `eval/ground_truth/`, the app's
   `final_check`. Criterion: accuracy against real ground truth, spread over seeds,
   return-to-start error; ARKit only as information ("Our own method against real ground
   truth").
4. **Checks of the plain port against plain upstream C++ ORB-SLAM3:** done 7 Dec on the public
   datasets (app `scripts/oss_check/RESULTS_UPSTREAM_2026-12-07.md`): identical wherever upstream is
   defined, every difference a listed guard; `atlas-files` and the cases that need `code/runs` not
   run. Only re-run if the port changes. `code/runs` (the 8 recordings in EuRoC layout) is missing
   since before 7 Dec: export them again from the raw recordings before the comparison (item 3).
5. **The report**, 8 pages, assessable from these pages alone: draft in `report/report.tex`
   (last updated 2 Dec), due by Fri 18 Dec. Known fixes:
   - the readout sentences ("the count peaks at the true value", the check by putting +20 and
     -15 ms in) do not hold as written ("Fitting points against misfit", "For the report");
   - the tables and every earlier distance from ARKit were computed one frame off and with the
     old reader ("Every picture one frame late"): recompute the ones that stay in the report;
   - the comparison of item 3;
   - remove the link to the former C++ ORB-SLAM3 repository (`report.tex`, line 450): ORB-SLAM3
     is the plain Swift port inside `phonevio-ios`; numbers only from `OWN_VIO.md`.
6. **The README walk-through** against the current build (Titus reproduces from it). The app
   section ("Build and install") must match the app after the rename and the plain port,
   including where the ORB-SLAM3 vocabulary file `ORBvoc.bin` comes from.
7. **Hand-in:** target Wed 23 Dec, deadline Mon 4 Jan 2027, 23:59.
8. **Pushing and pull requests.** Nothing pushed since 5 Dec: `rolling-shutter-app` here and
   `ui-refresh` in the app repository are ahead of their `main`. Push, then pull requests
   (team rule: nothing straight into `main`).
9. **Paper idea** ("Off by One Frame", `paper/SUBMISSION_PLAN.md`): with the team, after the
   hand-in. Remove the C++ ORB-SLAM3 repository as a source from `paper/paper.tex` (line 1) and
   `SUBMISSION_PLAN.md` (lines 4 and 119): ORB-SLAM3 is the plain Swift port inside `phonevio-ios`; numbers only
   from `OWN_VIO.md`.

## B. The app (PhoneVIO)

10. **The name PhoneVIO (7 Dec).** Done in the code: the app (display name, bundle identifiers
    `io.github.benejung.phonevio[.debug|.tests]`, Xcode project, targets, folders), the Python
    package and the command `phonevio`. Left: rename the GitHub repositories `phone2vio` →
    `phonevio` and `phone2vio-ios` → `phonevio-ios` (old links redirect) and tell the team to
    update their remotes. The new bundle identifier makes the phone see a new app: export the
    old app's recordings before deleting it. Trademark (TMview) not checked yet.
11. **App Store or TestFlight**, so that nobody has to build the app:
    - a build signed for TestFlight;
    - done 8 Dec: `PrivacyInfo.xcprivacy` (no tracking, no collected data; reasons for UserDefaults,
      file size, uptime, free disk space) and version 1.0 (1);
    - Apple Developer Program, the listing (screenshots, description, privacy policy URL, age rating);
    - GPLv3 against the App Store terms (ORB-SLAM3 and so the app are GPLv3;
      `ORBSLAM3_GAPS.md`, "Rules for code taken from ORB-SLAM3"). Decided 8 Dec: the ORB-SLAM3
      authors are asked for an additional permission for app stores (GPLv3 section 7); the Swift
      port alone is public under GPLv3 (https://github.com/BeneJung/orbslam3-swift). The app goes
      into the App Store with ORB-SLAM3 only if they agree. **10 Dec: they declined**, so no App
      Store or TestFlight with the ORB-SLAM3 port. The team installs the app directly from Xcode
      (each iPhone on the Mac by cable, Developer Mode on; with the free personal team the app runs
      7 days and at most 3 such apps fit on one phone).
    - The app's repository stays private until after the hand-in (4 Jan 2027), then it becomes
      public under GPLv3 (the team agrees first).
12. **Stray Scanner parts only where they are the best choice** (credited in About), our own
    record button, and optimisation of the app.
13. Fix or drop the app's `scripts/orbslam_check` (it has not built since 4 Dec).
14. Smaller app items:
    - `UIRequiredDeviceCapabilities` still lists `arkit`, so a phone without ARKit cannot
      install the app although the camera-only mode would run on it: decide;
    - Mac check scripts that compile `Odometry/*.swift` or `MapView.swift` must add
      `Helpers/FrameSource.swift`;
    - whether optical stabilisation can be switched off during video ("Recording without
      ARKit");
    - the current build on the iPhone SE.

## C. To be confirmed on the phone

15. Built, not yet confirmed by a recording on the phone:
    - live frame rate near 30, no dropped frames with depth on, verdict, focus setting, map
      points in the camera view, warm-up and pre-recording (memory, frame gaps);
    - the ARKit page and "Use ARKit as reference" with its three settings, the dark warning,
      the loop closing switch;
    - the restructured app ("The app restructured"): a recording's page laid over the camera
      (order, rotation, Done); Experiments (choose a set, Run, the run in the table, tap,
      delete); values of the pipeline (change, reset one, search, the "i" sheet, a dependent
      value greyed out); an old recording with kept runs and one with only its preview;
      landscape and the largest text size; the paths in one map, the video tied to the path,
      the longest exposure and the recording screen's new buttons;
    - the six settings and three presets of 3 Dec, the whole fit and "Compare runs";
    - Our VIO's copied-in Swift code and the switches "Camera turn from the recording";
    - the recorder fix for the lost first frame: as many pictures as rows, first packet at 0;
    - time and memory of the ORB-SLAM3 port on the phone (Mac: 1.1 to 1.9 times the C++'s
      time; the C++ build the app ran until 5 Dec kept 260 to 550 MB per run, the port kept
      70 to 100 MB per run until its reference cycles were cut after each run).
16. Smaller known faults: the live camera delay estimate (switched off; its starting value was
    fixed on 2 Dec, try it again on the phone); frame gaps in recordings without depth (3 to 71
    per recording, cause not shown); the limits behind the verdict are first settings;
    `inertial=1` changes nothing in `final_check`.

## D. Our VIO: accuracy work still open

17. **Full pass against live** on the 17 Pro recordings ("Full pass against live: where it
    loses"): confirm on new recordings at 30 fps; why 480 rows breaks up in dim light; why
    every second frame helps the 17 Pro but hurts advio-15; the loop's remaining gap.
18. **The size of the path in near-darkness** ("Fixing the three"): cause known (points on the
    sensor's own pattern). Open: what carries the position through seconds without vision;
    taking the sensor's pattern out before tracking.
19. **Loop closing** (on by default since 4 Dec): recordings that revisit places more than
    once; a description of points that survives a turned phone; orientation; memory on the
    phone.
20. **Choosing among several runs without ARKit**: a judge from the runs themselves (agreement,
    reprojection error, return-to-start distance); track once and run the odometry three times
    instead of tracking three times (`RecordingPass.swift`); more recordings with a marked
    start and end ("A few settings to choose from"). To settle first: which recordings start
    and end at a marked spot (return-to-start error), and which recent recordings beat ARKit,
    and by what evidence.
21. **Refining ARKit's path** is blocked on a measure of truth (marked spot, taped distance, or
    LiDAR depth in good light); then the jump repair, place recognition and the port to the
    app.
22. **The whole-recording fit**: in good light it ends 5 to 11 cm from ARKit whatever it starts
    from; the misfits are 0.7 to 0.9 correlated along a track (an offset per track that changes
    slowly is the one idea not built); LiDAR distance on a recording in good light; dim light:
    is the loop right or ARKit (needs the marked spot); more dim and dark recordings before
    more work on weights; its speed (62 s for the loop on a Mac, one thread) and why the loop
    comes out worse with the fit than without.
23. **Camera model**: k1 = 0.012 on the 17 Pro needs one walk in good light it was not read
    from; if it becomes the standard, the preview and the ORB-SLAM3 config need it too. The
    readout time found by the fit (`estimateCamera`) is not separated from k1: on the SE its
    4 ms made the one recording 0.5 cm worse. The older readout scan that counts points
    (`estimateReadout`) is rough: remove it or point its switch at the fit's value.
24. **Survey candidates** ("The survey's cheap candidates, measured"): stencils weighted by the
    accelerometer noise (helped the live chain against ARKit, full pass level) to be decided,
    tried in the live chain on the phone and given a row in the settings; the lever-arm
    estimate is not yet steady on phones (3.7, 8.4, 3.3 cm on one 17 Pro): a value per phone
    model or a calibration, the lever arm in the live chain and in the whole fit; camera delay
    by exposure (two recordings with the exposure locked at 10 and 16.6 ms); candidate 8
    (weights from the misfit reached); map reuse in the live chain (candidate 11, level within
    the spread, off): next try, if any, a descriptor per point.
25. **The camera-IMU rotation from the recording** (behind a switch per method, off): no
    hand-held phone recording has given a trusted estimate yet; recordings turned about two
    axes are needed; or a value per phone model.
26. **ADVIO's lens** ("ADVIO's lens", "ORB-SLAM3 as the judge of ADVIO's lens"): ORB-SLAM3 and
    Our VIO both move away from ARKit with ADVIO's Kalibr distortion, so not our pipeline.
    Open: whether that distortion fits the exported frames at all; whether the importer keeps
    writing the lens into the ORB-SLAM3 config by default. Until then the old ADVIO numbers
    stand. Results: `results/advio_lens_orbslam3_2026-12-04/` (beside the repositories).
27. **Every picture one frame late**: run the LiDAR distance in the whole fit and the readout
    measurement again with the corrected rows; scripts under `eval/` and `experiments/` that
    read the video by order; tell Stray Scanner upstream (text shown to the team first).

## E. Further out

28. **Recording with several cameras** (wide + ultrawide, all three, or the raw ultrawide as a
    fisheye; designed in `OWN_VIO.md`, "Multi-camera recording: design"): run the probe page on an
    iPhone Pro, share its JSON into `results/capture_without_arkit_2026-12-05/`, decide on
    stereo or trio, then a source on `AVCaptureMultiCamSession`; its first recording measures
    the timestamp spread between the cameras.
29. Closed-loop check: first against last picture, to say whether the walk ended where it
    began.
30. Rooms in 3D instead of points (fused LiDAR depth, or dense depth from the video).
31. Android: an app that writes ARCore's poses into `odometry.csv` gets the ARKit page,
    comparison and switch as they are.
