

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
    fin(mb, (0, 0.10, top), (0, 1, 0), (0, 0, 1),
        [(0, 0), (0.01, 0.18), (0.05, 0.36), (0.09, 0.44), (0.13, 0.40), (0.16, 0.20), (0.17, 0)], 0.026, FIN, FTIP,
        lambda p, u, v: blend_w(sw(p.y), {"dorsal": 1}, ss(0.0, 0.1, v)), center=(0.08, 0.05))
    fin(mb, (0, 0.10, -top), (0, 1, 0), (0, 0, -1),
        [(0, 0), (0.01, 0.18), (0.05, 0.36), (0.09, 0.44), (0.13, 0.40), (0.16, 0.20), (0.17, 0)], 0.026, FIN, FTIP,
        lambda p, u, v: blend_w(sw(p.y), {"anal": 1}, ss(0.0, 0.1, v)), center=(0.08, 0.05))
    # clavus: the scalloped rim that replaces a tail fin
    CL, CEDGE = hexc('#98a6b0'), hexc('#c9d2d8')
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
        ("dorsal", (0, 0.17, top), (0, 0.21, top + 0.44), "body", (0, 1, 0), False, True),
        ("anal", (0, 0.17, -top), (0, 0.21, -top - 0.44), "body", (0, 1, 0), False, True),
        ("pec.L", (0.12, -0.12, 0.01), (0.20, -0.07, 0.01), "body", (0, 0, 1), False, True),
        ("pec.R", (-0.12, -0.12, 0.01), (-0.20, -0.07, 0.01), "body", (0, 0, 1), False, True),
        ("mouth_tip", (0, -0.45, -0.04), (0, -0.50, -0.04), "head", (0, 0, 1), False, False),
        ("tail_tip", (0, 0.41, 0.0), (0, 0.46, 0.0), "clavus", (0, 0, 1), False, False),
        ("dorsal_tip", (0, 0.21, top + 0.44), (0, 0.25, top + 0.44), "dorsal", (0, 0, 1), False, False),
        ("anal_tip", (0, 0.21, -top - 0.44), (0, 0.25, -top - 0.44), "anal", (0, 0, 1), False, False),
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
