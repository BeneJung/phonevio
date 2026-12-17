# What ORB-SLAM3 has and our own odometry does not

Written 3 Dec 2026. Compared: ORB-SLAM3 at commit `4452a3c` (upstream's, the one our port follows)
against our own odometry in the app (`Odometry/`, as described in `OWN_VIO.md`, "How the code
does it"). Goal: trajectories as good as possible with every method available; each item is
taken over only if it measurably helps on the test set.

**Licence.** Code taken or translated from ORB-SLAM3 is GPLv3, and so is anything built with
it. Fine for research and for publishing on GitHub under GPLv3; not for the App Store (see
the note under "Rules"). Taking an *idea* from the papers and writing it ourselves is not
bound by the licence; taking the *code* is.

## The list

Where: file and function in ORB-SLAM3. Ours: what our odometry does instead.

### A. Tracking (where is the current frame)

| # | What | Where | Ours |
|---|---|---|---|
| 1 | ORB features with descriptors: 8-level pyramid, spread over the image by an octree | `ORBextractor.cc` | none; KLT tracks without descriptors (BRIEF only in the experimental loop closing). Needed by most items below |
| 2 | Tracking against the local map: points of neighbouring keyframes projected into the frame, matched by descriptor | `Tracking::TrackLocalMap`, `SearchLocalPoints`, `UpdateLocalKeyFrames/Points` | none; a point KLT lost is never found again |
| 3 | Tracking against the reference keyframe by bag of words, as a fallback | `Tracking::TrackReferenceKeyFrame` | none |
| 4 | Relocalisation: candidates by bag of words, PnP RANSAC, pose optimisation | `Tracking::Relocalization`, `KeyFrameDatabase::DetectRelocalizationCandidates`, `MLPnPsolver.cpp` | none; a new map is started |
| 5 | Initialisation choosing between homography and fundamental matrix | `TwoViewReconstruction.cc` | different (2 points with the gyro's rotation); compare only |

### B. IMU

| # | What | Where | Ours |
|---|---|---|---|
| 6 | IMU preintegration with bias Jacobians and covariance | `ImuTypes.cc` (`Preintegrated`) | none in Swift (a simpler form in Python) |
| 7 | Pose optimisation per frame with the IMU | `Optimizer::PoseInertialOptimizationLastFrame/LastKeyFrame` | none; rotation from the gyro, accelerometer not per frame |
| 8 | IMU initialisation as an estimate of scale, gravity and biases, in three stages | `LocalMapping::InitializeIMU`, `Optimizer::InertialOptimization` | would replace the loose fit in `InertialAlign.swift` |
| 9 | Scale refinement while running | `LocalMapping::ScaleRefinement` | partly: the sliding scale fit |
| 10 | Local inertial bundle adjustment with marginalisation | `Optimizer::LocalInertialBA`, `Marginalize` | none; the window BA runs without the accelerometer |
| 11 | Full inertial bundle adjustment | `Optimizer::FullInertialBA` | similar aim: `WholeFit.swift`; compare |

### C. Mapping

| # | What | Where | Ours |
|---|---|---|---|
| 12 | Covisibility graph, spanning tree, essential graph | `KeyFrame::UpdateConnections` and others | none; 2, 13-16 and 21 build on it |
| 13 | New points from neighbouring keyframes by descriptor and epipolar search | `LocalMapping::CreateNewMapPoints`, `ORBmatcher::SearchForTriangulation` | partly: only from KLT tracks |
| 14 | Fusing duplicate points | `LocalMapping::SearchInNeighbors`, `ORBmatcher::Fuse` | none |
| 15 | Culling bad points and redundant keyframes | `MapPointCulling`, `KeyFrameCulling` | different: all is forgotten after 30 s |
| 16 | Local BA over all covisible keyframes | `Optimizer::LocalBundleAdjustment` | different: fixed window of 8 |
| 17 | Per point: representative descriptor, viewing direction, scale range | `MapPoint::ComputeDistinctiveDescriptors`, `UpdateNormalAndDepth`, `PredictScale` | none (needed for 2) |

### D. Place recognition and loop closing

| # | What | Where | Ours |
|---|---|---|---|
| 18 | Bag-of-words vocabulary and keyframe database (inverted index) | DBoW2, `KeyFrameDatabase.cc` | none; BRIEF compared one by one, 0 to 2 places found |
| 19 | Loop and merge detection, confirmed over several keyframes | `LoopClosing::NewDetectCommonRegions`, `DetectCommonRegionsFromBoW` | none |
| 20 | Sim3/SE3 solver for the loop's geometry | `Sim3Solver.cc`, `Optimizer::OptimizeSim3` | none |
| 21 | Loop correction: fusing points, pose graph (4 degrees of freedom with the IMU) | `LoopClosing::CorrectLoop`, `Optimizer::OptimizeEssentialGraph(4DoF)` | partly: correction without orientation |
| 22 | Global BA after a loop | `LoopClosing::RunGlobalBundleAdjustment` | none |

### E. Several maps (Atlas)

| # | What | Where | Ours |
|---|---|---|---|
| 23 | Several maps, each kept whole | `Atlas.cc`, `Tracking::CreateMapInAtlas` | partly: segments with a scale tie |
| 24 | Merging maps when a place is seen again | `LoopClosing::MergeLocal2`, `Optimizer::MergeInertialBA` | none; aims at our 6 to 27 maps per recording |

### F. Beyond a single recording, and depth

| # | What | Where | Ours | Value |
|---|---|---|---|---|
| 25 | Depth from the LiDAR as a measurement (the idea of the RGB-D mode; ORB-SLAM3 also has RGB-D with IMU) | `Frame` RGB-D constructor, `Tracking::GrabImageRGBD` | none; LiDAR is used as the judge only | high on Pro phones: scale from the first frame, maps can start at once after a loss, pure turns keep their points. Catch: LiDAR is then no longer an independent judge |
| 26 | Several recordings in one map (Atlas across recordings) | `Atlas`, map merging (24) | none | medium; a shared frame for recordings of the same place |
| 27 | Saving and loading a map, localising against it (localisation-only mode) | `System::SaveAtlas/LoadAtlas`, `Tracking::InformOnlyTracking` | none | medium; a reference map of a room, a measure of truth independent of ARKit (`OPEN_ITEMS.md`, "Refining ARKit's path") |
| 28 | Stereo (with and without IMU) | `Frame` stereo constructors, `Tracking::GrabImageStereo`, `StereoInitialization` | none | medium, long term: iPhones can record two rear cameras at once (`AVCaptureMultiCamSession`); scale from the baseline, though that is short (1 to 2 cm) |
| 29 | Fisheye camera model | `CameraModels/KannalaBrandt8.cpp` | none (pinhole with radial distortion) | medium, long term: the ultra-wide camera (about 120 deg) sees far more of the scene, which helps in fast turns and small rooms |

Items 25 to 29 are features of the app as a research tool for the long term, after the core
(steps 1 to 6) works.

## Not worth taking over

Decided on 3 Dec 2026 (research project: everything is ported unless it has no use at all).
The list is in the app, `PhoneVIO/OrbSlamSwift/README.md` ("Scope: feature items", "Left
out for good"), with the design in `PORTING.md` (part "Extensions"): the OpenGL drawing of
Viewer, FrameDrawer and MapDrawer (what they choose to show is kept as data), step-by-step
mode, the old settings readers, `ComputeKeyPointsOld`, the Boost serialization (map saving
itself is kept, in a format of its own), the RealSense and ROS 1 examples. g2o is replaced by a
small solver of our own with the same residuals. ORB-SLAM2 is not ported (ORB-SLAM3 is a
superset; the old loop detector only delays detection).

Ported in addition to the list above: stereo, RGB-D and the fisheye model, saving and loading
the atlas, localisation only, timing statistics, threads as a mode, all savers, the dataset
readers for EuRoC, TUM-VI, KITTI and TUM RGB-D, the viewer's features in the app, and OpenCV's
four image functions in Swift; a ROS 2 bridge sits in the app beside the port. Interim versions
of the port also had the inverse-depth point type, the AR plane demo and ORB-SLAM2's values as
switches; they were removed with the plain port (5-6 Dec), whose only result-changing option,
threads mode, the app never turns on.

Keep from our own odometry: the KLT tracker (7 ms a frame on the phone, robust in the dark
and in fast turns), rolling shutter and camera delay from the recording, `WholeFit`, the live
guidance and the ARKit comparison.

## Order

By what limits us most: losses first, then drift, then scale.

1. Descriptors on keyframes and map points (1, 17), about 2,000 lines of C++.
2. Vocabulary and database, relocalisation (18, 4, 3), about 2,500.
3. Atlas and map merging (23, 24, 20), about 3,000.
4. Covisibility graph and tracking against the local map (12, 2, 13-16), about 5,000; the
   largest change to `Odometry.swift`.
5. IMU preintegration, inertial BA, IMU initialisation (6-10), about 4,000.
6. Loop closing (19, 21, 22), about 2,500.
7. LiDAR depth as a measurement (25), after 5, since both set the scale.
8. Several recordings in one map (26), after 3.
9. Reference map and localisation against it (27), after 2 to 4.
10. Stereo (28) and the fisheye model (29), with the recording of a second camera or the
    ultra-wide one in the app.

Every step is measured on the test set (`OWN_VIO.md`, "Test set") against our odometry as it
was and against the C++ ORB-SLAM3. Line counts are rough, from the C++ files.

## How: wrap first, port what wins

Until 5 Dec an item could be measured without being in Swift, through the C++ library's C
interface; since then the app is pure Swift, and items are taken from the Swift port
(`PhoneVIO/OrbSlamSwift` in the app), behind a switch, off until measured. A Swift port
brings no licence advantage (both are GPLv3). The plan of then was to wrap self-contained
parts first and port them only if they stay: the ORB extractor, the DBoW2 vocabulary,
`TwoViewReconstruction`, IMU preintegration. Parts that work on ORB-SLAM3's own `KeyFrame` and `Map` objects (optimiser,
map merging, loop closing) are ported and adapted to our data, since they have to be adapted
either way.

## Rules for code taken from ORB-SLAM3

- Its own folder (`PhoneVIO/OrbSlamSwift/` in the app), not mixed into `Odometry/`, so it
  can be found, replaced or left out.
- Each file starts with: the ORB-SLAM3 file it comes from, the original copyright (Carlos
  Campos, Richard Elvira, Juan J. Gómez Rodríguez, José M.M. Montiel, Juan D. Tardós,
  University of Zaragoza; for older parts Raúl Mur-Artal), GPLv3, and what was changed.
- Code taken into Our VIO: behind a switch in the settings, off by default until it is
  measured. This does not apply to the plain port of ORB-SLAM3 in the app, whose only
  result-changing option, threads mode, the app never turns on
  (`PhoneVIO/OrbSlamSwift/README.md`).
- **App Store:** `OPEN_ITEMS.md` ("App Store or TestFlight") lists GPLv3 against the App Store
  terms as an open decision. The app contains the GPLv3 Swift port of ORB-SLAM3, whose
  copyright is not ours; to be settled before any release there.
