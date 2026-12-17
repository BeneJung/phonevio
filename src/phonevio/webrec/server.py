"""Small HTTP(S) server on the laptop that the phone talks to.

Plain HTTP serves the upload page (no certificate needed). HTTPS, with a self-signed
certificate, serves the in-browser recorder, because browsers only hand out camera and motion
sensors to secure pages.

Only the standard library is used. The server binds to the local network and accepts files
from anyone who can reach it, so it runs only while `phonevio receive` is open.
"""

from __future__ import annotations

import json
import queue
import shutil
import socket
import ssl
import struct
import subprocess
import threading
import time
import zipfile
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from ..importers import find_session

HERE = Path(__file__).parent
MAX_BODY = 8 * 1024**3
CHUNK = 1 << 20


def lan_ip() -> str:
    """Address of this computer on the local network (no packet is sent)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.1", 9))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def make_certificate(ip: str, cache: Path) -> tuple[Path, Path] | None:
    """Self-signed certificate for this IP, via the openssl command line tool."""
    cache.mkdir(parents=True, exist_ok=True)
    key, crt = cache / f"{ip}.key", cache / f"{ip}.crt"
    if key.is_file() and crt.is_file() and time.time() - crt.stat().st_mtime < 300 * 86400:
        return key, crt
    if not shutil.which("openssl"):
        return None
    cmd = ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "365",
           "-keyout", str(key), "-out", str(crt), "-subj", "/CN=phonevio",
           "-addext", f"subjectAltName=IP:{ip},DNS:localhost"]
    try:
        ok = subprocess.run(cmd, capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.SubprocessError):
        ok = False
    return (key, crt) if ok and key.is_file() and crt.is_file() else None


@dataclass
class Job:
    """One recording waiting to be processed."""
    path: Path  # session folder
    origin: str  # "upload" | "browser" | "folder"
    session_id: str | None = None


@dataclass
class Session:
    id: str
    kind: str  # "upload" | "web"
    dir: Path
    meta: dict
    lock: threading.Lock = field(default_factory=threading.Lock)
    n_frames: int = 0
    n_imu: int = 0
    status: dict = field(default_factory=lambda: {"stage": "receiving",
                                                  "message": "Receiving..."})
    image: Path | None = None
    viewer: Path | None = None


class Hub:
    """State shared between the request handlers and the main loop."""

    def __init__(self, inbox: Path):
        self.inbox = Path(inbox)
        self.inbox.mkdir(parents=True, exist_ok=True)
        self.sessions: dict[str, Session] = {}
        self.jobs: queue.Queue[Job] = queue.Queue()
        self.https_port: int | None = None
        self._lock = threading.Lock()

    def new_session(self, kind: str, meta: dict) -> Session:
        with self._lock:
            stamp = time.strftime("%Y%m%d-%H%M%S")
            sid, k = f"{'web' if kind == 'web' else 'upload'}-{stamp}", 1
            while sid in self.sessions or (self.inbox / sid).exists():
                k += 1
                sid = f"{'web' if kind == 'web' else 'upload'}-{stamp}-{k}"
            d = self.inbox / sid
            d.mkdir(parents=True)
            s = Session(sid, kind, d, meta)
            self.sessions[sid] = s
        if kind == "web":
            (d / "frames").mkdir()
            (d / "frames.csv").write_text("index,t_ms\n")
            (d / "imu.csv").write_text("t_ms,ax,ay,az,alpha,beta,gamma\n")
            (d / "orientation.csv").write_text("t_ms,alpha,beta,gamma\n")
        return s

    def set_status(self, sid: str | None, stage: str, message: str, detail: str = "",
                   image: Path | None = None, viewer: Path | None = None) -> None:
        s = self.sessions.get(sid or "")
        if s is None:
            return
        s.image, s.viewer = image, viewer
        s.status = {"stage": stage, "message": message, "detail": detail,
                    "image": image is not None, "viewer": viewer is not None}


def _safe_extract(archive: Path, dest: Path) -> None:
    with zipfile.ZipFile(archive) as zf:
        base = dest.resolve()
        for m in zf.infolist():
            target = (dest / m.filename).resolve()
            if base != target and base not in target.parents:
                raise ValueError(f"unsafe path in archive: {m.filename}")
        zf.extractall(dest)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    hub: Hub  # set on the subclass in start_servers

    def log_message(self, *args) -> None:  # keep the terminal for the pipeline's output
        pass

    # ---- helpers ----
    def _send(self, code: int, body: bytes, ctype: str = "application/json") -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code: int = 200) -> None:
        self._send(code, json.dumps(obj).encode())

    def _error(self, code: int, text: str) -> None:
        self.close_connection = True
        self._send(code, text.encode(), "text/plain; charset=utf-8")

    def _length(self) -> int:
        n = int(self.headers.get("Content-Length") or 0)
        if n < 0 or n > MAX_BODY:
            raise ValueError("body too large")
        return n

    def _body(self) -> bytes:
        n, parts = self._length(), []
        while n > 0:
            chunk = self.rfile.read(min(n, CHUNK))
            if not chunk:
                raise ConnectionError("upload interrupted")
            parts.append(chunk)
            n -= len(chunk)
        return b"".join(parts)

    def _session(self, query: dict) -> Session | None:
        return self.hub.sessions.get((query.get("id") or [""])[0])

    # ---- routes ----
    def do_GET(self) -> None:
        url = urlparse(self.path)
        q = parse_qs(url.query)
        if url.path in ("/", "/index.html"):
            page = (HERE / "index.html").read_text().replace(
                "__HTTPS_PORT__", str(self.hub.https_port or ""))
            self._send(200, page.encode(), "text/html; charset=utf-8")
        elif url.path == "/record":
            self._send(200, (HERE / "page.html").read_bytes(), "text/html; charset=utf-8")
        elif url.path == "/status":
            s = self._session(q)
            self._json(s.status if s else {"stage": "failed", "message": "Unknown session."})
        elif url.path == "/result":
            s = self._session(q)
            if s and s.image and s.image.is_file():
                self._send(200, s.image.read_bytes(), "image/png")
            else:
                self._error(404, "no result")
        elif url.path == "/viewer":  # the run's interactive page (path, map, images)
            s = self._session(q)
            if s and s.viewer and s.viewer.is_file():
                self._send(200, s.viewer.read_bytes(), "text/html; charset=utf-8")
            else:
                self._error(404, "no result")
        else:
            self._error(404, "not found")

    def do_POST(self) -> None:
        url = urlparse(self.path)
        q = parse_qs(url.query)
        try:
            if url.path == "/start":
                meta = json.loads(self._body() or b"{}")
                kind = "upload" if meta.get("kind") == "upload" else "web"
                s = self.hub.new_session(kind, meta)
                self._json({"id": s.id})
                return
            s = self._session(q)
            if s is None:
                self._body()
                self._error(404, "Unknown session; reload the page.")
                return
            if url.path == "/frames" and s.kind == "web":
                self._frames(s)
            elif url.path == "/imu" and s.kind == "web":
                self._imu(s)
            elif url.path == "/upload" and s.kind == "upload":
                self._upload(s, (q.get("name") or ["file"])[0])
            elif url.path == "/finish":
                self._finish(s)
            else:
                self._body()
                self._error(404, "not found")
        except (ValueError, ConnectionError, OSError, struct.error, zipfile.BadZipFile) as e:
            self._error(400, f"{type(e).__name__}: {e}")

    def _frames(self, s: Session) -> None:
        data = memoryview(self._body())
        pos, rows = 0, []
        with s.lock:
            while pos + 12 <= len(data):
                t_ms, size = struct.unpack_from("<dI", data, pos)
                pos += 12
                if size == 0 or pos + size > len(data):
                    raise ValueError("truncated frame batch")
                (s.dir / "frames" / f"{s.n_frames:06d}.jpg").write_bytes(data[pos:pos + size])
                rows.append(f"{s.n_frames},{t_ms:.3f}\n")
                s.n_frames += 1
                pos += size
            with open(s.dir / "frames.csv", "a") as fh:
                fh.writelines(rows)
        self._json({"frames": s.n_frames})

    def _imu(self, s: Session) -> None:
        d = json.loads(self._body())
        num = lambda v: f"{float(v):.6f}" if v is not None else "nan"
        with s.lock:
            with open(s.dir / "imu.csv", "a") as fh:
                for row in d.get("imu", []):
                    if len(row) == 7:
                        fh.write(",".join(num(v) for v in row) + "\n")
                        s.n_imu += 1
            with open(s.dir / "orientation.csv", "a") as fh:
                for row in d.get("ori", []):
                    if len(row) == 4 and None not in row[1:]:
                        fh.write(",".join(num(v) for v in row) + "\n")
        self._json({"imu": s.n_imu})

    def _upload(self, s: Session, name: str) -> None:
        name = Path(name.replace("\\", "/")).name or "file"
        n = self._length()
        with open(s.dir / name, "wb") as fh:
            while n > 0:
                chunk = self.rfile.read(min(n, CHUNK))
                if not chunk:
                    raise ConnectionError("upload interrupted")
                fh.write(chunk)
                n -= len(chunk)
        self._json({"ok": True})

    def _finish(self, s: Session) -> None:
        client = json.loads(self._body() or b"{}")
        if s.kind == "web":
            meta = {**s.meta, **client, "received_frames": s.n_frames, "received_imu": s.n_imu}
            (s.dir / "meta.json").write_text(json.dumps(meta, indent=2))
            if s.n_frames < 2:
                self.hub.set_status(s.id, "failed", "No frames arrived at the laptop.")
                self._json({"ok": False})
                return
            root = s.dir
        else:
            for z in sorted(s.dir.glob("*.zip")):
                _safe_extract(z, s.dir)
                z.unlink()
            root = find_session(s.dir)
            if root is None:
                names = ", ".join(sorted(p.name for p in s.dir.iterdir())[:10]) or "nothing"
                self.hub.set_status(
                    s.id, "failed", "These files are not a complete recording.",
                    "MARS Logger needs gyro_accel.csv, movie_metadata.csv and the video "
                    "(Android also frame_timestamps.txt). PhoneVIO / Stray Scanner needs "
                    "rgb.mp4, odometry.csv and imu.csv (ARKit poses optional).\n"
                    f"Received: {names}")
                self._json({"ok": False})
                return
        self.hub.set_status(s.id, "queued", "Received. Waiting for the pipeline...")
        self.hub.jobs.put(Job(root, "browser" if s.kind == "web" else "upload", s.id))
        self._json({"ok": True})


def start_servers(hub: Hub, port: int, https_port: int, cert_cache: Path
                  ) -> tuple[str, str | None, list[str]]:
    """Start HTTP (upload) and, if a certificate can be made, HTTPS (browser recorder).

    Returns (http_url, https_url or None, problems).
    """
    ip, problems = lan_ip(), []
    if ip.startswith("127."):
        problems.append("This computer has no local network address; the phone cannot reach "
                        "it. Join the same Wi-Fi as the phone, or the phone's hotspot.")
    handler = type("BoundHandler", (Handler,), {"hub": hub})

    def serve(p: int, context: ssl.SSLContext | None) -> None:
        srv = ThreadingHTTPServer(("0.0.0.0", p), handler)
        srv.daemon_threads = True
        if context is not None:
            srv.socket = context.wrap_socket(srv.socket, server_side=True)
        threading.Thread(target=srv.serve_forever, daemon=True).start()

    try:
        serve(port, None)
    except OSError as e:
        raise RuntimeError(f"Port {port} is in use ({e}). Is another `phonevio receive` running? "
                           "Choose another with --port.") from e
    https_url = None
    pair = make_certificate(ip, cert_cache)
    if pair is None:
        problems.append("Could not create a certificate (openssl missing); recording in the "
                        "browser is disabled. Uploading and AirDrop still work.")
    else:
        try:
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(certfile=str(pair[1]), keyfile=str(pair[0]))
            serve(https_port, ctx)
            hub.https_port = https_port
            https_url = f"https://{ip}:{https_port}/record"
        except (OSError, ssl.SSLError) as e:
            problems.append(f"HTTPS server not started ({e}); recording in the browser is "
                            "disabled.")
    return f"http://{ip}:{port}", https_url, problems
