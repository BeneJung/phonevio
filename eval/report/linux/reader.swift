// The app's reader (Guidance/RecordingReader.swift) with ffmpeg in place of AVAssetReader; no pre-roll, no trim.
func readPassFrames(_ d: URL) -> [String: [Double]] { readNumberTable(d.appendingPathComponent("odometry.csv")) }
func readPassImu(_ d: URL) -> [String: [Double]] { readNumberTable(d.appendingPathComponent("imu.csv")) }
func trackRecording(directory: URL, config cfg: RecordingPassConfig) throws -> TrackingLane {
    let frames = readPassFrames(directory)
    guard let frameT = frames["timestamp"], frameT.count >= 10 else { throw RecordingPassError.missing("odometry.csv") }
    func middle(_ n: String) -> Double { median(frames[n]!.filter { $0.isFinite }) }
    let imu = mergedImu([readPassImu(directory)])
    let video = directory.appendingPathComponent("rgb.mp4")
    let size = try String(contentsOf: directory.appendingPathComponent("size.txt"), encoding: .utf8).split(separator: " ").map { Int($0.trimmingCharacters(in: .whitespacesAndNewlines))! }
    let (width, height) = (size[0], size[1])
    let lane = TrackingLane(config: cfg, kept: imu, fx: middle("fx"), fy: middle("fy"), cx: middle("cx"), cy: middle("cy"))
    lane.tracker.parallel = true
    lane.begin(RecordingPart(video: video, frames: frames, frameT: frameT, imu: [:], recording: true), videoRows: Double(height), firstFrameLost: false, cameraRows: Double(height))
    let tic = Date()
    let p = Process(); p.executableURL = URL(fileURLWithPath: "/usr/bin/ffmpeg")
    p.arguments = ["-v", "error", "-i", video.path, "-fps_mode", "passthrough", "-vf", "scale=out_range=full", "-pix_fmt", "gray", "-f", "rawvideo", "-"]
    let pipe = Pipe(); p.standardOutput = pipe; try p.run()
    var bytes = [UInt8](repeating: 0, count: width * height), index = 0
    let fd = pipe.fileHandleForReading.fileDescriptor
    while true {
        var got = 0
        while got < bytes.count { let n = bytes.withUnsafeMutableBytes { read(fd, $0.baseAddress! + got, $0.count - got) }; if n <= 0 { break }; got += n }
        if got < bytes.count { break }
        if lane.chooses(index) {
            let factor = max(1, height / cfg.tracker.workingHeight)
            let image = bytes.withUnsafeBufferPointer { GrayImage(luma: $0.baseAddress!, width: width, height: height, bytesPerRow: width, factor: factor, linear: false) }
            lane.take(index, picture: bytes.withUnsafeBufferPointer { buf in
                TrackFrame(width: width, height: height, image: image, colour: { _, _ in nil },
                           detail: { GrayImage(luma: buf.baseAddress!, width: width, height: height, bytesPerRow: width, factor: $0) }) })
        }
        index += 1
    }
    p.waitUntilExit()
    guard index == frameT.count else { throw RecordingPassError.video("\(index) pictures for \(frameT.count) rows") }
    lane.trackSeconds = Date().timeIntervalSince(tic)
    return lane
}
func runRecordingPass(directory: URL, config cfg: RecordingPassConfig) throws -> RecordingPassResult {
    try finishRecordingPass(lane: try trackRecording(directory: directory, config: cfg), config: cfg)
}
