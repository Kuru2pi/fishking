"""Fighting-game animation clips for every fish, then GLB export.

usage: blender -b <rigged.blend> --python fightanim.py -- <fish> <out.blend> <out.glb>
  fish: puffer | shark | marlin | eel | angler   (puffer = the Meshy pufferfish rig, its old clips are kept)

Values: rotations in degrees, root/body locations in multiples of the fish size S.
Axis conventions are written at the top of fishgen.py.  Role helpers:
  head(axis, ...)  front chain (axis 0: + nose up, 2: + toward the fish's left).  Puffer: maps onto body.
  tail(axis, ...)  back chain + tail fin   (axis 0: + tail up, 2: yaw).          wave() = travelling sine.
  jaw(...)         + = open.   pecs(sweep + back / flap + up / feather).   dorsal(sway, fold + back).
"""
import bpy, math, sys, os
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
FISH, OUT, GLB = argv[0], argv[1], argv[2]
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
PROP = {"rot": "rotation_euler", "loc": "location", "scale": "scale"}

ROLES = {
    "puffer": dict(body="body", front=[], back=["tail_base"], tail="tail_fin", jaw="jaw",
                   pecs=("fin_pectoral.L", "fin_pectoral.R"), dorsal="fin_dorsal", lure=[]),
    "shark": dict(body="body", front=["head"], back=["tail1", "tail2"], tail="tail_fin", jaw="jaw",
                  pecs=("pec.L", "pec.R"), dorsal="dorsal", lure=[]),
    "marlin": dict(body="body", front=["head"], back=["tail1", "tail2"], tail="tail_fin", jaw="jaw",
                   pecs=("pec.L", "pec.R"), dorsal="dorsal", lure=[]),
    "eel": dict(body="body", front=["neck1", "neck2", "head"], back=["tail%d" % i for i in range(1, 6)], tail=None,
                jaw="jaw", pecs=("pec.L", "pec.R"), dorsal=None, lure=[]),
    "angler": dict(body="body", front=["head"], back=["tail1", "tail2"], tail="tail_fin", jaw="jaw",
                   pecs=("pec.L", "pec.R"), dorsal="dorsal", lure=["lure1", "lure2", "lure3"]),
}
for _f in ("piranha", "flyfish", "lionfish", "catfish"):
    ROLES[_f] = dict(body="body", front=["head"], back=["tail1", "tail2"], tail="tail_fin", jaw="jaw",
                     pecs=("pec.L", "pec.R"), dorsal="dorsal", lure=[])
ROLES["mola"] = dict(body="body", front=["head"], back=["tail1"], tail="clavus", jaw="jaw", pecs=("pec.L", "pec.R"),
                     dorsal="dorsal", anal="anal", lure=[])
# 第3弾（fishkit.py で作った 20 種）：動きは「土台の魚」から全部借り、足りない技を「借りる魚」から 1 つ足す
KITS = {
    "clown": ("lionfish", None, []), "aji": ("piranha", None, []), "kawahagi": ("piranha", "lionfish", ["Counter", "CounterHit"]),
    "madai": ("shark", None, []), "ishidai": ("shark", "piranha", ["Leap"]), "buri": ("marlin", None, []),
    "hata": ("shark", "mola", ["Press"]), "tuna": ("marlin", "shark", ["Tackle"]), "shiira": ("marlin", "piranha", ["Leap"]),
    "napoleon": ("mola", "shark", ["Tackle"]),
    "ayu": ("flyfish", None, []), "yamame": ("piranha", None, []), "oikawa": ("lionfish", None, []), "trout": ("marlin", None, []),
    "bass": ("shark", None, []), "koi": ("mola", "marlin", ["Rising"]), "snakehead": ("piranha", "shark", ["Grab", "Thrash"]),
    "arapaima": ("shark", None, []), "sturgeon": ("catfish", None, []), "gar": ("marlin", "piranha", ["Rush"]),
    "archer": ("flyfish", None, []),
}
for _f in KITS:
    ROLES[_f] = dict(body="body", front=["head"], back=["tail1", "tail2"], tail="tail_fin", jaw="jaw",
                     pecs=("pec.L", "pec.R"), dorsal="dorsal", anal="anal", lure=[])
SIZE = {"puffer": 1.0, "shark": 1.7, "marlin": 1.4, "eel": 1.6, "angler": 1.1, "piranha": 0.9, "flyfish": 1.3,
        "mola": 0.9, "lionfish": 1.0, "catfish": 1.5}
# constant pose offsets added to every clip made with stance=True (fighting stance)
STANCE = {
    "puffer": {},
    "shark": {("head", "rot", 0): -4, ("tail1", "rot", 0): 2, ("tail2", "rot", 0): 2, ("tail_fin", "rot", 0): 2,
              ("pec.L", "rot", 0): -8, ("pec.R", "rot", 0): -8},
    "marlin": {("head", "rot", 0): -3, ("tail1", "rot", 0): 2, ("tail2", "rot", 0): 2},
    # cobra stance: front third raised, the rest coiled on the ground away from the camera
    "eel": {("neck1", "rot", 0): 62, ("neck2", "rot", 0): -14, ("head", "rot", 0): -44,
            ("tail1", "rot", 2): 50, ("tail2", "rot", 2): 58, ("tail3", "rot", 2): 60, ("tail4", "rot", 2): 58,
            ("tail5", "rot", 2): 52, ("tail2", "rot", 0): 4, ("tail4", "rot", 0): 6},
    "angler": {("lure1", "rot", 0): -6},
    "piranha": {("head", "rot", 0): -3, ("tail1", "rot", 0): 2},
    # wings half raised and swept back so they read from the side camera
    "flyfish": {("pec.L", "rot", 0): 30, ("pec.R", "rot", 0): 30, ("pec.L", "rot", 2): 18, ("pec.R", "rot", 2): -18},
    "mola": {},
    "lionfish": {("dorsal", "rot", 0): -4, ("pec.L", "rot", 0): -6, ("pec.R", "rot", 0): -6},
    "catfish": {},
}
for _f in KITS:
    SIZE[_f] = 1.5 if _f in ("gar", "sturgeon", "snakehead") else 1.3
    STANCE[_f] = {}


class Rig:
    def __init__(self, fish):
        self.fish = fish
        self.R = ROLES[fish]
        self.S = SIZE[fish]
        self.stance = {(b, p, i): (math.radians(v) if p == "rot" else v * self.S)
                       for (b, p, i), v in STANCE[fish].items()}
        arm.animation_data_create()
        self.pbs = arm.pose.bones
        for pb in self.pbs:
            pb.rotation_mode = 'XYZ'
        self.made = []

    # ------------------------------------------------ low level
    def reset(self):
        for pb in self.pbs:
            pb.location = (0, 0, 0)
            pb.rotation_euler = (0, 0, 0)
            pb.scale = (1, 1, 1)

    def new(self, name, L, cyclic=False, stance=True):
        old = bpy.data.actions.get(name)
        if old:
            bpy.data.actions.remove(old)
        act = bpy.data.actions.new(name)
        act.use_fake_user = True
        act.use_frame_range = True
        act.frame_start, act.frame_end = 0, L
        act.use_cyclic = cyclic
        arm.animation_data.action = act
        self.reset()
        self.act, self.L, self.cyc, self.st = act, L, cyclic, stance
        if stance:
            for (b, p, i), v in self.stance.items():
                self._put(b, p, i, 0, v)
                self._put(b, p, i, L, v)
        self.made.append(act)
        return act

    def _put(self, b, p, i, f, v):
        pb = self.pbs[b]
        getattr(pb, PROP[p])[i] = v
        pb.keyframe_insert(PROP[p], index=i, frame=f, group=b)

    def put(self, b, p, i, f, v):
        if b is None:
            return
        if self.st:
            v += self.stance.get((b, p, i), 0.0)
        self._put(b, p, i, f, v)

    def conv(self, p):
        return math.radians(1) if p == "rot" else (self.S if p == "loc" else 1.0)

    def k(self, b, p, i, pairs, mul=1.0):
        c = self.conv(p) * mul
        for f, v in pairs:
            self.put(b, p, i, f, v * c if p != "scale" else 1 + (v - 1) * mul)

    def sine(self, b, p, i, amp, cycles, phase=0.0, offset=0.0, f0=0, f1=None, mul=1.0):
        if b is None:
            return
        f1 = self.L if f1 is None else f1
        c = self.conv(p) * mul
        w = 2 * math.pi * cycles / (f1 - f0)
        ph = math.radians(phase)
        frames = {float(f0), float(f1)}
        q = math.pi / 2
        for n in range(math.floor(ph / q) - 1, math.ceil((w * (f1 - f0) + ph) / q) + 2):
            f = f0 + (n * q - ph) / w
            if f0 + 0.05 < f < f1 - 0.05:
                frames.add(round(f, 3))
        for f in sorted(frames):
            self.put(b, p, i, f, (offset + amp * math.sin(w * (f - f0) + ph)) * c)

    def finish(self):
        try:
            fcs = list(self.act.fcurves)
        except AttributeError:
            from bpy_extras import anim_utils
            fcs = list(anim_utils.action_get_channelbag_for_slot(self.act, self.act.slots[0]).fcurves)
        for fc in fcs:
            for kp in fc.keyframe_points:
                kp.interpolation = 'BEZIER'
                kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
            if self.cyc:
                fc.modifiers.new('CYCLES')
            fc.update()
        tr = arm.animation_data.nla_tracks.new()
        tr.name = self.act.name
        tr.strips.new(self.act.name, 0, self.act)
        tr.mute = True

    # ------------------------------------------------ role helpers
    def chain(self):
        return self.R["back"] + ([self.R["tail"]] if self.R["tail"] else [])

    def tw(self):
        n = len(self.chain())
        g = [0.5 + (i / (n - 1) if n > 1 else 1.0) for i in range(n)]
        t = sum(g)
        return [x / t for x in g]

    def head(self, i, pairs):
        F = self.R["front"]
        if F:
            for b in F:
                self.k(b, "rot", i, pairs, 1.0 / len(F))
        else:
            self.k(self.R["body"], "rot", i, pairs, -0.6 if i == 0 else 0.6)

    def head_sine(self, i, amp, cycles, phase=0, offset=0, f0=0, f1=None):
        F = self.R["front"]
        if F:
            for b in F:
                self.sine(b, "rot", i, amp, cycles, phase, offset, f0, f1, 1.0 / len(F))
        else:
            m = -0.6 if i == 0 else 0.6
            self.sine(self.R["body"], "rot", i, amp, cycles, phase, offset, f0, f1, m)

    def tail(self, i, pairs, mul=1.0):
        for b, w in zip(self.chain(), self.tw()):
            self.k(b, "rot", i, pairs, w * mul)

    def tail_sine(self, i, amp, cycles, phase=0, offset=0, f0=0, f1=None):
        for b, w in zip(self.chain(), self.tw()):
            self.sine(b, "rot", i, amp, cycles, phase, offset, f0, f1, w)

    def wave(self, i, amp, cycles, phase=0, lag=None, f0=0, f1=None):
        B, W = self.chain(), self.tw()
        n = len(B)
        lag = (130 if n <= 3 else 320) if lag is None else lag
        for k, (b, w) in enumerate(zip(B, W)):
            self.sine(b, "rot", i, amp * w * 1.3, cycles, phase - lag * k / max(1, n - 1), 0, f0, f1)

    def jaw(self, pairs):
        self.k(self.R["jaw"], "rot", 0, [(f, -v) for f, v in pairs])

    def jaw_sine(self, amp, cycles, phase=0, f0=0, f1=None):
        self.sine(self.R["jaw"], "rot", 0, -amp / 2, cycles, phase - 90, -amp / 2, f0, f1)

    def pecs(self, sweep=None, flap=None, feather=None):
        L, R = self.R["pecs"]
        if sweep:
            self.k(L, "rot", 2, sweep); self.k(R, "rot", 2, sweep, -1)
        if feather:
            self.k(L, "rot", 1, feather); self.k(R, "rot", 1, feather, -1)
        if flap:
            self.k(L, "rot", 0, flap); self.k(R, "rot", 0, flap)

    def pecs_sine(self, sweep, flap, cycles, phase=0, so=0, fo=0, f0=0, f1=None):
        L, R = self.R["pecs"]
        self.sine(L, "rot", 2, sweep, cycles, phase, so, f0, f1)
        self.sine(R, "rot", 2, -sweep, cycles, phase, -so, f0, f1)
        self.sine(L, "rot", 0, flap, cycles, phase + 90, fo, f0, f1)
        self.sine(R, "rot", 0, flap, cycles, phase + 90, fo, f0, f1)

    def dorsal(self, sway=None, fold=None):
        for D in (self.R["dorsal"], self.R.get("anal")):
            if D and sway:
                self.k(D, "rot", 2, sway)
            if D and fold:
                self.k(D, "rot", 0, fold)

    def dorsal_sine(self, amp, cycles, phase=0, offset=0, f0=0, f1=None):
        for D in (self.R["dorsal"], self.R.get("anal")):
            self.sine(D, "rot", 2, amp, cycles, phase, offset, f0, f1)

    def lure(self, pairs, weights=(0.3, 0.4, 0.3)):
        for b, w in zip(self.R["lure"], weights):
            self.k(b, "rot", 0, pairs, w)

    def lure_sine(self, amp, cycles, phase=0, offset=0, f0=0, f1=None, lag=50):
        for k, b in enumerate(self.R["lure"]):
            self.sine(b, "rot", 0, amp / 3, cycles, phase - lag * k, offset / 3, f0, f1)

    def root(self, p, i, pairs):
        self.k("root", p, i, pairs)


# ================================================================== shared clips
def g_idle(r, extra=None, L=48):
    r.new("Idle", L, cyclic=True)
    r.sine("root", "loc", 2, 0.012, 1, 90)
    r.sine("root", "rot", 0, 1.5, 1, 0)
    r.wave(2, 12, 2)
    r.tail_sine(0, 4, 1, 90)
    r.pecs_sine(14, 10, 2)
    r.jaw_sine(4, 1)
    r.dorsal_sine(5, 2, 60)
    if extra:
        extra(r)
    r.finish()


def g_walk(r, extra=None, L=24):
    r.new("Walk", L, cyclic=True)
    r.sine("root", "loc", 2, 0.008, 2, 90)
    r.sine("root", "rot", 2, 2.5, 2, 180)
    r.sine("root", "rot", 0, 1.5, 2, 0, offset=3)
    r.wave(2, 26, 2)
    r.pecs_sine(26, 14, 2)
    r.head_sine(2, 3, 2, 200)
    r.dorsal_sine(8, 2, 40)
    if extra:
        extra(r)
    r.finish()


def g_jump(r, extra=None, L=20):
    r.new("Jump", L)
    r.root("loc", 2, [(0, 0), (3, -0.03), (6, 0.02), (20, 0)])
    r.head(0, [(0, 0), (3, -12), (7, 14), (12, 6), (20, 4)])
    r.tail(0, [(0, 0), (3, -10), (7, 22), (12, 10), (20, 8)])
    r.pecs(flap=[(0, 0), (3, -20), (6, 35), (9, -10), (14, 20), (20, 15)], sweep=[(0, 0), (6, 30), (20, 10)])
    r.dorsal(fold=[(0, 0), (6, 20), (20, 5)])
    if extra:
        extra(r)
    r.finish()


def g_crouch(r, extra=None, L=36):
    r.new("Crouch", L, cyclic=True)
    r.sine("root", "loc", 2, 0.005, 1, 90, offset=-0.05)
    r.sine("root", "rot", 0, 1.0, 1, 0, offset=6)
    r.head_sine(0, 2, 1, 180, offset=-10)
    r.tail_sine(0, 2, 1, 0, offset=-10)
    r.pecs_sine(8, 5, 2, so=-20, fo=-22)
    r.wave(2, 6, 2)
    if extra:
        extra(r)
    r.finish()


def g_block(r, extra=None, L=8):
    r.new("Block", L)
    r.head(0, [(0, 0), (3, -16), (8, -14)])
    r.root("rot", 0, [(0, 0), (3, 8), (8, 7)])
    r.root("loc", 1, [(0, 0), (3, 0.03), (8, 0.025)])
    r.tail(2, [(0, 0), (3, 30), (8, 28)])
    r.tail(0, [(0, 0), (3, -8), (8, -8)])
    r.pecs(sweep=[(0, 0), (3, -55), (8, -50)], flap=[(0, 0), (3, 15), (8, 12)])
    r.dorsal(fold=[(0, 0), (3, 25), (8, 25)])
    if extra:
        extra(r)
    r.finish()


def g_hurt(r, extra=None, L=12):
    r.new("Hurt", L)
    r.head(0, [(0, 0), (2, 22), (5, 10), (12, 0)])
    r.tail(0, [(0, 0), (2, -18), (5, 8), (12, 0)])
    r.root("loc", 1, [(0, 0), (2, 0.05), (6, 0.02), (12, 0)])
    r.root("rot", 0, [(0, 0), (2, -10), (6, 3), (12, 0)])
    r.jaw([(0, 0), (2, 22), (6, 8), (12, 0)])
    r.pecs(flap=[(0, 0), (2, 40), (4, -30), (7, 20), (12, 0)])
    r.dorsal(sway=[(0, 0), (2, 15), (5, -10), (12, 0)])
    if extra:
        extra(r)
    r.finish()


def g_down(r, extra=None, L=30):
    r.new("Down", L, stance=False)
    r.head(0, [(0, 0), (4, 25), (10, -8), (30, -6)])
    r.tail(0, [(0, 0), (4, 25), (10, -14), (30, -12)])
    r.tail(2, [(0, 0), (3, 30), (6, -30), (9, 20), (12, -10), (16, 0), (30, 0)])
    r.jaw([(0, 0), (4, 25), (30, 18)])
    r.pecs(flap=[(0, 0), (3, 45), (7, -20), (12, -35), (30, -35)], sweep=[(0, 0), (12, 25), (30, 25)])
    r.dorsal(fold=[(0, 0), (10, 40), (30, 40)])
    if extra:
        extra(r)
    r.finish()


def g_getup(r, extra=None, L=16):
    r.new("GetUp", L)
    r.head(0, [(0, -6), (5, 10), (10, -3), (16, 0)])
    r.tail(0, [(0, -12), (4, 15), (9, -5), (16, 0)])
    r.jaw([(0, 18), (6, 0), (16, 0)])
    r.pecs(flap=[(0, -35), (4, 40), (8, -10), (16, 0)], sweep=[(0, 25), (8, 0), (16, 0)])
    r.dorsal(fold=[(0, 40), (8, 0), (16, 0)])
    r.root("loc", 2, [(0, 0), (4, 0.04), (10, 0), (16, 0)])
    if extra:
        extra(r)
    r.finish()


def g_lowbite(r, L=14, lunge=0.08, jaw_open=30, name="CrouchAttack"):
    r.new(name, L)
    r.root("loc", 2, [(0, -0.05), (4, -0.07), (10, -0.07), (14, -0.05)])
    r.root("rot", 0, [(0, 6), (4, 16), (7, 20), (11, 10), (14, 6)])
    r.root("loc", 1, [(0, 0), (4, 0.02), (7, -lunge), (11, -lunge * 0.4), (14, 0)])
    r.jaw([(0, 0), (4, jaw_open), (7, 4), (9, jaw_open * 0.5), (14, 0)])
    r.head(0, [(0, -10), (4, -14), (7, -4), (14, -10)])
    r.tail(0, [(0, -10), (4, 10), (7, 22), (11, 6), (14, -10)])
    r.pecs(flap=[(0, -22), (4, -30), (7, 25), (14, -22)])
    r.finish()


def g_divebite(r, L=12):
    r.new("AirAttack", L)
    r.root("rot", 0, [(0, 0), (3, -10), (6, 32), (12, 28)])
    r.jaw([(0, 0), (3, 30), (6, 0), (12, 0)])
    r.head(0, [(0, 0), (3, 10), (6, -10), (12, -8)])
    r.tail(0, [(0, 0), (3, -10), (6, 28), (12, 24)])
    r.pecs(flap=[(0, 0), (3, -20), (6, 40), (12, 32)], sweep=[(0, 0), (6, 30), (12, 25)])
    r.dorsal(fold=[(0, 0), (6, 25), (12, 20)])
    r.finish()


def g_toss(r, L=26):
    r.new("Throw", L)
    r.jaw([(0, 0), (3, 32), (6, 2), (15, 2), (17, 30), (21, 0), (26, 0)])
    r.root("loc", 1, [(0, 0), (5, -0.08), (10, -0.02), (26, 0)])
    r.head(0, [(0, 0), (5, -6), (10, 10), (15, 40), (18, 20), (26, 0)])
    r.root("rot", 0, [(0, 0), (6, 8), (11, -20), (16, -34), (19, 6), (26, 0)])
    r.tail(0, [(0, 0), (6, -8), (12, 22), (17, -14), (26, 0)])
    r.tail(2, [(0, 0), (8, 25), (16, -30), (22, 6), (26, 0)])
    r.pecs(flap=[(0, 0), (6, 20), (16, -25), (26, 0)])
    r.finish()


def shared(r, idle=None, walk=None, crouch=None, block=None, jump=None):
    g_idle(r, idle)
    if walk is not False:
        g_walk(r, walk)
    g_jump(r, jump)
    g_crouch(r, crouch)
    g_block(r, block)
    if r.fish != "puffer":
        g_hurt(r)
    g_down(r)
    g_getup(r)


# ================================================================== per fish
def clips_puffer(r):
    # Idle, Swim (=walk), Attack (=heavy), Spit (=special 1), Puff, Hurt already exist in the rig
    for name in ("Idle",):
        pass
    g_jump(r); g_crouch(r); g_block(r); g_down(r); g_getup(r)
    r.new("Light", 9)
    r.k("body", "rot", 2, [(0, 0), (3, -15), (5, 10), (9, 0)])
    r.root("loc", 1, [(0, 0), (3, -0.06), (6, -0.02), (9, 0)])
    r.pecs(sweep=[(0, 0), (2, 20), (4, -70), (7, -20), (9, 0)], flap=[(0, 0), (4, 30), (9, 0)])
    r.tail(2, [(0, 0), (3, 25), (6, -10), (9, 0)])
    r.finish()
    g_lowbite(r, lunge=0.10, jaw_open=32)
    r.new("AirAttack", 12)
    r.root("rot", 0, [(0, 0), (3, -10), (6, 35), (12, 30)])
    for i in range(3):
        r.k("body", "scale", i, [(0, 1), (4, 1.2), (12, 1.15)])
    r.pecs(flap=[(0, 0), (4, 40), (12, 30)])
    r.tail(0, [(0, 0), (5, 30), (12, 25)])
    r.jaw([(0, 0), (4, 15), (12, 10)])
    r.finish()
    r.new("PuffQuick", 27)
    for i in range(3):
        r.k("body", "scale", i, [(0, 1), (3, 1.45), (5, 1.38), (18, 1.4), (24, 1.05), (27, 1)])
    r.jaw([(0, 0), (3, 20), (18, 15), (24, 0)])
    r.pecs(flap=[(0, 0), (3, 50), (18, 45), (24, 0)])
    r.tail(0, [(0, 0), (3, -15), (18, -12), (24, 0)])
    r.root("loc", 2, [(0, 0), (3, 0.04), (18, 0.04), (27, 0)])
    r.root("rot", 1, [(0, 0), (4, 6), (6, -6), (8, 5), (10, -5), (12, 4), (14, -3), (18, 0), (27, 0)])
    r.finish()
    r.new("Super", 66)
    r.root("rot", 2, [(0, 0), (12, 0), (24, 360), (66, 360)])
    for i in range(3):
        r.k("body", "scale", i, [(0, 1), (12, 1.25), (24, 1.6), (36, 1.62), (40, 0.95), (46, 1.05), (56, 1.0), (66, 1)])
    r.root("loc", 0, [(0, 0), (24, 0), (26, 0.015), (28, -0.015), (30, 0.015), (32, -0.015), (34, 0.01), (36, 0),
                      (66, 0)])
    r.root("loc", 2, [(0, 0), (12, 0.03), (24, 0.08), (36, 0.08), (40, 0.12), (50, 0.0), (66, 0)])
    r.jaw([(0, 0), (12, 10), (36, 10), (38, 35), (46, 10), (66, 0)])
    r.pecs(flap=[(0, 0), (12, 40), (24, 55), (36, 55), (40, -30), (48, 10), (66, 0)],
           sweep=[(0, 0), (24, -20), (36, -20), (40, 40), (66, 0)])
    r.tail(0, [(0, 0), (24, -20), (36, -20), (40, 25), (50, 0), (66, 0)])
    r.dorsal(fold=[(0, 0), (24, -25), (36, -25), (40, 10), (66, 0)])
    r.finish()
    g_toss(r)
    r.new("Win", 48, cyclic=True)
    for i in range(3):
        r.k("body", "scale", i, [(0, 1), (8, 1.3), (16, 1.0), (24, 1.3), (32, 1.0), (48, 1.0)])
    r.root("loc", 2, [(0, 0), (8, 0.08), (16, 0), (24, 0.08), (32, 0), (48, 0)])
    r.pecs_sine(20, 25, 4)
    r.wave(2, 18, 2)
    r.finish()


def clips_shark(r):
    shared(r)
    r.new("Light", 10)
    r.jaw([(0, 0), (2, 24), (4, 0), (10, 0)])
    r.root("loc", 1, [(0, 0), (2, -0.02), (4, -0.06), (7, -0.02), (10, 0)])
    r.head(0, [(0, 0), (2, 8), (4, -6), (10, 0)])
    r.tail(2, [(0, 0), (3, 18), (6, -8), (10, 0)])
    r.pecs(sweep=[(0, 0), (3, 20), (10, 0)])
    r.finish()
    r.new("Heavy", 22)
    r.jaw([(0, 0), (5, 40), (8, 42), (10, 0), (22, 0)])
    r.head(0, [(0, 0), (6, 18), (9, -12), (12, -8), (22, 0)])
    r.root("loc", 1, [(0, 0), (6, 0.04), (9, -0.12), (13, -0.08), (22, 0)])
    r.root("rot", 0, [(0, 0), (6, -8), (9, 10), (13, 6), (22, 0)])
    r.tail(0, [(0, 0), (6, -12), (9, 14), (14, 4), (22, 0)])
    r.tail(2, [(0, 0), (6, -20), (9, 30), (12, -12), (16, 4), (22, 0)])
    r.pecs(sweep=[(0, 0), (6, -25), (9, 40), (16, 10), (22, 0)], flap=[(0, 0), (6, 15), (9, -10), (22, 0)])
    r.dorsal(fold=[(0, 0), (8, 20), (14, 10), (22, 0)])
    r.finish()
    g_lowbite(r, lunge=0.07, jaw_open=34)
    g_divebite(r)
    g_toss(r)
    r.new("Grab", 22)
    r.jaw([(0, 0), (5, 52), (7, 50), (9, 0), (22, 0)])
    r.root("loc", 1, [(0, 0), (4, 0.04), (8, -0.16), (12, -0.12), (22, 0)])
    r.head(0, [(0, 0), (4, 14), (8, -10), (13, -4), (22, 0)])
    r.root("rot", 0, [(0, 0), (4, -6), (8, 8), (22, 0)])
    r.tail(2, [(0, 0), (4, -24), (8, 32), (12, -12), (16, 4), (22, 0)])
    r.pecs(sweep=[(0, 0), (4, -20), (8, 45), (22, 0)])
    r.finish()
    r.new("Thrash", 40)
    r.jaw([(0, 4), (28, 4), (32, 34), (36, 0), (40, 0)])
    r.head(2, [(0, 0), (4, 34), (8, -34), (12, 34), (16, -34), (20, 30), (24, -30), (28, 0), (40, 0)])
    r.root("rot", 1, [(0, 0), (4, -14), (8, 14), (12, -14), (16, 14), (20, -12), (24, 12), (28, 0), (40, 0)])
    r.tail(2, [(0, 0), (4, -30), (8, 30), (12, -30), (16, 30), (20, -26), (24, 26), (28, 0), (40, 0)])
    r.head(0, [(0, 0), (26, 0), (31, 38), (35, 16), (40, 0)])
    r.root("rot", 0, [(0, 0), (26, 4), (31, -24), (36, 4), (40, 0)])
    r.finish()
    r.new("Tackle", 26)
    r.root("loc", 1, [(0, 0), (6, 0.06), (9, -0.06), (16, -0.05), (26, 0)])
    r.root("rot", 0, [(0, 0), (6, -6), (9, 8), (16, 6), (26, 0)])
    r.head(0, [(0, 0), (6, -12), (16, -10), (26, 0)])
    r.pecs(sweep=[(0, 0), (6, 40), (16, 40), (26, 0)], flap=[(0, 0), (6, -10), (16, -10), (26, 0)])
    r.dorsal(fold=[(0, 0), (6, 30), (16, 30), (26, 0)])
    r.wave(2, 34, 3, f0=6, f1=16)
    r.jaw([(0, 0), (6, 0), (9, 10), (16, 10), (26, 0)])
    r.finish()
    r.new("Super", 54)
    r.jaw([(0, 0), (6, 50), (13, 0), (17, 48), (23, 0), (27, 48), (33, 0), (37, 55), (43, 0), (54, 0)])
    r.root("loc", 1, [(0, 0), (6, 0.05), (13, -0.10), (17, -0.04), (23, -0.12), (27, -0.06), (33, -0.14),
                      (37, -0.06), (43, -0.18), (48, -0.08), (54, 0)])
    r.head(0, [(0, 0), (6, 20), (13, -10), (17, 15), (23, -10), (27, 15), (33, -10), (37, 25), (43, -15),
               (48, 0), (54, 0)])
    r.root("rot", 1, [(0, 0), (13, 12), (23, -12), (33, 12), (43, 0), (54, 0)])
    r.tail(2, [(0, 0), (6, -20), (13, 30), (17, -20), (23, 30), (27, -20), (33, 30), (37, -30), (43, 35),
               (48, -10), (54, 0)])
    r.pecs(sweep=[(0, 0), (6, -30), (13, 40), (43, 45), (54, 0)])
    r.dorsal(fold=[(0, 0), (6, 30), (48, 30), (54, 0)])
    r.finish()
    r.new("Win", 48, cyclic=True)
    r.jaw([(0, 0), (6, 30), (10, 0), (14, 30), (18, 0), (48, 0)])
    r.head(0, [(0, 0), (6, 14), (18, 10), (30, 4), (48, 0)])
    r.root("loc", 2, [(0, 0), (10, 0.03), (24, 0.0), (48, 0)])
    r.wave(2, 24, 2)
    r.pecs_sine(20, 12, 2)
    r.finish()


def clips_marlin(r):
    def crouch_extra(r):  # the bill is long: keep it level instead of pointing into the sand
        r.sine("root", "rot", 0, 1.0, 1, 0, offset=1)
        r.head_sine(0, 2, 1, 180, offset=3)
    shared(r, walk=lambda r: r.dorsal(fold=[(0, 30), (24, 30)]), crouch=crouch_extra)
    r.new("Light", 9)
    r.root("loc", 1, [(0, 0), (2, 0.02), (4, -0.10), (6, -0.05), (9, 0)])
    r.head(0, [(0, 0), (2, 3), (4, -2), (9, 0)])
    r.tail(2, [(0, 0), (3, 20), (6, -10), (9, 0)])
    r.dorsal(fold=[(0, 0), (3, 30), (9, 0)])
    r.pecs(sweep=[(0, 0), (3, 35), (9, 0)])
    r.finish()
    r.new("Heavy", 20)
    r.head(0, [(0, 0), (6, -25), (9, 30), (11, 45), (14, 30), (20, 0)])
    r.root("rot", 0, [(0, 0), (6, 10), (9, -12), (11, -20), (15, -8), (20, 0)])
    r.root("loc", 1, [(0, 0), (6, 0.03), (10, -0.06), (14, -0.03), (20, 0)])
    r.root("loc", 2, [(0, 0), (6, -0.02), (11, 0.05), (20, 0)])
    r.tail(0, [(0, 0), (6, 15), (10, -20), (14, -8), (20, 0)])
    r.tail(2, [(0, 0), (6, -15), (10, 25), (14, -8), (20, 0)])
    r.dorsal(fold=[(0, 0), (6, 10), (10, -15), (20, 0)])
    r.pecs(flap=[(0, 0), (6, -15), (10, 35), (20, 0)])
    r.finish()
    r.new("CrouchAttack", 12)
    r.root("loc", 2, [(0, -0.05), (3, -0.07), (9, -0.07), (12, -0.05)])
    r.root("rot", 0, [(0, 1), (3, 4), (8, 4), (12, 1)])
    r.root("loc", 1, [(0, 0), (2, 0.03), (4, -0.12), (8, -0.06), (12, 0)])
    r.head(0, [(0, 3), (3, 4), (8, 3), (12, 3)])
    r.tail(0, [(0, -10), (4, 15), (12, -10)])
    r.dorsal(fold=[(0, 0), (3, 40), (12, 0)])
    r.finish()
    r.new("AirAttack", 12)
    r.root("rot", 0, [(0, 0), (3, -10), (6, 45), (12, 42)])
    r.head(0, [(0, 0), (6, -10), (12, -8)])
    r.tail(0, [(0, 0), (6, 25), (12, 22)])
    r.dorsal(fold=[(0, 0), (5, 45), (12, 45)])
    r.pecs(sweep=[(0, 0), (6, 40), (12, 40)])
    r.finish()
    g_toss(r)
    r.new("Dash", 22)
    r.root("loc", 1, [(0, 0), (5, 0.06), (7, -0.04), (14, -0.04), (22, 0)])
    r.head(0, [(0, 0), (5, -6), (14, -4), (22, 0)])
    r.dorsal(fold=[(0, 0), (5, 60), (14, 60), (22, 0)])
    r.pecs(sweep=[(0, 0), (5, 60), (14, 60), (22, 0)])
    r.wave(2, 30, 3, f0=5, f1=14)
    r.root("rot", 1, [(0, 0), (5, 0), (8, 25), (11, 0), (14, -15), (22, 0)])
    r.finish()
    r.new("Rising", 26)
    r.root("loc", 2, [(0, 0), (3, -0.04), (10, 0.02), (26, 0)])
    r.root("rot", 0, [(0, 0), (3, 10), (9, -60), (18, -55), (26, 0)])
    r.head(0, [(0, 0), (3, -5), (9, 15), (18, 10), (26, 0)])
    r.tail(0, [(0, 0), (3, 10), (9, -15), (18, -10), (26, 0)])
    r.dorsal(fold=[(0, 0), (3, 30), (9, -15), (18, -10), (26, 0)])
    r.pecs(flap=[(0, 0), (3, -20), (9, 40), (18, 30), (26, 0)])
    r.wave(2, 26, 2, f0=3, f1=18)
    r.finish()
    r.new("Super", 54)
    lunge = [(0, 0), (6, 0.06), (10, -0.08)]
    for n in range(15):
        f = 11 + n * 2
        lunge.append((f, -0.04 if n % 2 == 0 else -0.12))
    lunge += [(41, -0.04), (44, -0.18), (48, -0.10), (54, 0)]
    r.root("loc", 1, lunge)
    r.head(0, [(0, 0), (6, -6)] + [(11 + n * 2, 7 if n % 2 else -7) for n in range(15)] +
           [(41, -4), (44, 6), (54, 0)])
    r.root("loc", 2, [(0, 0), (10, 0.0)] + [(11 + n * 2, 0.012 * ((n % 3) - 1)) for n in range(15)] + [(44, 0), (54, 0)])
    r.dorsal(fold=[(0, 0), (6, 60), (44, 60), (50, 0), (54, 0)])
    r.pecs(sweep=[(0, 0), (6, 50), (44, 50), (54, 0)])
    r.wave(2, 22, 6, f0=6, f1=44)
    r.finish()
    r.new("Win", 48, cyclic=True)
    r.root("rot", 0, [(0, 0), (10, -32), (38, -32), (48, 0)])
    r.head(0, [(0, 0), (10, 10), (38, 10), (48, 0)])
    r.dorsal(fold=[(0, 0), (10, -12), (38, -12), (48, 0)])
    r.wave(2, 22, 3)
    r.pecs_sine(16, 10, 2)
    r.finish()


def clips_eel(r):
    def idle_extra(r):
        r.sine("neck1", "rot", 0, 3, 1, 0)
        r.sine("head", "rot", 2, 4, 1, 90)

    def crouch_extra(r):  # same cycles/phase as head_sine in g_crouch -> replaces those keys
        r.sine("neck1", "rot", 0, 2, 1, 180, offset=-34)
        r.sine("neck2", "rot", 0, 2, 1, 180, offset=0)
        r.sine("head", "rot", 0, 2, 1, 180, offset=28)
    shared(r, idle=idle_extra, walk=lambda r: r.tail_sine(0, 6, 2, 0), crouch=crouch_extra)
    r.new("Light", 10)
    r.k("neck1", "rot", 0, [(0, 0), (2, 8), (4, -40), (7, -14), (10, 0)])
    r.k("neck2", "rot", 0, [(0, 0), (4, 10), (10, 0)])
    r.k("head", "rot", 0, [(0, 0), (2, -6), (4, 30), (7, 10), (10, 0)])
    r.root("loc", 1, [(0, 0), (4, -0.06), (10, 0)])
    r.jaw([(0, 0), (2, 25), (4, 10), (6, 0), (10, 0)])
    r.finish()
    r.new("Heavy", 22)
    r.k("neck1", "rot", 0, [(0, 0), (6, 10), (11, -12), (22, 0)])
    cur = r.chain()
    for k, b in enumerate(cur):
        w = 0.6 + 0.8 * k / (len(cur) - 1)
        r.k(b, "rot", 0, [(0, 0), (6, 12 * w), (11, 42 * w), (15, 12 * w), (22, 0)])
        st = math.degrees(r.stance.get((b, "rot", 2), 0.0))
        r.k(b, "rot", 2, [(0, 0), (7, -st), (16, -st), (22, 0)])
    r.root("rot", 0, [(0, 0), (6, -6), (11, 8), (22, 0)])
    r.finish()
    r.new("CrouchAttack", 12)
    r.root("loc", 2, [(0, -0.03), (12, -0.03)])
    r.k("neck1", "rot", 0, [(0, -34), (3, -24), (5, -60), (9, -44), (12, -34)])
    r.k("head", "rot", 0, [(0, 28), (3, 18), (5, 56), (9, 38), (12, 28)])
    r.root("loc", 1, [(0, 0), (5, -0.06), (12, 0)])
    r.jaw([(0, 0), (3, 25), (5, 0), (12, 0)])
    r.finish()
    r.new("AirAttack", 12)
    r.k("neck1", "rot", 0, [(0, 0), (3, 10), (6, -50), (12, -45)])
    r.k("head", "rot", 0, [(0, 0), (6, 22), (12, 20)])
    r.tail(0, [(0, 0), (6, 40), (12, 35)])
    r.root("rot", 0, [(0, 0), (6, 20), (12, 18)])
    r.jaw([(0, 0), (3, 25), (6, 0), (12, 0)])
    r.finish()
    g_toss(r)
    r.new("Spark", 22)
    r.k("neck1", "rot", 0, [(0, 0), (6, 18), (8, -28), (12, -12), (22, 0)])
    r.k("head", "rot", 0, [(0, 0), (6, -12), (8, 24), (12, 8), (22, 0)])
    r.jaw([(0, 0), (6, 0), (8, 30), (12, 20), (16, 0), (22, 0)])
    r.root("loc", 1, [(0, 0), (6, 0.03), (8, -0.04), (22, 0)])
    r.pecs(flap=[(0, 0), (6, 30), (9, -20), (22, 0)])
    r.finish()
    r.new("Discharge", 30)
    r.k("neck1", "rot", 0, [(0, 0), (4, -12), (22, -12), (30, 0)])
    r.k("head", "rot", 0, [(0, 0), (4, 10), (22, 10), (30, 0)])
    r.jaw([(0, 0), (4, 15), (22, 15), (30, 0)])
    r.pecs(flap=[(0, 0), (4, 40), (22, 40), (30, 0)])
    r.root("loc", 0, [(0, 0), (4, 0)] + [(5 + n * 2, 0.008 * (1 if n % 2 else -1)) for n in range(9)] + [(23, 0), (30, 0)])
    r.root("loc", 2, [(0, 0), (4, 0.01)] + [(6 + n * 2, 0.01 + 0.008 * (1 if n % 2 else -1)) for n in range(8)] + [(23, 0.01), (30, 0)])
    r.tail_sine(2, 10, 6, f0=4, f1=22)
    r.finish()
    r.new("Super", 60)
    r.k("neck1", "rot", 0, [(0, 0), (15, 24), (48, 22), (60, 0)])
    r.k("neck2", "rot", 0, [(0, 0), (15, -6), (48, -6), (60, 0)])
    r.k("head", "rot", 0, [(0, 0), (15, -20), (48, -18), (60, 0)])
    r.root("loc", 2, [(0, 0), (15, 0.04), (48, 0.04), (60, 0)])
    r.jaw([(0, 0), (12, 10), (16, 45), (46, 45), (52, 0), (60, 0)])
    r.k("head", "rot", 2, [(0, 0), (16, 0)] + [(18 + n * 3, 2 if n % 2 else -2) for n in range(10)] + [(48, 0), (60, 0)])
    r.pecs(flap=[(0, 0), (15, 45), (48, 45), (60, 0)])
    r.tail_sine(2, 8, 4, f0=15, f1=48)
    r.finish()
    r.new("Win", 48, cyclic=True)
    r.k("neck1", "rot", 0, [(0, 0), (12, 18), (36, 18), (48, 0)])
    r.k("head", "rot", 0, [(0, 0), (12, -16), (36, -16), (48, 0)])
    r.sine("head", "rot", 2, 10, 2)
    r.wave(2, 10, 2)
    r.jaw_sine(10, 2)
    r.finish()


def clips_angler(r):
    def idle_extra(r):
        r.lure_sine(8, 1, 0)
    shared(r, idle=idle_extra, walk=lambda r: r.lure_sine(12, 2, 0))
    r.new("Light", 10)
    r.k("lure1", "rot", 0, [(0, 0), (2, -15), (4, 25), (7, 8), (10, 0)])
    r.k("lure2", "rot", 0, [(0, 0), (2, -10), (4, 30), (7, 10), (10, 0)])
    r.k("lure3", "rot", 0, [(0, 0), (2, -5), (5, 25), (8, 5), (10, 0)])
    r.root("loc", 1, [(0, 0), (4, -0.04), (10, 0)])
    r.head(0, [(0, 0), (4, -5), (10, 0)])
    r.finish()
    r.new("Heavy", 24)
    r.jaw([(0, 0), (7, 55), (9, 56), (11, 0), (24, 0)])
    r.head(0, [(0, 0), (7, 12), (10, -6), (24, 0)])
    r.root("loc", 1, [(0, 0), (7, 0.03), (10, -0.14), (14, -0.10), (24, 0)])
    r.tail(2, [(0, 0), (7, -25), (10, 30), (14, -10), (24, 0)])
    r.lure([(0, 0), (7, -20), (11, 20), (24, 0)])
    r.finish()
    r.new("CrouchAttack", 14)
    r.root("loc", 2, [(0, -0.05), (4, -0.06), (10, -0.06), (14, -0.05)])
    r.root("rot", 0, [(0, 6), (3, 15), (7, 4), (14, 6)])
    r.jaw([(0, 0), (3, 35), (7, 0), (14, 0)])
    r.head(0, [(0, -10), (3, -14), (7, 10), (14, -10)])
    r.root("loc", 1, [(0, 0), (4, -0.06), (14, 0)])
    r.finish()
    r.new("AirAttack", 12)
    r.root("rot", 0, [(0, 0), (4, 25), (12, 22)])
    r.jaw([(0, 0), (3, 30), (8, 0), (12, 0)])
    r.lure([(0, 0), (4, -25), (8, 15), (12, 5)])
    r.tail(0, [(0, 0), (5, 25), (12, 20)])
    r.finish()
    g_toss(r)
    r.new("Flash", 26)
    r.lure([(0, 0), (8, -28), (10, 40), (13, 30), (26, 0)])
    r.head(0, [(0, 0), (8, 8), (11, -6), (26, 0)])
    r.root("loc", 1, [(0, 0), (8, 0.03), (11, -0.04), (26, 0)])
    r.jaw([(0, 0), (8, 10), (12, 0), (26, 0)])
    r.finish()
    r.new("Burrow", 14)
    r.root("loc", 2, [(0, 0), (4, 0.04), (14, -0.40)])
    r.root("rot", 0, [(0, 0), (4, -10), (14, 60)])
    r.tail(0, [(0, 0), (4, -10), (14, 30)])
    r.pecs(flap=[(0, 0), (4, 30), (14, 40)])
    r.finish()
    r.new("Emerge", 20)
    r.root("loc", 2, [(0, -0.40), (6, 0.10), (10, 0.08), (20, 0)])
    r.root("rot", 0, [(0, -60), (6, -25), (10, 0), (20, 0)])
    r.jaw([(0, 0), (4, 55), (6, 56), (8, 0), (20, 0)])
    r.lure([(0, 0), (6, -30), (12, 10), (20, 0)])
    r.tail(0, [(0, 0), (6, -20), (12, 10), (20, 0)])
    r.finish()
    r.new("Super", 66)
    r.head(0, [(0, 0), (12, 10), (40, 6), (42, -10), (46, -6), (66, 0)])
    r.lure([(0, 0), (12, -30), (18, 0), (24, -30), (30, 0), (36, -30), (40, -10), (44, 30), (66, 0)])
    r.k("lure2", "rot", 2, [(0, 0), (12, 0), (18, 25), (24, -25), (30, 25), (36, -25), (40, 0), (66, 0)])
    r.jaw([(0, 0), (12, 5), (40, 30), (42, 70), (46, 0), (66, 0)])
    r.root("loc", 1, [(0, 0), (40, 0.03), (43, -0.22), (50, -0.10), (66, 0)])
    r.dorsal(fold=[(0, 0), (12, -20), (40, -20), (66, 0)])
    r.pecs_sine(14, 10, 3, f0=12, f1=40)
    r.finish()
    r.new("Win", 48, cyclic=True)
    r.lure_sine(18, 2, 0, -10)
    r.k("lure2", "rot", 2, [(0, 0), (12, 15), (24, 0), (36, -15), (48, 0)])
    r.jaw([(0, 0), (6, 12), (10, 2), (14, 12), (18, 2), (22, 12), (26, 0), (48, 0)])
    r.root("loc", 2, [(0, 0), (12, 0.03), (24, 0), (36, 0.03), (48, 0)])
    r.wave(2, 18, 2)
    r.finish()


# ------------------------------------------------------------------ added fish (round 2)
def clips_piranha(r):
    shared(r, walk=lambda r: r.jaw_sine(10, 2))
    r.new("Light", 9)
    r.jaw([(0, 0), (2, 34), (4, 0), (9, 0)])
    r.root("loc", 1, [(0, 0), (2, -0.03), (4, -0.10), (6, -0.04), (9, 0)])
    r.head(0, [(0, 0), (2, 10), (4, -8), (9, 0)])
    r.tail(2, [(0, 0), (3, 22), (6, -10), (9, 0)])
    r.finish()
    r.new("Heavy", 22)
    r.jaw([(0, 0), (4, 40), (7, 0), (10, 0), (12, 44), (15, 0), (22, 0)])
    r.root("loc", 1, [(0, 0), (4, 0.03), (7, -0.12), (10, -0.06), (12, -0.10), (15, -0.18), (22, 0)])
    r.head(0, [(0, 0), (4, 14), (7, -10), (10, 6), (12, 14), (15, -12), (22, 0)])
    r.root("rot", 0, [(0, 0), (4, -8), (7, 8), (12, -8), (15, 10), (22, 0)])
    r.tail(2, [(0, 0), (4, -24), (7, 28), (11, -24), (15, 28), (22, 0)])
    r.pecs(sweep=[(0, 0), (6, 40), (22, 0)])
    r.dorsal(fold=[(0, 0), (6, 25), (22, 0)])
    r.finish()
    g_lowbite(r, L=12, lunge=0.12, jaw_open=40)
    g_divebite(r)
    g_toss(r)
    r.new("Rush", 30)
    bites = [8, 14, 20]
    jaw = [(0, 0)]
    for b in bites:
        jaw += [(b - 3, 42), (b, 0)]
    r.jaw(jaw + [(30, 0)])
    r.root("loc", 1, [(0, 0), (4, 0.04), (8, -0.10), (11, -0.05), (14, -0.12), (17, -0.06), (20, -0.14), (24, -0.04),
                      (30, 0)])
    r.head(0, [(0, 0), (5, 12), (8, -10), (11, 12), (14, -10), (17, 12), (20, -12), (30, 0)])
    r.root("rot", 1, [(0, 0), (8, 10), (14, -10), (20, 10), (26, 0), (30, 0)])
    r.tail(2, [(0, 0), (4, -20), (7, 30), (10, -30), (13, 30), (16, -30), (19, 30), (22, -20), (30, 0)])
    r.pecs(sweep=[(0, 0), (5, 50), (24, 50), (30, 0)])
    r.dorsal(fold=[(0, 0), (5, 35), (24, 35), (30, 0)])
    r.finish()
    r.new("Leap", 26)
    r.root("loc", 2, [(0, 0), (4, -0.05), (7, 0.02), (26, 0)])
    r.root("rot", 0, [(0, 0), (4, 12), (8, -30), (14, 10), (18, 34), (26, 30)])
    r.jaw([(0, 0), (8, 10), (14, 46), (18, 0), (26, 0)])
    r.head(0, [(0, 0), (8, 10), (14, 16), (18, -10), (26, -6)])
    r.tail(0, [(0, 0), (4, -10), (8, 24), (14, 0), (18, 20), (26, 16)])
    r.pecs(flap=[(0, 0), (6, -20), (10, 40), (26, 20)], sweep=[(0, 0), (8, 40), (26, 30)])
    r.dorsal(fold=[(0, 0), (8, 30), (26, 20)])
    r.finish()
    r.new("Super", 56)
    r.root("rot", 1, [(0, 0), (2, 8), (4, -8), (6, 8), (8, -8), (10, 6), (12, 0)] +
           [(13 + n * 3, 12 if n % 2 else -12) for n in range(12)] + [(50, 0), (56, 0)])
    jaw = [(0, 0), (4, 30), (10, 30), (12, 0)]
    for n in range(12):
        f = 13 + n * 3
        jaw += [(f, 40), (f + 1.5, 0)]
    r.jaw(jaw + [(46, 55), (49, 0), (56, 0)])
    r.root("loc", 1, [(0, 0), (12, 0.02)] + [(13 + n * 3, -0.04 if n % 2 else -0.10) for n in range(12)] +
           [(46, -0.04), (49, -0.20), (52, -0.10), (56, 0)])
    r.head(0, [(0, 0), (4, 16), (10, 16), (12, 0)] + [(13 + n * 3, 8 if n % 2 else -8) for n in range(12)] +
           [(46, 18), (49, -14), (56, 0)])
    r.tail(2, [(0, 0), (12, 0)] + [(13 + n * 3, -30 if n % 2 else 30) for n in range(12)] + [(49, 0), (56, 0)])
    r.pecs(sweep=[(0, 0), (12, 50), (49, 50), (56, 0)], flap=[(0, 0), (4, 30), (10, 30), (12, 0)])
    r.dorsal(fold=[(0, 0), (4, -20), (10, -20), (12, 30), (49, 30), (56, 0)])
    r.finish()
    r.new("Win", 48, cyclic=True)
    r.jaw([(0, 0), (4, 30), (8, 0), (12, 30), (16, 0), (20, 30), (24, 0), (48, 0)])
    r.root("loc", 2, [(0, 0), (6, 0.05), (12, 0), (18, 0.05), (24, 0), (48, 0)])
    r.root("rot", 0, [(0, 0), (6, -8), (12, 0), (18, -8), (24, 0), (48, 0)])
    r.wave(2, 22, 2)
    r.pecs_sine(20, 14, 2)
    r.finish()


def clips_flyfish(r):
    def jump_extra(r):   # wings open wide on take-off
        r.pecs(flap=[(0, 0), (4, 30), (8, 15), (20, 20)], sweep=[(0, 0), (4, -16), (20, -14)])
    shared(r, jump=jump_extra)
    r.new("Glide", 24, cyclic=True)
    r.root("rot", 0, [(0, -4), (12, -2), (24, -4)])
    r.pecs_sine(4, 8, 1, so=-16, fo=24)
    r.wave(2, 10, 2)
    r.tail_sine(0, 3, 1, 0)
    r.finish()
    r.new("Light", 9)
    r.root("loc", 1, [(0, 0), (2, 0.02), (4, -0.09), (6, -0.04), (9, 0)])
    r.head(0, [(0, 0), (2, 8), (4, -8), (9, 0)])
    r.pecs(sweep=[(0, 0), (2, 20), (4, -50), (7, -10), (9, 0)], flap=[(0, 0), (4, 20), (9, 0)])
    r.tail(2, [(0, 0), (3, 22), (6, -10), (9, 0)])
    r.finish()
    r.new("Heavy", 20)
    r.root("rot", 2, [(0, 0), (6, -20), (10, 40), (14, 10), (20, 0)])
    r.root("loc", 1, [(0, 0), (6, 0.04), (10, -0.10), (14, -0.06), (20, 0)])
    r.pecs(sweep=[(0, 0), (6, 30), (10, -70), (14, -40), (20, 0)], flap=[(0, 0), (6, 30), (10, -10), (20, 0)])
    r.tail(2, [(0, 0), (6, 30), (10, -30), (14, 10), (20, 0)])
    r.head(0, [(0, 0), (6, 10), (10, -6), (20, 0)])
    r.finish()
    g_lowbite(r, L=12, lunge=0.08, jaw_open=20)
    r.new("AirAttack", 12)
    r.root("rot", 0, [(0, 0), (3, -10), (6, 36), (12, 32)])
    r.pecs(flap=[(0, 0), (3, 30), (6, -30), (12, -24)], sweep=[(0, 0), (6, 40), (12, 36)])
    r.tail(0, [(0, 0), (6, 26), (12, 22)])
    r.finish()
    g_toss(r)
    r.new("Wind", 24)
    r.root("loc", 1, [(0, 0), (6, 0.05), (9, -0.05), (24, 0)])
    r.root("rot", 0, [(0, 0), (6, -14), (9, 6), (24, 0)])
    r.pecs(sweep=[(0, 0), (6, 40), (9, -70), (14, -50), (24, 0)], flap=[(0, 0), (6, 40), (9, -20), (24, 0)])
    r.tail(2, [(0, 0), (6, -20), (9, 30), (14, -8), (24, 0)])
    r.finish()
    r.new("Dive", 18)
    r.root("rot", 0, [(0, 0), (3, -20), (6, 42), (18, 40)])
    r.pecs(flap=[(0, 0), (3, 30), (6, -36), (18, -30)], sweep=[(0, 0), (6, 50), (18, 50)])
    r.tail(0, [(0, 0), (6, 20), (18, 18)])
    r.dorsal(fold=[(0, 0), (6, 40), (18, 40)])
    r.finish()
    r.new("Rising", 26)
    r.root("loc", 2, [(0, 0), (3, -0.04), (8, 0.02), (26, 0)])
    r.root("rot", 0, [(0, 0), (3, 10), (8, -55), (18, -50), (26, 0)])
    r.pecs_sine(10, 40, 4, f0=3, f1=20)
    r.tail(0, [(0, 0), (3, 10), (8, -14), (18, -10), (26, 0)])
    r.wave(2, 26, 3, f0=3, f1=20)
    r.finish()
    r.new("Super", 60)
    r.root("rot", 0, [(0, 0), (4, 12), (8, -50), (20, -40), (26, 10), (30, 46), (52, 44), (60, 0)])
    r.pecs(flap=[(0, 0), (4, -20), (8, 50), (12, 10), (16, 50), (20, 10), (24, 30), (30, -30), (52, -30), (60, 0)],
           sweep=[(0, 0), (8, -10), (24, -10), (30, 50), (52, 50), (60, 0)])
    r.tail(0, [(0, 0), (8, -16), (24, -10), (30, 20), (52, 18), (60, 0)])
    r.wave(2, 30, 6, f0=30, f1=52)
    r.dorsal(fold=[(0, 0), (30, 40), (52, 40), (60, 0)])
    r.finish()
    r.new("Win", 48, cyclic=True)
    r.root("loc", 2, [(0, 0), (12, 0.06), (24, 0), (36, 0.06), (48, 0)])
    r.root("rot", 0, [(0, 0), (12, -10), (24, 0), (36, -10), (48, 0)])
    r.pecs_sine(6, 36, 4)
    r.wave(2, 18, 2)
    r.finish()


def clips_mola(r):
    def idle_extra(r):
        r.dorsal_sine(10, 2, 60)
    def walk_extra(r):
        r.dorsal_sine(18, 2, 40)
    shared(r, idle=idle_extra, walk=walk_extra)
    r.new("Light", 10)
    r.root("loc", 1, [(0, 0), (3, 0.03), (5, -0.08), (7, -0.03), (10, 0)])
    r.root("rot", 0, [(0, 0), (3, -6), (5, 6), (10, 0)])
    r.dorsal(sway=[(0, 0), (3, 20), (6, -20), (10, 0)])
    r.pecs(sweep=[(0, 0), (3, 30), (10, 0)])
    r.finish()
    r.new("Heavy", 24)
    r.root("rot", 0, [(0, 0), (7, -16), (11, 24), (15, 18), (24, 0)])
    r.root("loc", 1, [(0, 0), (7, 0.04), (11, -0.08), (24, 0)])
    r.k("dorsal", "rot", 0, [(0, 0), (7, 30), (11, -55), (15, -40), (24, 0)])
    r.k("anal", "rot", 0, [(0, 0), (7, -10), (11, 30), (24, 0)])
    r.pecs(flap=[(0, 0), (7, 30), (11, -20), (24, 0)])
    r.finish()
    r.new("CrouchAttack", 14)
    r.root("loc", 2, [(0, -0.04), (14, -0.04)])
    r.root("rot", 0, [(0, -4), (4, -14), (8, 16), (14, -4)])
    r.root("loc", 1, [(0, 0), (4, 0.02), (8, -0.08), (14, 0)])
    r.k("anal", "rot", 0, [(0, 0), (4, 30), (8, -55), (11, -40), (14, 0)])
    r.finish()
    r.new("AirAttack", 12)
    r.root("rot", 0, [(0, 0), (3, -10), (6, 28), (12, 24)])
    r.dorsal(fold=[(0, 0), (6, -20), (12, -16)])
    r.pecs(flap=[(0, 0), (6, 40), (12, 30)])
    r.finish()
    g_toss(r)
    r.new("Press", 30)
    r.root("loc", 2, [(0, 0), (5, -0.06), (8, 0.03), (30, 0)])
    r.root("rot", 0, [(0, 0), (5, 8), (9, -16), (18, 12), (30, 14)])
    r.dorsal_sine(30, 3, 0, f0=8, f1=26)
    r.k("dorsal", "rot", 0, [(0, 0), (5, 20), (9, -20), (30, -20)])
    r.k("anal", "rot", 0, [(0, 0), (5, 20), (9, -20), (30, -20)])
    r.pecs(flap=[(0, 0), (5, -20), (9, 50), (30, 40)])
    r.finish()
    r.new("Sunbathe", 100)
    r.root("rot", 1, [(0, 0), (12, 82), (86, 82), (100, 0)])
    r.root("loc", 2, [(0, 0), (12, -0.55), (86, -0.55), (100, 0)])
    r.dorsal_sine(6, 4, 0, f0=12, f1=86)
    r.pecs_sine(18, 8, 6, f0=12, f1=86)
    r.jaw([(0, 0), (12, 25), (86, 25), (100, 0)])
    r.finish()
    r.new("Super", 64)
    r.root("loc", 2, [(0, 0), (10, -0.08), (14, 0.04), (64, 0.0)])
    r.root("rot", 0, [(0, 0), (10, 10), (14, -20), (26, 0), (40, 20), (64, 22)])
    r.root("rot", 2, [(0, 0), (14, 0), (34, 360), (64, 360)])
    r.dorsal_sine(30, 5, 0, f0=14, f1=60)
    r.pecs(flap=[(0, 0), (10, -30), (14, 60), (64, 50)])
    r.finish()
    r.new("Win", 48, cyclic=True)
    r.root("loc", 2, [(0, 0), (12, 0.05), (24, 0), (36, 0.05), (48, 0)])
    r.dorsal_sine(28, 3)
    r.pecs_sine(20, 14, 3)
    r.jaw_sine(16, 2)
    r.finish()


def clips_lionfish(r):
    def idle_extra(r):
        r.pecs_sine(8, 6, 1, so=0, fo=0)
    shared(r, idle=idle_extra)
    r.new("Light", 10)
    r.root("loc", 1, [(0, 0), (2, 0.02), (4, -0.08), (7, -0.03), (10, 0)])
    r.pecs(sweep=[(0, 0), (2, 25), (4, -55), (7, -20), (10, 0)], flap=[(0, 0), (4, 15), (10, 0)])
    r.head(0, [(0, 0), (4, -6), (10, 0)])
    r.finish()
    r.new("Heavy", 22)
    r.root("rot", 0, [(0, 0), (7, -12), (10, 30), (14, 26), (22, 0)])
    r.root("loc", 1, [(0, 0), (7, 0.05), (10, -0.12), (14, -0.08), (22, 0)])
    r.dorsal(fold=[(0, 0), (7, 20), (10, -45), (14, -40), (22, 0)])
    r.pecs(sweep=[(0, 0), (7, -20), (10, 50), (22, 0)])
    r.tail(0, [(0, 0), (7, 10), (10, 20), (22, 0)])
    r.finish()
    g_lowbite(r, L=13, lunge=0.08, jaw_open=28)
    g_divebite(r)
    g_toss(r)
    r.new("Fan", 34)
    r.root("loc", 1, [(0, 0), (6, 0.04), (10, -0.06), (16, -0.08), (22, -0.10), (34, 0)])
    sw = [(0, 0), (6, 40)]
    for b in (10, 16, 22):
        sw += [(b - 2, 30), (b, -60)]
    r.pecs(sweep=sw + [(28, -20), (34, 0)], flap=[(0, 0), (6, 30), (24, 30), (34, 0)])
    r.dorsal(fold=[(0, 0), (6, -15), (26, -15), (34, 0)])
    r.finish()
    r.new("Counter", 30)
    r.root("rot", 0, [(0, 0), (4, 22), (24, 22), (30, 0)])
    r.root("loc", 1, [(0, 0), (4, 0.03), (24, 0.03), (30, 0)])
    r.pecs(sweep=[(0, 0), (4, -30), (24, -30), (30, 0)], flap=[(0, 0), (4, 35), (24, 35), (30, 0)])
    r.dorsal(fold=[(0, 0), (4, -35), (24, -35), (30, 0)])
    r.sine("root", "loc", 0, 0.004, 5, 0, f0=4, f1=24)
    r.finish()
    r.new("CounterHit", 22)
    r.root("rot", 0, [(0, 22), (3, 34), (8, 26), (22, 0)])
    r.root("loc", 1, [(0, 0.03), (3, -0.16), (8, -0.10), (22, 0)])
    r.dorsal(fold=[(0, -35), (3, -50), (10, -40), (22, 0)])
    r.pecs(sweep=[(0, -30), (3, 40), (22, 0)], flap=[(0, 35), (3, 0), (22, 0)])
    r.finish()
    r.new("Super", 66)
    r.root("rot", 2, [(0, 0), (10, 0), (22, 360), (34, 720), (44, 1080), (66, 1080)])
    r.pecs(flap=[(0, 0), (10, 40), (44, 40), (48, -20), (66, 0)], sweep=[(0, 0), (10, -40), (44, -40), (48, 30), (66, 0)])
    r.dorsal(fold=[(0, 0), (10, -30), (44, -30), (66, 0)])
    r.root("loc", 2, [(0, 0), (10, 0.04), (44, 0.04), (48, 0.08), (56, 0), (66, 0)])
    r.finish()
    r.new("Win", 48, cyclic=True)
    r.pecs_sine(20, 20, 2, so=-10, fo=10)
    r.dorsal(fold=[(0, 0), (12, -30), (36, -30), (48, 0)])
    r.root("loc", 2, [(0, 0), (12, 0.03), (24, 0), (36, 0.03), (48, 0)])
    r.wave(2, 16, 2)
    r.finish()


def clips_catfish(r):
    W1 = ("barbel1.L", "barbel1.R")
    W2 = ("barbel2.L", "barbel2.R")

    def whisk(rot_x=None, rot_z=None, b=W1, mul=1.0):
        if rot_x:
            r.k(b[0], "rot", 0, rot_x, mul); r.k(b[1], "rot", 0, rot_x, mul)
        if rot_z:
            r.k(b[0], "rot", 2, rot_z, mul); r.k(b[1], "rot", 2, rot_z, -mul)

    def whisk_sine(amp, cycles, phase=0, f0=0, f1=None):
        for b in W1:
            r.sine(b, "rot", 0, amp, cycles, phase, 0, f0, f1)
        for b in W2:
            r.sine(b, "rot", 0, amp * 0.8, cycles, phase - 60, 0, f0, f1)

    shared(r, idle=lambda r: whisk_sine(8, 2), walk=lambda r: whisk_sine(12, 2))
    r.new("Light", 12)
    whisk(rot_x=[(0, 0), (3, 30), (5, -30), (8, -10), (12, 0)], rot_z=[(0, 0), (3, 30), (5, -45), (8, -20), (12, 0)])
    whisk(rot_x=[(0, 0), (3, 20), (5, -30), (8, -10), (12, 0)], b=W2)
    r.head(2, [(0, 0), (3, -8), (5, 10), (12, 0)])
    r.root("loc", 1, [(0, 0), (5, -0.04), (12, 0)])
    r.finish()
    r.new("Heavy", 24)
    r.jaw([(0, 0), (7, 50), (9, 52), (11, 0), (24, 0)])
    r.head(0, [(0, 0), (7, 14), (10, -8), (24, 0)])
    r.root("loc", 1, [(0, 0), (7, 0.04), (10, -0.12), (14, -0.08), (24, 0)])
    r.tail(2, [(0, 0), (7, -26), (10, 30), (14, -10), (24, 0)])
    whisk(rot_x=[(0, 0), (7, 30), (10, -20), (24, 0)])
    r.finish()
    g_lowbite(r, L=14, lunge=0.07, jaw_open=34)
    g_divebite(r)
    g_toss(r)
    r.new("Quake", 30)
    r.root("rot", 0, [(0, 0), (7, -28), (11, 14), (14, 8), (30, 0)])
    r.root("loc", 2, [(0, 0), (7, 0.10), (11, -0.03), (14, 0), (30, 0)])
    r.tail(0, [(0, 0), (7, 20), (11, -16), (30, 0)])
    whisk(rot_x=[(0, 0), (7, 30), (11, -30), (16, 10), (30, 0)])
    r.pecs(flap=[(0, 0), (7, 40), (11, -30), (30, 0)])
    r.finish()
    r.new("Mud", 26)
    r.root("rot", 0, [(0, 0), (6, 14), (11, -22), (16, -10), (26, 0)])
    r.head(0, [(0, 0), (6, -10), (11, 20), (26, 0)])
    r.jaw([(0, 0), (6, 10), (10, 45), (14, 20), (26, 0)])
    whisk(rot_x=[(0, 0), (6, -20), (11, 40), (26, 0)])
    r.finish()
    r.new("Super", 70)
    rx, lz = [(0, 0)], [(0, 0)]
    for s in (20, 36, 54):
        rx += [(s - 8, -30), (s, 14), (s + 4, 6)]
        lz += [(s - 8, 0.12), (s, -0.03), (s + 4, 0)]
    r.root("rot", 0, rx + [(70, 0)])
    r.root("loc", 2, lz + [(70, 0)])
    r.root("loc", 0, [(0, 0), (4, 0.01), (6, -0.01), (8, 0.01), (10, -0.01), (12, 0)])
    whisk_sine(30, 8, 0, f0=0, f1=62)
    r.tail(0, [(0, 0), (12, 20), (20, -16), (28, 20), (36, -16), (46, 20), (54, -20), (70, 0)])
    r.jaw([(0, 0), (12, 30), (54, 40), (60, 0), (70, 0)])
    r.finish()
    r.new("Win", 48, cyclic=True)
    whisk_sine(24, 2)
    r.root("loc", 2, [(0, 0), (12, 0.03), (24, 0), (36, 0.03), (48, 0)])
    r.wave(2, 20, 2)
    r.jaw([(0, 0), (8, 20), (16, 0), (48, 0)])
    r.finish()


def add_puffer_markers():
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.data.edit_bones
    def mk(name, head, tail, parent):
        if name in eb:
            return
        b = eb.new(name)
        b.head, b.tail = Vector(head), Vector(tail)
        b.align_roll(Vector((0, 0, 1)))
        b.parent = eb[parent]
        b.use_deform = False
    mk("mouth_tip", (0, -0.50, 0.01), (0, -0.56, 0.01), "body")
    mk("tail_tip", (0, 0.47, 0.0), (0, 0.52, 0.0), "tail_fin")
    mk("fin_tip.L", (0.42, -0.262, 0.035), (0.47, -0.262, 0.035), "fin_pectoral.L")
    mk("fin_tip.R", (-0.42, -0.262, 0.035), (-0.47, -0.262, 0.035), "fin_pectoral.R")
    bpy.ops.object.mode_set(mode='OBJECT')


def export(path):
    r.reset()
    arm.animation_data.action = bpy.data.actions["Idle"]
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    kw = dict(filepath=os.path.abspath(path), export_format='GLB', export_animations=True,
              export_animation_mode='ACTIONS', export_force_sampling=True, export_frame_step=1,
              export_reset_pose_bones=True, export_skins=True, export_apply=False, export_yup=True)
    try:
        bpy.ops.export_scene.gltf(export_vertex_color='MATERIAL', **kw)
    except TypeError:
        bpy.ops.export_scene.gltf(**kw)


if FISH == "puffer":
    add_puffer_markers()
CLIPS = {"puffer": clips_puffer, "shark": clips_shark, "marlin": clips_marlin, "eel": clips_eel,
         "angler": clips_angler, "piranha": clips_piranha, "flyfish": clips_flyfish, "mola": clips_mola,
         "lionfish": clips_lionfish, "catfish": clips_catfish}


def clips_kit(r):
    base, extra, want = KITS[r.fish]
    if extra:
        CLIPS[extra](r)
    keep = set(want)
    n0 = len(r.made)
    CLIPS[base](r)
    keep |= {a.name for a in r.made[n0:]}
    for a in list(bpy.data.actions):   # drop what the extra fish made but this one does not use
        if a.name not in keep:
            bpy.data.actions.remove(a)
    nla = arm.animation_data.nla_tracks   # one muted track per action left
    for tr in list(nla):
        nla.remove(tr)
    for a in bpy.data.actions:
        tr = nla.new()
        tr.name = a.name
        tr.strips.new(a.name, 0, a)
        tr.mute = True


def clips_archer(r):
    """テッポウウオだけの動き：水鉄砲（口を上に向けてためて、ぷっと吹く）と、続けて撃つ超必殺。"""
    r.new("Spit", 26)
    r.root("loc", 1, [(0, 0), (5, 0.05), (8, -0.05), (14, 0), (26, 0)])
    r.head(0, [(0, 0), (5, 14), (8, 6), (14, 4), (26, 0)])
    r.jaw([(0, 0), (5, 6), (8, 30), (13, 20), (20, 0)])
    r.pecs(flap=[(0, 0), (5, 20), (8, -10), (26, 0)], sweep=[(0, 0), (8, 20), (26, 0)])
    r.tail(2, [(0, 0), (6, -14), (9, 12), (16, -4), (26, 0)])
    r.dorsal(fold=[(0, 0), (8, -10), (26, 0)])
    r.finish()
    r.new("Barrage", 60)
    r.root("loc", 1, [(0, 0), (6, 0.05), (54, 0.05), (60, 0)])
    r.head(0, [(0, 0), (6, 10), (54, 10), (60, 0)])
    r.jaw_sine(22, 8, f0=8, f1=52)
    r.jaw([(0, 0), (6, 10), (54, 10), (60, 0)])
    r.pecs_sine(20, 18, 8, f0=6, f1=54)
    r.tail_sine(2, 10, 8, f0=6, f1=54)
    r.finish()
    r.new("Splash", 24)
    r.root("rot", 0, [(0, 0), (5, 12), (10, -18), (16, -10), (24, 0)])
    r.head(0, [(0, 0), (5, 10), (10, -16), (24, 0)])
    r.jaw([(0, 0), (8, 18), (14, 10), (24, 0)])
    r.tail(0, [(0, 0), (6, -14), (10, 18), (24, 0)])
    r.finish()


r = Rig(FISH)
if FISH in KITS:
    clips_kit(r)
    if FISH == "archer":
        clips_archer(r)
else:
  {"puffer": clips_puffer, "shark": clips_shark, "marlin": clips_marlin, "eel": clips_eel,
 "angler": clips_angler, "piranha": clips_piranha, "flyfish": clips_flyfish, "mola": clips_mola,
 "lionfish": clips_lionfish, "catfish": clips_catfish}[FISH](r)
for a in bpy.data.actions:
    a.use_fake_user = True
print("clips:", sorted((a.name, round(a.frame_range[1] / 30, 2)) for a in bpy.data.actions))
r.reset()
arm.animation_data.action = bpy.data.actions["Idle"]
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(OUT), compress=True)
export(GLB)
print("exported", GLB, round(os.path.getsize(GLB) / 1e6, 2), "MB")
