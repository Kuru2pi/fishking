"""Swap the procedural mesh of an animated fish for a Meshy-generated mesh, keeping the rig and every clip.

usage: blender -b <id>_anim.blend --python retarget.py -- <meshy.glb> <out_anim.blend> <out.glb> [still.png] [tex_px]

1. import the Meshy GLB, join its parts, turn its long axis onto Blender Y (nose -Y, the convention of fishgen.py);
   the nose direction is the one of the two that lies closer to the procedural mesh
2. scale uniformly to the procedural length and centre it on the procedural body
3. skin weights: every Meshy vertex takes the barycentric blend of the weights of the nearest point on the
   procedural surface (so the existing bones and clips drive it unchanged)
4. textures are downsized (default 1024 px) and exported as JPEG to keep the single-file game small
"""
import bpy, bmesh, math, sys, os
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
from mathutils.interpolate import poly_3d_calc

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT, GLB = argv[0], argv[1], argv[2]
STILL = argv[3] if len(argv) > 3 and argv[3] != "-" else None
TEX = int(argv[4]) if len(argv) > 4 else 1024
SMOOTH = int(argv[5]) if len(argv) > 5 else 2

arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
old = next(o for o in bpy.data.objects if o.type == 'MESH')
for tr in arm.animation_data.nla_tracks:
    tr.mute = True
act0 = arm.animation_data.action
arm.animation_data.action = None
for pb in arm.pose.bones:
    pb.location = (0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.scale = (1, 1, 1)
bpy.context.view_layer.update()

# ---------------------------------------------------------------- import + join
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=os.path.abspath(SRC))
new = [o for o in bpy.data.objects if o not in before]
meshes = [o for o in new if o.type == 'MESH']
bpy.ops.object.select_all(action='DESELECT')
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
if len(meshes) > 1:
    bpy.ops.object.join()
ob = bpy.context.view_layer.objects.active
mw = ob.matrix_world.copy()
ob.parent = None
ob.matrix_world = mw
for o in new:
    if o != ob and o.name in bpy.data.objects:
        bpy.data.objects.remove(o)
ob.data.transform(ob.matrix_world)
ob.matrix_world = Matrix.Identity(4)
for m in ob.modifiers:
    ob.modifiers.remove(m)
ob.name = old.name + "_hd"


def verts(o):
    return [o.matrix_world @ v.co for v in o.data.vertices]


def bbox(pts):
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


P = verts(old)
plo, phi = bbox(P)
Q = [v.co.copy() for v in ob.data.vertices]
qlo, qhi = bbox(Q)
# long axis of the new mesh -> Y
ext = qhi - qlo
R = Matrix.Identity(3) if ext.y >= ext.x else Matrix.Rotation(math.radians(90), 3, 'Z')

bvh_old = BVHTree.FromObject(old, bpy.context.evaluated_depsgraph_get())


def place(k):
    M = Matrix.Rotation(math.pi / 2 * k, 3, 'Z')
    pts = [M @ q for q in Q]
    lo, hi = bbox(pts)
    s = (phi.y - plo.y) / (hi.y - lo.y)
    pc, qc = (plo + phi) / 2, (lo + hi) / 2
    pts = [(p - qc) * s + pc for p in pts]
    step = max(1, len(pts) // 600)
    err = sum((bvh_old.find_nearest(p)[0] - p).length for p in pts[::step])
    return err, M, s, qc, pc


best = min((place(k) for k in range(4)), key=lambda t: t[0])
_, M, s, qc, pc = best
T = Matrix.Translation(pc) @ Matrix.Scale(s, 4) @ Matrix.Translation(-qc) @ M.to_4x4()
ob.data.transform(T)
ob.data.update()
print("fit: scale %.3f  rot %s" % (s, [round(x, 2) for x in M.to_euler()]))

# ---------------------------------------------------------------- weights from the nearest procedural surface
names = [g.name for g in old.vertex_groups]
ow = [dict() for _ in old.data.vertices]
for v in old.data.vertices:
    for g in v.groups:
        ow[v.index][names[g.group]] = g.weight
bm = bmesh.new()
bm.from_mesh(old.data)
bm.transform(old.matrix_world)
bmesh.ops.triangulate(bm, faces=bm.faces[:])
bm.faces.ensure_lookup_table()
bvh = BVHTree.FromBMesh(bm)
groups = {n: ob.vertex_groups.new(name=n) for n in names}
vw = []
for v in ob.data.vertices:
    loc, nrm, fi, d = bvh.find_nearest(v.co)
    f = bm.faces[fi]
    cos = [x.co for x in f.verts]
    bw = poly_3d_calc(cos, loc)
    acc = {}
    for x, b in zip(f.verts, bw):
        for n, w in ow[x.index].items():
            acc[n] = acc.get(n, 0) + w * b
    tot = sum(acc.values()) or 1
    vw.append({n: w / tot for n, w in acc.items()})
bm.free()
# a little smoothing over the mesh so seams between bones (jaw / head) stretch over several faces
nbr = [[] for _ in ob.data.vertices]
for e in ob.data.edges:
    a_, b_ = e.vertices
    nbr[a_].append(b_); nbr[b_].append(a_)
for _ in range(SMOOTH):
    nw = []
    for i, w in enumerate(vw):
        if not nbr[i]:
            nw.append(w); continue
        acc = {n: x * 0.5 for n, x in w.items()}
        k = 0.5 / len(nbr[i])
        for j in nbr[i]:
            for n, x in vw[j].items():
                acc[n] = acc.get(n, 0) + x * k
        nw.append(acc)
    vw = nw
for i, w in enumerate(vw):
    tot = sum(w.values()) or 1
    for n, x in w.items():
        if x / tot > 1e-3:
            groups[n].add([i], x / tot, 'REPLACE')
# marker bones that sit on a thin part follow the new mesh: each moves to the far end of its part
MARKERS = {"lure_tip": "lure3", "dorsal_tip": "dorsal", "anal_tip": "anal"}  # whisk_tip stays: the Meshy whiskers are too thin to pick out by weight
moves = {}
for mk, part in MARKERS.items():
    if mk not in arm.data.bones or part not in groups:
        continue
    gi = groups[part].index
    base = arm.matrix_world @ arm.data.bones[part].head_local
    cand = [v.co.copy() for v in ob.data.vertices if any(g.group == gi and g.weight > 0.6 for g in v.groups)]
    if not cand:
        continue
    far = max(cand, key=lambda c: (c - base).length)
    near = [c for c in cand if (c - far).length < 0.06]
    moves[mk] = sum(near, Vector()) / len(near)
if moves:
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    for mk, cen in moves.items():
        eb = arm.data.edit_bones[mk]
        d = eb.tail - eb.head
        eb.head = cen
        eb.tail = cen + d
        print(mk, "->", tuple(round(x, 3) for x in cen))
    bpy.ops.object.mode_set(mode='OBJECT')

ob.parent = arm
mod = ob.modifiers.new("Armature", 'ARMATURE')
mod.object = arm
for p in ob.data.polygons:
    p.use_smooth = True
bpy.data.objects.remove(old)

# ---------------------------------------------------------------- smaller textures
for img in bpy.data.images:
    if img.size[0] > TEX:
        img.scale(TEX, TEX)
for mat in ob.data.materials:
    if mat and mat.use_nodes:
        b = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if b:
            b.inputs['Roughness'].default_value = 0.6
            if 'Metallic' in b.inputs and not b.inputs['Metallic'].is_linked:
                b.inputs['Metallic'].default_value = 0.0

arm.animation_data.action = bpy.data.actions.get("Idle") or act0
if STILL:
    scene = bpy.context.scene
    try:
        scene.render.engine = 'BLENDER_EEVEE_NEXT'
    except TypeError:
        scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x, scene.render.resolution_y = 900, 500
    scene.view_settings.view_transform = 'Standard'
    w = scene.world or bpy.data.worlds.new("w")
    scene.world = w
    w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs[0].default_value = (0.8, 0.86, 0.9, 1)
    bg.inputs[1].default_value = 1.0
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", 'SUN'))
    sun.data.energy = 3
    sun.rotation_euler = (math.radians(40), math.radians(-25), math.radians(20))
    scene.collection.objects.link(sun)
    cd = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam
    scene.frame_set(10)
    lo, hi = plo, phi
    c = (lo + hi) / 2
    size = max(hi.y - lo.y, (hi.z - lo.z) * 1.8)
    cd.type = 'ORTHO'
    cd.ortho_scale = size * 1.1
    cam.location = c + Vector((-1, 0, 0)) * size * 3
    cam.rotation_euler = (c - cam.location).to_track_quat('-Z', 'Y').to_euler()
    scene.render.filepath = os.path.abspath(STILL)
    bpy.ops.render.render(write_still=True)
    scene.collection.objects.unlink(cam)
    scene.collection.objects.unlink(sun)

for a in bpy.data.actions:
    a.use_fake_user = True
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(OUT), compress=True)
for pb in arm.pose.bones:
    pb.location = (0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.scale = (1, 1, 1)
arm.animation_data.action = bpy.data.actions["Idle"]
kw = dict(filepath=os.path.abspath(GLB), export_format='GLB', export_animations=True,
          export_animation_mode='ACTIONS', export_force_sampling=True, export_frame_step=1,
          export_reset_pose_bones=True, export_skins=True, export_apply=False, export_yup=True,
          export_image_format='JPEG')
try:
    bpy.ops.export_scene.gltf(export_jpeg_quality=85, **kw)
except TypeError:
    bpy.ops.export_scene.gltf(**kw)
print("exported", GLB, round(os.path.getsize(GLB) / 1e6, 2), "MB")
