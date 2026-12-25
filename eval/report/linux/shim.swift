// Linux stand-ins for the Apple modules Our VIO's files use. Same formulas, no approximations.
import Foundation
public typealias simd_double3 = SIMD3<Double>
public typealias simd_float3 = SIMD3<Float>
public typealias vDSP_Length = UInt
public typealias vDSP_Stride = Int
@inline(__always) public func simd_dot<T: FloatingPoint>(_ a: SIMD3<T>, _ b: SIMD3<T>) -> T { a.x*b.x + a.y*b.y + a.z*b.z }
@inline(__always) public func simd_cross<T: FloatingPoint>(_ a: SIMD3<T>, _ b: SIMD3<T>) -> SIMD3<T> { SIMD3<T>(a.y*b.z-a.z*b.y, a.z*b.x-a.x*b.z, a.x*b.y-a.y*b.x) }
@inline(__always) public func simd_length_squared<T: FloatingPoint>(_ a: SIMD3<T>) -> T { simd_dot(a, a) }
@inline(__always) public func simd_length<T: FloatingPoint>(_ a: SIMD3<T>) -> T { simd_dot(a, a).squareRoot() }
@inline(__always) public func simd_length<T: FloatingPoint>(_ a: SIMD2<T>) -> T { (a.x*a.x + a.y*a.y).squareRoot() }
@inline(__always) public func simd_length_squared<T: FloatingPoint>(_ a: SIMD2<T>) -> T { a.x*a.x + a.y*a.y }
@inline(__always) public func simd_distance<T: FloatingPoint>(_ a: SIMD3<T>, _ b: SIMD3<T>) -> T { simd_length(a - b) }
@inline(__always) public func simd_distance<T: FloatingPoint>(_ a: SIMD2<T>, _ b: SIMD2<T>) -> T { simd_length(a - b) }
@inline(__always) public func simd_normalize<T: FloatingPoint>(_ a: SIMD3<T>) -> SIMD3<T> { a / simd_length(a) }
public func simd_clamp(_ x: SIMD3<Double>, _ lo: SIMD3<Double>, _ hi: SIMD3<Double>) -> SIMD3<Double> { pointwiseMin(pointwiseMax(x, lo), hi) }

public struct Mat3<T: FloatingPoint & SIMDScalar>: Equatable {
    public var columns: (SIMD3<T>, SIMD3<T>, SIMD3<T>)
    @inline(__always) public init(columns c: (SIMD3<T>, SIMD3<T>, SIMD3<T>)) { columns = c }
    @inline(__always) public init(_ a: SIMD3<T>, _ b: SIMD3<T>, _ c: SIMD3<T>) { columns = (a, b, c) }
    @inline(__always) public init() { columns = (.zero, .zero, .zero) }
    @inline(__always) public init(_ d: T) { columns = (SIMD3(d, 0, 0), SIMD3(0, d, 0), SIMD3(0, 0, d)) }
    public init(diagonal d: SIMD3<T>) { columns = (SIMD3(d.x, 0, 0), SIMD3(0, d.y, 0), SIMD3(0, 0, d.z)) }
    public init(rows r: [SIMD3<T>]) { self = Mat3(r[0], r[1], r[2]).transpose }
    public init(_ c: [SIMD3<T>]) { columns = (c[0], c[1], c[2]) }
    public static func == (a: Mat3, b: Mat3) -> Bool { a.columns.0 == b.columns.0 && a.columns.1 == b.columns.1 && a.columns.2 == b.columns.2 }
    @inline(__always) public subscript(c: Int) -> SIMD3<T> {
        get { c == 0 ? columns.0 : c == 1 ? columns.1 : columns.2 }
        set { if c == 0 { columns.0 = newValue } else if c == 1 { columns.1 = newValue } else { columns.2 = newValue } }
    }
    @inline(__always) public subscript(c: Int, r: Int) -> T { get { self[c][r] } set { self[c][r] = newValue } }
    @inline(__always) public var transpose: Mat3 { let (a, b, c) = columns; return Mat3(SIMD3(a.x, b.x, c.x), SIMD3(a.y, b.y, c.y), SIMD3(a.z, b.z, c.z)) }
    public var determinant: T { simd_dot(columns.0, simd_cross(columns.1, columns.2)) }
    public var inverse: Mat3 {
        let (a, b, c) = columns, r0 = simd_cross(b, c), r1 = simd_cross(c, a), r2 = simd_cross(a, b), d = simd_dot(a, r0)
        return Mat3(r0 / d, r1 / d, r2 / d).transpose
    }
    @inline(__always) public static func * (m: Mat3, v: SIMD3<T>) -> SIMD3<T> {
        let x = m.columns.0 * v.x, y = m.columns.1 * v.y, z = m.columns.2 * v.z; return x + y + z }
    @inline(__always) public static func * (a: Mat3, b: Mat3) -> Mat3 { Mat3(a * b.columns.0, a * b.columns.1, a * b.columns.2) }
    @inline(__always) public static func * (a: Mat3, s: T) -> Mat3 { Mat3(a.columns.0 * s, a.columns.1 * s, a.columns.2 * s) }
    @inline(__always) public static func * (s: T, a: Mat3) -> Mat3 { a * s }
    @inline(__always) public static func + (a: Mat3, b: Mat3) -> Mat3 { Mat3(a.columns.0 + b.columns.0, a.columns.1 + b.columns.1, a.columns.2 + b.columns.2) }
    @inline(__always) public static func - (a: Mat3, b: Mat3) -> Mat3 { Mat3(a.columns.0 - b.columns.0, a.columns.1 - b.columns.1, a.columns.2 - b.columns.2) }
    @inline(__always) public static prefix func - (a: Mat3) -> Mat3 { Mat3(-a.columns.0, -a.columns.1, -a.columns.2) }
    @inline(__always) public static func += (a: inout Mat3, b: Mat3) { a = a + b }
    @inline(__always) public static func -= (a: inout Mat3, b: Mat3) { a = a - b }
}
public typealias simd_double3x3 = Mat3<Double>
public typealias simd_float3x3 = Mat3<Float>
public let matrix_identity_double3x3 = simd_double3x3(1)
public let matrix_identity_float3x3 = simd_float3x3(1)

public struct simd_quatd: Equatable {
    public var vector: SIMD4<Double>
    public init(vector v: SIMD4<Double>) { vector = v }
    public init(ix: Double, iy: Double, iz: Double, r: Double) { vector = SIMD4(ix, iy, iz, r) }
    public init(real: Double, imag: SIMD3<Double>) { vector = SIMD4(imag.x, imag.y, imag.z, real) }
    public init(angle: Double, axis: SIMD3<Double>) { let s = sin(angle / 2); vector = SIMD4(axis.x*s, axis.y*s, axis.z*s, cos(angle / 2)) }
    public init(from a: SIMD3<Double>, to b: SIMD3<Double>) {
        let c = simd_cross(a, b), w = 1 + simd_dot(a, b)
        if w < 1e-12 { let o = simd_normalize(simd_cross(a, abs(a.x) < 0.9 ? SIMD3(1, 0, 0) : SIMD3(0, 1, 0))); vector = SIMD4(o.x, o.y, o.z, 0) }
        else { self = simd_normalize(simd_quatd(ix: c.x, iy: c.y, iz: c.z, r: w)) }
    }
    public init(_ m: simd_double3x3) {
        let (a, b, c) = m.columns, t = a.x + b.y + c.z
        if t >= 0 { let r = 2 * (1 + t).squareRoot(), i = 1 / r; vector = SIMD4(i*(b.z-c.y), i*(c.x-a.z), i*(a.y-b.x), r/4) }
        else if a.x >= b.y && a.x >= c.z { let r = 2 * (1 - b.y - c.z + a.x).squareRoot(), i = 1 / r; vector = SIMD4(r/4, i*(a.y+b.x), i*(a.z+c.x), i*(b.z-c.y)) }
        else if b.y >= c.z { let r = 2 * (1 - a.x - c.z + b.y).squareRoot(), i = 1 / r; vector = SIMD4(i*(a.y+b.x), r/4, i*(b.z+c.y), i*(c.x-a.z)) }
        else { let r = 2 * (1 - a.x - b.y + c.z).squareRoot(), i = 1 / r; vector = SIMD4(i*(a.z+c.x), i*(b.z+c.y), r/4, i*(a.y-b.x)) }
    }
    public var imag: SIMD3<Double> { SIMD3(vector.x, vector.y, vector.z) }
    public var real: Double { vector.w }
    public var angle: Double { 2 * atan2(simd_length(imag), real) }
    public var length: Double { (vector * vector).sum().squareRoot() }
    public var conjugate: simd_quatd { simd_quatd(ix: -vector.x, iy: -vector.y, iz: -vector.z, r: vector.w) }
    public var inverse: simd_quatd { simd_quatd(vector: conjugate.vector / (vector * vector).sum()) }
    @inline(__always) public func act(_ v: SIMD3<Double>) -> SIMD3<Double> { let u = imag, t = 2 * simd_cross(u, v); return v + real * t + simd_cross(u, t) }
    public static func * (p: simd_quatd, q: simd_quatd) -> simd_quatd {
        let a = p.imag, b = q.imag, v = p.real * b + q.real * a + simd_cross(a, b)
        return simd_quatd(ix: v.x, iy: v.y, iz: v.z, r: p.real * q.real - simd_dot(a, b)) }
    public static prefix func - (q: simd_quatd) -> simd_quatd { simd_quatd(vector: -q.vector) }
}
public func simd_normalize(_ q: simd_quatd) -> simd_quatd { simd_quatd(vector: q.vector / q.length) }
public func simd_dot(_ a: simd_quatd, _ b: simd_quatd) -> Double { (a.vector * b.vector).sum() }
public func simd_slerp(_ a: simd_quatd, _ b0: simd_quatd, _ t: Double) -> simd_quatd {
    let b = simd_dot(a, b0) < 0 ? -b0 : b0
    let th = 2 * atan2(simd_quatd(vector: a.vector - b.vector).length, simd_quatd(vector: a.vector + b.vector).length)
    func sinc(_ x: Double) -> Double { x == 0 ? 1 : sin(x) / x }
    let i = 1 / sinc(th)
    return simd_normalize(simd_quatd(vector: (sinc((1 - t) * th) * i * (1 - t)) * a.vector + (sinc(t * th) * i * t) * b.vector))
}
public extension simd_double3x3 {
    init(_ q: simd_quatd) { self.init(q.act(SIMD3(1, 0, 0)), q.act(SIMD3(0, 1, 0)), q.act(SIMD3(0, 0, 1))) }
}

public func vDSP_vfltu8(_ a: UnsafePointer<UInt8>, _ ia: Int, _ c: UnsafeMutablePointer<Float>, _ ic: Int, _ n: UInt) { for i in 0..<Int(n) { c[i*ic] = Float(a[i*ia]) } }
public func vDSP_vadd(_ a: UnsafePointer<Float>, _ ia: Int, _ b: UnsafePointer<Float>, _ ib: Int, _ c: UnsafeMutablePointer<Float>, _ ic: Int, _ n: UInt) { for i in 0..<Int(n) { c[i*ic] = a[i*ia] + b[i*ib] } }
public func vDSP_vsmul(_ a: UnsafePointer<Float>, _ ia: Int, _ s: UnsafePointer<Float>, _ c: UnsafeMutablePointer<Float>, _ ic: Int, _ n: UInt) { let k = s.pointee; for i in 0..<Int(n) { c[i*ic] = a[i*ia] * k } }
public func vDSP_dotprD(_ a: UnsafePointer<Double>, _ ia: Int, _ b: UnsafePointer<Double>, _ ib: Int, _ c: UnsafeMutablePointer<Double>, _ n: UInt) {
    var s = SIMD8<Double>.zero; let m = Int(n), k = m / 8 * 8
    let ra = UnsafeRawPointer(a), rb = UnsafeRawPointer(b)   // stride 1 only
    var i = 0
    while i < k { s += ra.loadUnaligned(fromByteOffset: 8*i, as: SIMD8<Double>.self) * rb.loadUnaligned(fromByteOffset: 8*i, as: SIMD8<Double>.self); i += 8 }
    var t = s.sum(); while i < m { t += a[i] * b[i]; i += 1 }
    c.pointee = t
}
public func vDSP_vsmaD(_ a: UnsafePointer<Double>, _ ia: Int, _ b: UnsafePointer<Double>, _ c: UnsafePointer<Double>, _ ic: Int, _ d: UnsafeMutablePointer<Double>, _ id: Int, _ n: UInt) { let k = b.pointee; for i in 0..<Int(n) { d[i*id] = a[i*ia] * k + c[i*ic] } }

public struct OSSignpostID {}
public struct OSSignpostIntervalState {}
public struct OSSignposter {
    public init(subsystem: String, category: String) {}
    private init() {}
    public static let disabled = OSSignposter()
    public func makeSignpostID() -> OSSignpostID { OSSignpostID() }
    public func beginInterval(_ n: StaticString, id: OSSignpostID) -> OSSignpostIntervalState { OSSignpostIntervalState() }
    public func endInterval(_ n: StaticString, _ s: OSSignpostIntervalState) {}
    public func withIntervalSignpost<T>(_ n: StaticString, _ body: () throws -> T) rethrows -> T { try body() }
}
// vDSP_vlint: C[n] = A[i] + f (A[i+1] - A[i]), i = trunc(B[n]), f = B[n] - i (Apple's vDSP reference).
public func vDSP_vlint(_ a: UnsafePointer<Float>, _ b: UnsafePointer<Float>, _ ib: Int, _ c: UnsafeMutablePointer<Float>, _ ic: Int, _ n: UInt, _ m: UInt) {
    for k in 0..<Int(n) { let x = b[k*ib]; let i = Int(x); let f = x - Float(i); c[k*ic] = a[i] + f * (a[i+1] - a[i]) }
}
// vDSP_vintb: D[n] = A[n] + C (B[n] - A[n]).
public func vDSP_vintb(_ a: UnsafePointer<Float>, _ ia: Int, _ b: UnsafePointer<Float>, _ ib: Int, _ c: UnsafePointer<Float>, _ d: UnsafeMutablePointer<Float>, _ id: Int, _ n: UInt) {
    let s = c.pointee; for k in 0..<Int(n) { d[k*id] = a[k*ia] + s * (b[k*ib] - a[k*ia]) }
}
@inline(__always) public func simd_min<T: SIMD>(_ a: T, _ b: T) -> T where T.Scalar: Comparable { pointwiseMin(a, b) }
@inline(__always) public func simd_max<T: SIMD>(_ a: T, _ b: T) -> T where T.Scalar: Comparable { pointwiseMax(a, b) }
@inline(__always) public func simd_dot(_ a: SIMD4<Double>, _ b: SIMD4<Double>) -> Double { (a * b).sum() }
