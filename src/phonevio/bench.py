"""Benchmark of Our VIO against ORB-SLAM3 on the same sequences.

Step 0 of `docs/OUR_VIO_VS_ORBSLAM3_PLAN.md`: before any building block is built, every method
runs on the same inputs and is scored the same way, so that each step is measured at once.

Methods (`METHODS`):
- `live`: Our VIO's live chain (`app/PhoneVIO/scripts/live_check`, `lens=1`). Scored is
  `<out>.live`, each position at the scale known when its frame came in. `<out>` itself has the
  scale fitted once more over the whole run at the stop; its error is kept as `se3_at_stop`;
- `pass`: Our VIO's pass after a recording with loop closing and the whole fit
  (`scripts/final_check`, the lens of `recording/lens.txt`);
- `port`: ORB-SLAM3 (our plain 1:1 Swift port), mono-inertial (`scripts/oss_run`); deterministic,
  so run once;
- `cpp`: upstream C++ ORB-SLAM3 4452a3c, mono-inertial, by default through the Docker image of
  `docker/orbslam3`; its threads make runs differ, so it gets as many runs as there are seeds.

Each sequence is a folder `<root>/<name>/` (root: `code/runs`, or `PHONEVIO_BENCH_ROOT`):
- `euroc/`: the export in EuRoC layout (`timestamps.txt`, `mav0/`, `calibration.json`) that
  live_check, the port and the C++ read;
- `recording/`: the app recording (`rgb.mp4`, `odometry.csv`, `imu.csv`, optional `lens.txt`)
  that final_check reads;
- `orbslam3.yaml`: ORB-SLAM3's settings, mono-inertial;
- `reference_tum.txt` in `euroc/` or `recording/`: ground truth at the camera centre
  (time in s, x y z), as `eval/ground_truth/make_export.py` writes it. Without it only coverage,
  start-to-end distance and time are scored.

Variants (`load_variants`, `bench run --variants a,b`): named builds and settings of one method,
listed in a YAML file (`--variants-file`, or PHONEVIO_BENCH_VARIANTS): per variant the method
(live or pass), optionally its own binary, and the name=value options added to its command line.
Each variant gets its own column; map losses and maps started are counted from the run's log.

Scores (as `eval/ground_truth/score.py`, the conventions of ORB-SLAM3's own evaluation of its
inertial modes): ATE as RMSE after SE3 alignment (main number), Sim3 ATE and scale (ground
truth / ours), drift as the median ATE of 10 s and 30 s windows each aligned on its own,
coverage (poses / images), start-to-end distance, wall time per frame and peak memory.
ORB-SLAM3 writes the IMU (body) pose in its inertial modes; it is moved to the camera centre
with `t_imu_cam` of the export's `calibration.json` before scoring.

Beside them (21 Dec 2026), the two scores of the RPG toolbox (rpg_trajectory_evaluation;
Zhang and Scaramuzza 2018) that VIO papers report: the 4-DoF ATE, aligned only in yaw and
translation because a VIO observes gravity, and the relative error over stretches of 10-50 %
of the path. The 4-DoF ATE needs the up direction in both frames: the reference's by kind
(`REFERENCE_UP`), the trajectory's fitted from its poses and the accelerometer
(`trajectory_up`), because ORB-SLAM3 writes its poses relative to its first keyframe, which
is not level. The relative error needs orientations in the reference (8 columns).
"""

from __future__ import annotations

import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import yaml
from scipy.spatial.transform import Rotation, Slerp

from .evaluate import align_4dof, gravity_up, near_reference, umeyama

METHODS = ("live", "pass", "port", "cpp")
DETERMINISTIC = {"port"}
WINDOWS_S = (10.0, 30.0)
# Relative error over stretches of these shares of the reference's path length, as the RPG
# toolbox does by default (rpg_trajectory_evaluation: 10, 20, 30, 40, 50 %).
RPE_SHARES = (0.1, 0.2, 0.3, 0.4, 0.5)
# Up (against gravity) in the reference's frame, by kind of sequence: EuRoC's and TUM-VI's
# ground truth are level with z up (checked on EuRoC MH_01 and V1_01 with the ground truth's
# own orientation and bias: within 0.07 deg); ARKit's world has y up. `up:` in the manifest
# overrides it, `up: none` for a reference that is not level (then no 4-DoF scores).
REFERENCE_UP = {"euroc": "z", "tumvi": "z", "phone": "y"}
_AXES = {"x": (1.0, 0.0, 0.0), "y": (0.0, 1.0, 0.0), "z": (0.0, 0.0, 1.0)}
REPO = Path(__file__).resolve().parents[2]
APP = REPO.parent / "app" / "PhoneVIO"
# The C++ run inside the image of docker/orbslam3, by kind of sequence: upstream's examples
# mono_inertial_euroc and mono_inertial_tum_vi (the latter with its CLAHE); {export},
# {settings}, {work} are mounted.
# The export links its images to the dataset ({images}), mounted at the same path.
_DOCKER = ("docker run --rm -v {export}:/data:ro -v {images}:{images}:ro "
           "-v {settings}:/settings.yaml:ro -v {work}:/work phonevio/orbslam3 ")
_VOC = "/opt/ORB_SLAM3/Vocabulary/ORBvoc.txt /settings.yaml "
CPP_DOCKER = {
    "euroc": _DOCKER + "mono_inertial_euroc " + _VOC + "/data /data/timestamps.txt x",
    "phone": _DOCKER + "mono_inertial_euroc " + _VOC + "/data /data/timestamps.txt x",
    "tumvi": _DOCKER + "mono_inertial_tum_vi " + _VOC + "/data/mav0/cam0/data "
                       "/data/timestamps.txt /data/mav0/imu0/data.csv x",
}


@dataclass
class Sequence:
    name: str
    folder: Path
    kind: str = "euroc"  # euroc | tumvi (also Hilti: fisheye, TUM-VI's example) | phone
    start_end: bool = False  # a walk that ends where it started
    up: str | None = ""  # the reference's up axis (x, y, z, none); "" = REFERENCE_UP of kind

    @property
    def export(self) -> Path:
        return self.folder / "euroc"

    @property
    def recording(self) -> Path:
        return self.folder / "recording"

    @property
    def settings(self) -> Path:
        return self.folder / "orbslam3.yaml"

    @property
    def reference(self) -> Path | None:
        for p in (self.export / "reference_tum.txt", self.recording / "reference_tum.txt"):
            if p.is_file():
                return p
        return None

    def n_images(self) -> int:
        for p in (self.export / "timestamps.txt", self.recording / "timestamps.txt"):
            if p.is_file():
                return sum(1 for ln in p.read_text().splitlines() if ln.strip())
        return 0

    def t_imu_cam(self) -> np.ndarray:
        """Camera centre in the IMU frame (m); zeros when the export does not say."""
        c = self.export / "calibration.json"
        if c.is_file():
            t = json.loads(c.read_text()).get("t_imu_cam")
            if t is not None:
                return np.asarray(t, dtype=float)
        return np.zeros(3)

    def reference_up(self) -> np.ndarray | None:
        """Up (against gravity) in the reference's frame, or None if it is not level."""
        axis = self.up if self.up != "" else REFERENCE_UP.get(self.kind)
        return np.array(_AXES[axis]) if axis in _AXES else None

    def R_imu_cam(self) -> np.ndarray | None:
        c = self.export / "calibration.json"
        R = json.loads(c.read_text()).get("R_imu_cam") if c.is_file() else None
        return None if R is None else np.asarray(R, dtype=float)

    def imu(self) -> tuple[np.ndarray, np.ndarray] | None:
        """(t [s], accelerometer (M, 3) m/s^2, IMU frame) of the export, or None."""
        f = self.export / "mav0" / "imu0" / "data.csv"
        if not f.is_file():
            return None
        d = np.loadtxt(f, delimiter=",", comments="#", ndmin=2)
        return d[:, 0] * 1e-9, d[:, 4:7]

    def can_run(self, method: str, fisheye: bool = False) -> str | None:
        """Why `method` cannot run on this sequence, or None. `fisheye`: the live binary has a
        fisheye model (a variant's `fisheye: true`)."""
        if method in ("live", "port", "cpp") and not (self.export / "timestamps.txt").is_file():
            return "no euroc/ export"
        if method == "pass" and not (self.recording / "imu.csv").is_file():
            return "no recording/"
        if method in ("port", "cpp") and not self.settings.is_file():
            return "no orbslam3.yaml"
        if method == "live" and self.kind == "tumvi" and not fisheye:
            return "live_check has no fisheye model"
        return None


def load_sets(manifest: Path, root: Path | None = None) -> tuple[dict[str, Sequence], dict]:
    """Sequences and named sets of `manifest` (`eval/bench/sets.yaml`)."""
    data = yaml.safe_load(manifest.read_text())
    root = (root or Path(os.environ.get("PHONEVIO_BENCH_ROOT", REPO / "runs"))).resolve()
    seqs = {}
    for name, spec in (data.get("sequences") or {}).items():
        spec = spec or {}
        up = spec.get("up", "")
        seqs[name] = Sequence(name, root / spec.get("folder", name), spec.get("kind", "euroc"),
                              bool(spec.get("start_end", False)),
                              "none" if up is None else str(up).lower())
    sets = data.get("sets") or {}
    for set_name, names in sets.items():
        missing = [n for n in names if n not in seqs]
        if missing:
            raise ValueError(f"set {set_name}: unknown sequences {missing}")
    return seqs, sets


@dataclass
class Variant:
    name: str
    method: str = "live"
    binary: Path | None = None  # None: the check `build_tools` builds
    options: tuple[str, ...] = ()
    fisheye: bool = False  # the binary reads calibration.json's fisheye (TUM-VI live)


def load_variants(path: Path) -> dict[str, Variant]:
    """Variants of a YAML file: `variants: {name: {method, binary, options}}`; options is a
    list or a string of name=value settings, binary may use ~ and $VARS."""
    data = yaml.safe_load(Path(path).read_text()) or {}
    out = {}
    for name, spec in (data.get("variants") or {}).items():
        spec = spec or {}
        method = spec.get("method", "live")
        if method not in ("live", "pass"):
            raise ValueError(f"variant {name}: method must be live or pass, not {method}")
        binary = spec.get("binary")
        binary = Path(os.path.expandvars(os.path.expanduser(binary))) if binary else None
        opts = spec.get("options") or []
        opts = shlex.split(opts) if isinstance(opts, str) else [str(o) for o in opts]
        out[name] = Variant(name, method, binary, tuple(opts), bool(spec.get("fisheye", False)))
    return out


# --- running ---------------------------------------------------------------------------------

@dataclass
class Job:
    seq: Sequence
    method: str  # method, or the variant's name
    run: int  # seed for live and pass, repetition for cpp
    out: Path  # trajectory file this job writes
    variant: Variant | None = None

    @property
    def base(self) -> str:
        return self.variant.method if self.variant else self.method

    @property
    def meta(self) -> Path:
        return self.out.with_suffix(".run.json")


def build_tools(bin_dir: Path, methods: list[str]) -> dict[str, Path]:
    """Compiles the Swift checks the methods need (macOS only) into `bin_dir`."""
    bin_dir = bin_dir.resolve()
    bin_dir.mkdir(parents=True, exist_ok=True)
    tools = {}
    for method, check in (("live", "live_check"), ("pass", "final_check"), ("port", "oss_run")):
        if method not in methods:
            continue
        out = bin_dir / check
        if not out.is_file():
            subprocess.run(["bash", str(APP / "scripts" / check / "build.sh"), str(out)],
                           check=True)
        tools[method] = out
    return tools


def plan_jobs(seqs: list[Sequence], methods: list[str], seeds: int, out_dir: Path,
              variants: dict[str, Variant] | None = None) -> tuple[list[Job], list[str]]:
    """The jobs to run, and the (sequence, method) pairs skipped with the reason. With
    `variants`, `methods` are variant names, each in its own folder."""
    jobs, skipped = [], []
    out_dir = out_dir.resolve()  # the jobs run in their own working folders
    for seq in seqs:
        for method in methods:
            variant = variants[method] if variants else None
            base = variant.method if variant else method
            why = seq.can_run(base, bool(variant and variant.fisheye))
            if why:
                skipped.append(f"{seq.name} {method}: {why}")
                continue
            for k in range(1 if base in DETERMINISTIC else seeds):
                jobs.append(Job(seq, method, k, out_dir / seq.name / method / f"run{k}.txt",
                                variant))
    return jobs, skipped


def _command(job: Job, tools: dict[str, Path], voc: Path | None,
             cpp: str | dict[str, str]) -> tuple[list, Path]:
    """Command line and working folder of a job."""
    seq, work = job.seq, job.out.parent / f"work{job.run}"
    v = job.variant
    tool = str(v.binary if v and v.binary else tools.get(job.base, ""))
    opts = list(v.options) if v else []
    if job.base == "live":
        return [tool, str(seq.export), str(job.out), f"seed={job.run}", "lens=1", *opts], work
    if job.base == "pass":
        lens = seq.recording / "lens.txt"
        extra = shlex.split(lens.read_text()) if lens.is_file() else []
        return [tool, str(seq.recording), str(job.out), f"seed={job.run}", *extra, *opts], work
    if job.method == "port":
        if voc is None:
            raise ValueError("the port needs the vocabulary (--voc)")
        mode = ["--sensor", "mono_inertial", "--dataset", "tumvi"] if seq.kind == "tumvi" else []
        return [str(tools["port"]), str(voc), str(seq.settings.resolve()),
                str(seq.export.resolve()), "x", *mode], work
    if not isinstance(cpp, str):
        cpp = cpp[seq.kind]
    first = next((seq.export / "mav0" / "cam0" / "data").iterdir(), None)
    images = Path(os.path.realpath(first)).parent if first else seq.export.resolve()
    cmd = cpp.format(export=shlex.quote(str(seq.export.resolve())),
                     images=shlex.quote(str(images)),
                     settings=shlex.quote(str(seq.settings.resolve())),
                     work=shlex.quote(str(work.resolve())))
    return shlex.split(cmd), work


def _peak_rss_mb(stderr: str) -> float | None:
    """Peak memory from `/usr/bin/time -l` (macOS, bytes) or `-v` (Linux, kB)."""
    m = re.search(r"(\d+)\s+maximum resident set size", stderr)
    if m:
        return int(m.group(1)) / 1e6
    m = re.search(r"Maximum resident set size \(kbytes\): (\d+)", stderr)
    return int(m.group(1)) / 1e3 if m else None


def run_job(job: Job, tools: dict[str, Path], voc: Path | None,
            cpp: str | dict[str, str]) -> dict:
    """Runs one job unless its result exists; returns its meta data."""
    if job.meta.is_file():
        return json.loads(job.meta.read_text())
    cmd, work = _command(job, tools, voc, cpp)
    work.mkdir(parents=True, exist_ok=True)
    timer = ["/usr/bin/time", "-l" if platform.system() == "Darwin" else "-v"]
    if job.base == "cpp" and cmd[0] == "docker":
        timer = []  # the container's memory is not the client's
    elif not Path(timer[0]).is_file():
        timer = []
    t0 = time.monotonic()
    p = subprocess.run(timer + cmd, cwd=work, capture_output=True, text=True)
    wall = time.monotonic() - t0
    (work / "log.txt").write_text(p.stdout + "\n--- stderr ---\n" + p.stderr)
    if job.base in ("port", "cpp") and (work / "f_x.txt").is_file():
        shutil.copy(work / "f_x.txt", job.out)
    meta = {"sequence": job.seq.name, "method": job.method, "run": job.run, "exit": p.returncode,
            "wall_s": wall, "rss_mb": _peak_rss_mb(p.stderr), "command": cmd}
    job.meta.write_text(json.dumps(meta, indent=1) + "\n")
    return meta


def run_all(jobs: list[Job], tools: dict[str, Path], voc: Path | None,
            cpp: str | dict[str, str] | None = None, parallel: int = 2,
            progress=None) -> list[dict]:
    """Runs the jobs, `parallel` at a time (at most 3-4 heavy jobs machine-wide)."""
    cpp = cpp or CPP_DOCKER
    for job in jobs:
        job.out.parent.mkdir(parents=True, exist_ok=True)

    def one(job: Job) -> dict:
        meta = run_job(job, tools, voc, cpp)
        if progress:
            progress(job, meta)
        return meta

    with ThreadPoolExecutor(max_workers=max(1, parallel)) as pool:
        return list(pool.map(one, jobs))


# --- scoring ---------------------------------------------------------------------------------

def _quat_rows_to_R(q: np.ndarray) -> np.ndarray:
    """(N, 4) as qx qy qz qw -> (N, 3, 3)."""
    q = q / np.linalg.norm(q, axis=1, keepdims=True)
    x, y, z, w = q.T
    return np.stack([
        np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], -1),
        np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], -1),
        np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1)], 1)


def load_poses(path: Path, body_to_cam: np.ndarray | None = None,
               R_imu_cam: np.ndarray | None = None
               ) -> tuple[np.ndarray, np.ndarray, np.ndarray | None]:
    """(t [s], camera centres (N, 3), camera orientations R_wc (N, 3, 3) or None) of a file
    `time[ns] x y z qx qy qz qw`.

    `body_to_cam`: the camera centre in the body frame (m), for ORB-SLAM3's inertial modes,
    which write the IMU pose; then the orientation columns are needed. `R_imu_cam` with it
    turns the IMU's orientation into the camera's."""
    d = np.loadtxt(path, ndmin=2, comments="#")
    if d.size == 0:
        return np.zeros(0), np.zeros((0, 3)), None
    t, p = d[:, 0] * 1e-9, d[:, 1:4].copy()
    R = _quat_rows_to_R(d[:, 4:8]) if d.shape[1] >= 8 else None
    if body_to_cam is not None and np.any(body_to_cam) and R is not None:
        p += R @ body_to_cam
    if R is not None and body_to_cam is not None and R_imu_cam is not None:
        R = R @ R_imu_cam
    order = np.argsort(t)
    return t[order], p[order], None if R is None else R[order]


def load_positions(path: Path, body_to_cam: np.ndarray | None = None
                   ) -> tuple[np.ndarray, np.ndarray]:
    """(t [s], camera centres (N, 3)) of a file `time[ns] x y z qx qy qz qw` (`load_poses`)."""
    return load_poses(path, body_to_cam)[:2]


def trajectory_up(seq: Sequence, path: Path, body_is_imu: bool) -> tuple[np.ndarray | None, dict]:
    """Up (against gravity) in the frame of the trajectory `path` (`evaluate.gravity_up`),
    from its orientations and the export's accelerometer. `body_is_imu`: the orientations are
    the IMU's (ORB-SLAM3's inertial modes); otherwise the camera's (Our VIO), turned with
    `R_imu_cam` of the export. (None, {}) when the file, IMU or calibration is missing."""
    imu = seq.imu()
    R_imu_cam = np.eye(3) if body_is_imu else seq.R_imu_cam()
    d = np.loadtxt(path, ndmin=2, comments="#") if path.is_file() and path.stat().st_size else None
    if imu is None or R_imu_cam is None or d is None or d.shape[1] < 8:
        return None, {}
    d = d[np.argsort(d[:, 0])]
    R_w_imu = _quat_rows_to_R(d[:, 4:8]) @ R_imu_cam.T
    p_imu = d[:, 1:4] if body_is_imu else d[:, 1:4] - R_w_imu @ seq.t_imu_cam()
    return gravity_up(d[:, 0] * 1e-9, p_imu, R_w_imu, *imu)


def _aligned_rmse(p: np.ndarray, g: np.ndarray, with_scale: bool) -> tuple[float, float]:
    s, R, tt = umeyama(p, g, with_scale)
    return float(100 * np.sqrt(np.mean(np.sum((s * p @ R.T + tt - g) ** 2, axis=1)))), s


def _rmse_4dof(p: np.ndarray, g: np.ndarray, up: np.ndarray, ref_up: np.ndarray) -> float:
    R, tt = align_4dof(p, g, up, ref_up)
    return float(100 * np.sqrt(np.mean(np.sum((p @ R.T + tt - g) ** 2, axis=1))))


def rpe_lengths(path_m: float) -> list[float]:
    """The stretch lengths of the relative error: `RPE_SHARES` of the path, in whole metres as
    the RPG toolbox (floor), to 0.1 m for paths under 10 m (phones)."""
    step = 1.0 if path_m >= 10 else 0.1
    return [round(float(d), 1) for d in (np.floor(f * path_m / step) * step for f in RPE_SHARES)
            if d > 0]


def path_length(ref: np.ndarray, hz: float = 20.0) -> float:
    """Metres along a reference (rows t [s], x y z), taken at about `hz` so that the jitter of a
    motion-capture system at 100-200 Hz does not add length; leaves out its gaps."""
    t = ref[:, 0]
    keep = np.concatenate([[0], np.flatnonzero(np.diff(np.floor(t * hz)) > 0) + 1])
    t, p = t[keep], ref[keep, 1:4]
    step = np.linalg.norm(np.diff(p, axis=0), axis=1)
    return float(step[np.diff(t) <= 2.5 / hz].sum())


def relative_error(p: np.ndarray, R_wc: np.ndarray, g: np.ndarray, R_g: np.ndarray,
                   lengths: list[float]) -> dict[float, float]:
    """Relative translation error per stretch length, as the RPG toolbox
    (`compute_relative_error`; Zhang and Scaramuzza 2018): for every pose i, the pose j where
    the reference has gone d further along its path (at most 0.2 d more); the error of the
    relative pose, |t(T_gt_ij^-1 T_est_ij)|, as % of d; mean over all i. No alignment: relative
    poses do not depend on the frame. Same body for both (here the camera); positions at the
    pose times. `lengths` (m): from `rpe_lengths` of the whole reference, the same for every
    method. Returns {d [m]: mean error [%]}, without the lengths no pair reaches."""
    walked = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(g, axis=0), axis=1))])
    out = {}
    for d in lengths:
        j = np.searchsorted(walked, walked + d)
        i = np.flatnonzero(j < len(walked))
        j = j[i]
        ok = walked[j] - walked[i] - d <= 0.2 * d
        i, j = i[ok], j[ok]
        if not len(i):
            continue
        # translation of T_e^-1 T_g with T_e = T_est_i^-1 T_est_j, T_g likewise:
        # R_e^T (t_g - t_e), whose length is |t_g - t_e|
        t_e = np.einsum("nji,nj->ni", R_wc[i], p[j] - p[i])
        t_g = np.einsum("nji,nj->ni", R_g[i], g[j] - g[i])
        out[float(d)] = float(100 * np.mean(np.linalg.norm(t_g - t_e, axis=1)) / d)
    return out


def score_run(t: np.ndarray, p: np.ndarray, ref: np.ndarray | None, n_images: int,
              up: np.ndarray | None = None, ref_up: np.ndarray | None = None,
              R_wc: np.ndarray | None = None) -> dict:
    """Scores of one trajectory (cm unless named otherwise). Beside them, the RPG toolbox's
    two (Zhang and Scaramuzza 2018): with `up` (in the trajectory's frame, `trajectory_up`)
    and `ref_up` (the reference's), `ate4`, the ATE after aligning only yaw and translation;
    with the camera orientations `R_wc` and a reference with orientations (8 columns), `rpe`,
    the relative error (`relative_error`) averaged over the stretch lengths, in % of the
    length (none if a length has no pair: the run covers too little), and `rpe_by_length`."""
    nan = float("nan")
    r = {"coverage": len(t) / n_images if n_images else nan, "poses": int(len(t)),
         "start_end_cm": float(100 * np.linalg.norm(p[-1] - p[0])) if len(p) > 1 else nan,
         "se3": nan, "sim3": nan, "scale": nan, "ate4": nan, "rpe": nan, "rpe_by_length": {}}
    for w in WINDOWS_S:
        r[f"drift{int(w)}"] = nan
    if ref is None or len(t) < 10:
        return r
    # Only poses with a real ground-truth sample nearby, none across a gap of the reference.
    m = near_reference(t, ref[:, 0]) & (t >= ref[0, 0]) & (t <= ref[-1, 0])
    if m.sum() < 10:
        return r
    tm, pm = t[m], p[m]
    g = np.stack([np.interp(tm, ref[:, 0], ref[:, k]) for k in (1, 2, 3)], 1)
    r["se3"], _ = _aligned_rmse(pm, g, False)
    r["sim3"], r["scale"] = _aligned_rmse(pm, g, True)
    for w in WINDOWS_S:
        errs = []
        for start in np.arange(tm[0], tm[-1] - w + 1e-9, w):
            k = (tm >= start) & (tm < start + w)
            if k.sum() >= 10:
                errs.append(_aligned_rmse(pm[k], g[k], False)[0])
        r[f"drift{int(w)}"] = float(np.median(errs)) if errs else nan
    if up is not None and ref_up is not None:
        r["ate4"] = _rmse_4dof(pm, g, up, ref_up)
    if R_wc is not None and ref.shape[1] >= 8:
        rising = np.concatenate([[True], np.diff(ref[:, 0]) > 0])  # Hilti repeats some times
        R_g = Slerp(ref[rising, 0], Rotation.from_quat(ref[rising, 4:8]))(tm).as_matrix()
        lengths = rpe_lengths(path_length(ref))
        by_length = relative_error(pm, R_wc[m], g, R_g, lengths)
        r["rpe_by_length"] = by_length
        # the mean only over all lengths, so that it means the same for every method
        r["rpe"] = float(np.mean(list(by_length.values()))) if len(by_length) == len(
            lengths) and lengths else nan
    return r


def _stats(values: list[float]) -> dict:
    v = np.array([x for x in values if x is not None and np.isfinite(x)], dtype=float)
    if not len(v):
        return {"median": None, "min": None, "max": None, "sd": None, "n": 0}
    return {"median": float(np.median(v)), "min": float(v.min()), "max": float(v.max()),
            "sd": float(v.std(ddof=1)) if len(v) > 1 else 0.0, "n": int(len(v))}


def map_events(traj: Path) -> tuple[int | None, int | None]:
    """(map losses, maps started) of a live or pass run, from its log `<traj>.log` or the
    job's `work<k>/log.txt`; None without a log."""
    for log in (traj.with_name(traj.name + ".log"),
                traj.parent / f"work{traj.stem.removeprefix('run')}" / "log.txt"):
        if log.is_file():
            text = log.read_text(errors="replace")
            return text.count("map lost, coasting"), text.count("started from frame")
    return None, None


def _scored_file(traj: Path, base: str) -> Path:
    """The trajectory to score: for the live chain the one as known live, never the one with
    the scale fitted at the stop."""
    return traj.with_name(traj.name + ".live") if base == "live" else traj


def score_all(seqs: list[Sequence], methods: list[str], out_dir: Path,
              base: dict[str, str] | None = None) -> dict:
    """Scores every run found in `out_dir`; writes and returns `scores.json`. `base`: the
    method of each column that is a variant."""
    base = base or {}
    out_dir.mkdir(parents=True, exist_ok=True)
    result = {}
    for seq in seqs:
        ref_file = seq.reference
        ref = np.loadtxt(ref_file, ndmin=2) if ref_file else None
        n_images = seq.n_images()
        for method in methods:
            folder = out_dir / seq.name / method
            metas = sorted(folder.glob("run*.run.json")) if folder.is_dir() else []
            if not metas:
                continue
            runs = []
            for meta_file in metas:
                meta = json.loads(meta_file.read_text())
                traj = meta_file.with_name(meta_file.name.replace(".run.json", ".txt"))
                kind = base.get(method, method)
                scored = _scored_file(traj, kind)
                frames = n_images or 1
                if scored.is_file() and scored.stat().st_size:
                    body = seq.t_imu_cam() if kind in ("port", "cpp") else None
                    t, p, R_wc = load_poses(scored, body, seq.R_imu_cam())
                    ref_up = seq.reference_up() if ref is not None else None
                    up, grav = (trajectory_up(seq, scored, body is not None) if ref_up is not None
                                else (None, {}))
                    s = score_run(t, p, ref, n_images, up, ref_up, R_wc)
                    s["gravity"] = grav
                else:
                    s = score_run(np.zeros(0), np.zeros((0, 3)), None, n_images)
                    s["coverage"] = 0.0
                s.update(exit=meta["exit"], wall_s=meta["wall_s"], rss_mb=meta.get("rss_mb"),
                         ms_per_frame=1000 * meta["wall_s"] / frames)
                s["losses"], s["maps"] = map_events(traj)
                if kind == "live" and traj.is_file() and traj.stat().st_size:
                    s["se3_at_stop"] = score_run(*load_positions(traj, None), ref, n_images)["se3"]
                runs.append(s)
            keys = ["se3", "sim3", "scale", "coverage", "start_end_cm", "ms_per_frame", "rss_mb",
                    *[f"drift{int(w)}" for w in WINDOWS_S], "ate4", "rpe"]
            events = {k: sum(r[k] for r in runs) if all(r[k] is not None for r in runs) else None
                      for k in ("losses", "maps")}
            if any("se3_at_stop" in r for r in runs):
                keys.append("se3_at_stop")
            result.setdefault(seq.name, {})[method] = {**events,
                "runs": runs, "failed": sum(1 for r in runs if not np.isfinite(r["se3"]))
                if ref is not None else sum(1 for r in runs if r["poses"] == 0),
                **{k: _stats([r.get(k) for r in runs]) for k in keys}}
    (out_dir / "scores.json").write_text(json.dumps(result, indent=1) + "\n")
    return result


# --- table and gate ---------------------------------------------------------------------------

def _fmt(st: dict, digits: int = 1) -> str:
    if not st or st.get("median") is None:
        return "–"
    if st["n"] == 1 or st["min"] == st["max"]:
        return f"{st['median']:.{digits}f}"
    return f"{st['median']:.{digits}f} ({st['min']:.{digits}f}–{st['max']:.{digits}f})"


def table(scores: dict, methods: list[str], compact: bool = False) -> str:
    """Markdown: SE3 ATE per sequence and method, best median in bold; then the other scores.
    `compact` (variants): each cell also gives map losses / maps summed over the runs and the
    median start-to-end distance."""
    lines = ["SE3 ATE in cm, median (min–max) over runs; coverage in %. Best median in bold "
             "among runs that cover at least 90 % of the images."
             + (" Then map losses / maps started, summed over the runs, and the median "
                "start-to-end distance in cm." if compact else ""), "",
             "| sequence | " + " | ".join(methods) + " |",
             "|---|" + "---|" * len(methods)]
    for seq, by_method in scores.items():
        best = None
        for m in methods:
            s = by_method.get(m)
            if s and s["se3"]["median"] is not None and (s["coverage"]["median"] or 0) >= 0.9:
                if best is None or s["se3"]["median"] < by_method[best]["se3"]["median"]:
                    best = m
        cells = []
        for m in methods:
            s = by_method.get(m)
            if not s:
                cells.append("–")
                continue
            cell = _fmt(s["se3"])
            if cell == "–" and s["start_end_cm"]["median"] is not None:
                cell = f"end {_fmt(s['start_end_cm'])}"
            cov = s["coverage"]["median"]
            cell = f"**{cell}**" if m == best else cell
            cell = f"{cell}, {100 * cov:.0f} %" if cov is not None else cell
            if compact:
                if s.get("losses") is not None:
                    cell += f"; {s['losses']}/{s['maps']}"
                if s["start_end_cm"]["median"] is not None and not cell.startswith("end"):
                    cell += f"; end {s['start_end_cm']['median']:.1f}"
            cells.append(cell)
        lines.append(f"| {seq} | " + " | ".join(cells) + " |")
    lines += ["", "Drift (10 s / 30 s windows, cm), 4-DoF ATE (only yaw and translation "
              "aligned, cm) and relative error (RPG toolbox: stretches of 10-50 % of the path, "
              "% of the length), scale (ground truth / ours), start to end (cm), time per "
              "frame (ms), peak memory (MB); medians.", "",
              "| sequence | method | drift 10 s | drift 30 s | 4-DoF ATE | rel. error % | scale "
              "| start-end | losses / maps | ms/frame | MB |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
    for seq, by_method in scores.items():
        for m in methods:
            s = by_method.get(m)
            if not s:
                continue
            med = {k: (s[k]["median"] if s[k]["median"] is not None else None) for k in s
                   if isinstance(s[k], dict)}
            f = lambda v, d=1: "–" if v is None else f"{v:.{d}f}"
            lines.append(f"| {seq} | {m} | {f(med['drift10'])} | {f(med['drift30'])} | "
                         f"{f(med.get('ate4'))} | {f(med.get('rpe'), 2)} | {f(med['scale'], 3)} | {f(med['start_end_cm'])} | "
                         f"{'–' if s.get('losses') is None else str(s['losses']) + ' / ' + str(s['maps'])} | "
                         f"{f(med['ms_per_frame'])} | {f(med['rss_mb'], 0)} |")
    return "\n".join(lines) + "\n"


def compare(new: dict, base: dict, tolerance_cm: float = 0.1, coverage_drop: float = 0.02
            ) -> list[dict]:
    """The regression gate: per (sequence, method) in both, `worse` when the new median SE3
    ATE lies above the baseline's largest run (outside its spread over seeds) or the coverage
    fell by more than `coverage_drop`; `better` when below the smallest run."""
    rows = []
    for seq, by_method in new.items():
        for m, s in by_method.items():
            b = base.get(seq, {}).get(m)
            if not b:
                continue
            verdict = "level"
            nm, bmin, bmax = s["se3"]["median"], b["se3"]["min"], b["se3"]["max"]
            if nm is not None and bmax is not None:
                if nm > bmax + tolerance_cm:
                    verdict = "worse"
                elif nm < bmin - tolerance_cm:
                    verdict = "better"
            elif nm is None and bmax is not None:
                verdict = "worse"
            nc, bc = s["coverage"]["median"], b["coverage"]["median"]
            if nc is not None and bc is not None and nc < bc - coverage_drop:
                verdict = "worse"
            rows.append({"sequence": seq, "method": m, "verdict": verdict, "new": nm,
                         "base_median": b["se3"]["median"], "base_range": (bmin, bmax),
                         "new_coverage": nc, "base_coverage": bc})
    return rows
