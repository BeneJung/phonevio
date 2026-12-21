"""A Hilti SLAM Challenge sequence (ROS1 bag) as an ASL folder, so that `prepare.py hilti` can
make it a benchmark sequence like EuRoC and TUM-VI (backlog E1, 21 Dec 2026).

The handheld rig (Sevensense Alphasense Core) has five global-shutter fisheye cameras and an IMU
(Bosch BMI085) in one PTP-synchronised unit. This takes cam0 (the forward-left one) and the IMU:

- `mav0/cam0/data/<ns>.png` and `data.csv`: cam0's images, grey, with Kalibr's time shift
  applied (t_imu = t_cam + timeshift_cam_imu); `--half` halves them (2021: 1440x1080);
- `mav0/imu0/data.csv`: the IMU as EuRoC (ns, gyro rad/s, accelerometer m/s^2);
- `mav0/mocap0/data.csv`: the dense 6-DoF ground truth (the IMU's pose, as the challenge's
  `*_imu.txt`: TUM, s), in ASL's order (ns, p, q w x y z), where `make_export.py` reads TUM-VI's;
- `orbslam3.yaml`: ORB-SLAM3's mono-inertial settings for cam0 (KannalaBrandt8, IMU.T_b_c1),
  from upstream's TUM-VI.yaml as template; its IMU noise stays (TUM-VI's BMI160, a phone-class
  Bosch IMU like the BMI085; no noise values for the BMI085 were at hand).

Calibration: the 2022/2023 Kalibr camchain (`calib_3_cam0-1-camchain-imucam.yaml`: T_cam_imu,
equidistant) or the 2021 `calibration.yaml` (cam0's pose in the IMU frame, quaternion x y z w,
KannalaBrandt). Only sequences with dense ground truth make sense here: 2022 exp14, exp16,
exp18; 2021 UZH Tracking Area Run 2, LAB Survey 2.

usage: uv run python -I eval/bench/hilti_to_asl.py <bag> <calibration .yaml> <ground truth .txt>
           <out folder> [--half] [--template <TUM-VI.yaml>]
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

import cv2
import numpy as np
import yaml
from rosbags.highlevel import AnyReader
from scipy.spatial.transform import Rotation

CAMERA_TOPIC = "/alphasense/cam0/image_raw"
IMU_TOPIC = "/alphasense/imu"


def read_calibration(path: Path) -> dict:
    """cam0's intrinsics (fx fy cx cy), fisheye k1-k4, size, T_b_c (IMU <- camera), time shift."""
    data = yaml.safe_load(path.read_text())
    if "cam0" in data and "T_cam_imu" in data["cam0"]:  # Kalibr camchain (2022, 2023)
        c = data["cam0"]
        T_bc = np.linalg.inv(np.array(c["T_cam_imu"], dtype=float))
        return {"K": [float(v) for v in c["intrinsics"]], "k": [float(v) for v in c["distortion_coeffs"]],
                "size": [int(v) for v in c["resolution"]], "T_bc": T_bc,
                "shift_s": float(c.get("timeshift_cam_imu", 0.0))}
    c = data["sensors"]["cam0"]  # 2021: the camera's pose in the IMU frame
    T_bc = np.eye(4)
    T_bc[:3, :3] = Rotation.from_quat(c["extrinsics"]["quaternion"]).as_matrix()
    T_bc[:3, 3] = c["extrinsics"]["translation"]
    q = c["intrinsics"]["parameters"]
    return {"K": [q["fx"], q["fy"], q["cx"], q["cy"]], "k": [q["k1"], q["k2"], q["k3"], q["k4"]],
            "size": list(q["image_size"]), "T_bc": T_bc, "shift_s": 0.0}


def _image(msg) -> np.ndarray:
    raw = np.frombuffer(msg.data, dtype=np.uint8)
    if msg.encoding in ("mono8", "8UC1"):
        return raw.reshape(msg.height, msg.step)[:, :msg.width]
    img = raw.reshape(msg.height, msg.step // 3 if msg.encoding.endswith("8") else msg.step, -1)
    return cv2.cvtColor(img[:, :msg.width], cv2.COLOR_RGB2GRAY if msg.encoding.startswith("rgb")
                        else cv2.COLOR_BGR2GRAY)


def write_settings(template: Path, out: Path, calib: dict, scale: float, fps: float,
                   imu_hz: float) -> None:
    text = template.read_text()
    fx, fy, cx, cy = (v * scale for v in calib["K"])
    values = {"Camera1.fx": fx, "Camera1.fy": fy, "Camera1.cx": cx, "Camera1.cy": cy,
              **{f"Camera1.k{i + 1}": calib["k"][i] for i in range(4)},
              "Camera.width": int(round(calib["size"][0] * scale)),
              "Camera.height": int(round(calib["size"][1] * scale)), "Camera.fps": int(round(fps)),
              "Camera.RGB": 0, "IMU.Frequency": round(imu_hz, 1)}
    for key, value in values.items():
        text, n = re.subn(rf"^{re.escape(key)}:.*$", f"{key}: {value}", text, flags=re.M)
        if not n:
            raise SystemExit(f"{template}: no {key}")
    data = ", ".join(f"{v:.12g}" for v in calib["T_bc"].ravel())
    text = re.sub(r"(IMU\.T_b_c1: !!opencv-matrix.*?data: )\[[^\]]*\]", lambda m: m.group(1) + f"[{data}]",
                  text, flags=re.S)
    out.write_text(text)


def convert(bag: Path, calibration: Path, truth: Path, out: Path, half: bool,
            template: Path) -> None:
    calib = read_calibration(calibration)
    scale = 0.5 if half else 1.0
    cam_dir = out / "mav0" / "cam0" / "data"
    cam_dir.mkdir(parents=True, exist_ok=True)
    (out / "mav0" / "imu0").mkdir(parents=True, exist_ok=True)
    (out / "mav0" / "mocap0").mkdir(parents=True, exist_ok=True)
    shift_ns = int(round(calib["shift_s"] * 1e9))
    stamps, imu = [], []
    with AnyReader([bag]) as reader:
        conns = [c for c in reader.connections if c.topic in (CAMERA_TOPIC, IMU_TOPIC)]
        if {c.topic for c in conns} != {CAMERA_TOPIC, IMU_TOPIC}:
            raise SystemExit(f"{bag}: topics {sorted(c.topic for c in reader.connections)}")
        for conn, _, raw in reader.messages(connections=conns):
            msg = reader.deserialize(raw, conn.msgtype)
            ns = msg.header.stamp.sec * 1_000_000_000 + msg.header.stamp.nanosec
            if conn.topic == IMU_TOPIC:
                w, a = msg.angular_velocity, msg.linear_acceleration
                imu.append((ns, w.x, w.y, w.z, a.x, a.y, a.z))
                continue
            ns += shift_ns
            img = _image(msg)
            if half:
                img = cv2.resize(img, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
            name = cam_dir / f"{ns}.png"
            if not name.exists():
                cv2.imwrite(str(name), img)
            stamps.append(ns)
    stamps.sort()
    (out / "mav0" / "cam0" / "data.csv").write_text(
        "#timestamp [ns],filename\n" + "".join(f"{s},{s}.png\n" for s in stamps))
    imu.sort()
    with open(out / "mav0" / "imu0" / "data.csv", "w") as fh:
        fh.write("#timestamp [ns],w_RS_S_x [rad s^-1],w_RS_S_y [rad s^-1],w_RS_S_z [rad s^-1],"
                 "a_RS_S_x [m s^-2],a_RS_S_y [m s^-2],a_RS_S_z [m s^-2]\n")
        fh.writelines(f"{r[0]},{r[1]:.9f},{r[2]:.9f},{r[3]:.9f},{r[4]:.9f},{r[5]:.9f},{r[6]:.9f}\n"
                      for r in imu)
    gt = np.loadtxt(truth, comments="#", ndmin=2)
    with open(out / "mav0" / "mocap0" / "data.csv", "w") as fh:
        fh.write("#timestamp [ns], p_RS_R_x [m], p_RS_R_y [m], p_RS_R_z [m], q_RS_w [], "
                 "q_RS_x [], q_RS_y [], q_RS_z []\n")
        for r in gt:
            fh.write(f"{int(round(r[0] * 1e9))},{r[1]:.6f},{r[2]:.6f},{r[3]:.6f},"
                     f"{r[7]:.9f},{r[4]:.9f},{r[5]:.9f},{r[6]:.9f}\n")
    rate = lambda ns: 1e9 / float(np.median(np.diff(ns)))
    write_settings(template, out / "orbslam3.yaml", calib, scale, rate(stamps),
                   rate([r[0] for r in imu]))
    print(f"{bag.name}: {len(stamps)} images, {len(imu)} IMU samples, {len(gt)} ground-truth "
          f"poses -> {out}")


if __name__ == "__main__":
    flags = sys.argv[1:]
    template = Path(os.environ.get("ORBSLAM3_UPSTREAM_WORK", Path.home() / ".orbslam3-upstream")
                    ) / "upstream" / "ORB_SLAM3" / "Examples" / "Monocular-Inertial" / "TUM-VI.yaml"
    if "--template" in flags:
        i = flags.index("--template")
        template = Path(flags[i + 1])
        del flags[i:i + 2]
    half = "--half" in flags
    args = [a for a in flags if a != "--half"]
    if len(args) != 4:
        raise SystemExit(__doc__)
    convert(*map(Path, args), half=half, template=template)
