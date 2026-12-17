"""Command line interface."""

from __future__ import annotations

import json
import os
import subprocess
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import typer
from rich.progress import Progress

from . import checks as chk
from .calib import Calibration, default_calibration
from .importers import UnknownFormatError, load_recording
from .report import console, print_assumptions, print_findings

app = typer.Typer(add_completion=False, no_args_is_help=True,
                  help="From a smartphone recording to a VIO/SLAM demo.")
REPO = Path(__file__).resolve().parents[2]


def _load(session: Path, preroll: bool = False):
    try:
        return load_recording(session, preroll=preroll)
    except (UnknownFormatError, FileNotFoundError, FileExistsError, ValueError) as e:
        console.print(f"[bold red]Cannot read the recording:[/bold red] {e}", highlight=False)
        raise typer.Exit(2)


def _from_recording(traj: Path, euroc: Path) -> Path:
    """The trajectory from the recording's first frame on. The export puts the frames the
    app kept from before the record button first (preroll/), so that the odometry starts
    the recording with a map; path, start-to-end distance and errors refer to the
    recording alone. Returns `traj` itself when nothing came before."""
    info_file = euroc / "export_info.json"
    info = json.loads(info_file.read_text()) if info_file.is_file() else {}
    if not info.get("preroll_frames"):
        return traj
    start = int(info["recording_from_ns"])
    kept = []
    for line in traj.read_text().splitlines():
        cells = line.split()
        if not cells or line.startswith("#"):
            kept.append(line)
            continue
        t = float(cells[0])
        t_ns = t if t > 1e11 else t * 1e9  # ORB-SLAM3 writes ns, TUM files seconds
        if t_ns >= start - 1000:
            kept.append(line)
    out = traj.with_name(traj.stem + "_recording" + traj.suffix)
    out.write_text("\n".join(kept) + "\n")
    return out


def _bar(label: str):
    prog = Progress(transient=True, console=console)
    task = prog.add_task(label, total=1)

    def update(i: int, n: int) -> None:
        prog.update(task, completed=i + 1, total=max(n, 1))
    return prog, update


@app.command()
def doctor():
    """Check that this computer is ready (Docker, image, tools)."""
    from .doctor import run_doctor
    worst = print_findings(run_doctor(Path.cwd()), "Computer")
    raise typer.Exit(1 if worst == chk.ERROR else 0)


@app.command()
def setup(jobs: int = typer.Option(2, help="Compile jobs for ORB-SLAM3 (2.5 GB RAM each).")):
    """Build the ORB-SLAM3 Docker image (once, 20-25 minutes)."""
    ctx = REPO / "docker" / "orbslam3"
    if not (ctx / "Dockerfile").is_file():
        console.print(f"[red]Dockerfile not found at {ctx}. Run from a git checkout.[/red]")
        raise typer.Exit(2)
    rc = subprocess.call(["docker", "build", "--build-arg", f"SLAM_JOBS={jobs}",
                          "-t", "phonevio/orbslam3", str(ctx)])
    if rc != 0:
        console.print("[bold red]Build failed.[/bold red] If the compiler was killed, Docker ran "
                      "out of memory: retry with `phonevio setup --jobs 1` or give Docker more RAM.")
    raise typer.Exit(rc)


@app.command()
def check(session: Path, no_decode: bool = typer.Option(False, help="Skip image checks.")):
    """Inspect a recording and report anything that would make VIO fail."""
    rec = _load(session)
    findings, _ = chk.run_checks(rec, decode=not no_decode)
    worst = print_findings(findings, f"Recording {rec.root.name}")
    print_assumptions(findings)
    raise typer.Exit(1 if worst == chk.ERROR else 0)


def _selfcalib(rec, info, calib: Calibration, search: float, seconds: float,
               rotation_model: bool = True):
    """Returns (self-calibration result or None, visual motion, image-motion findings)."""
    from .selfcalib.gyro_visual import calibrate, extract_visual_motion
    prog, update = _bar("Tracking image motion")
    with prog:
        vm = extract_visual_motion(rec, calib.camera, max_seconds=seconds, progress=update,
                                   use_rotation_model=rotation_model)
    motion = chk.check_image_motion(vm)
    try:
        res = calibrate(rec, vm, search_s=search)
    except ValueError as e:
        console.print(f"[yellow]\\[WARN][/yellow] Self-calibration skipped: {e}", highlight=False)
        res = None
    if res is not None:
        from .selfcalib.distortion import estimate_for
        res.distortion = estimate_for(rec, vm, res)
    return res, vm, motion


def _print_selfcalib(res, calib: Calibration, vm=None) -> None:
    console.rule("Self-calibration (gyro vs. image motion)")
    p = lambda s: console.print(s, highlight=False)
    p(f"time offset       {res.td_s * 1e3:+7.2f} ms  (+-{res.td_std_s * 1e3:.2f}; halves "
      f"{res.td_halves_s[0] * 1e3:+.1f} / {res.td_halves_s[1] * 1e3:+.1f}; metadata-based "
      f"prior {calib.td_s * 1e3:+.1f})")
    R = np.array(res.R_imu_cam_snapped)
    nominal = np.allclose(R, np.array(calib.R_imu_cam))
    p(f"camera-IMU rot.   {res.snap_angle_deg:.1f} deg from axis-aligned mounting "
      f"{R.astype(int).tolist()} ({'= nominal' if nominal else 'DIFFERS from nominal'})")
    p(f"gyro bias         {np.round(res.gyro_bias, 4).tolist()} rad/s")
    if res.readout_s is not None and res.readout_observable:
        p(f"rolling shutter   readout {res.readout_s * 1e3:.1f} ms along image {res.readout_axis} "
          f"(explains {res.readout_cost_gain * 100:.0f} % more image motion than a global "
          f"shutter; value in use: {calib.readout_s * 1e3:.1f} ms)")
    else:
        p("rolling shutter   readout not observable in this recording (needs faster rotation "
          "or a higher IMU rate)")
    p(f"fit quality       correlation {res.correlation:.2f} (next-best peak "
      f"{res.peak_ratio * 100:.0f} % of it), residual "
      f"{res.residual_rms:.3f} rad/s, {res.n_pairs} frame pairs")
    d = getattr(res, "distortion", None)
    if d is None:
        p("lens distortion   not estimated (too few rotation-only frame pairs)")
    else:
        p(f"lens distortion   k1 {d.k1:+.3f}: {d.corner_shift_px:+.1f} px at the image corner "
          f"({d.work_size[0]}x{d.work_size[1]}; halves {d.corner_shift_halves_px[0]:+.1f} / "
          f"{d.corner_shift_halves_px[1]:+.1f}) -> "
          + ("used" if d.significant else "not used, not clearly different from zero or "
             "inconsistent"))
    if vm is not None and len(vm.t_a):
        p(f"rotation model    rotation-only for {vm.n_rotation_model} of {len(vm.t_a)} pairs "
          "(little parallax), essential matrix for the rest")
    for m in res.messages:
        console.print(f"[yellow]\\[WARN][/yellow] {m}", highlight=False)


def _apply_selfcalib(res, calib: Calibration, features: dict | None = None) -> Calibration:
    """Adopt self-calibration values only where the estimate is trustworthy and the feature
    is switched on."""
    from .features import defaults
    f = features or defaults()
    prov = dict(calib.provenance)
    out = replace(calib, gyro_bias=[float(x) for x in res.gyro_bias])
    from .selfcalib.gyro_visual import PEAK_RATIO_MAX
    if (f["td"] and res.correlation >= 0.6 and np.isfinite(res.td_std_s) and res.td_std_s < 0.003
            and res.peak_ratio <= PEAK_RATIO_MAX):
        out = replace(out, td_s=float(res.td_s))
        prov["td_s"] = "self-calibration (gyro vs. image motion)"
    # A calibration that came with the data (a dataset's Kalibr file) is not replaced.
    given = {k for k in ("distortion", "R_imu_cam") if k in prov
             and not prov[k].startswith(("assumed", "nominal"))}
    if (f["cam_imu_rotation"] and "R_imu_cam" not in given and res.snap_angle_deg < 8.0
            and res.axis_excitation[1] >= 0.08):
        out = replace(out, R_imu_cam=np.array(res.R_imu_cam_snapped).tolist())
        prov["R_imu_cam"] = "self-calibration, snapped to axis-aligned mounting"
    d = getattr(res, "distortion", None)
    if f["distortion"] and "distortion" not in given and d is not None and d.significant:
        # k1 refers to normalised coordinates, so it holds at every image size.
        out = replace(out, distortion=[float(d.k1), float(d.k2), 0.0, 0.0])
        prov["distortion"] = "self-calibration (gyro-predicted feature motion), radial k1"
    if f["readout"] and res.readout_observable and res.readout_s:
        out = replace(out, readout_s=float(res.readout_s), readout_axis=res.readout_axis)
        prov["readout_s"] = (f"self-calibration ({res.readout_s * 1e3:.1f} ms along "
                             f"{res.readout_axis})")
    return replace(out, provenance=prov)


@app.command()
def selfcalib(session: Path,
              search: float = typer.Option(0.5, help="Time offset search range [s]."),
              seconds: float = typer.Option(60.0, help="Seconds of video to use.")):
    """Estimate time offset, camera-IMU rotation and rolling-shutter readout, no target."""
    rec = _load(session)
    _, info = chk.run_checks(rec, decode=False)
    calib = default_calibration(rec, info)
    res, vm, motion = _selfcalib(rec, info, calib, search, seconds)
    print_findings(motion, "Image motion")
    if res is None:
        console.print("[bold red]Self-calibration failed.[/bold red]")
        raise typer.Exit(1)
    _print_selfcalib(res, calib, vm)


def _open_file(path: Path) -> None:
    import platform
    import shutil
    opener = {"Darwin": "open", "Linux": "xdg-open"}.get(platform.system())
    if opener and shutil.which(opener):
        subprocess.run([opener, str(path)], capture_output=True)


def _inbox_sessions(inbox: Path) -> list[Path]:
    """Sessions in the inbox folder: sub-folders, zips (unpacked in place) and loose files."""
    import zipfile

    from .importers import find_session, is_session
    from .webrec.server import _safe_extract

    inbox.mkdir(parents=True, exist_ok=True)
    if is_session(inbox):  # files were dragged in without their folder
        sub = inbox / f"session-{time.strftime('%Y%m%d-%H%M%S')}"
        sub.mkdir()
        for f in [f for f in inbox.iterdir() if f.is_file() and not f.name.startswith(".")
                  and f.suffix.lower() != ".zip"]:
            f.rename(sub / f.name)
        console.print(f"[dim]\\[info][/dim] Loose files in {inbox} moved to {sub.name}/",
                      highlight=False)
    for z in sorted(inbox.glob("*.zip")):
        target = inbox / z.stem
        if target.exists():
            continue
        try:
            target.mkdir()
            _safe_extract(z, target)
        except (OSError, ValueError, zipfile.BadZipFile) as e:
            console.print(f"[yellow]\\[WARN][/yellow] Cannot unpack {z.name}: {e}",
                          highlight=False)
    out: list[Path] = []
    for d in sorted(p for p in inbox.iterdir() if p.is_dir() and not p.name.startswith(".")):
        session = find_session(d)
        if session is not None:
            out.append(session)
        elif any(d.iterdir()):
            console.print(f"[yellow]\\[WARN][/yellow] {d.name}/ is not a complete recording. "
                          "MARS Logger needs gyro_accel.csv, movie_metadata.csv and the video; "
                          "PhoneVIO / Stray Scanner needs rgb.mp4, odometry.csv and imu.csv "
                          "(ARKit poses optional).",
                          highlight=False)
    return out


@app.command()
def run(session: Path = typer.Argument(None, help="Session folder. Without it, every new "
                                       "recording in the inbox folder is processed."),
        out: Path = typer.Option(None, help="Output folder (default: runs/<session name>)."),
        mono: bool = typer.Option(False, help="Monocular only (no IMU)."),
        no_selfcalib: bool = typer.Option(False, help="Use metadata/nominal values only."),
        calibration: Path = typer.Option(None, help="calibration.json to use instead."),
        min_side: int = typer.Option(480, help="Shorter image side after resizing [px]."),
        force: bool = typer.Option(False, help="Continue despite failed checks."),
        inbox: Path = typer.Option(Path("inbox"), help="Folder you drop recordings into."),
        again: bool = typer.Option(False, help="Inbox mode: also redo finished recordings."),
        no_open: bool = typer.Option(False, help="Do not open the plot at the end."),
        odometry: bool = typer.Option(False, help="Loop closure off: pure odometry, so the "
                                      "start-to-end distance of a closed loop measures drift."),
        imu_noise_from_static: bool = typer.Option(
            False, help="Use IMU white noise measured while the phone lay still (inflated "
            "5x) instead of generic phone values. Same as --on static_noise."),
        on: str = typer.Option(None, "--on", help="Features to switch on, comma-separated "
                               "(see `phonevio features`)."),
        off: str = typer.Option(None, "--off", help="Features to switch off, "
                                "comma-separated."),
        readout_ms: float = typer.Option(None, help="Rolling-shutter readout time in ms, "
                                         "overrides metadata and self-calibration."),
        readout_axis: str = typer.Option(None, help="Direction the shutter sweeps: +v (rows "
                                         "top to bottom), -v, +u, -u. Overrides the "
                                         "estimate."),
        engine: str = typer.Option("orbslam3", help="What computes the trajectory: orbslam3 "
                                   "(in Docker) or own (this project's odometry; needs no "
                                   "Docker and no setup)."),
        preroll: bool = typer.Option(False, help="Put what the phonevio app kept from "
                                     "before the record button (preroll/) in front of the "
                                     "recording; results still start with the recording. Off: "
                                     "on the one recording tried it made the own odometry "
                                     "worse (docs/OWN_VIO.md).")):
    """Full pipeline: check, self-calibrate, convert, run the odometry, plot.

    Without SESSION: drop recordings (folders or zips, e.g. from AirDrop) into ./inbox and
    run this; everything new in there is processed.
    """
    if readout_axis is not None and readout_axis not in ("+v", "-v", "+u", "-u"):
        console.print("[bold red]--readout-axis must be +v, -v, +u or -u.[/bold red]")
        raise typer.Exit(2)
    if engine not in ("orbslam3", "own"):
        console.print("[bold red]--engine must be orbslam3 or own.[/bold red]")
        raise typer.Exit(2)
    extra = {"features": _features(on, off, odometry, imu_noise_from_static),
             "readout": (readout_ms, readout_axis), "engine": engine, "preroll": preroll}
    if session is not None:
        _run_one(session, out, mono, no_selfcalib, calibration, min_side, force, no_open, **extra)
        return
    sessions = _inbox_sessions(inbox)
    todo = [s for s in sessions
            if again or not (Path("runs") / s.name / "trajectory.png").is_file()]
    if not todo:
        console.print(
            f"Nothing new in {inbox.resolve()}"
            + (f" ({len(sessions)} recording(s) already done; --again repeats them)."
               if sessions else ".")
            + "\nDrop a recording there (the session folder or a zip, e.g. straight from "
            "AirDrop) and run this again.", highlight=False)
        raise typer.Exit(0 if sessions else 1)
    failed = []
    for k, s in enumerate(todo, 1):
        console.rule(f"[bold]Recording {k} of {len(todo)}: {s.name}[/bold]")
        try:
            _run_one(s, None, mono, no_selfcalib, calibration, min_side, force, no_open, **extra)
        except typer.Exit as e:
            if e.exit_code not in (0, None):
                failed.append(s.name)
    if len(todo) > 1:
        console.rule("Summary")
        for s in todo:
            mark = "[bold red]failed[/bold red]" if s.name in failed else "[green]ok[/green]"
            console.print(f"  {mark}  {s.name}  -> runs/{s.name}/", highlight=False)
    if failed:
        raise typer.Exit(1)


def _features(on: str | None, off: str | None, odometry: bool = False,
              static_noise: bool = False) -> dict[str, bool]:
    from .features import resolve
    legacy = {}
    if odometry:
        legacy["loop_closure"] = False
    if static_noise:
        legacy["static_noise"] = True
    try:
        return resolve(on, off, **legacy)
    except ValueError as e:
        console.print(f"[bold red]{e}[/bold red]", highlight=False)
        raise typer.Exit(2)


@app.command()
def features():
    """List the features that --on / --off switch, with their defaults."""
    from .features import FEATURES
    for name, (default, text) in FEATURES.items():
        console.print(f"  {name:<17} {'on ' if default else 'off'}  {text}", highlight=False)


def _apply_static_noise(rec, calib: Calibration) -> Calibration:
    from .imu_noise import INFLATION, estimate_static
    st = estimate_static(rec)
    if st is None:
        console.print("[yellow]\\[WARN][/yellow] --imu-noise-from-static: the phone never lay "
                      "still for 2 s; generic IMU noise is used.", highlight=False)
        return calib
    noise = dict(calib.imu_noise, gyro_noise=INFLATION * st.gyro_noise,
                 accel_noise=INFLATION * st.accel_noise)
    prov = dict(calib.provenance, imu_noise=f"white noise measured at rest ({st.duration_s:.1f} "
                f"s) x{INFLATION:g}; random walks generic")
    return replace(calib, imu_noise=noise, provenance=prov)


def _print_result(summary: dict, metric: bool) -> None:
    unit = "m" if metric else "units (no scale)"
    console.print(f"  path length {summary['path_length']:.2f} {unit}, start-to-end distance "
                  f"{summary['start_end_distance']:.2f}", highlight=False)
    pct = summary.get("start_end_pct_of_path")
    lc = summary.get("loop_check")
    if pct is not None:
        if summary.get("loop_closing") is False:
            from .evaluate import VO_DRIFT_BAND_PCT
            lo, hi = VO_DRIFT_BAND_PCT
            console.print(f"  odometry drift  {pct:.1f} % of the path (visual odometry typically "
                          f"drifts {lo:g}-{hi:g} %; valid only if the recording ends where it "
                          "started)", highlight=False)
        else:
            console.print("  [dim]loop closure was on, so the start-to-end distance is not "
                          "odometry drift; rerun with --odometry to measure drift[/dim]",
                          highlight=False)
    if lc is not None:
        if lc.get("returned"):
            console.print(f"  [green]\\[ ok ][/green] the recording ends where it started: first and "
                          f"last image match ({lc['inliers']} matches, parallax "
                          f"{lc['parallax_deg']:.0f} deg)", highlight=False)
        elif lc.get("overlap"):
            console.print(f"  [yellow]\\[WARN][/yellow] first and last image show the same scene "
                          f"but from another place (parallax {lc['parallax_deg']:.0f} deg): "
                          "start-to-end distance is no error measure", highlight=False)
        else:
            console.print(f"  [yellow]\\[WARN][/yellow] first and last image do not match "
                          f"({lc['inliers']} geometric matches): the recording did not end where "
                          "it started, so start-to-end distance is no error measure",
                          highlight=False)
    if "ate_rmse_se3" in summary:
        console.print(f"  vs. phone tracker: ATE {summary['ate_rmse_se3']:.3f} m (SE3), "
                      f"{summary['ate_rmse_sim3']:.3f} m (Sim3), scale "
                      f"{summary['scale_est_to_ref']:.3f}", highlight=False)


def _run_one(session: Path, out: Path | None, mono: bool, no_selfcalib: bool,
             calibration: Path | None, min_side: int, force: bool, no_open: bool,
             features: dict[str, bool] | None = None,
             readout: tuple[float | None, str | None] = (None, None),
             engine: str = "orbslam3", preroll: bool = False) -> None:
    from .configs.orbslam3 import write_orbslam3_yaml
    from .evaluate import evaluate
    from .export.euroc import export_euroc
    from .runners.orbslam3 import docker_running, image_available, run_orbslam3

    from .features import changed, defaults
    f = features or defaults()
    odometry = not f["loop_closure"]
    timing: dict[str, float] = {}
    t_start = time.time()
    rec = _load(session, preroll=preroll)
    out = out or Path("runs") / rec.root.name
    out.mkdir(parents=True, exist_ok=True)
    (out / "features.json").write_text(json.dumps(f, indent=2))
    if changed(f):
        console.print("  features changed from the defaults: " + ", ".join(
            f"{k} {'on' if v else 'off'}" for k, v in changed(f).items()), highlight=False)

    t0 = time.time()
    findings, info = chk.run_checks(rec)
    worst = print_findings(findings, f"1/5  Recording {rec.root.name}")
    timing["check"] = time.time() - t0
    if worst == chk.ERROR and not force:
        console.print("Fix the problems above, or rerun with --force to try anyway.")
        raise typer.Exit(1)
    if engine != "own" and not docker_running():
        console.print("[bold red]Docker is not running.[/bold red] Start Docker Desktop (Linux: "
                      "`sudo systemctl start docker`), wait until it is ready, and run this "
                      "again.")
        raise typer.Exit(1)
    if engine != "own" and not image_available():
        console.print("[bold red]The ORB-SLAM3 image is not built.[/bold red] Run "
                      "`phonevio setup` first (`phonevio doctor` checks everything).")
        raise typer.Exit(1)

    t0 = time.time()
    calib = Calibration.from_json(calibration) if calibration else default_calibration(rec, info)
    vm = None
    if not no_selfcalib and not calibration:
        res, vm, motion = _selfcalib(rec, info, calib, 0.5, 60.0,
                                     rotation_model=f["rotation_model"])
        print_findings(motion, "Image motion")
        findings = findings + motion
        if res is not None:
            _print_selfcalib(res, calib, vm)
            calib = _apply_selfcalib(res, calib, f)
    print_assumptions(findings)
    if f["static_noise"]:
        calib = _apply_static_noise(rec, calib)
    if readout[0] is not None or readout[1] is not None:
        prov = dict(calib.provenance)
        if readout[0] is not None:
            calib = replace(calib, readout_s=readout[0] * 1e-3)
            prov["readout_s"] = f"given on the command line ({readout[0]:g} ms)"
        if readout[1] is not None:
            calib = replace(calib, readout_axis=readout[1])
            prov["readout_axis"] = f"given on the command line ({readout[1]})"
        calib = replace(calib, provenance=prov)
    timing["selfcalib"] = time.time() - t0
    console.rule("2/5  Calibration in use")
    for k, v in calib.provenance.items():
        console.print(f"  {k:<10} {v}", highlight=False)

    t0 = time.time()
    console.rule("3/5  Convert to EuRoC format")
    rs = f["rs_correction"]
    if rs and calib.readout_axis is None:
        console.print("[yellow]\\[WARN][/yellow] rs_correction skipped: the readout direction "
                      "is unknown (not in the metadata, not observable in the recording).",
                      highlight=False)
        rs = False
    prog, update = _bar("Extracting frames" + (" and correcting rolling shutter" if rs else ""))
    with prog:
        calib_x = export_euroc(rec, info, calib, out / "euroc", min_side=min_side,
                               progress=update, rs_correction=rs)
    exp = json.loads((out / "euroc" / "export_info.json").read_text())
    if exp.get("rs_corrected"):
        console.print(f"  rolling shutter corrected: readout {exp['rs_readout_s'] * 1e3:.1f} ms "
                      f"along {exp['rs_readout_axis']}, median largest shift "
                      f"{exp['rs_max_shift_px_median']:.1f} px per frame", highlight=False)
    if exp.get("preroll_frames"):
        console.print(f"  {exp['preroll_frames']} frames from before the record button go first "
                      "(the results start with the recording)", highlight=False)
    console.print(f"  {exp['frames']} frames at {exp['fps']:.1f} fps, "
                  f"{calib_x.camera.width}x{calib_x.camera.height}, {exp['imu_samples']} IMU "
                  f"samples -> {out / 'euroc'}", highlight=False)
    write_orbslam3_yaml(calib_x, exp["fps"], out / "orbslam3.yaml", loop_closing=not odometry)
    timing["convert"] = time.time() - t0

    own = None
    if engine == "own":
        console.rule("4/5  Own visual-inertial odometry")
        from .vio.pipeline import run_euroc, write_orbslam_style
        t0 = time.time()
        with console.status(f"Tracking and odometry on {exp['frames']} frames..."):
            own = run_euroc(out / "euroc")
        timing["own_vio"] = time.time() - t0
        timing["total"] = time.time() - t_start
        (out / "timing.json").write_text(json.dumps(timing, indent=2))
        if own.valid.sum() < 10:
            console.print("[bold red]No trajectory:[/bold red] the odometry never found a map. "
                          "See docs/RECORDING.md for how to record.")
            raise typer.Exit(1)
        traj, metric = out / "f_own.txt", True
        write_orbslam_style(own, traj)
        maps = int(own.vo.segment.max() + 1)
        console.print(f"[green]\\[ ok ][/green] {int(own.valid.sum())} poses "
                      f"({100 * own.valid.mean():.0f} % of frames, "
                      f"{100 * own.from_vision.mean():.0f} % located by the camera) in "
                      f"{timing['own_vio']:.0f} s; metres from the {own.metres_from}",
                      highlight=False)
        if maps > 1:
            console.print(f"[yellow]\\[WARN][/yellow] the map was lost {maps - 1} time(s); the "
                          "pieces are joined by the inertial sensors, which is less accurate",
                          highlight=False)
    else:
        console.rule("4/5  ORB-SLAM3")
        modes = [False] if mono else [True, False]
        result = None
        for inertial in modes:
            label = "monocular-inertial" if inertial else "monocular"
            t0 = time.time()
            with console.status(f"Running ORB-SLAM3 ({label}) on {exp['frames']} frames..."):
                result = run_orbslam3(out / "euroc", out / "orbslam3.yaml", out, inertial=inertial)
            timing[f"orbslam3_{'inertial' if inertial else 'mono'}"] = time.time() - t0
            if result.ok:
                console.print(f"[green]\\[ ok ][/green] {label}: {result.n_poses} poses "
                              f"({result.coverage * 100:.0f} % of frames) in {result.seconds:.0f} s",
                              highlight=False)
                break
            console.print(f"[bold red]\\[FAIL][/bold red] {label}", highlight=False)
            for p in result.problems:
                console.print(f"       [dim]-> {p}[/dim]", highlight=False)
            console.print(f"       [dim]-> log: {result.log}[/dim]", highlight=False)
            if inertial and len(modes) > 1:
                console.print("  Falling back to monocular (no metric scale).")

        timing["total"] = time.time() - t_start
        (out / "timing.json").write_text(json.dumps(timing, indent=2))
        if result is None or result.trajectory is None:
            console.print("[bold red]No trajectory.[/bold red] See the hints above and "
                          "docs/RECORDING.md for how to record.")
            raise typer.Exit(1)

    console.rule("5/5  Result")
    ref = out / "euroc" / "reference_tum.txt"
    if own is None:
        traj, metric = result.trajectory, result.trajectory.name.startswith("f_inertial")
        if not metric and f["mono_scale"]:
            from .monoscale import estimate_scale, write_scaled
            est = estimate_scale(traj, out / "euroc", calib_x.R_imu_cam)
            if est is None:
                console.print("  metric scale: too little tracked motion to estimate it from the "
                              "accelerometer", highlight=False)
            else:
                console.print(f"  metric scale from the accelerometer (loosely coupled): "
                              f"{est.scale:.3f} m per unit (halves {est.scale_halves[0]:.3f} / "
                              f"{est.scale_halves[1]:.3f}, gravity {est.gravity_free_norm:.2f} m/s^2)",
                              highlight=False)
                if est.trustworthy:
                    traj = out / "f_mono_metric.txt"
                    write_scaled(result.trajectory, traj, est.scale)
                    metric = True
                else:
                    console.print(f"  [yellow]\\[WARN][/yellow] not used: {est.reason}",
                                  highlight=False)
    traj = _from_recording(traj, out / "euroc")
    summary = evaluate(traj, out, ref if ref.is_file() else None,
                       title=f"{rec.root.name} ({rec.source})", euroc=out / "euroc",
                       loop_closing=False if own is not None else not odometry)
    _print_result(summary, metric)
    from .applog import camera_summary, hint_summary
    for line in hint_summary(rec.root) + camera_summary(rec.root):
        console.print(f"  {line}", highlight=False)
    from .viewer import build_viewer
    viewer = build_viewer(out, traj, out / "euroc", ref if ref.is_file() else None,
                          title=f"{rec.root.name} ({rec.source})", vm=vm, td_s=calib.td_s,
                          metric=metric, cloud=own.cloud if own is not None else None)
    if own is not None and own.cloud is not None:
        from .vio.pipeline import write_ply
        write_ply(own.cloud, out / "map.ply")
        console.print(f"  map: {out / 'map.ply'} ({len(own.cloud.xyz)} points)", highlight=False)
    console.print(f"  viewer: {viewer}", highlight=False)
    console.print(f"  plot: {out / 'trajectory.png'}\n  total time {timing['total']:.0f} s",
                  highlight=False)
    if not no_open:
        _open_file(out / "trajectory.png")


@app.command()
def repeat(run_dir: Path = typer.Argument(..., help="Output folder of an earlier `run`, e.g. "
                                          "runs/advio-15."),
           n: int = typer.Option(5, "-n", help="Number of ORB-SLAM3 runs."),
           odometry: bool = typer.Option(False, help="Loop closure off (drift measurement)."),
           mono: bool = typer.Option(False, help="Monocular only.")):
    """Run ORB-SLAM3 N times on a converted recording and report median and spread.

    ORB-SLAM3 is not deterministic (RANSAC, multithreading), so one run says little; the
    lecture recommends error statistics and boxplots (VAMR L10).
    """
    import re

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from .evaluate import evaluate
    from .runners.orbslam3 import docker_running, run_orbslam3

    euroc, settings = run_dir / "euroc", run_dir / "orbslam3.yaml"
    if not (euroc / "timestamps.txt").is_file() or not settings.is_file():
        console.print(f"[bold red]{run_dir} has no converted recording.[/bold red] Run "
                      "`phonevio run <session>` first.", highlight=False)
        raise typer.Exit(2)
    if not docker_running():
        console.print("[bold red]Docker is not running.[/bold red]")
        raise typer.Exit(1)
    mode = ("odometry" if odometry else "slam") + ("-mono" if mono else "")
    base = run_dir / f"repeat-{mode}"
    base.mkdir(exist_ok=True)
    text = settings.read_text()
    lc_line = f"loopClosing: {0 if odometry else 1}"
    if re.search(r"^loopClosing:", text, flags=re.MULTILINE):
        text = re.sub(r"^loopClosing:.*$", lc_line, text, flags=re.MULTILINE)
    else:
        text = text.replace("Camera.RGB: 1", f"Camera.RGB: 1\n{lc_line}")
    (base / "orbslam3.yaml").write_text(text)
    ref = euroc / "reference_tum.txt"

    rows = []
    for k in range(1, n + 1):
        out = base / f"{k:02d}"
        with console.status(f"ORB-SLAM3 run {k} of {n} ({mode})..."):
            r = run_orbslam3(euroc, base / "orbslam3.yaml", out, inertial=not mono)
        row = {"run": k, "ok": r.ok, "coverage": r.coverage, "seconds": r.seconds}
        if r.trajectory is not None:
            row.update(evaluate(_from_recording(r.trajectory, euroc), out, ref if ref.is_file() else None,
                                euroc=euroc if k == 1 else None, loop_closing=not odometry))
        rows.append(row)
        console.print(f"  run {k}: " + ("ok" if r.ok else "[red]failed[/red]")
                      + f", {r.coverage * 100:.0f} % tracked"
                      + (f", start-end {row['start_end_distance']:.2f}"
                         if "start_end_distance" in row else "")
                      + (f", ATE {row['ate_rmse_se3']:.3f} m" if "ate_rmse_se3" in row else ""),
                      highlight=False)

    metrics = [("start_end_pct_of_path", "start-end [% of path]"),
               ("ate_rmse_se3", "ATE SE3 [m]"), ("ate_rmse_sim3", "ATE Sim3 [m]"),
               ("scale_est_to_ref", "scale vs. reference"), ("coverage", "frames tracked")]
    stats = {"mode": mode, "runs": n, "succeeded": sum(r["ok"] for r in rows)}
    present = []
    for key, label in metrics:
        vals = [r[key] for r in rows if key in r]
        if vals:
            v = np.array(vals, float)
            stats[key] = {"median": float(np.median(v)), "min": float(v.min()),
                          "max": float(v.max()), "values": v.tolist()}
            present.append((key, label, v))
    (base / "repeats.json").write_text(json.dumps({"stats": stats, "runs": rows}, indent=2,
                                                  default=str))
    if present:
        fig, axes = plt.subplots(1, len(present), figsize=(2.6 * len(present), 3.4))
        for ax, (_, label, v) in zip(np.atleast_1d(axes), present):
            ax.boxplot(v, widths=0.5)
            ax.plot(np.ones(len(v)), v, "k.", alpha=0.6)
            ax.set_title(label, fontsize=9); ax.set_xticks([]); ax.grid(alpha=0.3)
        fig.suptitle(f"{run_dir.name}: {stats['succeeded']} of {n} ORB-SLAM3 runs ({mode})",
                     fontsize=10)
        fig.tight_layout()
        fig.savefig(base / "repeats.png", dpi=130)
        plt.close(fig)
    console.rule(f"{stats['succeeded']} of {n} runs succeeded ({mode})")
    for key, label, v in present:
        console.print(f"  {label:<24} median {np.median(v):.3f}  range {v.min():.3f}-"
                      f"{v.max():.3f}", highlight=False)
    console.print(f"  -> {base / 'repeats.png'}, {base / 'repeats.json'}", highlight=False)


ABLATION_DEFAULT = ("td", "cam_imu_rotation", "rotation_model", "distortion", "readout",
                    "rs_correction", "static_noise")


@app.command()
def ablate(session: Path = typer.Argument(..., help="Session folder."),
           only: str = typer.Option(",".join(ABLATION_DEFAULT), "--features",
                                    help="Features to switch, one at a time."),
           n: int = typer.Option(6, "-n", help="ORB-SLAM3 runs per variant."),
           out: Path = typer.Option(None, help="Output folder (default: "
                                    "runs/<session>/ablation)."),
           odometry: bool = typer.Option(False, help="Loop closure off in every variant.")):
    """Measure what each feature is worth: baseline, then each feature switched alone.

    Every variant is converted once and ORB-SLAM3 runs N times on it; a difference only
    counts if it is larger than the spread between runs of the same variant.
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from .features import _names, defaults
    try:
        names = _names(only)
    except ValueError as e:
        console.print(f"[bold red]{e}[/bold red]", highlight=False)
        raise typer.Exit(2)
    rec = _load(session)
    base = out or Path("runs") / rec.root.name / "ablation"
    base_f = defaults()
    if odometry:
        base_f["loop_closure"] = False
    variants = [("baseline", base_f)]
    for name in names:
        variants.append((f"{name}-{'off' if base_f[name] else 'on'}",
                         dict(base_f, **{name: not base_f[name]})))
    console.print(f"{len(variants)} variants x {n} ORB-SLAM3 runs -> {base}", highlight=False)

    results = {}
    for label, f in variants:
        console.rule(f"[bold]Variant {label}[/bold]")
        vdir = base / label
        try:
            _run_one(session, vdir, False, False, None, 480, True, True, features=f)
        except typer.Exit as e:
            if e.exit_code not in (0, None):
                console.print(f"[red]Variant {label} failed before ORB-SLAM3 repeats.[/red]")
                results[label] = None
                continue
        repeat(vdir, n=n, odometry=not f["loop_closure"], mono=False)
        mode = "odometry" if not f["loop_closure"] else "slam"
        results[label] = json.loads((vdir / f"repeat-{mode}" / "repeats.json").read_text())

    rows = []
    for label, r in results.items():
        st = (r or {}).get("stats", {})
        rows.append({"variant": label, "succeeded": st.get("succeeded", 0), "runs": n,
                     **{k: st[k]["median"] for k in ("ate_rmse_sim3", "ate_rmse_se3",
                                                     "coverage", "start_end_pct_of_path")
                        if k in st},
                     "ate_sim3_values": st.get("ate_rmse_sim3", {}).get("values", [])})
    (base / "ablation.json").write_text(json.dumps(rows, indent=2))
    console.rule("Ablation summary (medians)")
    ref = next((r.get("ate_rmse_sim3") for r in rows if r["variant"] == "baseline"), None)
    for r in rows:
        a = r.get("ate_rmse_sim3")
        vals = r["ate_sim3_values"]
        spread = f"{min(vals) * 100:.1f}-{max(vals) * 100:.1f}" if vals else "-"
        diff = (f"{(a - ref) * 100:+.1f} cm vs baseline" if a is not None and ref is not None
                and r["variant"] != "baseline" else "")
        console.print(f"  {r['variant']:<22} {r['succeeded']}/{n} ok   ATE Sim3 "
                      + (f"{a * 100:5.1f} cm (range {spread})" if a is not None else "   -  ")
                      + (f"   tracked {r['coverage'] * 100:.0f} %" if "coverage" in r else "")
                      + f"   {diff}", highlight=False)
    data = [(r["variant"], r["ate_sim3_values"]) for r in rows if r["ate_sim3_values"]]
    if data:
        fig, ax = plt.subplots(figsize=(1.1 * len(data) + 2, 3.8))
        ax.boxplot([np.array(v) * 100 for _, v in data], widths=0.5)
        for k, (_, v) in enumerate(data, 1):
            ax.plot(np.full(len(v), k), np.array(v) * 100, "k.", alpha=0.6)
        ax.set_xticks(range(1, len(data) + 1), [lbl for lbl, _ in data], rotation=30,
                      ha="right", fontsize=8)
        ax.set_ylabel("ATE Sim3 [cm]")
        ax.set_title(f"{rec.root.name}: one feature switched per variant, {n} runs each",
                     fontsize=9)
        ax.grid(alpha=0.3)
        fig.tight_layout()
        fig.savefig(base / "ablation.png", dpi=130)
        plt.close(fig)
    console.print(f"  -> {base / 'ablation.png'}, {base / 'ablation.json'}", highlight=False)


@app.command()
def demo(dest: Path = typer.Option(Path("data"), help="Where to store the sample.")):
    """Download a public iPhone recording (ADVIO 15, 55 MB) and run the full pipeline on it."""
    import urllib.request
    import zipfile
    url = "https://zenodo.org/api/records/1476931/files/advio-15.zip/content"
    seq = dest / "advio-15"
    if not (seq / "iphone" / "frames.mov").is_file():
        dest.mkdir(parents=True, exist_ok=True)
        archive = dest / "advio-15.zip"
        console.print(f"Downloading {url}")
        try:
            urllib.request.urlretrieve(url, archive)
            with zipfile.ZipFile(archive) as zf:
                zf.extractall(dest)
        except (OSError, zipfile.BadZipFile) as e:
            console.print(f"[bold red]Download failed:[/bold red] {e}. Check the network "
                          f"connection, or download the file by hand into {dest}.")
            raise typer.Exit(1)
        archive.unlink()
    _run_one(seq, None, False, False, None, 480, False, False)


@app.command()
def receive(dest: Path = typer.Option(Path("inbox"), help="Where received recordings go."),
          port: int = typer.Option(8000, help="Port of the upload page."),
          https_port: int = typer.Option(8443, help="Port of the in-browser recorder."),
          no_open: bool = typer.Option(False, help="Do not open the plot when a run ends."),
          once: bool = typer.Option(False, help="Exit after the first recording."),
          engine: str = typer.Option("orbslam3", help="orbslam3 (in Docker) or own (no "
                                     "Docker, no setup).")):
    """Show a QR code; the phone uploads a recording (or records in its browser) and it runs."""
    import queue

    import segno

    from .runners.orbslam3 import docker_running, image_available
    from .webrec import Hub, Job, start_servers

    hub = Hub(dest)
    try:
        http_url, https_url, problems = start_servers(
            hub, port, https_port, Path.home() / ".cache" / "phonevio")
    except RuntimeError as e:
        console.print(f"[bold red]{e}[/bold red]", highlight=False)
        raise typer.Exit(1)
    if engine == "own":
        pass  # needs neither Docker nor the image
    elif not docker_running():
        problems.append("Docker is not running; recordings will be received but cannot run. "
                        "Start Docker Desktop.")
    elif not image_available():
        problems.append("The ORB-SLAM3 image is not built yet; recordings will be received but "
                        "cannot run. Run `phonevio setup` in another terminal.")

    console.rule("phonevio is waiting for a recording")
    segno.make(http_url, error="m").terminal(compact=True)  # prints the QR code
    console.print(f"  [bold]1. Upload:[/bold]  scan the code with the phone camera, or open "
                  f"[bold]{http_url}[/bold]\n"
                  + (f"  [bold]2. No app:[/bold]  record in the browser at {https_url} "
                     "(experimental; accept the certificate warning once)\n" if https_url else "")
                  + "  Phone and laptop must be on the same network. University Wi-Fi often "
                  "blocks this:\n  use the phone's hotspot instead. Stop with Ctrl-C.",
                  highlight=False)
    for p in problems:
        console.print(f"[yellow]\\[WARN][/yellow] {p}", highlight=False)

    def process(job: Job) -> None:
        name = job.path.name if job.path.name not in ("", "Downloads") else "session"
        out = Path("runs") / name
        console.rule(f"New recording ({job.origin}): {job.path}")
        hub.set_status(job.session_id, "processing", "Processing on the laptop...")
        try:
            _run_one(job.path, out, False, False, None, 480, False, no_open, engine=engine)
            ok, why = True, ""
        except typer.Exit as e:
            ok, why = e.exit_code in (0, None), "see the laptop for the reason"
        except Exception as e:  # noqa: BLE001 - keep waiting for the next recording
            console.print(f"[bold red]Unexpected error:[/bold red] {type(e).__name__}: {e}",
                          highlight=False)
            ok, why = False, f"{type(e).__name__}: {e}"
        plot = out / "trajectory.png"
        if ok and plot.is_file():
            detail = ""
            summary = out / "summary.json"
            if summary.is_file():
                sm = json.loads(summary.read_text())
                detail = (f"path length {sm.get('path_length', float('nan')):.2f}, start-to-end "
                          f"{sm.get('start_end_distance', float('nan')):.2f}")
                if "ate_rmse_se3" in sm:
                    detail += f"\nATE vs. phone tracker {sm['ate_rmse_se3']:.3f} m"
            page = out / "viewer.html"
            hub.set_status(job.session_id, "done", "Done.", detail, image=plot,
                           viewer=page if page.is_file() else None)
        else:
            hub.set_status(job.session_id, "failed", "The run failed.", why)
        console.rule("Waiting for the next recording")

    try:
        while True:
            try:
                job = hub.jobs.get(timeout=1.0)
            except queue.Empty:
                continue
            process(job)
            if once:
                break
    except KeyboardInterrupt:
        console.print("Stopped.")


@app.command()
def simulate(out: Path, seconds: float = 20.0, td_ms: float = 12.0, readout_ms: float = 20.0):
    """Write a synthetic rolling-shutter recording with known ground truth (for testing)."""
    from .simulate import SimConfig
    from .simulate import simulate as sim
    truth = sim(out, SimConfig(duration_s=seconds, td_s=td_ms * 1e-3,
                               readout_s=readout_ms * 1e-3))
    console.print(f"Wrote {out}; centre-row time offset {truth['td_center_row_s'] * 1e3:.1f} ms")


@app.command()
def pull(dest: Path = typer.Option(Path("data"), help="Where to store sessions."),
         all_sessions: bool = typer.Option(False, "--all", help="Pull every session.")):
    """Copy the latest MARS Logger session from a connected Android phone."""
    from .pull import PullError, list_sessions, pull_session
    try:
        sessions = list_sessions()
        if not sessions:
            console.print("[yellow]No MARS Logger sessions on the phone.[/yellow] In newer app "
                          "versions use Settings > Export Recording Data first.")
            raise typer.Exit(1)
        for remote in (sessions if all_sessions else sessions[-1:]):
            local = pull_session(remote, dest)
            console.print(f"Pulled {remote} -> {local}", highlight=False)
        console.print(f"Next: phonevio run '{local}'", highlight=False)
    except PullError as e:
        console.print(f"[bold red]{e}[/bold red]", highlight=False)
        raise typer.Exit(1)


bench_app = typer.Typer(no_args_is_help=True,
                        help="Our VIO against ORB-SLAM3 on the same sequences "
                             "(docs/OUR_VIO_VS_ORBSLAM3_PLAN.md, step 0).")
app.add_typer(bench_app, name="bench")
_BENCH_SETS = REPO / "eval" / "bench" / "sets.yaml"


def _bench_variants(variants: str | None, variants_file: Path | None):
    """The chosen variants of the variants file, or None without --variants."""
    if not variants:
        return None
    from . import bench
    path = variants_file or Path(os.environ.get("PHONEVIO_BENCH_VARIANTS",
                                                REPO / "eval" / "bench" / "variants.yaml"))
    if not Path(path).is_file():
        console.print(f"[bold red]No variants file[/bold red] {path} (--variants-file or "
                      "PHONEVIO_BENCH_VARIANTS)", highlight=False)
        raise typer.Exit(2)
    known = bench.load_variants(Path(path))
    names = [v.strip() for v in variants.split(",") if v.strip()]
    if names == ["all"]:
        names = list(known)
    unknown = [n for n in names if n not in known]
    if unknown:
        console.print(f"[bold red]Unknown variants {unknown}[/bold red] in {path}; "
                      f"known: {', '.join(known)}", highlight=False)
        raise typer.Exit(2)
    return {n: known[n] for n in names}


def _bench_selection(set_name: str, only: str | None, methods: str, manifest: Path,
                     root: Path | None, variants: dict | None = None):
    from . import bench
    seqs, sets = bench.load_sets(manifest, root)
    if set_name not in sets:
        console.print(f"[bold red]No set {set_name}[/bold red] in {manifest}: "
                      f"{', '.join(sets)}", highlight=False)
        raise typer.Exit(2)
    names = [n for n in sets[set_name] if not only or n in only.split(",")]
    if variants:
        return [seqs[n] for n in names], list(variants)
    chosen = [m.strip() for m in methods.split(",") if m.strip()]
    unknown = [m for m in chosen if m not in bench.METHODS]
    if unknown:
        console.print(f"[bold red]Unknown methods {unknown}[/bold red]; "
                      f"known: {', '.join(bench.METHODS)}", highlight=False)
        raise typer.Exit(2)
    return [seqs[n] for n in names], chosen


@bench_app.command("run")
def bench_run(
        out: Path = typer.Argument(..., help="Output folder; finished runs in it are kept."),
        set_name: str = typer.Option("quick", "--set", help="Set of eval/bench/sets.yaml."),
        only: str = typer.Option(None, help="Only these sequences of the set, comma separated."),
        methods: str = typer.Option("live,pass,port,cpp", help="Comma separated."),
        seeds: int = typer.Option(5, help="Seeds of live and pass, runs of the C++."),
        parallel: int = typer.Option(2, help="Jobs at a time (3-4 heavy jobs machine-wide)."),
        voc: Path = typer.Option(None, help="ORB vocabulary for the port "
                                 "(default: app/PhoneVIO/vocabulary/ORBvoc.bin)."),
        cpp: str = typer.Option(None, help="Command of a C++ run, with {export}, {settings}, "
                                "{work}; default: the Docker image of docker/orbslam3."),
        bin_dir: Path = typer.Option(None, help="Where the Swift checks are built "
                                     "(default: <out>/bin)."),
        manifest: Path = typer.Option(_BENCH_SETS, help="Sets and sequences."),
        root: Path = typer.Option(None, help="Folder of the sequences (default: code/runs or "
                                  "PHONEVIO_BENCH_ROOT)."),
        variants: str = typer.Option(None, help="Named variants instead of --methods, comma "
                                     "separated, or all: one column each."),
        variants_file: Path = typer.Option(None, help="YAML of the variants (default: "
                                           "PHONEVIO_BENCH_VARIANTS or eval/bench/variants.yaml).")):
    """Run the methods on a set of sequences, then score them (as `bench score`)."""
    from . import bench
    chosen_variants = _bench_variants(variants, variants_file)
    seqs, chosen = _bench_selection(set_name, only, methods, manifest, root, chosen_variants)
    out.mkdir(parents=True, exist_ok=True)
    jobs, skipped = bench.plan_jobs(seqs, chosen, seeds, out, chosen_variants)
    for s in skipped:
        console.print(f"[yellow]skipped[/yellow] {s}", highlight=False)
    voc = voc or bench.APP / "vocabulary" / "ORBvoc.bin"
    if any(j.method == "port" for j in jobs) and not voc.is_file():
        console.print(f"[bold red]No vocabulary at {voc}[/bold red]: run "
                      "app/PhoneVIO/scripts/make_vocabulary/build.sh", highlight=False)
        raise typer.Exit(2)
    tools = bench.build_tools(bin_dir or out / "bin",
                              sorted({j.base for j in jobs if not (j.variant and j.variant.binary)}))
    done = [0]

    def progress(job, meta):
        done[0] += 1
        mark = "[green]ok[/green]" if meta["exit"] == 0 else f"[red]exit {meta['exit']}[/red]"
        console.print(f"{done[0]}/{len(jobs)} {job.seq.name} {job.method} run{job.run} {mark} "
                      f"{meta['wall_s']:.0f} s", highlight=False)

    bench.run_all(jobs, tools, voc, cpp, parallel, progress)
    bench_score(out, set_name, only, methods, None, manifest, root, variants, variants_file)


@bench_app.command("score")
def bench_score(
        out: Path = typer.Argument(..., help="Output folder of `bench run`."),
        set_name: str = typer.Option("quick", "--set", help="Set of eval/bench/sets.yaml."),
        only: str = typer.Option(None, help="Only these sequences, comma separated."),
        methods: str = typer.Option("live,pass,port,cpp", help="Comma separated."),
        baseline: Path = typer.Option(None, help="scores.json of an earlier run: the gate "
                                      "fails if a sequence got worse beyond its spread."),
        manifest: Path = typer.Option(_BENCH_SETS, help="Sets and sequences."),
        root: Path = typer.Option(None, help="Folder of the sequences."),
        variants: str = typer.Option(None, help="Named variants, as in `bench run`."),
        variants_file: Path = typer.Option(None, help="YAML of the variants.")):
    """Score the runs of an output folder: scores.json and table.md."""
    from . import bench
    chosen_variants = _bench_variants(variants, variants_file)
    seqs, chosen = _bench_selection(set_name, only, methods, manifest, root, chosen_variants)
    base = {n: v.method for n, v in (chosen_variants or {}).items()}
    scores = bench.score_all(seqs, chosen, out, base)
    text = bench.table(scores, chosen, compact=bool(chosen_variants))
    (out / "table.md").write_text(text)
    console.print(text, highlight=False, markup=False)
    if baseline:
        rows = bench.compare(scores, json.loads(baseline.read_text()))
        (out / "gate.json").write_text(json.dumps(rows, indent=1) + "\n")
        worse = [r for r in rows if r["verdict"] == "worse"]
        for r in rows:
            if r["verdict"] != "level":
                colour = "red" if r["verdict"] == "worse" else "green"
                console.print(f"[{colour}]{r['verdict']}[/{colour}] {r['sequence']} "
                              f"{r['method']}: {r['new']} cm against {r['base_median']} "
                              f"(range {r['base_range'][0]}-{r['base_range'][1]})",
                              highlight=False)
        console.print(f"GATE: {'FAILED, ' + str(len(worse)) + ' worse' if worse else 'PASSED'}",
                      highlight=False)
        if worse:
            raise typer.Exit(1)


@app.command("compare")
def compare_cmd(
        recording: Path = typer.Argument(..., help="Phone session folder (rgb.mp4, imu.csv) or a "
                                         "prepared sequence folder (code/runs/<name>)."),
        out: Path = typer.Option(None, help="Output folder (default: <sequence>/compare); "
                                 "finished runs in it are kept."),
        methods: str = typer.Option("pass,cpp", help="Comma separated: pass (Our VIO), cpp "
                                    "(ORB-SLAM3 upstream C++); empty for loaded ones only."),
        seeds: int = typer.Option(1, help="Runs per method (seeds of Our VIO)."),
        load: list[str] = typer.Option(None, help="name=trajectory file to score too "
                                       "(time[ns] x y z qx qy qz qw); repeatable."),
        pass_binary: Path = typer.Option(None, help="A final_check built elsewhere (default: "
                                         "built from app/PhoneVIO)."),
        cpp: str = typer.Option(None, help="Command of a C++ run, with {export}, {settings}, "
                                "{work}; default: native ~/.orbslam3-upstream build, else Docker."),
        parallel: int = typer.Option(2, help="Jobs at a time (3-4 heavy jobs machine-wide).")):
    """Compare methods on one recording: ATE (SE3, Sim3), scale, tracked share, maps, runtime."""
    from . import compare as cmp
    chosen = [m.strip() for m in methods.split(",") if m.strip()]
    bad = [m for m in chosen if m not in ("pass", "cpp", "live")]
    loaded = {}
    for item in load or []:
        name, _, path = item.partition("=")
        if not path or not Path(path).is_file():
            bad.append(item)
        loaded[name] = Path(path)
    if bad:
        console.print(f"[bold red]Not understood:[/bold red] {bad} (methods: pass, cpp, live; "
                      "--load name=file)", highlight=False)
        raise typer.Exit(2)
    try:
        seq = cmp.sequence(recording)
    except ValueError as e:
        console.print(f"[bold red]{e}[/bold red]", highlight=False)
        raise typer.Exit(2)
    out = out or seq.folder / "compare"

    def progress(job, meta):
        mark = "[green]ok[/green]" if meta["exit"] == 0 else f"[red]exit {meta['exit']}[/red]"
        console.print(f"{job.method} run{job.run} {mark} {meta['wall_s']:.0f} s", highlight=False)

    text, skipped = cmp.compare(seq.folder, out, chosen, seeds, loaded, parallel, cpp,
                                pass_binary, progress)
    for s in skipped:
        console.print(f"[yellow]skipped[/yellow] {s}", highlight=False)
    console.print(text, highlight=False, markup=False)
    console.print(f"Written: {out / 'table.md'}", highlight=False)


if __name__ == "__main__":
    app()
