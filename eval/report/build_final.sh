#!/bin/bash
# build_final.sh <app commit> <out binary>: the app's final stage (scripts/final_check) on Linux.
# Takes PhoneVIO/OurVIO and final_check from the app repository at <commit>; the video reader is
# replaced by linux/reader.swift (ffmpeg) and Apple frameworks by linux/shim.swift (same formulas).
# The report: build_final.sh b0bbd41 fc-b14   (build 14)
# Needs: APP = phonevio-app checkout, SWIFTC = Swift 6.1 swiftc (default: swiftc on PATH), ffmpeg.
set -euo pipefail
H=$(cd "$(dirname "$0")" && pwd); W=${PHONEVIO_WORK:-$HOME/vamr-eval}; SWIFTC=${SWIFTC:-swiftc}
D=$W/src-$1; rm -rf "$D"; mkdir -p "$D"
git -C "$APP" archive $1 PhoneVIO/OurVIO PhoneVIO/Guidance/RecordingReader.swift scripts/final_check/main.swift scripts/tracker_options.swift | tar x -C $D
mkdir $D/b; cp $D/PhoneVIO/OurVIO/*.swift $D/b/; cp $D/scripts/tracker_options.swift $D/b/
python3 -I - "$D" "$H/linux/reader.swift" <<'P'
import re,sys
d=sys.argv[1]; r=open(d+'/PhoneVIO/Guidance/RecordingReader.swift').read()
def fn(name):
    i=r.index('func '+name+'('); j=r.index('\n}\n',i); return r[i:j+3]
open(d+'/b/reader.swift','w').write('import Foundation\n'+'\n'.join(fn(n) for n in ('readNumberTable','readNumberLines','numberTable','mergedImu'))+open(sys.argv[2]).read())
m=open(d+'/scripts/final_check/main.swift').read()
m=re.sub(r'let out = byTheLight \?.*?\n\s*:\s*try runRecordingPass\(directory: directory, config: cfg\)','let out = try runRecordingPass(directory: directory, config: cfg)',m,flags=re.S)
open(d+'/b/main.swift','w').write(m)
t=open(d+'/b/TrackingLane.swift').read(); i=t.index('extension TrackFrame {'); j=t.index('\n}\n',i)
open(d+'/b/TrackingLane.swift','w').write(t[:i]+t[j+3:])
w=open(d+'/b/WholeFit.swift').read()
old="let rP = Rt * (pj - pi - vi * T - (0.5 * T * T) * g) - (m.dp + m.jPg * dbg + m.jPa * dba)"
assert w.count(old)==1
w=w.replace(old,"let rPa: D3 = pj - pi - vi * T - (0.5 * T * T) * g; let rPb: D3 = m.dp + m.jPg * dbg + m.jPa * dba; let rP = Rt * rPa - rPb")
open(d+'/b/WholeFit.swift','w').write(w)
import glob
for f in glob.glob(d+'/b/*.swift'):
    s=open(f).read(); s=re.sub(r'^import (simd|Accelerate|os|CoreVideo|AVFoundation)\n','',s,flags=re.M)
    open(f,'w').write(s)
P
cp "$H/linux/shim.swift" "$D/b/"
"$SWIFTC" -O -wmo -Xfrontend -solver-expression-time-threshold=600 -swift-version 5 -static-stdlib $D/b/*.swift -o $2
