"""Replace the pufferfish mesh in its fight rig with a procedural faceted mesh (same style as fishgen.py).

usage: blender -b pufferfish_fight_anim.blend --python pufferproc.py -- <fishgen_dir> <out.blend> <out.glb> [still_dir]
Bones of the existing rig: body, tail_base, tail_fin, fin_dorsal, fin_pectoral.L/.R, jaw (all clips are kept).
"""
import bpy, bmesh, math, sys, os, random
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
sys.path.insert(0, argv[0])
OUT, GLB = argv[1], argv[2]
STILLS = argv[3] if len(argv) > 3 else None
import fishgen as F  # noqa: E402  (argv after "--" satisfies its module-level parsing)

rng = random.Random(11)
hexc, mixc, ss, jit = F.hexc, F.mixc, F.ss, F.jit

# v6：本物のハリセンボン（ネズミフグ）に近い色。背は黄土色、黒い斑点、腹は白（紫の版は 旧版/pufferproc_v5.py）
TOP, SIDE, BELLY = hexc('#7a6844'), hexc('#bfa97a'), hexc('#f1ece0')
SPOT, SPINE, SPINE_T = hexc('#3a2f22'), hexc('#e6dcc6'), hexc('#a88f66')
FIN0, FIN1 = hexc('#a08a5e'), hexc('#e0d3b4')
LIP, EYE_W, EYE_I, EYE_P = hexc('#c8ad86'), hexc('#4f5a34'), hexc('#b9862e'), hexc('#0e0b0c')

prof = F.Profile(
    w=[(-0.47, 0.0), (-0.455, 0.07), (-0.40, 0.2), (-0.28, 0.31), (-0.10, 0.355), (0.06, 0.34), (0.18, 0.25),
       (0.26, 0.12), (0.30, 0.055), (0.32, 0.0)],
    h=[(-0.47, 0.0), (-0.455, 0.075), (-0.40, 0.21), (-0.28, 0.32), (-0.10, 0.36), (0.06, 0.345), (0.18, 0.26),
       (0.26, 0.13), (0.30, 0.06), (0.32, 0.0)],
    cz=[(-0.47, -0.02), (-0.2, 0.0), (0.32, 0.0)], n=2.0, belly=0.95)
spots = [(rng.uniform(-0.38, 0.22), rng.uniform(-0.2, 1.0), rng.uniform(-1, 1)) for _ in range(0)]


def body_w(p):
    w = {"body": 1 - ss(0.16, 0.26, p.y), "tail_base": ss(0.16, 0.26, p.y)}
    if p.y < -0.38 and p.z < -0.005:
        t = ss(-0.38, -0.44, p.y)
        w = {"body": w["body"] * (1 - t), "jaw": t}
    return {k: v for k, v in w.items() if v > 1e-4}


def col(p):
    rel, w = prof.rel(p)
    c = mixc(BELLY, SIDE, ss(-0.55, -0.05, rel))
    c = mixc(c, TOP, ss(0.15, 0.85, rel))
    side = p.x / max(w, 1e-3)
    for sy, sr, sx in spots:
        if abs(p.y - sy) < 0.018 and abs(rel - sr) < 0.06 and (abs(side - sx) < 0.5 or rel > 0.8):
            c = mixc(c, SPOT, 0.75)
    return c


mb = F.MB()
ys = F.ys_dense((-0.47, -0.40, 3), (-0.40, 0.18, 12), (0.18, 0.32, 4))
rings = [prof.ring(y, 22) for y in ys]
F.loft(mb, rings, col, body_w, noise=0.006)

# lips (upper = body, lower = jaw)
for z, bone in ((0.035, "body"), (-0.04, "jaw")):
    F.ico(mb, (0, -0.462, z), 0.062, LIP, {bone: 1}, sub=1, scale=(1.3, 0.8, 0.66))
for k in range(46):
    y = rng.uniform(-0.36, 0.16); th = rng.uniform(0.15, 2.99) * (1 if k % 2 else 1)
    w_, h_, cz_ = prof.at(y); sx = 1 if k % 2 else -1
    p = Vector((sx * w_ * math.cos(th) * 0.995, y, cz_ + h_ * math.sin(th) * 0.995))
    if (p - Vector((0.262 * sx, -0.28, 0.12))).length < 0.13: continue
    F.ico(mb, p, 0.016, SPOT, body_w(p), sub=1, scale=(1, 1, 1), jitter=0.01)

# eyes
for sx in (1, -1):
    c = Vector((0.262 * sx, -0.28, 0.12))
    F.ico(mb, c, 0.092, EYE_W, {"body": 1}, sub=1, scale=(0.62, 1, 1))
    F.ico(mb, c + Vector((0.03 * sx, -0.012, 0.0)), 0.064, EYE_I, {"body": 1}, sub=1, scale=(0.45, 1, 1))
    F.ico(mb, c + Vector((0.048 * sx, -0.016, 0.0)), 0.038, EYE_P, {"body": 1}, sub=1, scale=(0.4, 1, 1))
    F.ico(mb, c + Vector((0.058 * sx, -0.035, 0.03)), 0.013, (1, 1, 1), {"body": 1}, sub=1)

# spines: short cones along the surface normal, avoiding eyes and lips
cand = []
for i in range(1, len(ys) - 2):
    y = ys[i]
    if y < -0.42 or y > 0.2:
        continue
    w, h, cz = prof.at(y)
    if i % 2:
        continue
    for k in range(13):
        th = 2 * math.pi * (k + 0.5 * (i % 4 == 0)) / 13
        p = Vector((w * math.cos(th), y, cz + h * math.sin(th) * (0.95 if math.sin(th) < 0 else 1)))
        if (p - Vector((0.262 * (1 if p.x > 0 else -1), -0.28, 0.12))).length < 0.15:
            continue
        if y < -0.36 and abs(p.z) < 0.09:
            continue
        cand.append(p)
for p in cand:
    rel, w = prof.rel(p)
    n = Vector((p.x, 0.0, p.z - prof.at(p.y)[2])).normalized() * 0.8 + Vector((0, 0.45, 0))
    n.normalize()
    hgt = 0.04 + 0.025 * rng.random()
    base = p - n * 0.006
    F.tooth(mb, base, n, hgt, 0.013, mixc(SPINE, SPINE_T, rng.random() * 0.5), body_w(p))


def fin_col(u, v, far):
    t = math.hypot(u, v) / far
    ray = 0.5 + 0.5 * math.cos(math.atan2(v, u) * 16)
    return mixc(mixc(FIN0, FIN1, ss(0.2, 1.0, t)), FIN0, 0.25 * ray)


# tail fin: fan behind the body
F.fin(mb, (0, 0.28, 0.0), (0, 1, 0), (0, 0, 1),
      [(0.0, 0.05), (0.08, 0.16), (0.18, 0.2), (0.21, 0.08), (0.19, -0.0), (0.21, -0.08), (0.18, -0.2), (0.08, -0.16),
       (0.0, -0.05)],
      0.025, FIN0, FIN1, lambda p, u, v: {"tail_base": 1 - ss(0.0, 0.06, u), "tail_fin": ss(0.0, 0.06, u)},
      center=(0.03, 0.0), col_fn=fin_col)
# dorsal and anal fins
F.fin(mb, (0, 0.02, 0.3), (0, 1, 0), (0, 0, 1),
      [(-0.06, 0.0), (0.0, 0.1), (0.09, 0.13), (0.14, 0.06), (0.13, -0.02)], 0.02, FIN0, FIN1,
      lambda p, u, v: {"fin_dorsal": 1}, center=(0.04, 0.02), col_fn=fin_col)
F.fin(mb, (0, 0.04, -0.29), (0, 1, 0), (0, 0, -1),
      [(-0.05, 0.0), (0.0, 0.08), (0.08, 0.1), (0.12, 0.04), (0.11, -0.02)], 0.02, FIN0, FIN1,
      lambda p, u, v: {"body": 1}, center=(0.04, 0.02), col_fn=fin_col)
# pectoral fins (small fans behind the eyes)
for sx, bone in ((1, "fin_pectoral.L"), (-1, "fin_pectoral.R")):
    F.fin(mb, (0.27 * sx, -0.2, 0.02), (sx, 0.55, 0), (0, 0, 1),
          [(0.0, 0.04), (0.06, 0.09), (0.14, 0.08), (0.17, 0.0), (0.14, -0.07), (0.06, -0.07), (0.0, -0.03)],
          0.018, FIN0, FIN1, lambda p, u, v, b=bone: {b: 1}, center=(0.03, 0.0), col_fn=fin_col)

# ------------------------------------------------------------------ swap the mesh into the rig
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
old = next(o for o in bpy.data.objects if o.type == 'MESH')
for tr in (arm.animation_data.nla_tracks if arm.animation_data else []):
    tr.mute = True
me = bpy.data.meshes.new("Pufferfish")
me.from_pydata(mb.v, [], mb.f)
me.update()
bm = bmesh.new(); bm.from_mesh(me)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
bm.to_mesh(me); bm.free()
skin = bpy.data.materials.new("puffer_skin")
skin.use_nodes = True
nt = skin.node_tree
bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = "Col"
nt.links.new(vc.outputs['Color'], bsdf.inputs['Base Color'])
bsdf.inputs['Roughness'].default_value = 0.55
if "Specular IOR Level" in bsdf.inputs:
    bsdf.inputs["Specular IOR Level"].default_value = 0.35
me.materials.append(skin)
ca = me.color_attributes.new("Col", 'BYTE_COLOR', 'CORNER')
for p in me.polygons:
    p.use_smooth = False
    c = mb.c[p.index]
    for li in p.loop_indices:
        ca.data[li].color_srgb = (c[0], c[1], c[2], 1.0)
me.color_attributes.active_color = ca
name = old.name
bpy.data.objects.remove(old)
ob = bpy.data.objects.new(name, me)
bpy.context.scene.collection.objects.link(ob)
groups = {}
for i, w in enumerate(mb.w):
    tot = sum(w.values()) or 1
    for g, val in w.items():
        if g not in groups:
            groups[g] = ob.vertex_groups.new(name=g)
        groups[g].add([i], val / tot, 'REPLACE')
assert all(g in arm.data.bones for g in groups), groups.keys()
ob.parent = arm
mod = ob.modifiers.new("Armature", 'ARMATURE'); mod.object = arm
for img in list(bpy.data.images):
    bpy.data.images.remove(img)
print("verts", len(mb.v), "faces", len(mb.f))

if STILLS:
    F.stills(ob, STILLS, "puffer")
for a in bpy.data.actions:
    a.use_fake_user = True
for pb in arm.pose.bones:
    pb.location = (0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.scale = (1, 1, 1)
arm.animation_data.action = bpy.data.actions["Idle"]
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(OUT), compress=True)
bpy.ops.export_scene.gltf(filepath=os.path.abspath(GLB), export_format='GLB', export_animations=True,
                          export_animation_mode='ACTIONS', export_force_sampling=True, export_frame_step=1,
                          export_reset_pose_bones=True, export_skins=True, export_apply=False, export_yup=True)
print("exported", GLB, round(os.path.getsize(GLB) / 1e6, 2), "MB")
