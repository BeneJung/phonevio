# Open items, in one place

Written 1 Dec 2026. The reasoning and numbers behind each item are in `OWN_VIO.md` (section
named in brackets; its own list "Open items" carries the same things with their history).
An item is removed here when it is solved.

## Accuracy of our own odometry (state after "Fixing the three", 1 Dec 2026)

1. Done: triangulation angle of 2 deg is the default (live chain 5.8 to 4.5 cm).
2. Explained, not removed: the size of the path in near-darkness. Up to two thirds of the
   tracked points there sit on the sensor's own pattern and stay put in the image.
   Giving them up (`stuckBelow`, off) gives the right size and a worse path. The result
   page now warns when 5 % or more of a recording was too dark. Next: what carries the
   position through seconds without vision; taking the sensor's pattern out before
   tracking.
3. Done: a position is judged by how widely its points are spread (2 per part of the
   image). advio-15 at every second frame 33.5 to 9.9 cm, the eight recordings 4.5 to 4.3.
   Every second frame stays a candidate: still worse on bright recordings.
4. In the app behind its own switch, off by default: loop closing. Agrees with ARKit to
   2 to 3 cm per loop on the loop recording, neutral on the whole path, finds 0 to 2
   places per recording. Next: recordings that revisit places; a description of points
   that survives a turned phone; orientation.

## Choosing the best of several runs

5. A judge that is not ARKit: agreement between runs, reprojection error, the
   return-to-start distance. Until then a chosen result is "ARKit-assisted" and its numbers
   do not go into the report ("ARKit as a reference").
6. Track once, run the odometry three times: today each of the three runs repeats the
   tracking, three times the cost instead of about a fifth more (`RecordingPass.swift`).
7. More recordings: seven cannot show whether a fourth setting adds anything beyond chance
   ("A few settings to choose from").

## Better than ARKit

8. The refinement of ARKit's path is blocked on a measure of truth: recordings that start
   and end on a marked spot, a taped distance, or LiDAR depth in good light. After that:
   the jump repair, place recognition, the port to the app ("Refining ARKit's path with our
   own points"). The same recordings serve items 5 and 7.

## ORB-SLAM3

9. About one run in four or five has a wrong scale (half a metre or more off); only the
   gross cases are detected ("ORB-SLAM3 keeps its young maps").
10. 260 to 550 MB stay in memory per run; its local mapping thread sometimes does not stop.

## To be confirmed on the phone

11. Nothing built since the fixes of 30 Nov has been confirmed by a recording on the phone:
    live frame rate near 30, no dropped frames with depth on, verdict, focus setting, map
    points in the camera view, warm-up and pre-recording (memory, frame gaps), ORB-SLAM3
    with young maps, the ARKit page and the switch "Use ARKit as reference", and the three
    settings behind that switch, the dark warning and the loop closing switch (all of 1 Dec; the app compiles, none of it ran on the phone).
12. Smaller known faults: the live camera delay estimate is about 14 ms off (switched off);
    frame gaps in recordings without depth (3 to 71 per recording, cause not shown); the
    limits behind the verdict are first settings; `inertial=1` changes nothing in
    `final_check`.

## What the grade depends on

13. Decisions by the user: which engine is the result of the project; the commits in `code`
    and `app`; a repository for `orbslam3-ios`; the repository links in the README. Nothing
    goes to GitHub before that.
14. The README walk-through against the current build (Titus reproduces from it), and the
    report (from `OWN_VIO.md` and `orbslam3-ios/README.md`).

## Further out

15. Closed-loop check: first against last picture, to say whether the walk ended where it began.
16. UI refinement of the app.
17. Rooms in 3D instead of points (fused LiDAR depth, or dense depth from the video).
18. The current build on the iPhone SE.
19. Android: an app that writes ARCore's poses into `odometry.csv` gets the ARKit page,
    comparison and switch as they are.
