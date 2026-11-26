"""A self-contained HTML viewer for one run: open it in any browser, no install, no network.

Four panels, laid out like the VO result figure of the VAMR course (lecture 1): the current
image with its corners, feature counts over time, the local trajectory around the current
pose, and the whole trajectory against the phone's own tracker. A time slider and a play
button step through the recording. Everything (thumbnails as JPEG, trajectories as JSON) is
embedded in the one file, so it can be mailed or opened years later.
"""

from __future__ import annotations

import base64
import json
from pathlib import Path

import cv2
import numpy as np

from .evaluate import load_trajectory, umeyama


def _thumbs(cam_dir: Path, times: np.ndarray, width: int) -> tuple[list[str], list[int]]:
    files = sorted(cam_dir.glob("*.png"))
    stamps = np.array([int(f.stem) for f in files]) * 1e-9
    imgs, counts = [], []
    for t in times:
        img = cv2.imread(str(files[int(np.argmin(np.abs(stamps - t)))]), cv2.IMREAD_GRAYSCALE)
        pts = cv2.goodFeaturesToTrack(img, 500, 0.01, 12)
        s = width / img.shape[1]
        small = cv2.cvtColor(cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA),
                             cv2.COLOR_GRAY2BGR)
        for x, y in ([] if pts is None else pts.reshape(-1, 2) * s):
            cv2.circle(small, (int(x), int(y)), 2, (60, 200, 60), -1, cv2.LINE_AA)
        ok, buf = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, 70])
        imgs.append(base64.b64encode(buf.tobytes()).decode() if ok else "")
        counts.append(0 if pts is None else len(pts))
    return imgs, counts


def build_viewer(out_dir: Path, traj: Path, euroc: Path, reference: Path | None = None,
                 title: str = "", vm=None, td_s: float = 0.0, fps: float = 5.0,
                 width: int = 360, metric: bool = True) -> Path:
    out_dir = Path(out_dir)
    t, p = load_trajectory(traj, "ns")
    ref = None
    if reference is not None and Path(reference).is_file():
        tr, pr = load_trajectory(reference)
        inside = (t >= tr[0]) & (t <= tr[-1])
        if inside.sum() >= 10:
            pr_i = np.stack([np.interp(t[inside], tr, pr[:, k]) for k in range(3)], axis=1)
            s, R, tt = umeyama(p[inside], pr_i, with_scale=not metric)
            p = p @ (s * R).T + tt  # estimate in the reference frame
            ref = {"t": (tr - t[0]).round(3).tolist(), "xyz": pr.round(4).tolist()}
    ax = np.argsort(-np.ptp(p, axis=0))[:2]
    times = np.arange(t[0], t[-1], 1.0 / fps)
    imgs, corners = _thumbs(Path(euroc) / "mav0" / "cam0" / "data", times, width)

    stats = {}
    if vm is not None and len(getattr(vm, "st_t", [])):
        # The self-calibration counts seconds from the first video frame on the camera clock;
        # the trajectory is on the IMU clock (camera stamp + td).
        st_t = vm.st_t + vm.t0_ns * 1e-9 + td_s - t[0]
        stats = {"t": st_t.round(3).tolist(), "tracked": vm.st_tracked.astype(int).tolist(),
                 "inliers": vm.st_inliers.astype(int).tolist()}
    data = {
        "title": title, "unit": "m" if metric else "units", "axes": [int(a) for a in ax],
        "t": (t - t[0]).round(3).tolist(), "xyz": p.round(4).tolist(),
        "frames": {"t": (times - t[0]).round(3).tolist(), "jpg": imgs, "corners": corners},
        "ref": ref, "stats": stats,
    }
    html = _TEMPLATE.replace("/*DATA*/null", json.dumps(data, separators=(",", ":")))
    path = out_dir / "viewer.html"
    path.write_text(html)
    return path


_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>phone2vio viewer</title>
<style>
body{font:14px system-ui,sans-serif;margin:16px;background:#fafafa;color:#222}
h1{font-size:17px;margin:0 0 4px}.sub{color:#666;margin-bottom:10px}
.grid{display:grid;grid-template-columns:repeat(2,minmax(300px,1fr));gap:12px;max-width:1100px}
.card{background:#fff;border:1px solid #ddd;border-radius:6px;padding:8px}
.card h2{font-size:13px;margin:0 0 6px;color:#444;font-weight:600}
canvas,img{width:100%;display:block}.ctl{margin:10px 0;display:flex;gap:10px;align-items:center;max-width:1100px}
input[type=range]{flex:1}button{font:inherit;padding:3px 12px}
</style></head><body>
<h1 id="title"></h1><div class="sub" id="sub"></div>
<div class="ctl"><button id="play">Play</button><input type="range" id="slider" min="0" value="0">
<span id="time"></span></div>
<div class="grid">
<div class="card"><h2>Current image (green: corners)</h2><img id="frame"></div>
<div class="card"><h2>Features over time</h2><canvas id="feat" height="260"></canvas></div>
<div class="card"><h2>Local trajectory (last 5 s)</h2><canvas id="local" height="300"></canvas></div>
<div class="card"><h2>Full trajectory</h2><canvas id="full" height="300"></canvas></div>
</div>
<script>
const D=/*DATA*/null;
const A=D.axes,L="xyz";
document.getElementById("title").textContent=D.title||"phone2vio run";
document.getElementById("sub").textContent=(D.ref?"grey: phone tracker (reference), ":"")+
 "blue: estimate. Axes "+L[A[0]]+" / "+L[A[1]]+" in "+D.unit+".";
const sl=document.getElementById("slider");sl.max=D.frames.t.length-1;
function idxAt(ts,x){let lo=0,hi=ts.length-1;while(lo<hi){const m=(lo+hi)>>1;if(ts[m]<x)lo=m+1;else hi=m}return lo}
function fit(cv){const r=window.devicePixelRatio||1;const w=cv.clientWidth;cv.width=w*r;cv.height=cv.getAttribute("height")*r;
 const c=cv.getContext("2d");c.setTransform(r,0,0,r,0,0);return [c,w,+cv.getAttribute("height")]}
function frameOf(pts){let x0=1e9,x1=-1e9,y0=1e9,y1=-1e9;for(const p of pts){x0=Math.min(x0,p[A[0]]);x1=Math.max(x1,p[A[0]]);
 y0=Math.min(y0,p[A[1]]);y1=Math.max(y1,p[A[1]])}return [x0,x1,y0,y1]}
function view(c,w,h,b,pad){const sx=(w-2*pad)/Math.max(b[1]-b[0],1e-6),sy=(h-2*pad)/Math.max(b[3]-b[2],1e-6),s=Math.min(sx,sy);
 const cx=(b[0]+b[1])/2,cy=(b[2]+b[3])/2;return p=>[w/2+(p[A[0]]-cx)*s,h/2-(p[A[1]]-cy)*s]}
function line(c,pts,f,col,lw){c.strokeStyle=col;c.lineWidth=lw;c.beginPath();pts.forEach((p,i)=>{const q=f(p);i?c.lineTo(q[0],q[1]):c.moveTo(q[0],q[1])});c.stroke()}
function dot(c,q,col,r){c.fillStyle=col;c.beginPath();c.arc(q[0],q[1],r,0,7);c.fill()}
function scalebar(c,w,h,b){const span=b[1]-b[0];const m=Math.pow(10,Math.floor(Math.log10(span/3)));const f=(w-40)/Math.max(span,1e-6);
 c.fillStyle="#555";c.fillRect(20,h-14,m*Math.min(f,(h-40)/Math.max(b[3]-b[2],1e-6)),2);c.font="11px system-ui";c.fillText(m+" "+D.unit,20,h-18)}
function traj(cv,now,local){const [c,w,h]=fit(cv);c.clearRect(0,0,w,h);const k=idxAt(D.t,now);
 let pts=D.xyz,refpts=D.ref?D.ref.xyz:null;
 if(local){const k0=idxAt(D.t,now-5);pts=D.xyz.slice(k0,k+1);if(refpts){refpts=refpts.slice(idxAt(D.ref.t,now-5),idxAt(D.ref.t,now)+1)}}
 if(pts.length<2)return;const b=frameOf(local?pts:(refpts?pts.concat(refpts):pts));
 if(local){const m=Math.max(b[1]-b[0],b[3]-b[2],0.2)/2,cx=(b[0]+b[1])/2,cy=(b[2]+b[3])/2;b[0]=cx-m;b[1]=cx+m;b[2]=cy-m;b[3]=cy+m}
 const f=view(c,w,h,b,20);if(refpts&&refpts.length>1)line(c,refpts,f,"#bbb",3);
 line(c,local?pts:D.xyz.slice(0,k+1),f,"#1f6fd1",1.6);if(!local){c.globalAlpha=.25;line(c,D.xyz,f,"#1f6fd1",1);c.globalAlpha=1;
 dot(c,f(D.xyz[0]),"#2a2",4);dot(c,f(D.xyz[D.xyz.length-1]),"#c22",4)}dot(c,f(D.xyz[k]),"#000",4);scalebar(c,w,h,b)}
function feat(now){const cv=document.getElementById("feat");const [c,w,h]=fit(cv);c.clearRect(0,0,w,h);
 const T=D.t[D.t.length-1];const X=t=>30+(w-40)*t/T;
 const S=D.stats&&D.stats.t?D.stats:null;let ymax=10;
 const ser=S?[["tracked",S.t,S.tracked,"#1f6fd1"],["inliers",S.t,S.inliers,"#2a2"]]:[["corners",D.frames.t,D.frames.corners,"#1f6fd1"]];
 ser.forEach(s=>s[2].forEach(v=>ymax=Math.max(ymax,v)));const Y=v=>h-20-(h-30)*v/ymax;
 // shade where the estimate has no pose (tracking lost)
 c.fillStyle="#fde2e2";for(let i=1;i<D.t.length;i++){if(D.t[i]-D.t[i-1]>0.5)c.fillRect(X(D.t[i-1]),10,X(D.t[i])-X(D.t[i-1]),h-30)}
 ser.forEach(([n,ts,vs,col],j)=>{c.strokeStyle=col;c.lineWidth=1.3;c.beginPath();ts.forEach((t,i)=>{i?c.lineTo(X(t),Y(vs[i])):c.moveTo(X(t),Y(vs[i]))});c.stroke();
 c.fillStyle=col;c.font="11px system-ui";c.fillText(n,40+j*70,14)});
 c.fillStyle="#555";c.fillText(ymax,2,14);c.fillText("0",2,h-20);c.fillText("time [s]",w-60,h-4);
 c.strokeStyle="#000";c.beginPath();c.moveTo(X(now),10);c.lineTo(X(now),h-20);c.stroke()}
function show(i){const now=D.frames.t[i];document.getElementById("frame").src="data:image/jpeg;base64,"+D.frames.jpg[i];
 document.getElementById("time").textContent=now.toFixed(1)+" s";traj(document.getElementById("local"),now,true);
 traj(document.getElementById("full"),now,false);feat(now)}
let timer=null;document.getElementById("play").onclick=e=>{if(timer){clearInterval(timer);timer=null;e.target.textContent="Play";return}
 e.target.textContent="Pause";timer=setInterval(()=>{let i=+sl.value+1;if(i>+sl.max)i=0;sl.value=i;show(i)},200)};
sl.oninput=()=>show(+sl.value);window.onresize=()=>show(+sl.value);
const h0=/t=([0-9.]+)/.exec(location.hash);sl.value=h0?idxAt(D.frames.t,+h0[1]):0;show(+sl.value);
</script></body></html>
"""
