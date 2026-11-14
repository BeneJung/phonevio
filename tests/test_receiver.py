"""The receiver (`phone2vio receive`): a simulated phone talks to the real server over HTTP."""

import io
import json
import socket
import struct
import urllib.request
import zipfile

import cv2
import numpy as np
import pytest

from phone2vio.calib import default_calibration
from phone2vio.importers import load_recording
from phone2vio.simulate import SimConfig, simulate
from phone2vio.video import iter_frames, probe
from phone2vio.webrec import Hub, start_servers

def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _post(url: str, body: bytes, ctype: str = "application/json") -> dict:
    req = urllib.request.Request(url, data=body, headers={"Content-Type": ctype})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


@pytest.fixture(scope="module")
def sim(tmp_path_factory):
    d = tmp_path_factory.mktemp("sim")
    simulate(d, SimConfig(duration_s=4.0))
    return d


@pytest.fixture()
def server(tmp_path):
    hub = Hub(tmp_path / "inbox")
    port = _free_port()
    start_servers(hub, port, _free_port(), tmp_path / "certs")
    return hub, f"http://127.0.0.1:{port}"


def _browser_session(sim, hub, base) -> str:
    """Replay a simulated recording the way the /record page sends it (iOS sign convention)."""
    rec = load_recording(sim)
    sid = _post(base + "/start", json.dumps(
        {"userAgent": "test (Android)", "width": 640, "height": 480}).encode())["id"]
    t_ms = rec.frame_t_ns * 1e-6
    batch = io.BytesIO()
    for idx, img in iter_frames(rec.video, gray=False):
        jpg = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 90])[1].tobytes()
        batch.write(struct.pack("<dI", t_ms[idx], len(jpg)) + jpg)
        if idx % 40 == 39:
            _post(f"{base}/frames?id={sid}", batch.getvalue(), "application/octet-stream")
            batch = io.BytesIO()
    if batch.tell():
        _post(f"{base}/frames?id={sid}", batch.getvalue(), "application/octet-stream")
    it = rec.imu_t_ns * 1e-6
    deg = np.degrees(rec.gyro)
    acc = -rec.accel  # iOS reports the opposite sign of specific force
    imu = [[float(t), *map(float, a), float(g[2]), float(g[0]), float(g[1])]
           for t, a, g in zip(it, acc, deg)]
    up = rec.accel / np.linalg.norm(rec.accel, axis=1, keepdims=True)
    ori = [[float(it[i]), 0.0, float(np.degrees(np.arcsin(up[i, 1]))),
            float(np.degrees(np.arctan2(-up[i, 0], up[i, 2])))] for i in range(0, len(it), 20)]
    _post(f"{base}/imu?id={sid}", json.dumps({"imu": imu, "ori": ori}).encode())
    _post(f"{base}/finish?id={sid}", json.dumps({"frames": rec.n_frames, "dropped": 0,
                                                 "timeSource": "captureTime"}).encode())
    assert hub.sessions[sid].status["stage"] == "queued"
    return sid


def test_browser_recording_roundtrip(sim, server):
    hub, base = server
    ref = load_recording(sim)
    _browser_session(sim, hub, base)
    job = hub.jobs.get_nowait()
    assert job.origin == "browser"
    rec = load_recording(job.path)
    assert rec.source == "web" and rec.n_frames == ref.n_frames
    assert probe(rec.video).n_frames == ref.n_frames
    assert rec.fx is None
    # Sign was sent inverted and must have been restored from the orientation events.
    np.testing.assert_allclose(rec.accel, ref.accel, atol=1e-4)
    np.testing.assert_allclose(rec.gyro, ref.gyro, atol=1e-6)

    # No intrinsics from a browser: the pipeline falls back to a field-of-view guess.
    assert default_calibration(rec, probe(rec.video)).camera.source.startswith("guess")


def test_upload_zip_with_wrapper_folder(sim, server):
    hub, base = server
    sid = _post(base + "/start", json.dumps({"kind": "upload"}).encode())["id"]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for f in sim.iterdir():
            zf.write(f, f"My Session/{f.name}")
    _post(f"{base}/upload?id={sid}&name=..%2F..%2Fevil.zip", buf.getvalue(),
          "application/octet-stream")
    _post(f"{base}/finish?id={sid}", b"{}")
    job = hub.jobs.get_nowait()
    assert job.path.name == "My Session" and hub.inbox in job.path.parents
    assert load_recording(job.path).n_frames > 0


def test_upload_incomplete_is_explained(server):
    hub, base = server
    sid = _post(base + "/start", json.dumps({"kind": "upload"}).encode())["id"]
    _post(f"{base}/upload?id={sid}&name=imu.csv", b"timestamp\n", "application/octet-stream")
    _post(f"{base}/finish?id={sid}", b"{}")
    st = hub.sessions[sid].status
    assert st["stage"] == "failed" and "rgb.mp4" in st["detail"] and hub.jobs.empty()



def test_inbox_accepts_folder_zip_and_loose_files(sim, tmp_path):
    import shutil

    from phone2vio.cli import _inbox_sessions

    inbox = tmp_path / "inbox"
    assert _inbox_sessions(inbox) == []  # creates the folder
    shutil.copytree(sim, inbox / "a_folder")
    shutil.make_archive(str(inbox / "b_zip"), "zip", sim)
    for f in sim.iterdir():  # dragged in without their folder
        shutil.copy(f, inbox / f.name)
    found = _inbox_sessions(inbox)
    assert len(found) == 3 and all(load_recording(p).n_frames > 0 for p in found)
    assert not any(f.is_file() and f.suffix != ".zip" for f in inbox.iterdir())
    assert len(_inbox_sessions(inbox)) == 3  # second call finds the same, unpacks nothing new
