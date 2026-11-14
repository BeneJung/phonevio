"""The MARS Logger formats differ between app generations; each one must import to the same
Recording. The newer formats are rebuilt here from a simulated legacy session."""

import shutil

import numpy as np
import pytest

from phone2vio.checks import ERROR, run_checks
from phone2vio.importers import UnknownFormatError, load_recording
from phone2vio.importers.mars import G0
from phone2vio.simulate import SimConfig, simulate


@pytest.fixture(scope="module")
def legacy(tmp_path_factory):
    d = tmp_path_factory.mktemp("legacy")
    simulate(d, SimConfig(duration_s=4.0))
    return d


def test_android_seconds_generation(legacy, tmp_path):
    ref = load_recording(legacy)
    shutil.copy(legacy / "movie.mp4", tmp_path / "movie.mp4")
    with open(tmp_path / "gyro_accel.csv", "w") as fh:
        fh.write("sensor_timestamp_monotonic[sec],gx[rad/s],gy[rad/s],gz[rad/s],ax[m/s^2],"
                 "ay[m/s^2],az[m/s^2],mx[uT],my[uT],mz[uT],host unix time[sec]\n")
        for t, g, a in zip(ref.imu_t_ns, ref.gyro, ref.accel):
            fh.write(f"{t * 1e-9:.9f},{g[0]},{g[1]},{g[2]},{a[0]},{a[1]},{a[2]},0,0,0,1.7e9\n")
    with open(tmp_path / "frame_timestamps.txt", "w") as fh:
        fh.write("Frame sensor time[sec],host unix time[sec]\n")
        fh.writelines(f"{t * 1e-9:.9f},1.7e9\n" for t in ref.frame_t_ns)
    with open(tmp_path / "movie_metadata.csv", "w") as fh:
        fh.write("sensor_timestamp_monotonic[sec],fx[px],fy[px],Frame No.,Exposure time[nanosec],"
                 "Sensor frame duration[nanosec],Frame readout time[nanosec],ISO,Focal length,"
                 "Focus distance,AF mode, host unix time[sec],Lens facing,"
                 "Camera output width[pixel],Camera output height[pixel]\n")
        for k, t in enumerate(ref.frame_t_ns):
            fh.write(f"{t * 1e-9:.9f},500,500,{k},1000000,33333333,20000000,100,4.0,0.5,0,"
                     "1.7e9,1,640,480\n")
        fh.write("123.4,500")  # recording cut off mid-line
    rec = load_recording(tmp_path)
    assert rec.source == "mars-android"
    assert np.abs(rec.frame_t_ns - ref.frame_t_ns).max() <= 1
    assert np.abs(rec.imu_t_ns - ref.imu_t_ns).max() <= 1
    assert np.allclose(rec.gyro, ref.gyro) and np.allclose(rec.accel, ref.accel)
    assert rec.median_or_none("readout_ns") == 20_000_000
    assert rec.intrinsics_size == (640, 480)
    assert any("incomplete line" in w for w in rec.import_warnings)


def test_android_clock_correction(legacy, tmp_path):
    for f in legacy.iterdir():
        shutil.copy(f, tmp_path / f.name)
    # Camera on CLOCK_MONOTONIC, 2.5 s behind the IMU clock.
    (tmp_path / "edge_epochs.txt").write_text(
        "#...TIMESTAMP_SOURCE is SENSOR_INFO_TIMESTAMP_SOURCE_UNKNOWN.\n"
        "5000000000\t2500000000\t2500000000\n9000000000\t6500000000\t2500000000\n")
    ref, rec = load_recording(legacy), load_recording(tmp_path)
    assert np.array_equal(rec.frame_t_ns, ref.frame_t_ns + 2_500_000_000)
    findings, _ = run_checks(rec, decode=False)
    assert any(f.code == "clock_mismatch" and f.level == ERROR for f in findings) or any(
        f.code == "partial_overlap" for f in findings)


def test_ios_arkit_generation(legacy, tmp_path):
    ref = load_recording(legacy)
    shutil.copy(legacy / "movie.mp4", tmp_path / "camera.mov")
    with open(tmp_path / "frames.csv", "w") as fh:
        names = ["frame_timestamp_s", "unix_timestamp_s"]
        names += [f"transform_m{r}{c}" for c in range(4) for r in range(4)]
        names += [f"intrinsics_m{r}{c}" for c in range(3) for r in range(3)]
        fh.write(",".join(names + ["image_width", "image_height", "tracking_state"]) + "\n")
        for k, t in enumerate(ref.frame_t_ns):
            T = np.eye(4)
            T[:3, 3] = [0.01 * k, 2.0, 3.0]
            K = np.array([[1000.0, 0, 959.5], [0, 1000.0, 719.5], [0, 0, 1]])
            vals = [t * 1e-9, 1.7e9, *T.T.ravel(), *K.T.ravel()]
            fh.write(",".join(f"{v:.9g}" for v in vals) + ",1920,1440,normal\n")
    with open(tmp_path / "imu.csv", "w") as fh:
        fh.write("motion_timestamp_s,unix_timestamp_s,user_acceleration_x_g,"
                 "user_acceleration_y_g,user_acceleration_z_g,rotation_rate_x_rad_s,"
                 "rotation_rate_y_rad_s,rotation_rate_z_rad_s,gravity_x_g,gravity_y_g,"
                 "gravity_z_g,attitude_quaternion_x,attitude_quaternion_y,"
                 "attitude_quaternion_z,attitude_quaternion_w\n")
        for t, g, a in zip(ref.imu_t_ns, ref.gyro, ref.accel):
            grav = -a / G0  # put everything into the gravity term
            fh.write(f"{t * 1e-9:.9f},1.7e9,0,0,0,{g[0]},{g[1]},{g[2]},{grav[0]},{grav[1]},"
                     f"{grav[2]},0,0,0,1\n")
    rec = load_recording(tmp_path)
    assert rec.source == "mars-ios-arkit"
    assert np.allclose(rec.accel, ref.accel, atol=1e-6)
    assert rec.median_or_none("cx") == 959.5 and rec.median_or_none("cy") == 719.5
    assert rec.intrinsics_size == (1920, 1440)
    assert np.allclose(rec.ref_poses[5, 1:4], [0.05, 2.0, 3.0])
    # Intrinsics given for 1920x1440 must be rescaled to the 640x480 video.
    from phone2vio.camera import intrinsics_from_metadata
    _, info = run_checks(rec, decode=False)
    cam = intrinsics_from_metadata(rec, info)
    assert abs(cam.fx - 1000 / 3) < 0.01 and abs(cam.cx - 319.5) < 0.01


def test_helpful_error_for_parent_folder(legacy):
    with pytest.raises(UnknownFormatError, match="Pass one of them"):
        load_recording(legacy.parent)


def test_spectacular_rec_format(legacy, tmp_path):
    """data.jsonl with separate accelerometer and gyroscope stamps, per-frame intrinsics."""
    import json

    ref = load_recording(legacy)
    shutil.copy(legacy / "movie.mp4", tmp_path / "data.mp4")
    lines = []
    for t, g, a in zip(ref.imu_t_ns * 1e-9, ref.gyro, ref.accel):
        lines.append((t, {"sensor": {"type": "gyroscope", "values": g.tolist()}, "time": t}))
        lines.append((t, {"sensor": {"type": "accelerometer", "values": a.tolist()}, "time": t}))
    for k, t in enumerate(ref.frame_t_ns * 1e-9):
        cal = {"focalLengthX": 500.0, "focalLengthY": 500.0, "principalPointX": 319.5,
               "principalPointY": 239.5}
        lines.append((t, {"frames": [{"cameraInd": 0, "calibration": cal,
                                      "exposureTimeSeconds": 0.01}], "number": k, "time": t}))
    with open(tmp_path / "data.jsonl", "w") as fh:
        fh.writelines(json.dumps(d) + "\n" for _, d in sorted(lines, key=lambda x: x[0]))
    (tmp_path / "calibration.json").write_text(json.dumps(
        {"cameras": [{"imageWidth": 640, "imageHeight": 480, "focalLengthX": 500.0,
                      "focalLengthY": 500.0}]}))
    rec = load_recording(tmp_path)
    assert rec.source == "spectacular-rec" and rec.n_frames == ref.n_frames
    np.testing.assert_allclose(rec.gyro, ref.gyro, atol=1e-9)
    np.testing.assert_allclose(rec.accel, ref.accel, atol=1e-6)
    assert rec.median_or_none("fx") == 500.0 and rec.median_or_none("exposure_ns") == 1e7
    findings, _ = run_checks(rec, decode=False)
    assert not [f for f in findings if f.level == ERROR]
