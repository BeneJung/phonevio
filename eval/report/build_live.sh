#!/bin/bash
# build_live.sh <app commit> <out binary>: the app's live stage (scripts/live_check) on Linux.
# Only the PNG reader is replaced (ImageIO is Apple-only): ffmpeg decodes each picture to 8-bit gray.
# The report used b0bbd41 plus the one-line gyro-axes fix of app commit 6afb319
# (tcfg.mounting = cfg.mounting in scripts/live_check/main.swift) -> live-b14fix.
# Needs: APP = phonevio-app checkout, SWIFTC = Swift 6.1 swiftc (default: swiftc on PATH), ffmpeg.
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd); W=${PHONEVIO_WORK:-$HOME/vamr-eval}; SWIFTC=${SWIFTC:-swiftc}
D=$W/srclive-$1; rm -rf "$D"; mkdir -p "$D"
git -C "$APP" archive $1 PhoneVIO/OurVIO scripts/live_check/main.swift scripts/tracker_options.swift | tar x -C $D
mkdir $D/b; cp $D/PhoneVIO/OurVIO/*.swift $D/scripts/tracker_options.swift $D/b/
python3 -I - "$D" "$H/linux/reader.swift" <<'P'
import re,sys
d=sys.argv[1]; m=open(d+'/scripts/live_check/main.swift').read()
i=m.index('/// The image as stored'); j=m.index('\n}\n',i)+3
m=m[:i]+'''/// The image as stored: decoded by ffmpeg to 8-bit gray (Linux stand-in for ImageIO).
func gray(_ url: URL) -> (data: [UInt8], width: Int, height: Int)? {
    guard let h = try? Data(contentsOf: url, options: .alwaysMapped), h.count > 24 else { return nil }
    let w = Int(h[16]) << 24 | Int(h[17]) << 16 | Int(h[18]) << 8 | Int(h[19])
    let ht = Int(h[20]) << 24 | Int(h[21]) << 16 | Int(h[22]) << 8 | Int(h[23])
    let p = Process(); p.executableURL = URL(fileURLWithPath: "/usr/bin/ffmpeg")
    p.arguments = ["-v", "error", "-i", url.path, "-f", "rawvideo", "-pix_fmt", "gray", "-"]
    let pipe = Pipe(); p.standardOutput = pipe
    guard (try? p.run()) != nil else { return nil }
    let out = pipe.fileHandleForReading.readDataToEndOfFile(); p.waitUntilExit()
    return out.count == w * ht ? ([UInt8](out), w, ht) : nil
}
'''+m[j:]
m=re.sub(r'^import (ImageIO|CoreGraphics|simd)\n','',m,flags=re.M)
open(d+'/b/main.swift','w').write(m)
w=open(d+'/b/WholeFit.swift').read()
old="let rP = Rt * (pj - pi - vi * T - (0.5 * T * T) * g) - (m.dp + m.jPg * dbg + m.jPa * dba)"
if old in w: w=w.replace(old,"let rPa: D3 = pj - pi - vi * T - (0.5 * T * T) * g; let rPb: D3 = m.dp + m.jPg * dbg + m.jPa * dba; let rP = Rt * rPa - rPb")
open(d+'/b/WholeFit.swift','w').write(w)
t=open(d+'/b/TrackingLane.swift').read()
if 'extension TrackFrame {' in t:
    i=t.index('extension TrackFrame {'); j=t.index('\n}\n',i); t=t[:i]+t[j+3:]
open(d+'/b/TrackingLane.swift','w').write(t)
import glob
for f in glob.glob(d+'/b/*.swift'):
    s=open(f).read(); s=re.sub(r'^import (simd|Accelerate|os|CoreVideo|AVFoundation)\n','',s,flags=re.M); open(f,'w').write(s)
P
cp "$H/linux/shim.swift" "$D/b/"
"$SWIFTC" -O -wmo -Xfrontend -solver-expression-time-threshold=600 -swift-version 5 -static-stdlib $D/b/*.swift -o $2
