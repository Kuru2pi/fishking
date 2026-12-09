"""Put a downloaded fish model on an existing fight rig (bones + clips stay as they are).

usage: blender -b <fish>_anim.blend --python swapmesh.py -- <new.glb> <out.glb> [pose=rest|Idle] [fit=y|yz] [tris=26000] [tex=1024]

  1. the old (procedural) mesh is posed (rest, or the first frame of a clip) and kept as the weight source
  2. the new model is imported (glTF: head +z, up +y -> Blender head -Y, up +Z, the same way the rigs face),
     scaled and moved onto the old mesh's bounding box
  3. bone weights are copied from the nearest point of the old mesh (Data Transfer), smoothed and normalised
  4. if the old mesh was posed, the new mesh is un-skinned back to the rest pose (inverse of the blended bone matrices)
  5. decimated, textures shrunk, bound to the armature, exported with every clip (same settings as fightanim.py)
"""
import bpy, sys, os, math
from mathutils import Vector, Matrix

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT = argv[0], argv[1]
opt = dict(a.split("=") for a in argv[2:])
POSE = opt.get("pose", "rest")
FIT = opt.get("fit", "y")
TRIS = int(opt.get("tris", 26000))
TEX = int(opt.get("tex", 1024))
ROTZ = float(opt.get("rotz", 0))

old = next(o for o in bpy.data.objects if o.type == 'MESH' and o.find_armature())
arm = old.find_armature()
for o in list(bpy.data.objects):
    if o.type in ('CAMERA', 'LIGHT'):
        bpy.data.objects.remove(o)
scene = bpy.context.scene

# ---------------------------------------------------------------- 1. weight source in the binding pose
for pb in arm.pose.bones:
    pb.location = (0, 0, 0); pb.rotation_quaternion = (1, 0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.scale = (1, 1, 1)
if arm.animation_data is None:
    arm.animation_data_create()
if POSE == "rest":
    arm.animation_data.action = None
else:
    arm.animation_data.action = bpy.data.actions[POSE]
scene.frame_set(int(opt.get("frame", 0)))
bpy.context.view_layer.update()

bpy.ops.object.select_all(action='DESELECT')
src = old.copy(); src.data = old.data.copy(); src.name = "weight_src"; scene.collection.objects.link(src)
bpy.context.view_layer.objects.active = src; src.select_set(True)
for m in list(src.modifiers):
    if m.type == 'ARMATURE':
        bpy.ops.object.modifier_apply(modifier=m.name)
    else:
        src.modifiers.remove(m)
src.parent = None; src.matrix_world = old.matrix_world.copy()
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)


def bbox(o):
    vs = [o.matrix_world @ v.co for v in o.data.vertices]
    mn = Vector([min(v[i] for v in vs) for i in range(3)]); mx = Vector([max(v[i] for v in vs) for i in range(3)])
    return mn, mx


# ---------------------------------------------------------------- 2. the new model
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=os.path.abspath(SRC))
new = [o for o in bpy.data.objects if o not in before and o.type == 'MESH']
bpy.ops.object.select_all(action='DESELECT')
for o in new:
    o.select_set(True)
bpy.context.view_layer.objects.active = new[0]
if len(new) > 1:
    bpy.ops.object.join()
nob = bpy.context.view_layer.objects.active
for o in [o for o in bpy.data.objects if o not in before and o != nob]:
    bpy.data.objects.remove(o)
nob.parent = None
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
if ROTZ:
    nob.rotation_euler = (0, 0, math.radians(ROTZ)); bpy.ops.object.transform_apply(rotation=True)


def unbend(ob, plane="yz"):
    """A long fish modelled in a curve: lay it out straight along -Y, head first, back up (+Z).
    plane "yz": the curve is in the side plane; "xy": it lies coiled flat (seen from above).
    Distance along the body comes from walking the surface (Dijkstra) from one end to the other; the thicker end is
    the head. A centre line is the mean of each distance band; every vertex keeps its offset from that line
    in the line's own frame. The result is never mirrored (the faces keep facing out)."""
    import heapq
    A, Bx, Cx = (1, 2, 0) if plane == "yz" else (0, 1, 2)   # in-plane axes a, b and the axis across the plane
    me = ob.data; V = [v.co.copy() for v in me.vertices]; n = len(V)
    P2 = lambda v: (v[A], v[Bx])
    key = {}; canon = [key.setdefault((round(v.x * 2e4), round(v.y * 2e4), round(v.z * 2e4)), i) for i, v in enumerate(V)]
    nb = [[] for _ in range(n)]
    for e in me.edges:
        a, b = canon[e.vertices[0]], canon[e.vertices[1]]; w = (V[a] - V[b]).length; nb[a].append((b, w)); nb[b].append((a, w))
    comp = [-1] * n; sizes = []
    for i in range(n):
        if canon[i] != i or comp[i] >= 0:
            continue
        st = [i]; comp[i] = len(sizes); c = 0
        while st:
            u = st.pop(); c += 1
            for j, _ in nb[u]:
                if comp[j] < 0:
                    comp[j] = comp[i]; st.append(j)
        sizes.append(c)
    big = max(range(len(sizes)), key=lambda c: sizes[c])
    body = [i for i in range(n) if canon[i] == i and comp[i] == big]
    print("body piece", sizes[big], "of", len(sizes), "pieces")

    def dij(s0):
        d = [math.inf] * n; d[s0] = 0; h = [(0, s0)]
        while h:
            x, i = heapq.heappop(h)
            if x > d[i]:
                continue
            for j, w in nb[i]:
                if x + w < d[j]:
                    d[j] = x + w; heapq.heappush(h, (x + w, j))
        return d
    d0 = dij(body[0]); e1 = max(body, key=lambda i: d0[i])
    d1 = dij(e1); e2 = max(body, key=lambda i: d1[i]); D = d1[e2]
    # which end is the head: the one whose first 12 % is thicker (mean distance from that band's centre)

    def thick(near):
        band = [i for i in body if (d1[i] if near else D - d1[i]) < D * 0.12]
        c = sum((V[i] for i in band), Vector()) / len(band)
        return sum((V[i] - c).length for i in band) / len(band)
    tail_first = thick(True) < thick(False)   # walk from the tail to the head
    dist = [(d1[canon[i]] if tail_first else D - d1[canon[i]]) for i in range(n)]
    NB = 90; bins = [[] for _ in range(NB)]
    for i in body:
        if dist[i] < math.inf:
            bins[min(NB - 1, int(dist[i] / D * NB))].append(i)
    C = [sum((Vector((V[i][A], V[i][Bx], 0)) for i in b), Vector()) / len(b) for b in bins if b]
    for _ in range(6):
        C = [C[0]] + [(C[k - 1] + C[k] * 2 + C[k + 1]) / 4 for k in range(1, len(C) - 1)] + [C[-1]]
    tail = e1 if tail_first else e2; head = e2 if tail_first else e1
    C[0] = Vector((V[tail][A], V[tail][Bx], 0)); C[-1] = Vector((V[head][A], V[head][Bx], 0))
    S = [0.0]
    for k in range(1, len(C)):
        S.append(S[-1] + (C[k] - C[k - 1]).length)
    T = [(C[min(k + 1, len(C) - 1)] - C[max(k - 1, 0)]).normalized() for k in range(len(C))]
    N = [Vector((-t.y, t.x, 0)) for t in T]   # T turned +90 deg in the plane
    sg = 1
    if plane == "yz" and N[-1].y < 0:   # side plane: N must be "up" (+Z, the 2nd in-plane axis) at the head
        sg = -1
    N = [x * sg for x in N]
    out = [None] * n
    for i in range(n):
        p = Vector((V[i][A], V[i][Bx], 0)); acr = V[i][Cx]
        dv = dist[i] if dist[i] < math.inf else None
        if dv is None:   # loose parts (eyes, fins): nearest line point anywhere
            rng = range(len(C) - 1)
        else:
            k0 = min(len(C) - 2, int(dv / D * (len(C) - 1))); rng = range(max(0, k0 - 8), min(len(C) - 1, k0 + 9))
        best = None
        for k in rng:
            a, b = C[k], C[k + 1]; ab = b - a
            t = max(0, min(1, (p - a).dot(ab) / max(ab.length_squared, 1e-12))); q = a + ab * t
            dd = (p - q).length
            if best is None or dd < best[0]:
                best = (dd, k, t, q)
        _, k, t, q = best
        s = S[k] + (S[k + 1] - S[k]) * t
        tt = (T[k] * (1 - t) + T[k + 1] * t).normalized(); nn = (N[k] * (1 - t) + N[k + 1] * t).normalized()
        u = s + (p - q).dot(tt); w = (p - q).dot(nn)
        # frame (T, N, across) -> (-Y, ...): orientation kept by choosing the sign of the "across" axis
        if plane == "yz":
            out[i] = Vector((acr * -sg, -u, w))          # N -> +Z (up), across -> X
        else:
            out[i] = Vector((w, -u, acr))                # N -> +X (side), across (height) -> Z
    for i, v in enumerate(me.vertices):
        v.co = out[i]
    me.update()
    print("unbent", plane, ": length", round(S[-1], 3), "head first" if not tail_first else "tail first")


if opt.get("unbend"):
    unbend(nob, opt["unbend"])
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
omn, omx = bbox(src); nmn, nmx = bbox(nob)
od, nd = omx - omn, nmx - nmn
k = od.y / nd.y if FIT == "y" else math.sqrt((od.y / nd.y) * (od.z / nd.z))
oc, nc = (omn + omx) / 2, (nmn + nmx) / 2
nob.matrix_world = Matrix.Translation(oc) @ Matrix.Scale(k, 4) @ Matrix.Translation(-nc)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
print("fit k", round(k, 3), "old", [round(x, 3) for x in od], "new", [round(x * k, 3) for x in nd])

# electric eel colouring on an ordinary eel: dark grey-brown back, the pale belly turned yellow-orange
if opt.get("recolor") == "eel":
    import numpy as np
    for m in nob.data.materials:
        for nd in (m.node_tree.nodes if m and m.use_nodes else []):
            if nd.type == 'TEX_IMAGE' and nd.image and any(l.to_socket.name == 'Base Color' for o in nd.outputs for l in o.links):
                im = nd.image; px = np.array(im.pixels[:], dtype=np.float32).reshape(-1, 4)
                l = px[:, 0] * 0.3 + px[:, 1] * 0.59 + px[:, 2] * 0.11
                t = np.clip((l - 0.35) / 0.5, 0, 1); t = t * t * (3 - 2 * t)
                dark, belly = np.array([0.13, 0.12, 0.11]), np.array([0.40, 0.27, 0.14])
                col = dark[None] * (1 - t[:, None]) + belly[None] * t[:, None]
                px[:, :3] = np.clip(col * (0.6 + 0.5 * l[:, None]), 0, 1)
                im.pixels[:] = px.ravel(); im.pack(); print("recoloured", im.name, im.size[:])

# decimate first (fewer vertices to weight and un-skin)
tris = sum(len(p.vertices) - 2 for p in nob.data.polygons)
if tris > TRIS:
    d = nob.modifiers.new("dec", 'DECIMATE'); d.ratio = TRIS / tris
    bpy.ops.object.modifier_apply(modifier=d.name)
print("tris", tris, "->", sum(len(p.vertices) - 2 for p in nob.data.polygons))

# ---------------------------------------------------------------- 3. weights from the nearest point of the old mesh
for vg in src.vertex_groups:
    nob.vertex_groups.new(name=vg.name)
dt = nob.modifiers.new("dt", 'DATA_TRANSFER')
dt.object = src; dt.use_vert_data = True; dt.data_types_verts = {'VGROUP_WEIGHTS'}
dt.vert_mapping = 'POLYINTERP_NEAREST'; dt.layers_vgroup_select_src = 'ALL'; dt.layers_vgroup_select_dst = 'NAME'
bpy.ops.object.modifier_apply(modifier=dt.name)
bpy.ops.object.mode_set(mode='WEIGHT_PAINT')
bpy.ops.object.vertex_group_smooth(group_select_mode='ALL', factor=0.5, repeat=int(opt.get("smooth", 3)))
bpy.ops.object.vertex_group_normalize_all(lock_active=False)
bpy.ops.object.mode_set(mode='OBJECT')
bones = {b.name for b in arm.data.bones}
for vg in list(nob.vertex_groups):
    if vg.name not in bones:
        nob.vertex_groups.remove(vg)

# ---------------------------------------------------------------- 4. back to the rest pose
if POSE != "rest":
    aw = arm.matrix_world; awi = aw.inverted()
    S = {pb.name: aw @ pb.matrix @ arm.data.bones[pb.name].matrix_local.inverted() @ awi for pb in arm.pose.bones}
    names = {vg.index: vg.name for vg in nob.vertex_groups}
    for v in nob.data.vertices:
        M = Matrix(((0, 0, 0, 0), (0, 0, 0, 0), (0, 0, 0, 0), (0, 0, 0, 0))); tw = 0
        for g in v.groups:
            n = names.get(g.group)
            if n in S and g.weight > 0:
                M = M + S[n] * g.weight; tw += g.weight
        if tw > 0:
            M = M * (1 / tw)
            v.co = M.inverted_safe() @ v.co
    nob.data.update()

# ---------------------------------------------------------------- 5. bind, tidy, export
bpy.data.objects.remove(src); bpy.data.objects.remove(old)
nob.name = arm.name.replace("_rig", "") or "fish"
nob.parent = arm; nob.matrix_parent_inverse = arm.matrix_world.inverted()
am = nob.modifiers.new("Armature", 'ARMATURE'); am.object = arm
for p in nob.data.polygons:
    p.use_smooth = True
for img in bpy.data.images:
    if img.size[0] > TEX:
        img.scale(TEX, int(img.size[1] * TEX / img.size[0]))
        img.pack()
for m in nob.data.materials:
    if m and m.use_nodes:
        b = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if b:
            m.name = nob.name + "_skin"
for pbn in arm.pose.bones:
    pbn.location = (0, 0, 0); pbn.rotation_quaternion = (1, 0, 0, 0); pbn.rotation_euler = (0, 0, 0); pbn.scale = (1, 1, 1)
if "Idle" in bpy.data.actions:
    arm.animation_data.action = bpy.data.actions["Idle"]
kw = dict(filepath=os.path.abspath(OUT), export_format='GLB', export_animations=True,
          export_animation_mode='ACTIONS', export_force_sampling=True, export_frame_step=1,
          export_reset_pose_bones=True, export_skins=True, export_apply=False, export_yup=True,
          export_image_format='JPEG')
try:
    bpy.ops.export_scene.gltf(**kw)
except TypeError:
    kw.pop('export_image_format'); bpy.ops.export_scene.gltf(**kw)
print("exported", OUT, round(os.path.getsize(OUT) / 1e6, 2), "MB")
if opt.get("save"):
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(opt["save"]), copy=True)
