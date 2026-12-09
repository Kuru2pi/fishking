# 追加の魚（第3弾・海10＋川10）：形と色を数字で決める共通の作り方。fishgen.py の最後で読みこまれる。
# 座標は fishgen.py と同じ（鼻が -Y、上が +Z、魚の左が +X）。体は y = -0.62（鼻）から 0.60（尾のつけね）。
# 骨は ROLES の標準（root body head jaw tail1 tail2 tail_fin pec.L/R dorsal anal mouth_tip tail_tip）。
# くちばしの魚は bill_tip、チョウザメはナマズと同じ barbel1/2.L/R も持つ（借りる動きがその骨を使うため）。

Y0, Y1 = -0.62, 0.60


def ymap(t):
    return Y0 + (Y1 - Y0) * t


def fin_outline(shape, L, H):
    if shape == "round":
        return [(0, 0)] + [(L * (0.5 - 0.5 * math.cos(math.pi * k / 8)), H * math.sin(math.pi * k / 8) * (0.7 + 0.3 * k / 8))
                           for k in range(1, 8)] + [(L, 0.15 * H), (L, 0)]
    if shape == "spiky":
        pts, n = [(0, 0)], 7
        for k in range(1, n + 1):
            u = L * k / (n + 1)
            pts.append((u - L * 0.03, H * (0.95 - 0.35 * k / n)))
            pts.append((u + L * 0.03, H * (0.55 - 0.3 * k / n)))
        return pts + [(L, 0.12 * H), (L, 0)]
    if shape == "sail":
        return [(0, 0), (0.02 * L, 0.8 * H), (0.15 * L, H), (0.5 * L, 0.85 * H), (0.85 * L, 0.55 * H), (L, 0.2 * H), (L, 0)]
    if shape == "long":
        return [(0, 0), (0.04 * L, 0.7 * H), (0.2 * L, H), (0.8 * L, H), (0.97 * L, 0.6 * H), (L, 0)]
    if shape == "spine":   # one tall spike (kawahagi)
        return [(0, 0), (0.25 * L, H), (0.45 * L, H * 0.92), (L, 0)]
    # "tri"
    return [(0, 0), (0.12 * L, 0.75 * H), (0.32 * L, H), (0.55 * L, 0.7 * H), (L, 0.18 * H), (L, 0)]


def tail_outline(kind, L, H):
    if kind == "lunate":
        return [(0, 0.035), (0.3 * L, 0.35 * H), (L, H), (0.75 * L, 0.55 * H), (0.42 * L, 0), (0.75 * L, -0.55 * H),
                (L, -H), (0.3 * L, -0.35 * H), (0, -0.035)]
    if kind == "round":
        return [(0, 0.04)] + [(L * (0.35 + 0.65 * math.cos(a)), H * math.sin(a) * 1.0)
                              for a in [math.radians(x) for x in (70, 45, 20, 0, -20, -45, -70)]] + [(0, -0.04)]
    if kind == "truncate":
        return [(0, 0.04), (0.25 * L, 0.6 * H), (L, H), (0.94 * L, 0.3 * H), (0.92 * L, 0), (0.94 * L, -0.3 * H),
                (L, -H), (0.25 * L, -0.6 * H), (0, -0.04)]
    # "fork"
    return [(0, 0.04), (0.15 * L, 0.3 * H), (L, H), (0.7 * L, 0.35 * H), (0.55 * L, 0), (0.7 * L, -0.35 * H),
            (L, -H), (0.15 * L, -0.3 * H), (0, -0.04)]


def generic(S):
    mb = MB()
    tw = lambda pts: [(ymap(t), v) for t, v in pts]
    H = tw(S["h"])
    W = tw(S["w"]) if "w" in S else [(y, v * S.get("wr", 0.5)) for y, v in H]
    CZ = tw(S.get("cz", [(0, 0), (1, 0)]))
    prof = Profile(W, H, CZ, n=S.get("n", 2.3), belly=S.get("belly", 0.9))
    jt = S.get("joints", (0.28, 0.6, 0.8))
    J, SEG = [ymap(jt[0]), ymap(jt[1]), ymap(jt[2]), Y1], ["head", "body", "tail1", "tail2", "tail_fin"]
    sw = spine_weights(SEG, J, 0.06)
    C = {k: hexc(v) for k, v in S["col"].items()}
    R = random.Random(S.get("seed", 3))
    pats = []
    for P in S.get("pat", []):
        kind = P[0]
        if kind in ("spots", "blotch"):
            _, col, n, r, rel0, rel1, t0, t1 = P
            pats.append((kind, hexc(col), [(R.uniform(t0, t1), R.uniform(rel0, rel1), r * R.uniform(0.7, 1.2)) for _ in range(n)]))
        else:
            pats.append((kind, hexc(P[1])) + tuple(P[2:]))
    mouth_t = S.get("mouth_t", 0.12)

    def body_col(p):
        rel, w = prof.rel(p)
        t = (p.y - Y0) / (Y1 - Y0)
        c = mixc(C["belly"], C["flank"], ss(-0.65, -0.1, rel))
        c = mixc(c, C["back"], ss(S.get("back_lo", 0.2), S.get("back_hi", 0.75), rel))
        for P in pats:
            k = P[0]
            if k == "vbands":
                for (t0, t1) in P[2]:
                    edge = P[3] if len(P) > 3 else None
                    if t0 <= t < t1 and rel > (P[4] if len(P) > 4 else -2):
                        c = P[1]
                    elif edge and (t0 - 0.018 <= t < t0 or t1 <= t < t1 + 0.018):
                        c = hexc(edge)
            elif k == "hband":
                _, col, rc, hw, t0, t1 = P
                if abs(rel - rc) < hw and t0 <= t <= t1:
                    c = col
            elif k == "mask":
                _, col, t0, t1, r0, r1 = P
                if t0 <= t <= t1 and r0 <= rel <= r1:
                    c = col
            elif k == "headmix":
                _, col, t1, amt = P
                c = mixc(c, col, amt * ss(t1, t1 * 0.4, t))
            elif k == "tailmix":
                _, col, t0, amt = P
                c = mixc(c, col, amt * ss(t0, 1.0, t))
            elif k in ("spots", "blotch"):
                for ts, rs, r in P[2]:
                    if abs(t - ts) < r and abs(rel - rs) < r * (4.5 if k == "spots" else 3.2):
                        c = P[1] if k == "spots" else mixc(c, P[1], 0.85)
            elif k == "parr":
                _, col, n, rc, t0, t1 = P
                for i in range(n):
                    tc = t0 + (t1 - t0) * (i + 0.5) / n
                    if ((t - tc) / 0.025) ** 2 + ((rel - rc) / 0.28) ** 2 < 1:
                        c = mixc(c, col, 0.8)
        if t < mouth_t and rel < S.get("mouth_rel", -0.25) and abs(p.x) < 0.85 * w and S.get("mouth_dark", True):
            c = C.get("mouth", hexc('#4a2a26'))
        return c

    nseg = S.get("segs", 22)
    ys = ys_dense((Y0, Y0 + 0.02, 1), (Y0 + 0.02, ymap(0.25), 5), (ymap(0.25), Y1, nseg))
    rings = [prof.ring(y, S.get("ring", 10)) for y in ys] + [[Vector((0, Y1 + 0.012, prof.at(Y1)[2]))]]
    loft(mb, rings, body_col, lambda p: sw(p.y), noise=S.get("noise", 0.004))

    # ---- beak (gar): an upper and a lower half, long and thin, full of small teeth
    beak = S.get("beak")
    nose_y = Y0
    if beak:
        BL, BW = beak["len"], beak["w"]
        bz = prof.at(Y0 + 0.02)[2]
        nose_y = Y0 - BL
        up = Profile([(nose_y, 0.0), (nose_y + 0.02, BW * 0.4), (Y0 + 0.04, BW)], [(nose_y, 0.0), (nose_y + 0.02, 0.012), (Y0 + 0.04, 0.03)],
                     lambda y: bz + 0.004, n=2.2, belly=0.3)
        lo = Profile([(nose_y + 0.01, 0.0), (nose_y + 0.03, BW * 0.38), (Y0 + 0.04, BW * 0.9)], [(nose_y + 0.01, 0.0), (nose_y + 0.03, 0.01), (Y0 + 0.04, 0.022)],
                     lambda y: bz - 0.012, n=2.2, belly=1.0)
        bc = lambda p: mixc(C["flank"], C["back"], ss(bz - 0.01, bz + 0.02, p.z))
        loft(mb, [up.ring(y, 8) for y in ys_dense((nose_y, Y0 + 0.04, 9))], bc, lambda p: {"head": 1})
        loft(mb, [lo.ring(y, 8) for y in ys_dense((nose_y + 0.01, Y0 + 0.04, 9))], lambda p: C["belly"], lambda p: {"jaw": 1})
        for sgn in (1, -1):
            for k in range(9):
                y = nose_y + 0.04 + (BL - 0.06) * k / 8
                tooth(mb, (sgn * BW * 0.55 * (0.4 + 0.6 * k / 8), y, bz - 0.006), (sgn * 0.2, 0, -1), 0.02, 0.005, hexc('#f4efe2'), {"head": 1})
                tooth(mb, (sgn * BW * 0.5 * (0.4 + 0.6 * k / 8), y + 0.01, bz - 0.006), (sgn * 0.2, 0, 1), 0.016, 0.005, hexc('#f4efe2'), {"jaw": 1})
    # ---- rostrum (sturgeon): a pointed cone above a small mouth underneath
    ros = S.get("rostrum")
    if ros:
        rz = prof.at(Y0 + 0.03)[2] + 0.01
        nose_y = Y0 - ros
        rp = Profile([(nose_y, 0.0), (nose_y + 0.03, 0.035), (Y0 + 0.06, prof.at(Y0 + 0.06)[0] * 0.9)],
                     [(nose_y, 0.0), (nose_y + 0.03, 0.02), (Y0 + 0.06, prof.at(Y0 + 0.06)[1] * 0.7)], lambda y: rz, n=2.2, belly=0.6)
        loft(mb, [rp.ring(y, 8) for y in ys_dense((nose_y, Y0 + 0.06, 8))], lambda p: mixc(C["flank"], C["back"], ss(rz - 0.02, rz + 0.03, p.z)),
             lambda p: {"head": 1})

    # ---- jaw: a lower lip under the front of the head
    jl, jwid, jth = S.get("jaw", (0.14, 0.85, 0.024))
    jy0, jy1 = Y0 - 0.012, Y0 + jl
    if S.get("under_mouth"):   # mouth underneath (sturgeon): a small jaw set back
        jy0, jy1 = Y0 + 0.05, Y0 + 0.05 + jl
    jprof = Profile([(jy0, 0.0), (jy0 + 0.012, prof.at(jy0 + 0.03)[0] * jwid * 0.7), (jy1 - 0.02, prof.at(jy1)[0] * jwid), (jy1, prof.at(jy1)[0] * jwid * 0.9)],
                    [(jy0, 0.0), (jy0 + 0.012, jth * 0.7), (jy1, jth)],
                    lambda y: prof.bottom(clamp(y, Y0 + 0.02, Y1)) + jth * 0.6 + S.get("jaw_z", 0.0), n=2.3, belly=1.0)
    JC = hexc(S["col"].get("lip", S["col"]["belly"]))
    loft(mb, [jprof.ring(y, 8) for y in ys_dense((jy0, jy1, 6))] + [[Vector((0, jy1 + 0.01, jprof.at(jy1)[2]))]],
         lambda p: C.get("mouth", hexc('#4a2a26')) if jprof.rel(p)[0] > 0.45 else JC, lambda p: {"jaw": 1})
    if S.get("teeth"):
        for sgn in (1, -1):
            for k in range(S["teeth"]):
                y = jy0 + 0.02 + (jy1 - jy0 - 0.05) * k / max(1, S["teeth"] - 1)
                wj, hj, czj = jprof.at(y)
                tooth(mb, (sgn * 0.7 * wj, y, czj + hj * 0.7), (sgn * 0.1, -0.05, 1), 0.028, 0.009, hexc('#f5f2ea'), {"jaw": 1})
                tooth(mb, (sgn * 0.72 * prof.at(y)[0], y, prof.bottom(y) + 0.015), (sgn * 0.1, -0.05, -1), 0.024, 0.008, hexc('#f5f2ea'), {"head": 1})
    if S.get("lips"):   # thick lips (napoleon)
        for z_off, wt in ((0.0, {"jaw": 1}), (0.04, {"head": 1})):
            ico(mb, (0, Y0 - 0.005, prof.bottom(Y0 + 0.03) + 0.03 + z_off), S["lips"], C.get("lipc", JC), wt, scale=(1.6, 0.8, 0.7))

    # ---- eyes
    et, er, es = S.get("eye", (0.1, 0.35, 0.03))
    w_, h_, cz_ = prof.at(ymap(et))
    EC = hexc(S["col"].get("eye", '#e8d9a8'))
    for sgn in (1, -1):
        ico(mb, (sgn * 0.82 * w_, ymap(et), cz_ + er * h_), es, EC, {"head": 1}, scale=(0.6, 1, 1))
        ico(mb, (sgn * (0.82 * w_ + es * 0.3), ymap(et) - 0.003, cz_ + er * h_), es * 0.6, hexc('#111214'), {"head": 1}, scale=(0.6, 1, 1))

    # ---- fins
    FIN = hexc(S["col"].get("fin", S["col"]["flank"]))
    FTIP = hexc(S["col"].get("fintip", S["col"].get("fin", S["col"]["back"])))
    def fcol_edge(edge):
        if not edge:
            return None
        E = hexc(edge)
        return lambda u, v, far: mixc(FIN, E, ss(0.6, 0.95, math.hypot(u, v) / far))
    dorsal_y = None
    for i, D in enumerate(S.get("dorsal", [])):
        y0, y1 = ymap(D["t0"]), ymap(D["t1"])
        bone = (lambda p, u, v: {"dorsal": 1}) if i == 0 else (lambda p, u, v: sw(p.y))
        col = D.get("col")
        out = [(u, v + prof.top(min(Y1, y0 + u)) - prof.top(y0)) for u, v in fin_outline(D.get("shape", "tri"), y1 - y0, D["h"])]   # the base follows the back
        fin(mb, (0, y0, prof.top(y0) - 0.012), (0, 1, 0), (0, 0, 1), out,
            0.012, hexc(col) if col else FIN, hexc(D.get("tip", col)) if (col or D.get("tip")) else FTIP, bone,
            center=((y1 - y0) * 0.4, D["h"] * 0.15), col_fn=fcol_edge(D.get("edge")))
        if i == 0:
            dorsal_y = (y0, prof.top(y0))
    A = S.get("anal")
    if A:
        y0, y1 = ymap(A["t0"]), ymap(A["t1"])
        out = [(u, v + prof.bottom(y0) - prof.bottom(min(Y1, y0 + u))) for u, v in fin_outline(A.get("shape", "tri"), y1 - y0, A["h"])]
        fin(mb, (0, y0, prof.bottom(y0) + 0.012), (0, 1, 0), (0, 0, -1), out,
            0.012, hexc(A["col"]) if A.get("col") else FIN, FTIP, lambda p, u, v: {"anal": 1}, center=((y1 - y0) * 0.4, A["h"] * 0.15),
            col_fn=fcol_edge(A.get("edge")))
        anal_y = (y0, prof.bottom(y0))
    else:
        anal_y = (ymap(0.7), prof.bottom(ymap(0.7)))
    T = S.get("tail", {"kind": "fork", "len": 0.22, "h": 0.17})
    TL = T["len"]
    tcol = T.get("col")
    fin(mb, (0, Y1 - 0.01, prof.at(Y1)[2]), (0, 1, 0), (0, 0, 1), tail_outline(T["kind"], TL, T["h"]), 0.014,
        hexc(tcol) if tcol else FIN, hexc(T.get("tip", tcol)) if (tcol or T.get("tip")) else FTIP, lambda p, u, v: {"tail_fin": 1},
        center=(0.03, 0.0), col_fn=fcol_edge(T.get("edge")))
    pt, ps = S.get("pec", (0.3, 0.11))
    py = ymap(pt)
    pw, ph, pcz = prof.at(py)
    pshape = S.get("pec_shape", "tri")
    pout = ([(0, -0.03), (ps * 0.7, -0.05), (ps, -0.01), (ps * 0.75, 0.04), (0, 0.035)] if pshape == "tri" else
            [(0, -0.03), (ps * 0.5, -0.06), (ps, -0.02), (ps * 1.05, 0.02), (ps * 0.6, 0.06), (0, 0.04)] if pshape == "round" else
            [(0, -0.02), (ps * 0.6, -0.025), (ps, -0.012), (ps * 0.6, 0.015), (0, 0.025)])   # "long"
    porig = (pw * 0.9, py, pcz - ph * 0.25)
    fin_pair(mb, porig, (1, 0.55, -0.25), (0, 1, 0), pout, 0.012, hexc(S["col"].get("pecc", S["col"].get("fin", S["col"]["flank"]))), FTIP,
             ("pec.L", "pec.R"), center=(ps * 0.25, 0.0), col_fn=fcol_edge(S.get("pec_edge")))
    vt, vs = S.get("pelvic", (0.42, 0.06))
    vy = ymap(vt)
    for sgn in (1, -1):
        fin(mb, (sgn * 0.04, vy, prof.bottom(vy) + 0.015), (sgn * 0.4, 0.6, -0.7), (0, 1, 0),
            [(0, -0.015), (vs, 0.0), (vs * 1.1, 0.03), (0, 0.02)], 0.01, FIN, FTIP, lambda p, u, v: sw(p.y), col_fn=fcol_edge(S.get("pelvic_edge")))

    # ---- extras
    X = S.get("extra", {})
    if "finlets" in X:   # small yellow flags along the back and belly before the tail (tuna)
        FC = hexc(X["finlets"])
        for k in range(6):
            y = ymap(0.74 + 0.04 * k)
            for top in (1, -1):
                z = prof.top(y) - 0.006 if top > 0 else prof.bottom(y) + 0.006
                fin(mb, (0, y, z), (0, 1, 0), (0, 0, top), [(0, 0), (0.012, 0.03), (0.03, 0.0)], 0.008, FC, FC, lambda p, u, v: sw(p.y))
    if "adipose" in X:   # the little fatty fin of trout and ayu
        y = ymap(X["adipose"])
        fin(mb, (0, y, prof.top(y) - 0.008), (0, 1, 0), (0, 0, 1), [(0, 0), (0.01, 0.03), (0.04, 0.032), (0.05, 0)], 0.01, FIN, FTIP,
            lambda p, u, v: sw(p.y))
    if "scutes" in X:   # bony plates (sturgeon): a row on the back and on each side
        SC = hexc(X["scutes"])
        for k in range(11):
            y = ymap(0.12 + 0.07 * k)
            w_, h_, cz_ = prof.at(y)
            ico(mb, (0, y, cz_ + h_ * 0.97), 0.022, SC, sw(y), sub=0, scale=(0.6, 1.4, 1.0))
            for sgn in (1, -1):
                ico(mb, (sgn * w_ * 0.92, y + 0.02, cz_ + h_ * 0.15), 0.016, SC, sw(y + 0.02), sub=0, scale=(0.6, 1.4, 1.0))
    if "zeigo" in X:   # the hard scale line on the rear half (aji)
        ZC = hexc(X["zeigo"])
        for k in range(12):
            y = ymap(0.5 + 0.04 * k)
            w_, h_, cz_ = prof.at(y)
            for sgn in (1, -1):
                ico(mb, (sgn * w_ * 0.98, y, cz_ + h_ * 0.05), 0.011, ZC, sw(y), sub=0, scale=(0.5, 1.6, 0.8))
    whisk = {}
    if "barbels" in X:   # (count per side, length); the first pair gets bones (sturgeon borrows the catfish moves)
        n_, ln = X["barbels"]
        BC = hexc(S["col"].get("barbel", S["col"]["belly"]))
        bz = prof.bottom(Y0 + 0.04) + 0.01 if not ros else prof.at(Y0)[2] - 0.02
        by = (Y0 - (ros or 0) * 0.45) if ros else Y0 + 0.02
        for sgn, side in ((1, "L"), (-1, "R")):
            for k in range(n_):
                p0 = Vector((sgn * (0.02 + 0.025 * k), by + 0.01 * k, bz))
                pts = bezier(p0, p0 + Vector((sgn * 0.01, -0.01, -ln * 0.4)), p0 + Vector((sgn * 0.02, 0.0, -ln * 0.8)),
                             p0 + Vector((sgn * 0.03, 0.02, -ln)), 6)
                if k == 0 and X.get("barbel_bones"):
                    b1, b2 = "barbel1." + side, "barbel2." + side
                    tube(mb, pts, [mix(0.009, 0.004, q / 6) for q in range(7)], 4, lambda p: BC,
                         lambda t, b1=b1, b2=b2: blend_w({b1: 1}, {b2: 1}, ss(0.35, 0.6, t)))
                    whisk[side] = pts
                else:
                    tube(mb, pts, [mix(0.008, 0.004, q / 6) for q in range(7)], 4, lambda p: BC, lambda t: {"head": 1})

    nose_tip = nose_y - 0.02
    bones = [
        ("root", (0, 0, 0), (0, 0.2, 0), None, (0, 0, 1), False, False),
        ("body", (0, J[0], 0.0), (0, J[1], 0.0), "root", (0, 0, 1), False, True),
        ("head", (0, J[0], 0.0), (0, Y0 + 0.04, prof.at(Y0 + 0.04)[2]), "body", (0, 0, 1), False, True),
        ("jaw", (0, jy1, jprof.at(jy1)[2]), (0, jy0, jprof.at(jy0 + 0.01)[2]), "head", (0, 0, 1), False, True),
        ("tail1", (0, J[1], 0.0), (0, J[2], 0.0), "body", (0, 0, 1), False, True),
        ("tail2", (0, J[2], 0.0), (0, Y1, 0.0), "tail1", (0, 0, 1), True, True),
        ("tail_fin", (0, Y1, 0.0), (0, Y1 + TL, 0.0), "tail2", (0, 0, 1), True, True),
        ("pec.L", porig, (porig[0] + 0.12, porig[1] + 0.06, porig[2] - 0.03), "body", (0, 0, 1), False, True),
        ("pec.R", (-porig[0], porig[1], porig[2]), (-porig[0] - 0.12, porig[1] + 0.06, porig[2] - 0.03), "body", (0, 0, 1), False, True),
        ("dorsal", (0, (dorsal_y or (ymap(0.35), 0))[0], (dorsal_y or (0, prof.top(ymap(0.35))))[1]),
         (0, (dorsal_y or (ymap(0.35), 0))[0] + 0.02, (dorsal_y or (0, prof.top(ymap(0.35))))[1] + 0.07), "body", (0, 1, 0), False, True),
        ("anal", (0, anal_y[0], anal_y[1]), (0, anal_y[0] + 0.02, anal_y[1] - 0.07), "tail1", (0, 1, 0), False, True),
        ("mouth_tip", (0, nose_tip, prof.bottom(Y0 + 0.03) + 0.02), (0, nose_tip - 0.05, prof.bottom(Y0 + 0.03) + 0.02), "head", (0, 0, 1), False, False),
        ("tail_tip", (0, Y1 + TL, 0.0), (0, Y1 + TL + 0.05, 0.0), "tail_fin", (0, 0, 1), False, False),
    ]
    if beak:
        bz = prof.at(Y0 + 0.02)[2]
        bones.append(("bill_tip", (0, nose_y, bz), (0, nose_y - 0.05, bz), "head", (0, 0, 1), False, False))
    if whisk:
        L_, R_ = whisk["L"], whisk["R"]
        bones += [("barbel1.L", tuple(L_[0]), tuple(L_[3]), "head", (0, 0, 1), False, True),
                  ("barbel2.L", tuple(L_[3]), tuple(L_[6]), "barbel1.L", (0, 0, 1), True, True),
                  ("barbel1.R", tuple(R_[0]), tuple(R_[3]), "head", (0, 0, 1), False, True),
                  ("barbel2.R", tuple(R_[3]), tuple(R_[6]), "barbel1.R", (0, 0, 1), True, True),
                  ("whisk_tip", tuple(L_[6]), tuple(L_[6] + Vector((0, -0.05, 0))), "barbel2.L", (0, 0, 1), False, False)]
    return mb, bones


# ================================================================== the 20 new fish
# h: half height along the body (t: 0 = nose, 1 = tail base); wr: width / height
FUSI = [(0, 0.0), (0.02, 0.05), (0.1, 0.11), (0.3, 0.155), (0.5, 0.15), (0.75, 0.095), (0.92, 0.05), (1, 0.04)]


def hs(k, base=FUSI):
    return [(t, v * k) for t, v in base]


SPECS = {
    # ---------------- sea
    "clown": dict(h=[(0, 0), (0.02, 0.07), (0.12, 0.17), (0.35, 0.22), (0.6, 0.19), (0.85, 0.11), (1, 0.08)], wr=0.55, n=2.6,
                  col=dict(back='#e8661f', flank='#f2852c', belly='#f6a14a', fin='#f07a24', fintip='#151515', eye='#e7a24d'),
                  pat=[("vbands", '#fbfbf6', [(0.14, 0.22), (0.47, 0.57), (0.88, 0.95)], '#151515')],
                  dorsal=[dict(t0=0.3, t1=0.55, h=0.12, shape="spiky", edge='#151515'), dict(t0=0.55, t1=0.85, h=0.14, shape="round", edge='#151515')],
                  anal=dict(t0=0.6, t1=0.85, h=0.12, shape="round", edge='#151515'), tail=dict(kind="round", len=0.2, h=0.16, edge='#151515'),
                  pec=(0.3, 0.13), pec_shape="round", pec_edge='#151515', pelvic_edge='#151515', eye=(0.1, 0.35, 0.034), jaw=(0.1, 0.7, 0.02), mouth_t=0.06),
    "aji": dict(h=hs(0.95), wr=0.5, col=dict(back='#566f73', flank='#b9c7c4', belly='#eef1ea', fin='#c7c49a', fintip='#a8a46e', eye='#e9e1b2'),
                pat=[("hband", '#d8c76a', 0.05, 0.08, 0.2, 0.95), ("spots", '#2b3133', 1, 0.03, 0.45, 0.6, 0.18, 0.19)],
                dorsal=[dict(t0=0.3, t1=0.45, h=0.09, shape="tri"), dict(t0=0.48, t1=0.88, h=0.05, shape="long")],
                anal=dict(t0=0.58, t1=0.88, h=0.04, shape="long"), tail=dict(kind="fork", len=0.24, h=0.19), pec=(0.3, 0.14), pec_shape="long",
                extra={"zeigo": '#c9ccc4'}, eye=(0.1, 0.32, 0.036)),
    "kawahagi": dict(h=[(0, 0), (0.03, 0.06), (0.15, 0.17), (0.4, 0.26), (0.62, 0.2), (0.85, 0.09), (1, 0.06)], wr=0.38, n=2.0,
                     col=dict(back='#8b7b5c', flank='#b7a681', belly='#d9cdb0', fin='#c9b98c', eye='#d6c79a'),
                     pat=[("blotch", '#6a5b40', 14, 0.05, -0.2, 0.9, 0.2, 0.85)],
                     dorsal=[dict(t0=0.2, t1=0.24, h=0.14, shape="spine", col='#5a4c34'), dict(t0=0.5, t1=0.85, h=0.07, shape="long")],
                     anal=dict(t0=0.52, t1=0.85, h=0.07, shape="long"), tail=dict(kind="truncate", len=0.15, h=0.12, edge='#5a4c34'),
                     pec=(0.3, 0.06), pec_shape="round", jaw=(0.05, 0.5, 0.018), mouth_t=0.04, eye=(0.2, 0.45, 0.03)),
    "madai": dict(h=[(0, 0), (0.03, 0.07), (0.15, 0.2), (0.38, 0.27), (0.6, 0.22), (0.85, 0.1), (1, 0.06)], wr=0.4,
                  col=dict(back='#d9586a', flank='#ec8a8f', belly='#f6dcd6', fin='#e7797f', fintip='#c94d5c', eye='#e4c27a'),
                  pat=[("spots", '#5fb3d8', 26, 0.012, 0.1, 0.9, 0.15, 0.85)],
                  dorsal=[dict(t0=0.25, t1=0.85, h=0.12, shape="spiky")], anal=dict(t0=0.6, t1=0.85, h=0.08, shape="tri"),
                  tail=dict(kind="fork", len=0.24, h=0.2, edge='#202a3a'), pec=(0.32, 0.15), pec_shape="long", eye=(0.12, 0.4, 0.034)),
    "ishidai": dict(h=[(0, 0), (0.03, 0.08), (0.15, 0.2), (0.38, 0.26), (0.6, 0.22), (0.85, 0.1), (1, 0.06)], wr=0.4,
                    col=dict(back='#b6bcb6', flank='#dad9cf', belly='#efeee6', fin='#3a3e40', eye='#d8d4b8', lip='#2a2d2f'),
                    pat=[("vbands", '#26292b', [(0.06, 0.13), (0.24, 0.3), (0.4, 0.47), (0.56, 0.62), (0.7, 0.76), (0.84, 0.9)])],
                    dorsal=[dict(t0=0.25, t1=0.85, h=0.12, shape="spiky")], anal=dict(t0=0.6, t1=0.85, h=0.09, shape="tri"),
                    tail=dict(kind="truncate", len=0.2, h=0.17), pec=(0.32, 0.12), jaw=(0.1, 0.7, 0.03), teeth=4, eye=(0.14, 0.42, 0.03)),
    "buri": dict(h=hs(1.0), wr=0.55, col=dict(back='#3d6f86', flank='#c9d3d3', belly='#f1f2ec', fin='#c9b65a', fintip='#ab9840', eye='#e3dcb0'),
                 pat=[("hband", '#e6c84a', 0.1, 0.09, 0.1, 1.0)], back_lo=0.25, back_hi=0.5,
                 dorsal=[dict(t0=0.3, t1=0.4, h=0.05, shape="tri"), dict(t0=0.42, t1=0.85, h=0.07, shape="long")],
                 anal=dict(t0=0.6, t1=0.85, h=0.06, shape="long"), tail=dict(kind="fork", len=0.27, h=0.21), pec=(0.3, 0.11), pec_shape="long",
                 eye=(0.09, 0.3, 0.032)),
    "hata": dict(h=[(0, 0), (0.03, 0.08), (0.15, 0.17), (0.4, 0.2), (0.65, 0.17), (0.88, 0.1), (1, 0.08)], wr=0.6,
                 col=dict(back='#6b4a35', flank='#9a6d4c', belly='#d2b394', fin='#7a553c', eye='#d8b46a', mouth='#5a2a24'),
                 pat=[("vbands", '#4a3020', [(0.18, 0.24), (0.38, 0.44), (0.58, 0.64), (0.78, 0.84)], None, -0.3),
                      ("spots", '#f1e1c6', 30, 0.01, -0.3, 0.8, 0.1, 0.95)],
                 dorsal=[dict(t0=0.25, t1=0.88, h=0.1, shape="spiky")], anal=dict(t0=0.65, t1=0.88, h=0.08, shape="round"),
                 tail=dict(kind="round", len=0.22, h=0.17), pec=(0.3, 0.14), pec_shape="round", jaw=(0.2, 0.95, 0.035), teeth=3,
                 eye=(0.12, 0.5, 0.03), mouth_t=0.14),
    "tuna": dict(h=[(0, 0), (0.02, 0.06), (0.12, 0.15), (0.35, 0.21), (0.55, 0.19), (0.8, 0.08), (0.95, 0.035), (1, 0.03)], wr=0.72, n=2.0,
                 col=dict(back='#1f2c4a', flank='#8fa0b4', belly='#e9edee', fin='#2b3550', fintip='#202840', eye='#c9c4b0'),
                 back_lo=0.05, back_hi=0.45, pat=[("hband", '#5b87b8', 0.32, 0.06, 0.15, 0.8)],
                 dorsal=[dict(t0=0.3, t1=0.42, h=0.08, shape="tri"), dict(t0=0.5, t1=0.6, h=0.12, shape="tri", col='#c9b346')],
                 anal=dict(t0=0.52, t1=0.62, h=0.11, shape="tri", col='#c9b346'), tail=dict(kind="lunate", len=0.24, h=0.3),
                 pec=(0.27, 0.2), pec_shape="long", extra={"finlets": '#e5c63c'}, eye=(0.08, 0.3, 0.03)),
    "shiira": dict(h=[(0, 0), (0.01, 0.16), (0.08, 0.22), (0.3, 0.2), (0.6, 0.15), (0.85, 0.08), (1, 0.05)],
                   cz=[(0, -0.04), (0.08, 0.0), (1, 0.0)], wr=0.38,
                   col=dict(back='#2f8f6e', flank='#d9c44a', belly='#f2e6a6', fin='#3b7fb5', fintip='#2d5f9a', eye='#d9c36a'),
                   pat=[("spots", '#3a8a7a', 24, 0.014, -0.3, 0.6, 0.12, 0.9)], back_lo=0.25, back_hi=0.6,
                   dorsal=[dict(t0=0.04, t1=0.95, h=0.11, shape="sail", col='#2f6fa8')], anal=dict(t0=0.5, t1=0.95, h=0.08, shape="long", col='#2f6fa8'),
                   tail=dict(kind="fork", len=0.27, h=0.24, col='#d3c04a'), pec=(0.3, 0.12), eye=(0.12, 0.05, 0.03), mouth_t=0.06),
    "napoleon": dict(h=[(0, 0), (0.02, 0.09), (0.1, 0.24), (0.22, 0.29), (0.45, 0.26), (0.7, 0.18), (0.9, 0.1), (1, 0.08)],
                     cz=[(0, -0.06), (0.15, 0.02), (1, 0.0)], wr=0.45,
                     col=dict(back='#2f7d7a', flank='#4ea19a', belly='#8fcfc1', fin='#2f6f78', fintip='#3d5f8a', eye='#e0c04a', lip='#2f6a6a', lipc='#3c8d86'),
                     pat=[("hband", '#1f5a62', 0.3, 0.03, 0.1, 0.25), ("hband", '#1f5a62', 0.05, 0.03, 0.1, 0.25), ("spots", '#2a6668', 40, 0.012, -0.5, 0.9, 0.3, 0.95)],
                     dorsal=[dict(t0=0.3, t1=0.9, h=0.1, shape="long")], anal=dict(t0=0.6, t1=0.9, h=0.1, shape="long"),
                     tail=dict(kind="round", len=0.2, h=0.2), pec=(0.33, 0.13), pec_shape="round", jaw=(0.12, 0.8, 0.03),
                     lips=0.04, eye=(0.17, 0.25, 0.026), mouth_t=0.05),
    # ---------------- river
    "ayu": dict(h=hs(0.75), wr=0.55, col=dict(back='#5d6a4a', flank='#b7b78e', belly='#ecebd8', fin='#c9bf7a', eye='#e0d9a8'),
                pat=[("spots", '#e9c63a', 1, 0.035, 0.0, 0.1, 0.27, 0.28)], back_lo=0.1, back_hi=0.6,
                dorsal=[dict(t0=0.4, t1=0.55, h=0.1, shape="tri")], anal=dict(t0=0.66, t1=0.82, h=0.05),
                tail=dict(kind="fork", len=0.22, h=0.15), pec=(0.3, 0.09), extra={"adipose": 0.8}, eye=(0.1, 0.35, 0.028), jaw=(0.1, 0.8, 0.018)),
    "yamame": dict(h=hs(0.85), wr=0.55, col=dict(back='#5a5a46', flank='#c0b6a0', belly='#f0e6dc', fin='#b9ad90', eye='#e0d6a8'),
                   pat=[("parr", '#4f5a6a', 8, 0.0, 0.18, 0.88), ("spots", '#2e2a24', 24, 0.008, 0.3, 0.9, 0.15, 0.9), ("hband", '#d99a9a', -0.15, 0.08, 0.2, 0.9)],
                   dorsal=[dict(t0=0.38, t1=0.52, h=0.1, shape="tri")], anal=dict(t0=0.66, t1=0.8, h=0.06),
                   tail=dict(kind="truncate", len=0.2, h=0.15), pec=(0.3, 0.09), extra={"adipose": 0.8}, eye=(0.1, 0.35, 0.028)),
    "oikawa": dict(h=hs(0.9), wr=0.45, col=dict(back='#4f7a8a', flank='#9cc0c0', belly='#e45a4a', fin='#d99a5a', fintip='#e45a4a', eye='#e4c86a'),
                   pat=[("vbands", '#3f8fae', [(0.2, 0.26), (0.32, 0.38), (0.44, 0.5), (0.56, 0.62), (0.68, 0.74), (0.8, 0.86)], None, -0.35),
                        ("headmix", '#c84a3a', 0.2, 0.5)], back_lo=0.3, back_hi=0.8,
                   dorsal=[dict(t0=0.4, t1=0.55, h=0.11, shape="tri")], anal=dict(t0=0.55, t1=0.85, h=0.14, shape="sail", col='#e07a4a'),
                   tail=dict(kind="fork", len=0.22, h=0.16), pec=(0.3, 0.1), eye=(0.1, 0.35, 0.03)),
    "trout": dict(h=hs(1.0), wr=0.55, col=dict(back='#5a6a4a', flank='#c2c0a4', belly='#efe9dc', fin='#a8a080', eye='#ddd2a4'),
                  pat=[("hband", '#d97a8a', 0.02, 0.14, 0.1, 0.95), ("spots", '#2a2a22', 60, 0.008, -0.2, 1.0, 0.1, 1.0)],
                  dorsal=[dict(t0=0.38, t1=0.52, h=0.1, shape="tri")], anal=dict(t0=0.66, t1=0.8, h=0.07),
                  tail=dict(kind="truncate", len=0.22, h=0.18), pec=(0.3, 0.1), extra={"adipose": 0.8}, eye=(0.1, 0.35, 0.03),
                  jaw=(0.16, 0.85, 0.024)),
    "bass": dict(h=[(0, 0), (0.03, 0.08), (0.15, 0.16), (0.38, 0.2), (0.62, 0.17), (0.88, 0.09), (1, 0.07)], wr=0.55,
                 col=dict(back='#3f5a2e', flank='#8a9a5c', belly='#e6e2c6', fin='#6a7a48', eye='#d6b04a'),
                 pat=[("blotch", '#2c3a20', 12, 0.035, -0.15, 0.2, 0.15, 0.95)],
                 dorsal=[dict(t0=0.28, t1=0.52, h=0.1, shape="spiky"), dict(t0=0.53, t1=0.82, h=0.1, shape="round")],
                 anal=dict(t0=0.64, t1=0.84, h=0.08, shape="round"), tail=dict(kind="truncate", len=0.22, h=0.17),
                 pec=(0.3, 0.12), pec_shape="round", jaw=(0.24, 1.0, 0.036), mouth_t=0.18, eye=(0.11, 0.4, 0.03)),
    "koi": dict(h=[(0, 0), (0.03, 0.07), (0.15, 0.15), (0.38, 0.2), (0.62, 0.17), (0.88, 0.08), (1, 0.06)], wr=0.6,
                col=dict(back='#f4f1ea', flank='#f6f3ec', belly='#f8f6f0', fin='#f4efe6', fintip='#f0b8a0', eye='#e0c070', mouth='#c8806a', barbel='#e8d8c8'),
                pat=[("blotch", '#d8402e', 7, 0.07, 0.0, 1.0, 0.08, 0.85)], seed=11,
                dorsal=[dict(t0=0.35, t1=0.78, h=0.08, shape="long")], anal=dict(t0=0.7, t1=0.82, h=0.07),
                tail=dict(kind="fork", len=0.24, h=0.18), pec=(0.3, 0.12), pec_shape="round", extra={"barbels": (2, 0.05)},
                eye=(0.12, 0.3, 0.026), mouth_dark=False),
    "snakehead": dict(h=[(0, 0), (0.03, 0.07), (0.12, 0.12), (0.3, 0.13), (0.7, 0.12), (0.92, 0.08), (1, 0.07)], wr=0.75, n=2.0,
                      col=dict(back='#3a3a2a', flank='#7a7454', belly='#d8d2b0', fin='#5a5640', eye='#d8a84a'),
                      pat=[("blotch", '#24241a', 16, 0.04, -0.4, 0.5, 0.15, 0.95)], segs=26,
                      dorsal=[dict(t0=0.3, t1=0.97, h=0.08, shape="long")], anal=dict(t0=0.5, t1=0.97, h=0.07, shape="long"),
                      tail=dict(kind="round", len=0.2, h=0.15), pec=(0.28, 0.1), pec_shape="round", jaw=(0.18, 0.95, 0.03), teeth=4,
                      eye=(0.08, 0.5, 0.026), mouth_t=0.14),
    "arapaima": dict(h=[(0, 0), (0.03, 0.06), (0.12, 0.12), (0.35, 0.16), (0.7, 0.15), (0.9, 0.1), (1, 0.08)], wr=0.7,
                     col=dict(back='#3a4a3a', flank='#7a8466', belly='#c8c4a4', fin='#4a3a30', fintip='#b8343a', eye='#c8b06a'),
                     pat=[("tailmix", '#c43a3a', 0.45, 0.9), ("spots", '#d14a40', 30, 0.012, -0.6, 0.8, 0.5, 1.0)], segs=26,
                     dorsal=[dict(t0=0.7, t1=0.97, h=0.1, shape="round", tip='#b8343a')], anal=dict(t0=0.72, t1=0.97, h=0.1, shape="round"),
                     tail=dict(kind="round", len=0.22, h=0.17, col='#4a3a30', tip='#c43a3a'), pec=(0.28, 0.1), jaw=(0.16, 0.9, 0.026),
                     eye=(0.08, 0.45, 0.024), cz=[(0, -0.02), (0.15, 0.0), (1, 0)]),
    "sturgeon": dict(h=[(0, 0), (0.02, 0.05), (0.12, 0.09), (0.35, 0.13), (0.65, 0.12), (0.88, 0.07), (1, 0.05)], wr=1.0, n=1.9,
                     col=dict(back='#5a6066', flank='#8a9096', belly='#e2e0d6', fin='#5a6066', eye='#c8c0a0', barbel='#d8d0c0'),
                     rostrum=0.16, under_mouth=True, jaw=(0.06, 0.6, 0.016), mouth_dark=False, segs=26,
                     dorsal=[dict(t0=0.78, t1=0.9, h=0.08, shape="tri")], anal=dict(t0=0.8, t1=0.9, h=0.06),
                     tail=dict(kind="fork", len=0.26, h=0.16), pec=(0.22, 0.13), pec_shape="long",
                     extra={"scutes": '#ece6d4', "barbels": (2, 0.07), "barbel_bones": True}, eye=(0.1, 0.4, 0.02)),
    # ---------------- v6：テッポウウオ（口から水を飛ばして虫を撃ち落とす）。背は平ら、目が大きい、黒い帯は背の側だけ
    "archer": dict(h=[(0, 0), (0.03, 0.07), (0.15, 0.17), (0.4, 0.23), (0.62, 0.2), (0.85, 0.1), (1, 0.07)], wr=0.42, n=2.2,
                   col=dict(back='#8f8f5a', flank='#d9dacd', belly='#f4f3ea', fin='#c9b75e', fintip='#1d1d1b', eye='#d9c27a'),
                   pat=[("vbands", '#1f201c', [(0.13, 0.19), (0.31, 0.38), (0.5, 0.57), (0.68, 0.74), (0.84, 0.89)], None, 0.05)],
                   back_lo=0.35, back_hi=0.75,
                   dorsal=[dict(t0=0.6, t1=0.85, h=0.11, shape="spiky", edge='#1d1d1b')], anal=dict(t0=0.55, t1=0.88, h=0.12, shape="round", edge='#1d1d1b'),
                   tail=dict(kind="truncate", len=0.2, h=0.16), pec=(0.3, 0.11), pec_shape="round",
                   jaw=(0.08, 0.6, 0.02), mouth_t=0.05, eye=(0.1, 0.4, 0.046), cz=[(0, 0.06), (0.15, 0.02), (1, 0)], segs=34),
    "gar": dict(h=[(0, 0), (0.03, 0.06), (0.12, 0.09), (0.4, 0.11), (0.75, 0.11), (0.92, 0.08), (1, 0.07)], wr=0.85, n=2.1,
                col=dict(back='#4a5a3a', flank='#8a9466', belly='#e0dcc0', fin='#6a6a44', eye='#d8b84a'),
                pat=[("spots", '#2a3020', 50, 0.012, -0.6, 0.9, 0.3, 1.0)], segs=26,
                beak=dict(len=0.36, w=0.05), jaw=(0.04, 0.6, 0.016), mouth_dark=False,
                dorsal=[dict(t0=0.8, t1=0.94, h=0.08, shape="round")], anal=dict(t0=0.78, t1=0.94, h=0.08, shape="round"),
                tail=dict(kind="round", len=0.2, h=0.13), pec=(0.15, 0.09), pec_shape="round", eye=(0.06, 0.4, 0.024)),
}
for _k, _s in SPECS.items():
    DESIGNS[_k] = (lambda s: lambda: generic(s))(_s)
