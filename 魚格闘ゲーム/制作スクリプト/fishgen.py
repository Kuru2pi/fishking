"""Procedural low-poly (faceted) fish for the fish fighting game: mesh + armature + skin weights.

usage: blender -b --python fishgen.py -- <fish> <out.blend> [stills_dir]
  fish: shark | marlin | eel | angler

Conventions (same as the pufferfish rig):
  Blender: nose toward -Y, up +Z, fish's left side = +X.  glTF export turns this into nose +Z, up +Y.
  root/body/tail chain bones point +Y (backward):  rot X + = tail tip up,  rot Z = yaw.
  head/neck/jaw/lure bones point forward (-Y):       rot X + = tip up (jaw: negative = open).
  pec.L/.R point outward, Z up:                       rot X + = flap up (same sign both sides),
                                                      rot Z = sweep (.R uses the negated value of .L).
  dorsal points up, local Z backward:                 rot Z = sway sideways, rot X + = fold back.
Each vertex colour is set per face (flat shading), so the export is faceted like the Meshy pufferfish.
"""
import bpy, bmesh, math, random, sys, os
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
FISH, OUT = argv[0], argv[1]
STILLS = argv[2] if len(argv) > 2 else None
rng = random.Random(7)


# ------------------------------------------------------------------ small math
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ss(e0, e1, x):
    if e0 == e1:
        return 1.0 if x >= e1 else 0.0
    t = clamp((x - e0) / (e1 - e0))
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return a + (b - a) * t


def mixc(c1, c2, t):
    return tuple(mix(a, b, t) for a, b in zip(c1, c2))


def hexc(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def interp(pts, x):
    """Cubic Hermite (Catmull-Rom tangents) through sorted (x, value) pairs."""
    xs = [p[0] for p in pts]
    if x <= xs[0]:
        return pts[0][1]
    if x >= xs[-1]:
        return pts[-1][1]
    i = max(j for j in range(len(xs) - 1) if xs[j] <= x)
    x0, x1 = xs[i], xs[i + 1]
    y0, y1 = pts[i][1], pts[i + 1][1]

    def slope(k):
        if k == 0:
            return (pts[1][1] - pts[0][1]) / (xs[1] - xs[0])
        if k == len(xs) - 1:
            return (pts[k][1] - pts[k - 1][1]) / (xs[k] - xs[k - 1])
        return (pts[k + 1][1] - pts[k - 1][1]) / (xs[k + 1] - xs[k - 1])

    t = (x - x0) / (x1 - x0)
    m0, m1 = slope(i) * (x1 - x0), slope(i + 1) * (x1 - x0)
    h00, h10, h01, h11 = 2 * t**3 - 3 * t**2 + 1, t**3 - 2 * t**2 + t, -2 * t**3 + 3 * t**2, t**3 - t**2
    return h00 * y0 + h10 * m0 + h01 * y1 + h11 * m1


def spow(v, p):
    return math.copysign(abs(v) ** p, v)


def jit(c, a=0.035):
    k = 1 + rng.uniform(-a, a)
    return tuple(clamp(x * k) for x in c)


# ------------------------------------------------------------------ mesh builder
class MB:
    def __init__(self):
        self.v, self.w, self.f, self.c, self.m = [], [], [], [], []

    def vert(self, co, w):
        self.v.append(tuple(co))
        self.w.append(dict(w))
        return len(self.v) - 1

    def face(self, idx, col, mat=0):
        self.f.append(tuple(idx))
        self.c.append(col)
        self.m.append(mat)

    def centroid(self, idx):
        n = len(idx)
        return Vector((sum(self.v[i][0] for i in idx) / n, sum(self.v[i][1] for i in idx) / n,
                       sum(self.v[i][2] for i in idx) / n))


class Profile:
    """Body cross sections along y: half width w(y), half height h(y), centre z cz(y), superellipse n."""

    def __init__(self, w, h, cz, n=2.3, belly=0.85):
        self.w, self.h, self.cz, self.n, self.belly = w, h, cz, n, belly

    def at(self, y):
        cz = self.cz(y) if callable(self.cz) else interp(self.cz, y)
        return max(0.0, interp(self.w, y)), max(0.0, interp(self.h, y)), cz

    def ring(self, y, M):
        w, h, cz = self.at(y)
        if w < 1e-4 or h < 1e-4:
            return [Vector((0, y, cz))]
        pts = []
        for k in range(M):
            th = math.pi / 2 + 2 * math.pi * k / M
            x = w * spow(math.cos(th), 2 / self.n)
            z = h * spow(math.sin(th), 2 / self.n)
            if z < 0:
                z *= self.belly
            pts.append(Vector((x, y, cz + z)))
        return pts

    def top(self, y):
        w, h, cz = self.at(y)
        return cz + h

    def bottom(self, y):
        w, h, cz = self.at(y)
        return cz - h * self.belly

    def rel(self, p):
        w, h, cz = self.at(p.y)
        return (p.z - cz) / max(h, 1e-3), w


def loft(mb, rings, color_fn, weight_fn, mat=0, alt=0, noise=0.0):
    if noise:
        rings = [ring if len(ring) == 1 else
                 [p + Vector((rng.uniform(-1, 1) * noise * (0.2 if abs(p.x) < 1e-6 else 1),
                              rng.uniform(-1, 1) * noise, rng.uniform(-1, 1) * noise)) for p in ring]
                 for ring in rings]
    idx = [[mb.vert(p, weight_fn(p)) for p in ring] for ring in rings]

    def tri(a, b, c):
        mb.face((a, b, c), jit(color_fn(mb.centroid((a, b, c)))), mat)

    for i in range(len(idx) - 1):
        a, b = idx[i], idx[i + 1]
        if len(a) == 1 and len(b) == 1:
            continue
        if len(a) == 1:
            for k in range(len(b)):
                tri(a[0], b[k], b[(k + 1) % len(b)])
        elif len(b) == 1:
            for k in range(len(a)):
                tri(a[k], a[(k + 1) % len(a)], b[0])
        else:
            M = len(a)
            for k in range(M):
                k1 = (k + 1) % M
                if (i + k + alt) % 2:
                    tri(a[k], a[k1], b[k1]); tri(a[k], b[k1], b[k])
                else:
                    tri(a[k], a[k1], b[k]); tri(a[k1], b[k1], b[k])


def fin(mb, origin, U, V, outline, thick, root_col, tip_col, weight_fn, center=None, mat=0, mirror=False, col_fn=None):
    """Flat fin with a faceted ridge: outline (u, v) in the plane spanned by U, V at origin."""
    O = Vector(origin)
    U = Vector(U).normalized()
    V = Vector(V)
    V = (V - V.dot(U) * U).normalized()
    N = U.cross(V)
    if mirror:
        O.x, U.x, V.x, N = -O.x, -U.x, -V.x, None
        N = U.cross(V)
    cu = center[0] if center else sum(p[0] for p in outline) / len(outline)
    cv = center[1] if center else sum(p[1] for p in outline) / len(outline)
    far = max(math.hypot(u, v) for u, v in outline) or 1

    def P(u, v, s):
        return O + U * u + V * v + N * s

    def W(u, v):
        return weight_fn(P(u, v, 0), u, v)

    mid = [(cu + (u - cu) * 0.55, cv + (v - cv) * 0.55) for u, v in outline]
    tc, tm, tr = thick * 0.5, thick * 0.32, thick * 0.08
    ct, cb = mb.vert(P(cu, cv, tc), W(cu, cv)), mb.vert(P(cu, cv, -tc), W(cu, cv))
    mt = [mb.vert(P(u, v, tm), W(u, v)) for u, v in mid]
    mbt = [mb.vert(P(u, v, -tm), W(u, v)) for u, v in mid]
    rt = [mb.vert(P(u, v, tr), W(u, v)) for u, v in outline]
    rb = [mb.vert(P(u, v, -tr), W(u, v)) for u, v in outline]

    def col(uv_pts):
        u = sum(p[0] for p in uv_pts) / len(uv_pts)
        v = sum(p[1] for p in uv_pts) / len(uv_pts)
        if col_fn:
            return jit(col_fn(u, v, far))
        return jit(mixc(root_col, tip_col, ss(0.15, 1.0, math.hypot(u, v) / far)))

    n = len(outline)
    for k in range(n):
        k1 = (k + 1) % n
        c_in = col([(cu, cv), mid[k], mid[k1]])
        c_out = col([mid[k], outline[k], outline[k1], mid[k1]])
        mb.face((ct, mt[k], mt[k1]), c_in, mat); mb.face((cb, mbt[k1], mbt[k]), c_in, mat)
        mb.face((mt[k], rt[k], rt[k1]), c_out, mat); mb.face((mt[k], rt[k1], mt[k1]), c_out, mat)
        mb.face((mbt[k], rb[k1], rb[k]), c_out, mat); mb.face((mbt[k], mbt[k1], rb[k1]), c_out, mat)
        mb.face((rt[k], rb[k], rb[k1]), c_out, mat); mb.face((rt[k], rb[k1], rt[k1]), c_out, mat)


def ico(mb, center, r, col, weight, sub=1, scale=(1, 1, 1), mat=0, jitter=0.02):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    ids = {}
    for v in bm.verts:
        co = Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2])) + Vector(center)
        ids[v.index] = mb.vert(co, weight)
    for f in bm.faces:
        mb.face([ids[v.index] for v in f.verts], jit(col, jitter), mat)
    bm.free()


def tooth(mb, base, direction, h, r, col, weight, mat=0):
    d = Vector(direction).normalized()
    a = d.orthogonal().normalized()
    b = d.cross(a)
    ids = [mb.vert(Vector(base) + (a * math.cos(t) + b * math.sin(t)) * r, weight) for t in (0, 2.094, 4.189)]
    tip = mb.vert(Vector(base) + d * h, weight)
    c = jit(col, 0.02)
    for f in ((ids[0], ids[1], tip), (ids[1], ids[2], tip), (ids[2], ids[0], tip), (ids[0], ids[2], ids[1])):
        mb.face(f, c, mat)


def tube(mb, pts, radii, M, color_fn, weight_fn, mat=0):
    rings = []
    S = Vector((1, 0, 0))
    for i, p in enumerate(pts):
        T = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        B = T.cross(S).normalized()
        rings.append([p + (S * math.cos(2 * math.pi * k / M) + B * math.sin(2 * math.pi * k / M)) * radii[i]
                      for k in range(M)])
    rings = [[pts[0] - (pts[1] - pts[0]).normalized() * radii[0] * 0.5]] + rings + \
            [[pts[-1] + (pts[-1] - pts[-2]).normalized() * radii[-1] * 0.5]]
    params = {}
    for i, ring in enumerate(rings):
        t = clamp((i - 1) / max(1, len(pts) - 1))
        for p in ring:
            params[p.to_tuple(6)] = t
    loft(mb, rings, color_fn, lambda p: weight_fn(params[p.to_tuple(6)]), mat)


def bezier(P0, P1, P2, P3, n):
    P0, P1, P2, P3 = map(Vector, (P0, P1, P2, P3))
    out = []
    for i in range(n + 1):
        t = i / n
        out.append(P0 * (1 - t)**3 + P1 * 3 * t * (1 - t)**2 + P2 * 3 * t * t * (1 - t) + P3 * t**3)
    return out


def spine_weights(segs, joints, bw):
    """Partition of unity over body segments ordered nose -> tail, blended around the joints."""
    def f(y):
        ts = [ss(j - bw, j + bw, y) for j in joints]
        w = {segs[0]: 1 - ts[0]}
        for k in range(1, len(segs) - 1):
            w[segs[k]] = ts[k - 1] - ts[k]
        w[segs[-1]] = ts[-1]
        return {k: v for k, v in w.items() if v > 1e-4}
    return f


def blend_w(a, b, t):
    out = {}
    for k, v in a.items():
        out[k] = out.get(k, 0) + v * (1 - t)
    for k, v in b.items():
        out[k] = out.get(k, 0) + v * t
    return {k: v for k, v in out.items() if v > 1e-4}


def ys_dense(*segments):
    """ys_dense((y0, y1, n), ...) -> evenly spaced stations per segment (ends shared)."""
    out = []
    for y0, y1, n in segments:
        for i in range(n + 1):
            y = y0 + (y1 - y0) * i / n
            if not out or abs(out[-1] - y) > 1e-6:
                out.append(y)
    return out


def fin_pair(mb, origin, U, V, outline, thick, root_col, tip_col, side_bones, center=None, col_fn=None):
    fin(mb, origin, U, V, outline, thick, root_col, tip_col, lambda p, u, v: {side_bones[0]: 1}, center, col_fn=col_fn)
    fin(mb, origin, U, V, outline, thick, root_col, tip_col, lambda p, u, v: {side_bones[1]: 1}, center, mirror=True,
        col_fn=col_fn)


# ================================================================== fish designs
def shark():
    mb = MB()
    prof = Profile(
        w=[(-0.86, 0.0), (-0.80, 0.06), (-0.68, 0.125), (-0.50, 0.175), (-0.25, 0.20), (0.0, 0.185),
           (0.25, 0.13), (0.45, 0.075), (0.62, 0.04)],
        h=[(-0.86, 0.0), (-0.80, 0.05), (-0.68, 0.11), (-0.50, 0.165), (-0.25, 0.195), (0.0, 0.18),
           (0.25, 0.125), (0.45, 0.075), (0.62, 0.05)],
        cz=[(-0.86, -0.03), (-0.6, 0.0), (0.0, 0.02), (0.62, 0.05)], n=2.3)
    J, SEG = [-0.42, 0.10, 0.36, 0.60], ["head", "body", "tail1", "tail2", "tail_fin"]
    sw = spine_weights(SEG, J, 0.06)
    BACK, MID, BELLY = hexc('#566f80'), hexc('#7891a0'), hexc('#eef1f0')
    MOUTH, TEETH, GILL = hexc('#5b2329'), hexc('#f4f1ea'), hexc('#3f5260')
    SLITS = [(-0.48, -0.465), (-0.44, -0.425), (-0.40, -0.385), (-0.36, -0.345)]

    def col(p):
        rel, w = prof.rel(p)
        c = mixc(BELLY, MID, ss(-0.3, 0.0, rel))
        c = mixc(c, BACK, ss(0.3, 0.8, rel))
        if any(a < p.y < b for a, b in SLITS) and abs(p.x) > 0.5 * w and -0.45 < rel < 0.45:
            c = GILL
        if -0.77 < p.y < -0.49 and rel < -0.6 and abs(p.x) < 0.66 * w:
            c = MOUTH
        return c

    ys = ys_dense((-0.86, -0.80, 2), (-0.80, -0.50, 4), (-0.50, -0.48, 1)) + \
        [-0.465, -0.44, -0.425, -0.40, -0.385, -0.36, -0.345, -0.32] + ys_dense((-0.32, 0.62, 8))
    rings = [prof.ring(y, 10) for y in ys] + [[Vector((0, 0.64, prof.at(0.62)[2]))]]
    loft(mb, rings, col, lambda p: sw(p.y), noise=0.006)

    # lower jaw (hinged at the back, mostly tucked inside the head)
    jw = [(-0.755, 0.0), (-0.73, 0.05), (-0.66, 0.095), (-0.56, 0.125), (-0.48, 0.135)]
    jh = [(-0.755, 0.0), (-0.73, 0.022), (-0.66, 0.032), (-0.56, 0.036), (-0.48, 0.036)]
    jprof = Profile(jw, jh, lambda y: prof.bottom(y) + 0.3 * max(0, interp(jh, y)), n=2.2, belly=1.0)

    def jcol(p):
        rel, w = jprof.rel(p)
        return MOUTH if rel > 0.35 else mixc(BELLY, hexc('#dfe4e3'), 0.5)
    jys = [-0.755, -0.74, -0.70, -0.64, -0.57, -0.50, -0.48]
    loft(mb, [jprof.ring(y, 8) for y in jys] + [[Vector((0, -0.47, jprof.at(-0.48)[2]))]], jcol,
         lambda p: {"jaw": 1})
    for sgn in (1, -1):
        y = -0.735
        while y < -0.50:
            w, h, cz = prof.at(y)
            tooth(mb, (sgn * 0.78 * w, y, prof.bottom(y) + 0.012), (sgn * 0.15, 0.1, -1), 0.034, 0.011,
                  TEETH, {"head": 1})
            wj, hj, czj = jprof.at(y + 0.012)
            if wj > 0.02:
                tooth(mb, (sgn * 0.74 * wj, y + 0.012, czj + hj * 0.8), (sgn * 0.12, 0.1, 1), 0.028, 0.01,
                      TEETH, {"jaw": 1})
            y += 0.03
    # eyes
    for sgn in (1, -1):
        w, h, cz = prof.at(-0.62)
        ico(mb, (sgn * 0.84 * w, -0.62, cz + 0.32 * h), 0.03, hexc('#15181b'), {"head": 1}, scale=(0.55, 1, 1))
    # fins
    FIN, FTIP = hexc('#5f7888'), hexc('#3f5462')
    fin(mb, (0, -0.20, 0.18), (0, 1, 0), (0, 0, 1),
        [(0, 0), (0.06, 0.14), (0.16, 0.30), (0.22, 0.345), (0.245, 0.30), (0.25, 0.18), (0.32, 0.05), (0.36, 0)],
        0.024, FIN, FTIP, lambda p, u, v: {"dorsal": 1}, center=(0.15, 0.03))
    fin(mb, (0, 0.39, 0.10), (0, 1, 0), (0, 0, 1), [(0, 0), (0.04, 0.06), (0.075, 0.075), (0.085, 0.0)],
        0.014, FIN, FTIP, lambda p, u, v: sw(p.y))
    fin(mb, (0, 0.36, 0.0), (0, 1, 0), (0, 0, -1), [(0, 0), (0.04, 0.05), (0.07, 0.06), (0.08, 0.0)],
        0.014, BELLY, FIN, lambda p, u, v: sw(p.y))
    fin_pair(mb, (0.14, -0.30, -0.10), (1, 0.35, -0.5), (0, 1, 0),
             [(0, -0.05), (0.12, -0.02), (0.30, 0.10), (0.37, 0.19), (0.30, 0.17), (0.12, 0.12), (0, 0.10)],
             0.022, MID, FTIP, ("pec.L", "pec.R"), center=(0.05, 0.03))
    for sgn in (1, -1):
        fin(mb, (sgn * 0.06, 0.24, -0.07), (sgn * 0.5, 0.6, -0.6), (0, 1, 0),
            [(0, -0.02), (0.06, 0.02), (0.09, 0.07), (0, 0.05)], 0.012, MID, FTIP, lambda p, u, v: sw(p.y))
    fin(mb, (0, 0.58, 0.05), (0, 1, 0), (0, 0, 1),
        [(0, 0.04), (0.10, 0.15), (0.24, 0.32), (0.34, 0.44), (0.365, 0.42), (0.26, 0.22), (0.20, 0.05),
         (0.24, -0.06), (0.285, -0.18), (0.245, -0.195), (0.14, -0.11), (0, -0.04)],
        0.024, FIN, FTIP, lambda p, u, v: {"tail_fin": 1}, center=(0.04, 0.0))

    bones = [
        ("root", (0, 0, 0), (0, 0.2, 0), None, (0, 0, 1), False, False),
        ("body", (0, -0.15, 0.02), (0, 0.05, 0.02), "root", (0, 0, 1), False, True),
        ("head", (0, -0.42, 0.02), (0, -0.70, 0.0), "body", (0, 0, 1), False, True),
        ("jaw", (0, -0.48, prof.bottom(-0.48) + 0.02), (0, -0.74, prof.bottom(-0.74) + 0.01), "head", (0, 0, 1), False, True),
        ("tail1", (0, 0.10, 0.025), (0, 0.36, 0.035), "body", (0, 0, 1), False, True),
        ("tail2", (0, 0.36, 0.035), (0, 0.60, 0.05), "tail1", (0, 0, 1), True, True),
        ("tail_fin", (0, 0.60, 0.05), (0, 0.90, 0.12), "tail2", (0, 0, 1), True, True),
        ("pec.L", (0.14, -0.30, -0.10), (0.40, -0.22, -0.22), "body", (0, 0, 1), False, True),
        ("pec.R", (-0.14, -0.30, -0.10), (-0.40, -0.22, -0.22), "body", (0, 0, 1), False, True),
        ("dorsal", (0, -0.10, 0.18), (0, -0.01, 0.44), "body", (0, 1, 0), False, True),
        ("mouth_tip", (0, -0.76, -0.06), (0, -0.84, -0.06), "head", (0, 0, 1), False, False),
        ("tail_tip", (0, 0.92, 0.40), (0, 0.98, 0.42), "tail_fin", (0, 0, 1), False, False),
    ]
    return mb, bones


def marlin():
    mb = MB()
    prof = Profile(
        w=[(-0.64, 0.0), (-0.60, 0.035), (-0.52, 0.07), (-0.36, 0.105), (-0.12, 0.115), (0.12, 0.10),
           (0.34, 0.065), (0.50, 0.032), (0.58, 0.022)],
        h=[(-0.64, 0.0), (-0.60, 0.05), (-0.52, 0.10), (-0.36, 0.16), (-0.12, 0.185), (0.12, 0.155),
           (0.34, 0.10), (0.50, 0.05), (0.58, 0.035)],
        cz=[(-0.64, 0.0), (-0.4, 0.02), (0.0, 0.03), (0.58, 0.04)], n=2.1)
    J, SEG = [-0.34, 0.08, 0.32, 0.55], ["head", "body", "tail1", "tail2", "tail_fin"]
    sw = spine_weights(SEG, J, 0.06)
    BACK, BLUE, SILVER, BELLY = hexc('#1b386d'), hexc('#2d5ca6'), hexc('#c9d4de'), hexc('#eef2f5')
    STRIPE, MOUTH = hexc('#86bfe9'), hexc('#4a2230')

    def col(p):
        rel, w = prof.rel(p)
        c = mixc(BELLY, SILVER, ss(-0.6, -0.2, rel))
        c = mixc(c, BLUE, ss(0.05, 0.45, rel))
        c = mixc(c, BACK, ss(0.55, 0.9, rel))
        if -0.26 < p.y < 0.40 and -0.15 < rel < 0.62 and ((p.y + 0.26) % 0.085) < 0.022:
            c = mixc(c, STRIPE, 0.75)
        if -0.62 < p.y < -0.5 and rel < -0.6 and abs(p.x) < 0.8 * w:
            c = MOUTH
        return c

    ys = ys_dense((-0.64, -0.60, 2), (-0.60, -0.36, 4), (-0.36, 0.40, 18), (0.40, 0.58, 3))
    rings = [prof.ring(y, 10) for y in ys] + [[Vector((0, 0.60, prof.at(0.58)[2]))]]
    loft(mb, rings, col, lambda p: sw(p.y), noise=0.004)
    # bill (upper jaw spear)
    bw = [(-1.20, 0.0), (-1.16, 0.006), (-0.90, 0.016), (-0.70, 0.026), (-0.60, 0.034)]
    bh = [(-1.20, 0.0), (-1.16, 0.005), (-0.90, 0.012), (-0.70, 0.02), (-0.60, 0.028)]
    bprof = Profile(bw, bh, [(-1.2, 0.024), (-0.6, 0.012)], n=2.0, belly=1.0)
    BILL = hexc('#203f6e')
    loft(mb, [bprof.ring(y, 6) for y in ys_dense((-1.20, -0.58, 8))], lambda p: BILL, lambda p: {"head": 1})
    # lower jaw
    jw = [(-0.70, 0.0), (-0.68, 0.025), (-0.60, 0.05), (-0.50, 0.07)]
    jh = [(-0.70, 0.0), (-0.68, 0.012), (-0.60, 0.022), (-0.50, 0.028)]
    jprof = Profile(jw, jh, lambda y: prof.bottom(max(y, -0.62)) + 0.35 * max(0, interp(jh, y)), n=2.1, belly=1.0)

    def jcol(p):
        rel, w = jprof.rel(p)
        return MOUTH if rel > 0.35 else SILVER
    loft(mb, [jprof.ring(y, 8) for y in [-0.70, -0.685, -0.65, -0.60, -0.55, -0.50]] +
         [[Vector((0, -0.49, jprof.at(-0.50)[2]))]], jcol, lambda p: {"jaw": 1})
    # eyes: dark pupil in a silver ring
    for sgn in (1, -1):
        w, h, cz = prof.at(-0.50)
        ico(mb, (sgn * 0.82 * w, -0.50, cz + 0.3 * h), 0.03, hexc('#d6dde3'), {"head": 1}, scale=(0.5, 1, 1))
        ico(mb, (sgn * (0.82 * w + 0.008), -0.502, cz + 0.3 * h), 0.02, hexc('#101418'), {"head": 1},
            scale=(0.5, 1, 1))
    # sail (dorsal) bends with the spine; its tall front folds with the dorsal bone
    SAIL, SAIL_TIP = hexc('#2a5aa8'), hexc('#1a3a78')
    fin(mb, (0, -0.38, 0.155), (0, 1, 0), (0, 0, 1),
        [(0, 0), (0.01, 0.18), (0.04, 0.34), (0.08, 0.37), (0.13, 0.27), (0.20, 0.19), (0.30, 0.135),
         (0.42, 0.10), (0.55, 0.07), (0.62, 0.03), (0.64, 0)],
        0.016, SAIL, SAIL_TIP, lambda p, u, v: blend_w(sw(p.y), {"dorsal": 1}, ss(0.06, 0.24, v) * ss(0.35, 0.1, u)),
        center=(0.2, 0.02))
    fin_pair(mb, (0.09, -0.34, -0.08), (1, 0.6, -0.9), (0, 1, 0),
             [(0, -0.03), (0.10, 0.0), (0.26, 0.06), (0.35, 0.09), (0.27, 0.10), (0.10, 0.07), (0, 0.04)],
             0.014, SILVER, BLUE, ("pec.L", "pec.R"), center=(0.04, 0.02))
    fin(mb, (0, 0.30, -0.06), (0, 1, 0), (0, 0, -1), [(0, 0), (0.03, 0.08), (0.08, 0.09), (0.12, 0.0)],
        0.012, SILVER, BLUE, lambda p, u, v: sw(p.y))
    fin(mb, (0, 0.40, 0.07), (0, 1, 0), (0, 0, 1), [(0, 0), (0.02, 0.05), (0.05, 0.05), (0.07, 0.0)],
        0.01, BLUE, BACK, lambda p, u, v: sw(p.y))
    TAIL, TAIL_TIP = hexc('#24477f'), hexc('#18305c')
    fin(mb, (0, 0.55, 0.04), (0, 1, 0), (0, 0, 1),
        [(0, 0.03), (0.10, 0.12), (0.26, 0.30), (0.36, 0.42), (0.385, 0.40), (0.24, 0.16), (0.17, 0.0),
         (0.24, -0.16), (0.385, -0.40), (0.36, -0.42), (0.26, -0.30), (0.10, -0.12), (0, -0.03)],
        0.02, TAIL, TAIL_TIP, lambda p, u, v: {"tail_fin": 1}, center=(0.03, 0.0))

    bones = [
        ("root", (0, 0, 0), (0, 0.2, 0), None, (0, 0, 1), False, False),
        ("body", (0, -0.12, 0.03), (0, 0.05, 0.03), "root", (0, 0, 1), False, True),
        ("head", (0, -0.34, 0.02), (0, -0.62, 0.0), "body", (0, 0, 1), False, True),
        ("jaw", (0, -0.50, prof.bottom(-0.50) + 0.02), (0, -0.69, prof.bottom(-0.62) + 0.0), "head", (0, 0, 1), False, True),
        ("tail1", (0, 0.08, 0.03), (0, 0.32, 0.035), "body", (0, 0, 1), False, True),
        ("tail2", (0, 0.32, 0.035), (0, 0.55, 0.04), "tail1", (0, 0, 1), True, True),
        ("tail_fin", (0, 0.55, 0.04), (0, 0.86, 0.04), "tail2", (0, 0, 1), True, True),
        ("pec.L", (0.09, -0.34, -0.08), (0.30, -0.22, -0.26), "body", (0, 0, 1), False, True),
        ("pec.R", (-0.09, -0.34, -0.08), (-0.30, -0.22, -0.26), "body", (0, 0, 1), False, True),
        ("dorsal", (0, -0.36, 0.16), (0, -0.30, 0.42), "body", (0, 1, 0), False, True),
        ("bill_tip", (0, -1.18, 0.024), (0, -1.24, 0.024), "head", (0, 0, 1), False, False),
        ("tail_tip", (0, 0.92, 0.0), (0, 0.98, 0.0), "tail_fin", (0, 0, 1), False, False),
    ]
    return mb, bones


def eel():
    mb = MB()
    prof = Profile(
        w=[(-1.11, 0.0), (-1.085, 0.06), (-1.0, 0.105), (-0.88, 0.125), (-0.6, 0.12), (-0.1, 0.115), (0.4, 0.1),
           (0.8, 0.07), (1.05, 0.04), (1.2, 0.018), (1.26, 0.0)],
        h=[(-1.11, 0.0), (-1.085, 0.04), (-1.0, 0.075), (-0.88, 0.10), (-0.6, 0.115), (-0.1, 0.115),
           (0.4, 0.105), (0.8, 0.085), (1.05, 0.06), (1.2, 0.035), (1.26, 0.0)],
        cz=[(-1.11, -0.005), (-0.9, 0.0), (1.26, 0.0)], n=2.2, belly=0.9)
    J = [-0.78, -0.50, -0.25, 0.0, 0.30, 0.58, 0.84, 1.06]
    SEG = ["head", "neck2", "neck1", "body", "tail1", "tail2", "tail3", "tail4", "tail5"]
    sw = spine_weights(SEG, J, 0.08)
    BACK, FLANK, ORANGE, GREY = hexc('#323d37'), hexc('#46534a'), hexc('#d9803a'), hexc('#7d8273')
    SPOT, MOUTH = hexc('#66756a'), hexc('#4a2224')
    spots = [(rng.uniform(-0.7, 1.0), rng.uniform(0.0, 0.55)) for _ in range(26)]

    def col(p):
        rel, w = prof.rel(p)
        belly = mixc(ORANGE, GREY, ss(-0.55, 0.1, p.y))
        c = mixc(belly, FLANK, ss(-0.7, 0.05, rel))
        c = mixc(c, BACK, ss(0.3, 0.9, rel))
        for sy, sr in spots:
            if abs(p.y - sy) < 0.03 and abs(rel - sr) < 0.12:
                c = mixc(c, SPOT, 0.8)
        if p.y < -0.96 and rel < -0.45 and abs(p.x) < 0.75 * w:
            c = MOUTH
        return c

    ys = ys_dense((-1.11, -1.085, 1), (-1.085, -0.88, 4), (-0.88, 1.16, 26), (1.16, 1.26, 2))
    loft(mb, [prof.ring(y, 10) for y in ys], col, lambda p: sw(p.y), noise=0.004)
    # lower jaw
    jw = [(-1.10, 0.0), (-1.08, 0.04), (-1.02, 0.07), (-0.95, 0.08)]
    jh = [(-1.10, 0.0), (-1.08, 0.016), (-1.02, 0.024), (-0.95, 0.026)]
    jprof = Profile(jw, jh, lambda y: prof.bottom(max(y, -1.09)) + 0.35 * max(0, interp(jh, y)), n=2.1, belly=1.0)

    def jcol(p):
        rel, w = jprof.rel(p)
        return MOUTH if rel > 0.35 else ORANGE
    loft(mb, [jprof.ring(y, 8) for y in [-1.10, -1.09, -1.06, -1.02, -0.98, -0.95]] +
         [[Vector((0, -0.94, jprof.at(-0.95)[2]))]], jcol, lambda p: {"jaw": 1})
    for sgn in (1, -1):
        w, h, cz = prof.at(-1.0)
        ico(mb, (sgn * 0.84 * w, -1.0, cz + 0.42 * h), 0.016, hexc('#1a2430'), {"head": 1}, scale=(0.6, 1, 1))
    # long anal fin ribbon under the body
    FIN, EDGE = hexc('#3d4842'), hexc('#8e958a')
    rys = ys_dense((-0.45, 1.22, 34))
    rows = []
    for y in rys:
        depth = 0.075 * ss(-0.45, -0.25, y) * (1 - 0.7 * ss(0.7, 1.22, y))
        zb = prof.bottom(y) + 0.012
        rows.append([mb.vert((x, y, zb), sw(y)) for x in (0.006, -0.006)] +
                    [mb.vert((x, y + 0.02, zb - max(depth, 0.004)), sw(y)) for x in (-0.002, 0.002)])
    for i in range(len(rows) - 1):
        a, b = rows[i], rows[i + 1]
        t = i / (len(rows) - 1)
        cc = jit(mixc(FIN, EDGE, 0.15 + 0.3 * t))
        ce = jit(mixc(FIN, EDGE, 0.6))
        for k in range(4):
            k1 = (k + 1) % 4
            mb.face((a[k], a[k1], b[k1]), ce if k in (1, 2) else cc)
            mb.face((a[k], b[k1], b[k]), ce if k in (1, 2) else cc)
    for r, flip in ((rows[0], False), (rows[-1], True)):
        mb.face(tuple(reversed(r)) if flip else tuple(r), jit(FIN))
    fin_pair(mb, (0.105, -0.82, -0.02), (1, 0.4, -0.3), (0, 1, 0),
             [(0, -0.03), (0.06, -0.035), (0.095, 0.0), (0.075, 0.045), (0, 0.04)],
             0.012, FLANK, hexc('#7a8578'), ("pec.L", "pec.R"), center=(0.02, 0.0))

    bones = [
        ("root", (0, 0, 0), (0, 0.2, 0), None, (0, 0, 1), False, False),
        ("body", (0, -0.25, 0.0), (0, 0.0, 0.0), "root", (0, 0, 1), False, True),
        ("neck1", (0, -0.25, 0.0), (0, -0.50, 0.0), "body", (0, 0, 1), False, True),
        ("neck2", (0, -0.50, 0.0), (0, -0.78, 0.0), "neck1", (0, 0, 1), True, True),
        ("head", (0, -0.78, 0.0), (0, -1.05, 0.0), "neck2", (0, 0, 1), True, True),
        ("jaw", (0, -0.95, prof.bottom(-0.95) + 0.02), (0, -1.10, prof.bottom(-1.09)), "head", (0, 0, 1), False, True),
    ]
    prev = "body"
    for i in range(5):
        y0 = J[3 + i]
        y1 = J[4 + i] if i < 4 else 1.26
        bones.append(("tail%d" % (i + 1), (0, y0, 0.0), (0, y1, 0.0), prev, (0, 0, 1), i > 0, True))
        prev = "tail%d" % (i + 1)
    bones += [
        ("pec.L", (0.105, -0.82, -0.02), (0.21, -0.78, -0.05), "head", (0, 0, 1), False, True),
        ("pec.R", (-0.105, -0.82, -0.02), (-0.21, -0.78, -0.05), "head", (0, 0, 1), False, True),
        ("mouth_tip", (0, -1.12, -0.01), (0, -1.18, -0.01), "head", (0, 0, 1), False, False),
        ("tail_tip", (0, 1.26, 0.0), (0, 1.32, 0.0), "tail5", (0, 0, 1), False, False),
    ]
    return mb, bones


def angler():
    mb = MB()
    prof = Profile(
        w=[(-0.50, 0.0), (-0.47, 0.15), (-0.38, 0.245), (-0.20, 0.28), (0.0, 0.235), (0.18, 0.14), (0.32, 0.075),
           (0.44, 0.04)],
        h=[(-0.50, 0.0), (-0.47, 0.14), (-0.38, 0.235), (-0.20, 0.265), (0.0, 0.22), (0.18, 0.135), (0.32, 0.08),
           (0.44, 0.05)],
        cz=[(-0.50, 0.06), (-0.3, 0.05), (0.0, 0.03), (0.44, 0.03)], n=2.2)
    J, SEG = [-0.12, 0.14, 0.30, 0.42], ["head", "body", "tail1", "tail2", "tail_fin"]
    sw = spine_weights(SEG, J, 0.09)
    BACK, FLANK, BELLY = hexc('#3a2e2a'), hexc('#524139'), hexc('#7b6859')
    DOT, MOUTH, TEETH = hexc('#8b7868'), hexc('#3a1216'), hexc('#efe9da')
    dots = [(rng.uniform(-0.42, 0.3), rng.uniform(-0.2, 0.8), rng.choice((1, -1))) for _ in range(30)]

    def col(p):
        rel, w = prof.rel(p)
        c = mixc(BELLY, FLANK, ss(-0.5, -0.05, rel))
        c = mixc(c, BACK, ss(0.35, 0.85, rel))
        for dy, dr, side in dots:
            if abs(p.y - dy) < 0.035 and abs(rel - dr) < 0.12 and p.x * side > 0:
                c = mixc(c, DOT, 0.7)
        if p.y < -0.33 and rel < -0.25 and abs(p.x) < 0.85 * w:
            c = MOUTH
        return c

    ys = ys_dense((-0.50, -0.47, 2), (-0.47, -0.36, 3), (-0.36, 0.44, 11))
    rings = [prof.ring(y, 10) for y in ys] + [[Vector((0, 0.455, 0.03))]]
    loft(mb, rings, col, lambda p: sw(p.y), noise=0.007)
    # big under-biting lower jaw
    jw = [(-0.585, 0.0), (-0.565, 0.14), (-0.45, 0.22), (-0.30, 0.25), (-0.14, 0.23)]
    jh = [(-0.585, 0.0), (-0.565, 0.05), (-0.45, 0.075), (-0.30, 0.08), (-0.14, 0.07)]
    jprof = Profile(jw, jh, [(-0.585, -0.10), (-0.45, -0.13), (-0.30, -0.15), (-0.14, -0.14)], n=2.4, belly=1.0)
    JAWC = hexc('#5f4c41')

    def jcol(p):
        rel, w = jprof.rel(p)
        return MOUTH if rel > 0.4 and abs(p.x) < 0.9 * w else mixc(JAWC, BELLY, ss(0.2, -0.6, rel))
    loft(mb, [jprof.ring(y, 10) for y in [-0.585, -0.575, -0.55, -0.50, -0.44, -0.36, -0.27, -0.19, -0.14]] +
         [[Vector((0, -0.13, -0.14))]], jcol, lambda p: {"jaw": 1})
    for sgn in (1, -1):
        for i, y in enumerate([-0.555, -0.52, -0.47, -0.42, -0.37, -0.32]):
            wj, hj, czj = jprof.at(y)
            x = 0.86 * wj if i else 0.45 * wj
            tooth(mb, (sgn * x, y, czj + hj * 0.75), (sgn * 0.25, -0.15, 1), 0.06 + 0.03 * ((i + 1) % 2), 0.014,
                  TEETH, {"jaw": 1})
        for i, y in enumerate([-0.465, -0.43, -0.39, -0.35]):
            w, h, cz = prof.at(y)
            tooth(mb, (sgn * 0.8 * w, y, cz - 0.7 * h), (sgn * 0.2, -0.1, -1), 0.05, 0.012, TEETH, {"head": 1})
    for sgn in (1, -1):
        w, h, cz = prof.at(-0.36)
        ico(mb, (sgn * 0.78 * w, -0.36, cz + 0.55 * h), 0.026, hexc('#b9c7cf'), {"head": 1}, scale=(0.55, 1, 1))
        ico(mb, (sgn * (0.78 * w + 0.007), -0.366, cz + 0.55 * h), 0.015, hexc('#111417'), {"head": 1},
            scale=(0.55, 1, 1))
    # lure (illicium) with a glowing bulb
    pts = bezier((0, -0.28, 0.30), (0, -0.36, 0.52), (0, -0.62, 0.56), (0, -0.76, 0.44), 12)
    radii = [mix(0.016, 0.008, i / 12) for i in range(13)]
    LURE = hexc('#4a3b33')

    def lure_w(t):
        if t < 0.33:
            return blend_w({"lure1": 1}, {"lure2": 1}, ss(0.25, 0.4, t))
        return blend_w({"lure2": 1}, {"lure3": 1}, ss(0.6, 0.73, t))
    tube(mb, pts, radii, 5, lambda p: LURE, lure_w)
    ico(mb, pts[-1] + Vector((0, -0.01, -0.035)), 0.052, hexc('#e9ff9c'), {"lure3": 1}, mat=1, jitter=0.0)
    FIN, FEDGE = hexc('#463832'), hexc('#6d5a4d')
    fin(mb, (0, 0.04, 0.22), (0, 1, 0), (0, 0, 1), [(0, 0), (0.03, 0.08), (0.10, 0.10), (0.15, 0.05), (0.16, 0)],
        0.014, FIN, FEDGE, lambda p, u, v: {"dorsal": 1}, center=(0.08, 0.02))
    fin(mb, (0, 0.18, -0.08), (0, 1, 0), (0, 0, -1), [(0, 0), (0.03, 0.06), (0.09, 0.07), (0.12, 0)],
        0.012, FIN, FEDGE, lambda p, u, v: sw(p.y))
    fin_pair(mb, (0.19, -0.02, -0.09), (1, 0.3, -0.4), (0, 1, 0),
             [(0, -0.04), (0.08, -0.06), (0.14, -0.02), (0.15, 0.04), (0.10, 0.08), (0, 0.05)],
             0.016, FLANK, FEDGE, ("pec.L", "pec.R"), center=(0.03, 0.0))
    fin(mb, (0, 0.42, 0.03), (0, 1, 0), (0, 0, 1),
        [(0, 0.04), (0.08, 0.12), (0.18, 0.135), (0.24, 0.07), (0.255, 0.0), (0.24, -0.07), (0.18, -0.13),
         (0.08, -0.115), (0, -0.04)], 0.018, FIN, FEDGE, lambda p, u, v: {"tail_fin": 1}, center=(0.03, 0.0))

    q1, q2 = pts[4], pts[8]
    bones = [
        ("root", (0, 0, 0), (0, 0.2, 0), None, (0, 0, 1), False, False),
        ("body", (0, -0.06, 0.03), (0, 0.10, 0.03), "root", (0, 0, 1), False, True),
        ("head", (0, -0.12, 0.04), (0, -0.46, 0.05), "body", (0, 0, 1), False, True),
        ("jaw", (0, -0.14, -0.13), (0, -0.57, -0.10), "head", (0, 0, 1), False, True),
        ("tail1", (0, 0.14, 0.03), (0, 0.30, 0.03), "body", (0, 0, 1), False, True),
        ("tail2", (0, 0.30, 0.03), (0, 0.42, 0.03), "tail1", (0, 0, 1), True, True),
        ("tail_fin", (0, 0.42, 0.03), (0, 0.66, 0.03), "tail2", (0, 0, 1), True, True),
        ("pec.L", (0.19, -0.02, -0.09), (0.33, 0.02, -0.15), "body", (0, 0, 1), False, True),
        ("pec.R", (-0.19, -0.02, -0.09), (-0.33, 0.02, -0.15), "body", (0, 0, 1), False, True),
        ("dorsal", (0, 0.10, 0.22), (0, 0.13, 0.33), "body", (0, 1, 0), False, True),
        ("lure1", tuple(pts[0]), tuple(q1), "head", 'X', False, True),
        ("lure2", tuple(q1), tuple(q2), "lure1", 'X', True, True),
        ("lure3", tuple(q2), tuple(pts[-1]), "lure2", 'X', True, True),
        ("mouth_tip", (0, -0.58, -0.04), (0, -0.64, -0.04), "head", (0, 0, 1), False, False),
        ("tail_tip", (0, 0.68, 0.03), (0, 0.74, 0.03), "tail_fin", (0, 0, 1), False, False),
        ("lure_tip", tuple(pts[-1] + Vector((0, -0.01, -0.035))), tuple(pts[-1] + Vector((0, -0.07, -0.035))), "lure3",
         (0, 0, 1), False, False),
    ]
    return mb, bones


# ------------------------------------------------------------------ added fish (round 2)
def piranha():
    mb = MB()
    prof = Profile(
        w=[(-0.40, 0.0), (-0.38, 0.05), (-0.30, 0.095), (-0.14, 0.125), (0.02, 0.115), (0.16, 0.08), (0.26, 0.045),
           (0.32, 0.03)],
        h=[(-0.40, 0.0), (-0.38, 0.07), (-0.30, 0.165), (-0.14, 0.255), (0.02, 0.245), (0.16, 0.165), (0.26, 0.085),
           (0.32, 0.055)],
        cz=[(-0.40, -0.05), (-0.25, -0.01), (0.0, 0.02), (0.32, 0.03)], n=2.2, belly=0.95)
    J, SEG = [-0.16, 0.08, 0.20, 0.30], ["head", "body", "tail1", "tail2", "tail_fin"]
    sw = spine_weights(SEG, J, 0.05)
    BACK, FLANK, GLINT = hexc('#4f5d63'), hexc('#97a3a4'), hexc('#c9d3d1')
    RED, MOUTH, TEETH = hexc('#d2452c'), hexc('#4a1a1c'), hexc('#f5f2ea')
    glints = [(rng.uniform(-0.25, 0.25), rng.uniform(-0.1, 0.7)) for _ in range(30)]

    def col(p):
        rel, w = prof.rel(p)
        c = mixc(FLANK, BACK, ss(0.25, 0.85, rel))
        for gy, gr in glints:
            if abs(p.y - gy) < 0.02 and abs(rel - gr) < 0.08:
                c = mixc(c, GLINT, 0.7)
        c = mixc(c, RED, ss(-0.15, -0.45, rel) * ss(0.22, 0.05, p.y))
        if p.y < -0.33 and rel < -0.35 and abs(p.x) < 0.8 * w:
            c = MOUTH
        return c

    ys = ys_dense((-0.40, -0.38, 1), (-0.38, -0.30, 3), (-0.30, 0.32, 14))
    rings = [prof.ring(y, 10) for y in ys] + [[Vector((0, 0.335, prof.at(0.32)[2]))]]
    loft(mb, rings, col, lambda p: sw(p.y), noise=0.004)
    # protruding lower jaw (underbite)
    jw = [(-0.455, 0.0), (-0.44, 0.05), (-0.38, 0.085), (-0.28, 0.10), (-0.17, 0.09)]
    jh = [(-0.455, 0.0), (-0.44, 0.028), (-0.38, 0.042), (-0.28, 0.048), (-0.17, 0.045)]
    jprof = Profile(jw, jh, lambda y: prof.bottom(clamp(y, -0.385, 0.3)) + 0.03 - 0.03 * ss(-0.38, -0.455, y),
                    n=2.2, belly=1.0)

    def jcol(p):
        rel, w = jprof.rel(p)
        return MOUTH if rel > 0.4 and abs(p.x) < 0.85 * w else RED
    loft(mb, [jprof.ring(y, 8) for y in [-0.455, -0.445, -0.42, -0.38, -0.32, -0.25, -0.17]] +
         [[Vector((0, -0.16, jprof.at(-0.17)[2]))]], jcol, lambda p: {"jaw": 1})
    for sgn in (1, -1):
        for i, y in enumerate([-0.435, -0.41, -0.385, -0.36, -0.335]):
            wj, hj, czj = jprof.at(y)
            x = 0.72 * wj if i else 0.4 * wj
            tooth(mb, (sgn * x, y, czj + hj * 0.75), (sgn * 0.1, -0.05, 1), 0.04, 0.013, TEETH, {"jaw": 1})
        for y in [-0.385, -0.36, -0.335, -0.31]:
            w, h, cz = prof.at(y)
            tooth(mb, (sgn * 0.72 * w, y, prof.bottom(y) + 0.01), (sgn * 0.1, -0.05, -1), 0.03, 0.011, TEETH,
                  {"head": 1})
    for sgn in (1, -1):
        w, h, cz = prof.at(-0.29)
        ico(mb, (sgn * 0.8 * w, -0.29, cz + 0.3 * h), 0.03, hexc('#c33a2a'), {"head": 1}, scale=(0.5, 1, 1))
        ico(mb, (sgn * (0.8 * w + 0.008), -0.293, cz + 0.3 * h), 0.017, hexc('#111214'), {"head": 1},
            scale=(0.5, 1, 1))
    FIN, FDARK = hexc('#5b676c'), hexc('#262a2d')
    fin(mb, (0, -0.10, prof.top(-0.10) - 0.01), (0, 1, 0), (0, 0, 1),
        [(0, 0), (0.05, 0.09), (0.11, 0.13), (0.16, 0.08), (0.20, 0.0)], 0.014, FIN, FDARK,
        lambda p, u, v: {"dorsal": 1}, center=(0.09, 0.02))
    fin(mb, (0, 0.20, prof.top(0.20) - 0.005), (0, 1, 0), (0, 0, 1), [(0, 0), (0.02, 0.035), (0.05, 0.03), (0.06, 0)],
        0.01, FIN, FDARK, lambda p, u, v: sw(p.y))
    fin(mb, (0, 0.06, prof.bottom(0.06) + 0.01), (0, 1, 0), (0, 0, -1),
        [(0, 0), (0.04, 0.07), (0.12, 0.09), (0.20, 0.04), (0.22, 0)], 0.012, RED, FDARK, lambda p, u, v: sw(p.y),
        center=(0.08, 0.02))
    fin_pair(mb, (0.08, -0.20, -0.10), (1, 0.5, -0.3), (0, 1, 0),
             [(0, -0.03), (0.06, -0.035), (0.10, 0.0), (0.08, 0.04), (0, 0.035)], 0.01, RED, FIN, ("pec.L", "pec.R"),
             center=(0.02, 0.0))
    for sgn in (1, -1):
        fin(mb, (sgn * 0.05, -0.05, prof.bottom(-0.05) + 0.02), (sgn * 0.4, 0.6, -0.7), (0, 1, 0),
            [(0, -0.02), (0.05, 0.0), (0.07, 0.04), (0, 0.03)], 0.01, RED, FIN, lambda p, u, v: sw(p.y))

    def tcol(u, v, far):
        return FDARK if math.hypot(u, v) > 0.8 * far else mixc(FIN, BACK, 0.3)
    fin(mb, (0, 0.30, prof.at(0.30)[2]), (0, 1, 0), (0, 0, 1),
        [(0, 0.05), (0.08, 0.15), (0.17, 0.21), (0.20, 0.18), (0.16, 0.0), (0.20, -0.18), (0.17, -0.21),
         (0.08, -0.15), (0, -0.05)], 0.016, FIN, FDARK, lambda p, u, v: {"tail_fin": 1}, center=(0.03, 0.0),
        col_fn=tcol)
    tz = prof.at(0.30)[2]
    bones = [
        ("root", (0, 0, 0), (0, 0.2, 0), None, (0, 0, 1), False, False),
        ("body", (0, -0.10, 0.0), (0, 0.08, 0.0), "root", (0, 0, 1), False, True),
        ("head", (0, -0.16, 0.0), (0, -0.38, -0.04), "body", (0, 0, 1), False, True),
        ("jaw", (0, -0.17, jprof.at(-0.17)[2]), (0, -0.45, jprof.at(-0.45)[2]), "head", (0, 0, 1), False, True),
        ("tail1", (0, 0.08, 0.02), (0, 0.20, 0.025), "body", (0, 0, 1), False, True),
        ("tail2", (0, 0.20, 0.025), (0, 0.30, tz), "tail1", (0, 0, 1), True, True),
        ("tail_fin", (0, 0.30, tz), (0, 0.50, tz), "tail2", (0, 0, 1), True, True),
        ("pec.L", (0.08, -0.20, -0.10), (0.17, -0.15, -0.13), "body", (0, 0, 1), False, True),
        ("pec.R", (-0.08, -0.20, -0.10), (-0.17, -0.15, -0.13), "body", (0, 0, 1), False, True),
        ("dorsal", (0, -0.02, prof.top(-0.02)), (0, 0.02, prof.top(-0.02) + 0.13), "body", (0, 1, 0), False, True),
        ("mouth_tip", (0, -0.46, -0.08), (0, -0.52, -0.08), "head", (0, 0, 1), False, False),
        ("tail_tip", (0, 0.51, tz), (0, 0.56, tz), "tail_fin", (0, 0, 1), False, False),
    ]
    return mb, bones


def flyfish():
    mb = MB()
    prof = Profile(
        w=[(-0.50, 0.0), (-0.47, 0.04), (-0.38, 0.075), (-0.20, 0.095), (0.0, 0.09), (0.20, 0.065), (0.34, 0.035),
           (0.42, 0.022)],
        h=[(-0.50, 0.0), (-0.47, 0.045), (-0.38, 0.08), (-0.20, 0.10), (0.0, 0.095), (0.20, 0.07), (0.34, 0.04),
           (0.42, 0.03)],
        cz=[(-0.50, -0.01), (0.0, 0.0), (0.42, 0.01)], n=2.1, belly=0.9)
    J, SEG = [-0.30, 0.06, 0.24, 0.40], ["head", "body", "tail1", "tail2", "tail_fin"]
    sw = spine_weights(SEG, J, 0.06)
    BACK, BLUE, SILVER, BELLY = hexc('#173f7a'), hexc('#2f6cb4'), hexc('#c8d6e2'), hexc('#eef3f6')
    MOUTH = hexc('#3a2430')

    def col(p):
        rel, w = prof.rel(p)
        c = mixc(BELLY, SILVER, ss(-0.6, -0.15, rel))
        c = mixc(c, BLUE, ss(0.0, 0.35, rel))
        c = mixc(c, BACK, ss(0.5, 0.9, rel))
        if p.y < -0.46 and rel < -0.3 and abs(p.x) < 0.8 * w:
            c = MOUTH
        return c

    ys = ys_dense((-0.50, -0.47, 1), (-0.47, -0.38, 3), (-0.38, 0.42, 16))
    rings = [prof.ring(y, 10) for y in ys] + [[Vector((0, 0.435, 0.01))]]
    loft(mb, rings, col, lambda p: sw(p.y), noise=0.003)
    jw = [(-0.505, 0.0), (-0.49, 0.03), (-0.44, 0.05), (-0.38, 0.06)]
    jh = [(-0.505, 0.0), (-0.49, 0.012), (-0.44, 0.018), (-0.38, 0.02)]
    jprof = Profile(jw, jh, lambda y: prof.bottom(max(y, -0.47)) + 0.4 * max(0, interp(jh, y)), n=2.1, belly=1.0)
    loft(mb, [jprof.ring(y, 8) for y in [-0.505, -0.495, -0.47, -0.43, -0.38]] +
         [[Vector((0, -0.37, jprof.at(-0.38)[2]))]], lambda p: SILVER, lambda p: {"jaw": 1})
    for sgn in (1, -1):
        w, h, cz = prof.at(-0.40)
        ico(mb, (sgn * 0.8 * w, -0.40, cz + 0.25 * h), 0.03, hexc('#d9e1e8'), {"head": 1}, scale=(0.5, 1, 1))
        ico(mb, (sgn * (0.8 * w + 0.008), -0.402, cz + 0.25 * h), 0.02, hexc('#0e1216'), {"head": 1},
            scale=(0.5, 1, 1))
    WING, WRAY, WEDGE = hexc('#8fb0cf'), hexc('#4d6f92'), hexc('#2b4c72')

    def wcol(u, v, far):
        a = math.atan2(v, u)
        c = WRAY if int((a + 2) * 9) % 2 else WING
        return mixc(c, WEDGE, ss(0.7, 1.0, math.hypot(u, v) / far))
    fin_pair(mb, (0.075, -0.28, 0.03), (1, 0.75, 0.12), (0, 1, 0),
             [(0, -0.035), (0.12, -0.07), (0.30, -0.08), (0.50, -0.05), (0.60, 0.01), (0.55, 0.09), (0.40, 0.15),
              (0.22, 0.15), (0.08, 0.09), (0, 0.035)], 0.012, WING, WEDGE, ("pec.L", "pec.R"), center=(0.03, 0.0),
             col_fn=wcol)
    for sgn in (1, -1):
        fin(mb, (sgn * 0.05, 0.10, prof.bottom(0.10) + 0.02), (sgn * 1, 0.8, -0.35), (0, 1, 0),
            [(0, -0.02), (0.10, -0.03), (0.22, 0.0), (0.20, 0.05), (0.08, 0.05), (0, 0.02)], 0.01, WING, WEDGE,
            lambda p, u, v: sw(p.y), col_fn=wcol)
    FIN = hexc('#2a5592')
    fin(mb, (0, 0.14, prof.top(0.14) - 0.005), (0, 1, 0), (0, 0, 1),
        [(0, 0), (0.03, 0.06), (0.10, 0.07), (0.15, 0.03), (0.16, 0)], 0.01, FIN, BACK,
        lambda p, u, v: {"dorsal": 1}, center=(0.06, 0.01))
    fin(mb, (0, 0.18, prof.bottom(0.18) + 0.005), (0, 1, 0), (0, 0, -1),
        [(0, 0), (0.03, 0.05), (0.10, 0.05), (0.14, 0)], 0.01, SILVER, FIN, lambda p, u, v: sw(p.y))
    fin(mb, (0, 0.40, 0.01), (0, 1, 0), (0, 0, 1),
        [(0, 0.03), (0.12, 0.12), (0.26, 0.24), (0.30, 0.25), (0.20, 0.10), (0.14, 0.0), (0.24, -0.14),
         (0.40, -0.30), (0.36, -0.32), (0.20, -0.18), (0.08, -0.10), (0, -0.03)], 0.016, FIN, BACK,
        lambda p, u, v: {"tail_fin": 1}, center=(0.03, 0.0))
    bones = [
        ("root", (0, 0, 0), (0, 0.2, 0), None, (0, 0, 1), False, False),
        ("body", (0, -0.12, 0.0), (0, 0.06, 0.0), "root", (0, 0, 1), False, True),
        ("head", (0, -0.30, 0.0), (0, -0.48, 0.0), "body", (0, 0, 1), False, True),
        ("jaw", (0, -0.38, jprof.at(-0.38)[2]), (0, -0.50, jprof.at(-0.49)[2]), "head", (0, 0, 1), False, True),
        ("tail1", (0, 0.06, 0.0), (0, 0.24, 0.005), "body", (0, 0, 1), False, True),
        ("tail2", (0, 0.24, 0.005), (0, 0.40, 0.01), "tail1", (0, 0, 1), True, True),
        ("tail_fin", (0, 0.40, 0.01), (0, 0.72, 0.01), "tail2", (0, 0, 1), True, True),
        ("pec.L", (0.075, -0.28, 0.03), (0.50, 0.04, 0.10), "body", (0, 0, 1), False, True),
        ("pec.R", (-0.075, -0.28, 0.03), (-0.50, 0.04, 0.10), "body", (0, 0, 1), False, True),
        ("dorsal", (0, 0.18, prof.top(0.18)), (0, 0.21, prof.top(0.18) + 0.07), "body", (0, 1, 0), False, True),
        ("mouth_tip", (0, -0.52, -0.01), (0, -0.58, -0.01), "head", (0, 0, 1), False, False),
        ("tail_tip", (0, 0.78, -0.25), (0, 0.84, -0.25), "tail_fin", (0, 0, 1), False, False),
    ]
    return mb, bones


def mola():
    mb = MB()
    prof = Profile(
        w=[(-0.40, 0.0), (-0.385, 0.05), (-0.30, 0.10), (-0.12, 0.14), (0.08, 0.13), (0.22, 0.10), (0.30, 0.075)],
        h=[(-0.40, 0.0), (-0.385, 0.10), (-0.30, 0.24), (-0.12, 0.36), (0.08, 0.375), (0.22, 0.33), (0.30, 0.285)],
        cz=[(-0.40, -0.02), (0.30, 0.0)], n=2.3, belly=1.0)
    J, SEG = [-0.12, 0.12, 0.27], ["head", "body", "tail1", "clavus"]
    sw = spine_weights(SEG, J, 0.06)
    BACK, FLANK, BELLY, SPOT = hexc('#7f8e99'), hexc('#aab6bf'), hexc('#e3e8eb'), hexc('#c4cdd3')
    MOUTH = hexc('#3d2a2c')
    spots = [(rng.uniform(-0.25, 0.25), rng.uniform(-0.7, 0.7)) for _ in range(34)]

    def col(p):
        rel, w = prof.rel(p)
        c = mixc(BELLY, FLANK, ss(-0.7, -0.1, rel))
        c = mixc(c, BACK, ss(0.4, 0.9, rel))
        for sy, sr in spots:
            if abs(p.y - sy) < 0.025 and abs(rel - sr) < 0.07 and abs(p.x) > 0.4 * w:
                c = mixc(c, SPOT, 0.75)
        if p.y < -0.385 and abs(rel + 0.1) < 0.18 and abs(p.x) < 0.6 * w:
            c = MOUTH
        return c

    ys = ys_dense((-0.40, -0.385, 1), (-0.385, -0.30, 3), (-0.30, 0.30, 12))
    rings = [prof.ring(y, 12) for y in ys] + [[Vector((0, 0.30, 0.0))]]
    loft(mb, rings, col, lambda p: sw(p.y), noise=0.005)
    # little beak mouth
    loft(mb, [Profile([(-0.44, 0.0), (-0.43, 0.025), (-0.39, 0.035)], [(-0.44, 0.0), (-0.43, 0.02), (-0.39, 0.03)],
                      [(-0.44, -0.04), (-0.39, -0.04)], n=2.0, belly=1.0).ring(y, 6) for y in (-0.44, -0.43, -0.39)] +
         [[Vector((0, -0.38, -0.04))]], lambda p: MOUTH if p.y < -0.435 else FLANK, lambda p: {"jaw": 1})
    for sgn in (1, -1):
        w, h, cz = prof.at(-0.27)
        ico(mb, (sgn * 0.84 * w, -0.27, 0.07), 0.035, hexc('#d7dde1'), {"head": 1}, scale=(0.45, 1, 1))
        ico(mb, (sgn * (0.84 * w + 0.008), -0.272, 0.07), 0.022, hexc('#121518'), {"head": 1}, scale=(0.45, 1, 1))
    FIN, FTIP = hexc('#6f7f8b'), hexc('#53616c')
    top = prof.top(0.14) - 0.02
    fin(mb, (0, 0.05, top), (0, 1, 0), (0, 0, 1),
        [(0, 0), (0.0, 0.16), (0.04, 0.34), (0.10, 0.45), (0.16, 0.42), (0.21, 0.24), (0.24, 0.06), (0.25, 0)], 0.026, FIN, FTIP,
        lambda p, u, v: blend_w(sw(p.y), {"dorsal": 1}, ss(0.0, 0.1, v)), center=(0.11, 0.06))
    fin(mb, (0, 0.05, -top), (0, 1, 0), (0, 0, -1),
        [(0, 0), (0.0, 0.16), (0.04, 0.34), (0.10, 0.45), (0.16, 0.42), (0.21, 0.24), (0.24, 0.06), (0.25, 0)], 0.026, FIN, FTIP,
        lambda p, u, v: blend_w(sw(p.y), {"anal": 1}, ss(0.0, 0.1, v)), center=(0.11, 0.06))
    # clavus: the scalloped rim that replaces a tail fin
    CL, CEDGE = hexc('#8696a1'), hexc('#a9b6be')
    outline = [(0, 0.29)]
    n = 7
    for i in range(n + 1):
        z = 0.29 - 0.58 * i / n
        outline.append((0.07 + (0.035 if i % 2 else 0.0), z))
    outline.append((0, -0.29))
    fin(mb, (0, 0.28, 0.0), (0, 1, 0), (0, 0, 1), outline, 0.05, CL, CEDGE,
        lambda p, u, v: blend_w(sw(p.y), {"clavus": 1}, ss(0.0, 0.05, u)), center=(0.02, 0.0))
    fin_pair(mb, (0.12, -0.12, 0.01), (1, 0.6, 0.0), (0, 0, 1),
             [(0, -0.04), (0.05, -0.045), (0.08, 0.0), (0.05, 0.045), (0, 0.04)], 0.014, FLANK, FIN,
             ("pec.L", "pec.R"), center=(0.02, 0.0))
    bones = [
        ("root", (0, 0, 0), (0, 0.2, 0), None, (0, 0, 1), False, False),
        ("body", (0, -0.05, 0.0), (0, 0.12, 0.0), "root", (0, 0, 1), False, True),
        ("head", (0, -0.12, 0.0), (0, -0.38, 0.0), "body", (0, 0, 1), False, True),
        ("jaw", (0, -0.39, -0.04), (0, -0.44, -0.04), "head", (0, 0, 1), False, True),
        ("tail1", (0, 0.12, 0.0), (0, 0.27, 0.0), "body", (0, 0, 1), False, True),
        ("clavus", (0, 0.27, 0.0), (0, 0.40, 0.0), "tail1", (0, 0, 1), True, True),
        ("dorsal", (0, 0.15, top), (0, 0.17, top + 0.45), "body", (0, 1, 0), False, True),
        ("anal", (0, 0.15, -top), (0, 0.17, -top - 0.45), "body", (0, 1, 0), False, True),
        ("pec.L", (0.12, -0.12, 0.01), (0.20, -0.07, 0.01), "body", (0, 0, 1), False, True),
        ("pec.R", (-0.12, -0.12, 0.01), (-0.20, -0.07, 0.01), "body", (0, 0, 1), False, True),
        ("mouth_tip", (0, -0.45, -0.04), (0, -0.50, -0.04), "head", (0, 0, 1), False, False),
        ("tail_tip", (0, 0.41, 0.0), (0, 0.46, 0.0), "clavus", (0, 0, 1), False, False),
        ("dorsal_tip", (0, 0.17, top + 0.45), (0, 0.21, top + 0.45), "dorsal", (0, 0, 1), False, False),
        ("anal_tip", (0, 0.17, -top - 0.45), (0, 0.21, -top - 0.45), "anal", (0, 0, 1), False, False),
    ]
    return mb, bones


def lionfish():
    mb = MB()
    prof = Profile(
        w=[(-0.40, 0.0), (-0.38, 0.045), (-0.30, 0.085), (-0.14, 0.11), (0.02, 0.10), (0.16, 0.07), (0.24, 0.045),
           (0.30, 0.03)],
        h=[(-0.40, 0.0), (-0.38, 0.06), (-0.30, 0.12), (-0.14, 0.165), (0.02, 0.155), (0.16, 0.10), (0.24, 0.06),
           (0.30, 0.045)],
        cz=[(-0.40, 0.0), (0.30, 0.02)], n=2.2)
    J, SEG = [-0.16, 0.08, 0.20, 0.30], ["head", "body", "tail1", "tail2", "tail_fin"]
    sw = spine_weights(SEG, J, 0.05)
    RB, CREAM, DARK, MOUTH = hexc('#a63c27'), hexc('#f4e7d6'), hexc('#6e2618'), hexc('#3f1a18')

    def band(y, rel, period=0.07, width=0.032):
        return ((y + 0.03 * rel + 1.0) % period) < width

    def col(p):
        rel, w = prof.rel(p)
        c = RB if band(p.y, rel) else CREAM
        if rel > 0.7:
            c = mixc(c, DARK, 0.35)
        if rel < -0.65:
            c = mixc(c, CREAM, 0.7)
        if p.y < -0.36 and rel < -0.2 and abs(p.x) < 0.8 * w:
            c = MOUTH
        return c

    ys = ys_dense((-0.40, -0.38, 1), (-0.38, -0.30, 3), (-0.30, 0.30, 18))
    rings = [prof.ring(y, 10) for y in ys] + [[Vector((0, 0.315, 0.02))]]
    loft(mb, rings, col, lambda p: sw(p.y), noise=0.004)
    jw = [(-0.41, 0.0), (-0.40, 0.035), (-0.35, 0.06), (-0.28, 0.07)]
    jh = [(-0.41, 0.0), (-0.40, 0.016), (-0.35, 0.024), (-0.28, 0.026)]
    jprof = Profile(jw, jh, lambda y: prof.bottom(max(y, -0.385)) + 0.4 * max(0, interp(jh, y)), n=2.1, belly=1.0)
    loft(mb, [jprof.ring(y, 8) for y in [-0.41, -0.40, -0.37, -0.33, -0.28]] +
         [[Vector((0, -0.27, jprof.at(-0.28)[2]))]], lambda p: CREAM, lambda p: {"jaw": 1})
    for sgn in (1, -1):
        w, h, cz = prof.at(-0.30)
        ico(mb, (sgn * 0.82 * w, -0.30, cz + 0.45 * h), 0.026, hexc('#b8542e'), {"head": 1}, scale=(0.5, 1, 1))
        ico(mb, (sgn * (0.82 * w + 0.007), -0.302, cz + 0.45 * h), 0.014, hexc('#121212'), {"head": 1},
            scale=(0.5, 1, 1))
        # eyebrow tentacle
        tooth(mb, (sgn * 0.6 * w, -0.31, cz + 0.85 * h), (sgn * 0.2, -0.3, 1), 0.07, 0.01, CREAM, {"head": 1})

    # huge fan pectorals with banded rays
    def fan_col(u, v, far):
        a = math.atan2(v, u)
        r = math.hypot(u, v) / far
        ray = int((a + 2) * 7) % 2 == 0
        ring_ = int(r * 6) % 2 == 0
        if ray:
            return RB if ring_ else CREAM
        return mixc(CREAM, RB, 0.25) if ring_ else mixc(CREAM, RB, 0.55)
    fin_pair(mb, (0.09, -0.18, -0.03), (1, 0.45, -0.2), (0, 1, 0),
             [(0, -0.04), (0.15, -0.10), (0.30, -0.10), (0.40, -0.04), (0.44, 0.06), (0.42, 0.18), (0.34, 0.30),
              (0.22, 0.34), (0.10, 0.24), (0, 0.06)], 0.012, CREAM, RB, ("pec.L", "pec.R"), center=(0.02, 0.0),
             col_fn=fan_col)
    # venomous dorsal spines
    top0 = prof.top(-0.24)
    nsp = 12
    for i in range(nsp):
        y = -0.24 + 0.32 * i / (nsp - 1)
        z0 = prof.top(y) - 0.01
        hgt = 0.30 * (1 - 0.45 * i / (nsp - 1))
        pts = bezier((0, y, z0), (0, y + 0.01, z0 + hgt * 0.4), (0, y + 0.05, z0 + hgt * 0.8),
                     (0, y + 0.08, z0 + hgt), 5)
        radii = [mix(0.009, 0.0025, k / 5) for k in range(6)]
        base_w = sw(y)
        tube(mb, pts, radii, 4, lambda p: RB if int((p.z - z0) / 0.035) % 2 == 0 else CREAM,
             lambda t, bw=base_w: blend_w(bw, {"dorsal": 1}, ss(0.0, 0.35, t)))
    FIN = hexc('#c9604a')
    fin(mb, (0, 0.10, prof.top(0.10) - 0.01), (0, 1, 0), (0, 0, 1),
        [(0, 0), (0.03, 0.08), (0.10, 0.10), (0.16, 0.06), (0.18, 0)], 0.01, CREAM, FIN, lambda p, u, v: sw(p.y),
        col_fn=lambda u, v, far: RB if int(u / 0.03) % 2 else CREAM)
    fin(mb, (0, 0.12, prof.bottom(0.12) + 0.01), (0, 1, 0), (0, 0, -1),
        [(0, 0), (0.03, 0.07), (0.10, 0.08), (0.14, 0)], 0.01, CREAM, FIN, lambda p, u, v: sw(p.y),
        col_fn=lambda u, v, far: RB if int(u / 0.03) % 2 else CREAM)
    for sgn in (1, -1):
        fin(mb, (sgn * 0.04, -0.12, prof.bottom(-0.12) + 0.02), (sgn * 0.3, 0.5, -1), (0, 1, 0),
            [(0, -0.02), (0.12, 0.0), (0.16, 0.04), (0, 0.03)], 0.01, CREAM, RB, lambda p, u, v: sw(p.y))

    def tcol(u, v, far):
        return RB if (int(u / 0.035) + int((v + 1) / 0.035)) % 2 == 0 and math.hypot(u, v) > 0.25 * far else CREAM
    fin(mb, (0, 0.30, 0.02), (0, 1, 0), (0, 0, 1),
        [(0, 0.04), (0.08, 0.12), (0.17, 0.14), (0.22, 0.08), (0.23, 0.0), (0.22, -0.08), (0.17, -0.14),
         (0.08, -0.12), (0, -0.04)], 0.014, CREAM, RB, lambda p, u, v: {"tail_fin": 1}, center=(0.03, 0.0),
        col_fn=tcol)
    zt = prof.top(-0.08)
    bones = [
        ("root", (0, 0, 0), (0, 0.2, 0), None, (0, 0, 1), False, False),
        ("body", (0, -0.10, 0.01), (0, 0.08, 0.01), "root", (0, 0, 1), False, True),
        ("head", (0, -0.16, 0.01), (0, -0.38, 0.0), "body", (0, 0, 1), False, True),
        ("jaw", (0, -0.28, jprof.at(-0.28)[2]), (0, -0.41, jprof.at(-0.40)[2]), "head", (0, 0, 1), False, True),
        ("tail1", (0, 0.08, 0.015), (0, 0.20, 0.02), "body", (0, 0, 1), False, True),
        ("tail2", (0, 0.20, 0.02), (0, 0.30, 0.02), "tail1", (0, 0, 1), True, True),
        ("tail_fin", (0, 0.30, 0.02), (0, 0.53, 0.02), "tail2", (0, 0, 1), True, True),
        ("pec.L", (0.09, -0.18, -0.03), (0.42, -0.04, -0.12), "body", (0, 0, 1), False, True),
        ("pec.R", (-0.09, -0.18, -0.03), (-0.42, -0.04, -0.12), "body", (0, 0, 1), False, True),
        ("dorsal", (0, -0.12, zt), (0, -0.06, zt + 0.26), "body", (0, 1, 0), False, True),
        ("spine_tip", (0, -0.06, zt + 0.26), (0, -0.02, zt + 0.26), "dorsal", (0, 0, 1), False, False),
        ("mouth_tip", (0, -0.42, -0.02), (0, -0.48, -0.02), "head", (0, 0, 1), False, False),
        ("tail_tip", (0, 0.54, 0.02), (0, 0.59, 0.02), "tail_fin", (0, 0, 1), False, False),
        ("fan_tip.L", (0.42, -0.0, -0.12), (0.46, 0.0, -0.12), "pec.L", (0, 0, 1), False, False),
    ]
    return mb, bones


def catfish():
    mb = MB()
    prof = Profile(
        w=[(-0.62, 0.0), (-0.60, 0.09), (-0.52, 0.15), (-0.38, 0.17), (-0.20, 0.15), (0.0, 0.125), (0.25, 0.09),
           (0.45, 0.055), (0.60, 0.03)],
        h=[(-0.62, 0.0), (-0.60, 0.04), (-0.52, 0.075), (-0.38, 0.105), (-0.20, 0.125), (0.0, 0.13), (0.25, 0.12),
           (0.45, 0.085), (0.60, 0.045)],
        cz=[(-0.62, -0.03), (-0.4, 0.0), (0.6, 0.01)], n=2.5, belly=0.9)
    J, SEG = [-0.30, 0.15, 0.38, 0.60], ["head", "body", "tail1", "tail2", "tail_fin"]
    sw = spine_weights(SEG, J, 0.07)
    BACK, MOT, FLANK, BELLY = hexc('#3f402d'), hexc('#5c5a3d'), hexc('#77714f'), hexc('#d8d0b2')
    MOUTH = hexc('#4a2a26')
    blots = [(rng.uniform(-0.5, 0.6), rng.uniform(-0.1, 0.9), rng.uniform(0.02, 0.045)) for _ in range(40)]

    def col(p):
        rel, w = prof.rel(p)
        c = mixc(BELLY, FLANK, ss(-0.55, -0.15, rel))
        c = mixc(c, BACK, ss(0.25, 0.8, rel))
        for by, br, rr_ in blots:
            if abs(p.y - by) < rr_ and abs(rel - br) < 0.12 and rel > -0.2:
                c = mixc(c, MOT if rel < 0.5 else FLANK, 0.6)
        if p.y < -0.56 and rel < -0.1 and abs(p.x) < 0.85 * w:
            c = MOUTH
        return c

    ys = ys_dense((-0.62, -0.60, 1), (-0.60, -0.38, 4), (-0.38, 0.60, 20))
    rings = [prof.ring(y, 10) for y in ys] + [[Vector((0, 0.615, 0.01))]]
    loft(mb, rings, col, lambda p: sw(p.y), noise=0.005)
    jw = [(-0.635, 0.0), (-0.625, 0.08), (-0.56, 0.13), (-0.46, 0.14)]
    jh = [(-0.635, 0.0), (-0.625, 0.018), (-0.56, 0.025), (-0.46, 0.026)]
    jprof = Profile(jw, jh, lambda y: prof.bottom(max(y, -0.605)) + 0.45 * max(0, interp(jh, y)), n=2.4, belly=1.0)

    def jcol(p):
        rel, w = jprof.rel(p)
        return MOUTH if rel > 0.4 and abs(p.x) < 0.88 * w else BELLY
    loft(mb, [jprof.ring(y, 10) for y in [-0.635, -0.625, -0.60, -0.55, -0.50, -0.46]] +
         [[Vector((0, -0.45, jprof.at(-0.46)[2]))]], jcol, lambda p: {"jaw": 1})
    for sgn in (1, -1):
        w, h, cz = prof.at(-0.48)
        ico(mb, (sgn * 0.62 * w, -0.48, cz + 0.72 * h), 0.016, hexc('#c9b98c'), {"head": 1}, scale=(0.7, 1, 1))
        ico(mb, (sgn * (0.62 * w + 0.006), -0.481, cz + 0.72 * h + 0.003), 0.01, hexc('#111111'), {"head": 1},
            scale=(0.7, 1, 1))
    # barbels: one long upper pair (bones), two short chin pairs (follow the jaw)
    BARB = hexc('#3a3828')
    whisk = {}
    for sgn, side in ((1, "L"), (-1, "R")):
        p0 = Vector((sgn * 0.12, -0.585, prof.at(-0.585)[2] - 0.005))
        pts = bezier(p0, p0 + Vector((sgn * 0.12, -0.10, 0.0)), p0 + Vector((sgn * 0.26, -0.18, -0.10)),
                     p0 + Vector((sgn * 0.34, -0.12, -0.26)), 10)
        radii = [mix(0.014, 0.004, k / 10) for k in range(11)]
        b1, b2 = "barbel1." + side, "barbel2." + side
        tube(mb, pts, radii, 4, lambda p: BARB,
             lambda t, b1=b1, b2=b2: blend_w({b1: 1}, {b2: 1}, ss(0.35, 0.6, t)))
        whisk[side] = pts
        for dx, ln in ((0.04, 0.10), (0.09, 0.08)):
            q0 = Vector((sgn * dx, -0.56, jprof.at(-0.56)[2] - 0.02))
            q = bezier(q0, q0 + Vector((0, -0.02, -0.04)), q0 + Vector((sgn * 0.02, -0.03, -ln * 0.8)),
                       q0 + Vector((sgn * 0.03, -0.02, -ln)), 4)
            tube(mb, q, [mix(0.007, 0.003, k / 4) for k in range(5)], 4, lambda p: BARB, lambda t: {"jaw": 1})
    FIN, FEDGE = hexc('#4a4a33'), hexc('#6e6a4a')
    fin(mb, (0, -0.16, prof.top(-0.16) - 0.01), (0, 1, 0), (0, 0, 1),
        [(0, 0), (0.02, 0.06), (0.06, 0.07), (0.09, 0.03), (0.10, 0)], 0.012, FIN, FEDGE,
        lambda p, u, v: {"dorsal": 1}, center=(0.05, 0.01))
    # long anal fin running into the tail
    out = [(0, 0)]
    for i in range(1, 12):
        u = 0.58 * i / 11
        out.append((u, 0.035 + 0.025 * math.sin(i * 1.7) * 0.3 + 0.03 * ss(0.0, 0.2, u)))
    out += [(0.62, 0.0)]
    fin(mb, (0, 0.0, prof.bottom(0.0) + 0.012), (0, 1, 0), (0, 0, -1), out, 0.012, FIN, FEDGE,
        lambda p, u, v: sw(p.y), center=(0.3, 0.02))
    fin_pair(mb, (0.15, -0.36, -0.07), (1, 0.4, -0.3), (0, 1, 0),
             [(0, -0.03), (0.08, -0.04), (0.13, 0.0), (0.10, 0.05), (0, 0.04)], 0.012, FLANK, FIN,
             ("pec.L", "pec.R"), center=(0.03, 0.0))
    for sgn in (1, -1):
        fin(mb, (sgn * 0.06, 0.05, prof.bottom(0.05) + 0.02), (sgn * 0.5, 0.6, -0.6), (0, 1, 0),
            [(0, -0.02), (0.06, 0.0), (0.08, 0.04), (0, 0.03)], 0.01, FLANK, FIN, lambda p, u, v: sw(p.y))
    fin(mb, (0, 0.59, 0.01), (0, 1, 0), (0, 0, 1),
        [(0, 0.04), (0.06, 0.08), (0.13, 0.085), (0.18, 0.04), (0.19, -0.01), (0.17, -0.06), (0.11, -0.08),
         (0.05, -0.06), (0, -0.04)], 0.014, FIN, FEDGE, lambda p, u, v: {"tail_fin": 1}, center=(0.03, 0.0))
    L = whisk["L"]
    R = whisk["R"]
    bones = [
        ("root", (0, 0, 0), (0, 0.2, 0), None, (0, 0, 1), False, False),
        ("body", (0, -0.15, 0.0), (0, 0.15, 0.0), "root", (0, 0, 1), False, True),
        ("head", (0, -0.30, 0.0), (0, -0.58, -0.02), "body", (0, 0, 1), False, True),
        ("jaw", (0, -0.46, jprof.at(-0.46)[2]), (0, -0.63, jprof.at(-0.625)[2]), "head", (0, 0, 1), False, True),
        ("tail1", (0, 0.15, 0.0), (0, 0.38, 0.005), "body", (0, 0, 1), False, True),
        ("tail2", (0, 0.38, 0.005), (0, 0.60, 0.01), "tail1", (0, 0, 1), True, True),
        ("tail_fin", (0, 0.60, 0.01), (0, 0.80, 0.01), "tail2", (0, 0, 1), True, True),
        ("pec.L", (0.15, -0.36, -0.07), (0.28, -0.31, -0.11), "body", (0, 0, 1), False, True),
        ("pec.R", (-0.15, -0.36, -0.07), (-0.28, -0.31, -0.11), "body", (0, 0, 1), False, True),
        ("dorsal", (0, -0.12, prof.top(-0.12)), (0, -0.10, prof.top(-0.12) + 0.07), "body", (0, 1, 0), False, True),
        ("barbel1.L", tuple(L[0]), tuple(L[5]), "head", (0, 0, 1), False, True),
        ("barbel2.L", tuple(L[5]), tuple(L[10]), "barbel1.L", (0, 0, 1), True, True),
        ("barbel1.R", tuple(R[0]), tuple(R[5]), "head", (0, 0, 1), False, True),
        ("barbel2.R", tuple(R[5]), tuple(R[10]), "barbel1.R", (0, 0, 1), True, True),
        ("whisk_tip", tuple(L[10]), tuple(L[10] + Vector((0, -0.05, 0))), "barbel2.L", (0, 0, 1), False, False),
        ("mouth_tip", (0, -0.65, -0.05), (0, -0.70, -0.05), "head", (0, 0, 1), False, False),
        ("tail_tip", (0, 0.80, 0.01), (0, 0.85, 0.01), "tail_fin", (0, 0, 1), False, False),
    ]
    return mb, bones


DESIGNS = {"shark": shark, "marlin": marlin, "eel": eel, "angler": angler, "piranha": piranha,
           "flyfish": flyfish, "mola": mola, "lionfish": lionfish, "catfish": catfish}
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fishkit.py"), encoding="utf-8").read())   # 追加の 20 種


# ================================================================== build scene objects
def build(name, mb, bones):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 30

    me = bpy.data.meshes.new(name)
    me.from_pydata(mb.v, [], mb.f)
    me.update()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()

    skin = bpy.data.materials.new(name + "_skin")
    skin.use_nodes = True
    nt = skin.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    vc = nt.nodes.new('ShaderNodeVertexColor')
    vc.layer_name = "Col"
    nt.links.new(vc.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.55
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.35
    glow = bpy.data.materials.new(name + "_glow")
    glow.use_nodes = True
    g = next(n for n in glow.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    g.inputs['Base Color'].default_value = (0.82, 1.0, 0.33, 1)
    g.inputs['Emission Color'].default_value = (0.82, 1.0, 0.33, 1)
    g.inputs['Emission Strength'].default_value = 2.5
    me.materials.append(skin)
    me.materials.append(glow)

    col = me.color_attributes.new("Col", 'BYTE_COLOR', 'CORNER')
    for p in me.polygons:
        p.use_smooth = False
        p.material_index = mb.m[p.index]
        c = mb.c[p.index]
        for li in p.loop_indices:
            col.data[li].color_srgb = (c[0], c[1], c[2], 1.0)
    me.color_attributes.active_color = col

    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)

    arm_data = bpy.data.armatures.new(name + "_rig")
    arm = bpy.data.objects.new(name + "_rig", arm_data)
    scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm_data.edit_bones
    for bname, head, tail, parent, roll_to, connect, deform in bones:
        b = eb.new(bname)
        b.head, b.tail = Vector(head), Vector(tail)
        if roll_to == 'X':
            roll_to = Vector((1, 0, 0)).cross((b.tail - b.head).normalized())
        b.align_roll(Vector(roll_to))
        if parent:
            b.parent = eb[parent]
            b.use_connect = connect
        b.use_deform = deform
    bpy.ops.object.mode_set(mode='OBJECT')
    arm_data.display_type = 'OCTAHEDRAL'
    arm.show_in_front = True

    groups = {}
    for i, w in enumerate(mb.w):
        tot = sum(w.values())
        for gname, val in w.items():
            if gname not in groups:
                groups[gname] = ob.vertex_groups.new(name=gname)
            groups[gname].add([i], val / tot, 'REPLACE')
    deform = {b[0] for b in bones if b[6]}
    missing = set(groups) - deform
    assert not missing, missing
    ob.parent = arm
    mod = ob.modifiers.new("Armature", 'ARMATURE')
    mod.object = arm
    for pb in arm.pose.bones:
        pb.rotation_mode = 'XYZ'
    return ob, arm


def stills(ob, out_dir, tag):
    os.makedirs(out_dir, exist_ok=True)
    scene = bpy.context.scene
    try:
        scene.render.engine = 'BLENDER_EEVEE_NEXT'
    except TypeError:
        scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x, scene.render.resolution_y = 900, 560
    scene.view_settings.view_transform = 'AgX'
    world = bpy.data.worlds.new("w")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background") or next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs[0].default_value = (0.62, 0.78, 0.9, 1)
    bg.inputs[1].default_value = 0.9
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", 'SUN'))
    sun.data.energy = 3.2
    sun.rotation_euler = (math.radians(40), math.radians(-25), math.radians(20))
    scene.collection.objects.link(sun)
    cd = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam
    bpy.context.view_layer.update()
    pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    c = (lo + hi) / 2
    size = max(hi.y - lo.y, (hi.z - lo.z) * 1.6)
    views = {
        "side": (Vector((-1, 0, 0)), 'ORTHO'),
        "three": (Vector((-0.75, -0.55, 0.32)).normalized(), 'PERSP'),
        "top": (Vector((0, 0, 1)), 'ORTHO'),
    }
    for vname, (d, kind) in views.items():
        cd.type = kind
        cd.ortho_scale = size * 1.15
        cd.lens = 50
        cam.location = c + d * size * 2.6
        up = 'Y'
        cam.rotation_euler = (c - cam.location).to_track_quat('-Z', 'Y' if vname != "top" else 'Y').to_euler()
        if vname == "top":
            cam.rotation_euler = (0, 0, math.radians(90))
        scene.render.filepath = os.path.join(out_dir, "%s_%s.png" % (tag, vname))
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    mb, bones = DESIGNS[FISH]()
    ob, arm = build(FISH, mb, bones)
    print("verts", len(mb.v), "faces", len(mb.f))
    if STILLS:
        stills(ob, STILLS, FISH)
    os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(OUT), compress=True)
    print("saved", OUT)
