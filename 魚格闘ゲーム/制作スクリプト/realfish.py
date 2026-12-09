"""Make a fight-ready fish look real: smooth body, smooth colour gradients, glossy eyes, UVs for scale bumps.

usage: blender -b <fish>_anim.blend --python realfish.py -- <out.glb> [level] [still.png]
Runs on the finished *_anim.blend (rig + clips are kept as they are).
  1. colours: each face corner takes the average of the neighbouring faces around that corner whose colour is close
     to its own (gradients melt, stripes / eyes / fin edges stay sharp).  Repeated a few times.
  2. Catmull-Clark subdivision applied under the armature (vertex groups and colours are interpolated).
  3. smooth shading by angle (thin fin edges stay crisp).
  4. UV = side projection (y along the body, z up) in model units, for the tiled scale normal map in the game.
  5. eye islands (small dark loose parts) get their own material "<name>_eye" so the game can make them glossy.
"""
import bpy, bmesh, math, sys, os
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
GLB = argv[0]
LEVEL = int(argv[1]) if len(argv) > 1 else 2
STILL = argv[2] if len(argv) > 2 else None

ob = next(o for o in bpy.data.objects if o.type == 'MESH' and o.find_armature())
arm = ob.find_armature()
me = ob.data
for o in list(bpy.data.objects):
    if o.type in ('CAMERA', 'LIGHT'):
        bpy.data.objects.remove(o)


def lin(c):
    return Vector(c[:3])


# ---------------------------------------------------------------- 1. colours
col = me.color_attributes["Col"]
bm = bmesh.new()
bm.from_mesh(me)
bm.faces.ensure_lookup_table()
lay = bm.loops.layers.color.get("Col") or bm.loops.layers.float_color.get("Col")
area = [f.calc_area() for f in bm.faces]
fcol = [sum((Vector(l[lay][:3]) for l in f.loops), Vector()) / len(f.loops) for f in bm.faces]
THR = 0.24
for it in range(5):
    new = {}
    for f in bm.faces:
        cf = fcol[f.index]
        for l in f.loops:
            acc, wsum = Vector(), 0.0
            for g in l.vert.link_faces:
                cg = fcol[g.index]
                if (cg - cf).length < THR:
                    w = area[g.index] + 1e-6
                    acc += cg * w
                    wsum += w
            new[(f.index, l.index)] = acc / wsum
    for f in bm.faces:
        for l in f.loops:
            c = new[(f.index, l.index)]
            l[lay] = (c.x, c.y, c.z, 1.0)
    fcol = [sum((Vector(l[lay][:3]) for l in f.loops), Vector()) / len(f.loops) for f in bm.faces]

# last pass: every corner mixes half-and-half with all faces around it, so band / stripe edges blur over one face
# instead of following the triangle edges (zigzag).  Loose parts (eyes, spines) are separate islands and stay apart.
new = {}
for f in bm.faces:
    for l in f.loops:
        acc, wsum = Vector(), 0.0
        for g in l.vert.link_faces:
            w = area[g.index] + 1e-6
            acc += fcol[g.index] * w
            wsum += w
        new[l.index] = Vector(l[lay][:3]) * 0.4 + (acc / wsum) * 0.6
for f in bm.faces:
    for l in f.loops:
        c = new[l.index]
        l[lay] = (c.x, c.y, c.z, 1.0)

# ---------------------------------------------------------------- 5. eyes (before subdivision: loose small dark parts)
eye_mat = bpy.data.materials.new(ob.name + "_eye")
eye_mat.use_nodes = True
pb = next(n for n in eye_mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
pb.inputs['Base Color'].default_value = (0.01, 0.01, 0.012, 1)
pb.inputs['Roughness'].default_value = 0.05
me.materials.append(eye_mat)
EYE = len(me.materials) - 1
seen, eyes, cand = set(), 0, []
L = max(v.co.y for v in bm.verts) - min(v.co.y for v in bm.verts)
y0 = min(v.co.y for v in bm.verts)
for f0 in bm.faces:
    if f0.index in seen:
        continue
    isl, stack = [], [f0]
    seen.add(f0.index)
    while stack:
        f = stack.pop()
        isl.append(f)
        for e in f.edges:
            for g in e.link_faces:
                if g.index not in seen:
                    seen.add(g.index)
                    stack.append(g)
    vs = {v for f in isl for v in f.verts}
    lo = Vector((min(v.co.x for v in vs), min(v.co.y for v in vs), min(v.co.z for v in vs)))
    hi = Vector((max(v.co.x for v in vs), max(v.co.y for v in vs), max(v.co.z for v in vs)))
    lum = min(sum(fcol[f.index]) / 3 for f in isl)
    if (hi - lo).length < 0.2 * L and len(isl) <= 400 and (lo.y + hi.y) / 2 < y0 + 0.4 * L and min(abs(lo.x), abs(hi.x)) > 0.004:
        cand.append((isl, (lo + hi) / 2, (hi - lo).length, lum))
dark = [c for c in cand if c[3] < 0.13]   # pupils; a ring counts when a pupil sits inside it
for isl, c, size, lum in cand:
    if lum < 0.13 or any((c - d[1]).length < 0.6 * size for d in dark):
        for f in isl:
            f.material_index = EYE
        eyes += 1
# small loose parts that are not eyes (spines, teeth, finlets) keep their points: crease their edges for the subdivision
cl = bm.edges.layers.float.get("crease_edge") or bm.edges.layers.float.new("crease_edge")
seen2, sharp = set(), 0
for f0 in bm.faces:
    if f0.index in seen2 or f0.material_index == EYE:
        continue
    isl, stack = [], [f0]
    seen2.add(f0.index)
    while stack:
        f = stack.pop()
        isl.append(f)
        for e in f.edges:
            for g in e.link_faces:
                if g.index not in seen2:
                    seen2.add(g.index)
                    stack.append(g)
    vs = {v for f in isl for v in f.verts}
    ext = max(max(v.co[i] for v in vs) - min(v.co[i] for v in vs) for i in range(3))
    dark_spot = sum(sum(fcol[f.index]) / 3 for f in isl) / len(isl) < 0.3
    if ext < 0.12 * L and len(isl) <= 24 and not dark_spot:
        for f in isl:
            for e in f.edges:
                e[cl] = 1.0
        sharp += 1
print("sharp parts", sharp)
bm.to_mesh(me)
bm.free()
print("eye parts", eyes)

# ---------------------------------------------------------------- 2. subdivision under the armature
bpy.context.view_layer.objects.active = ob
ob.select_set(True)
sub = ob.modifiers.new("Sub", 'SUBSURF')
sub.levels = sub.render_levels = LEVEL
sub.uv_smooth = 'PRESERVE_BOUNDARIES'
sub.boundary_smooth = 'PRESERVE_CORNERS'
while ob.modifiers[0] != sub:
    bpy.ops.object.modifier_move_up(modifier=sub.name)
bpy.ops.object.modifier_apply(modifier=sub.name)

# ---------------------------------------------------------------- 3. smooth shading by angle
try:
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(55), keep_sharp_edges=True)
except Exception as e:  # older API
    bpy.ops.object.shade_smooth()
    print("smooth fallback", e)
for m in list(ob.modifiers):   # 4.x may add a "Smooth by Angle" geometry-nodes modifier: apply it
    if m.type == 'NODES':
        while ob.modifiers[0] != m:
            bpy.ops.object.modifier_move_up(modifier=m.name)
        bpy.ops.object.modifier_apply(modifier=m.name)

# ---------------------------------------------------------------- 4. side-projection UVs (model units)
uv = me.uv_layers.new(name="UVMap")
for l in me.loops:
    co = me.vertices[l.vertex_index].co
    uv.data[l.index].uv = (co.y, co.z)

# body material: a little glossier (the game swaps it for its own wet material anyway)
for m in me.materials:
    if m.name.endswith("_skin") and m.use_nodes:
        b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        b.inputs['Roughness'].default_value = 0.35
print("verts", len(me.vertices), "faces", len(me.polygons))

# ---------------------------------------------------------------- export (same settings as fightanim.py)
for pbn in arm.pose.bones:
    pbn.location = (0, 0, 0)
    pbn.rotation_euler = (0, 0, 0)
    pbn.scale = (1, 1, 1)
if "Idle" in bpy.data.actions:
    arm.animation_data.action = bpy.data.actions["Idle"]
kw = dict(filepath=os.path.abspath(GLB), export_format='GLB', export_animations=True,
          export_animation_mode='ACTIONS', export_force_sampling=True, export_frame_step=1,
          export_reset_pose_bones=True, export_skins=True, export_apply=False, export_yup=True)
try:
    bpy.ops.export_scene.gltf(export_vertex_color='MATERIAL', **kw)
except TypeError:
    bpy.ops.export_scene.gltf(**kw)
print("exported", GLB, round(os.path.getsize(GLB) / 1e6, 2), "MB")

if STILL:
    scene = bpy.context.scene
    try:
        scene.render.engine = 'BLENDER_EEVEE_NEXT'
    except TypeError:
        scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x, scene.render.resolution_y = 1000, 560
    scene.view_settings.view_transform = 'AgX'
    world = bpy.data.worlds.new("w")
    scene.world = world
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs[0].default_value = (0.62, 0.74, 0.86, 1)
    bg.inputs[1].default_value = 0.8
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", 'SUN'))
    sun.data.energy = 3.0
    sun.rotation_euler = (math.radians(35), math.radians(-30), math.radians(20))
    scene.collection.objects.link(sun)
    cd = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam
    arm.animation_data.action = bpy.data.actions.get("Idle")
    scene.frame_set(1)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    pts = [ob.matrix_world @ v.co for v in ev.data.vertices]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    c = (lo + hi) / 2
    size = max(hi.y - lo.y, hi.z - lo.z, hi.x - lo.x)
    d = Vector((-0.85, -0.35, 0.22)).normalized()
    cd.lens = 60
    cam.location = c + d * size * 2.2
    cam.rotation_euler = (c - cam.location).to_track_quat('-Z', 'Y').to_euler()
    scene.render.filepath = os.path.abspath(STILL)
    bpy.ops.render.render(write_still=True)
    print("still", STILL)
