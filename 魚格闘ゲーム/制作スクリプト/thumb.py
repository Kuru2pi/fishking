"""Render a select-screen thumbnail (Idle pose, 3/4 view, transparent background).
usage: blender -b <anim.blend> --python thumb.py -- <out.png>
"""
import bpy, math, sys, os
from mathutils import Vector

out = sys.argv[sys.argv.index("--") + 1]
scene = bpy.context.scene
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
mesh = next(o for o in bpy.data.objects if o.type == 'MESH')
try:
    scene.render.engine = 'BLENDER_EEVEE_NEXT'
except TypeError:
    scene.render.engine = 'BLENDER_EEVEE'
scene.render.resolution_x, scene.render.resolution_y = 480, 320
scene.render.film_transparent = True
scene.view_settings.view_transform = 'Standard'
scene.view_settings.look = 'None'
world = scene.world or bpy.data.worlds.new("w")
scene.world = world
world.use_nodes = True
bg = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
bg.inputs[0].default_value = (0.85, 0.9, 0.95, 1)
bg.inputs[1].default_value = 0.8
for o in [o for o in bpy.data.objects if o.type in ('LIGHT', 'CAMERA')]:
    bpy.data.objects.remove(o)
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", 'SUN'))
sun.data.energy = 3.0
sun.rotation_euler = (math.radians(35), math.radians(-30), math.radians(-30))
scene.collection.objects.link(sun)
for tr in arm.animation_data.nla_tracks:
    tr.mute = True
act = bpy.data.actions["Idle"]
arm.animation_data.action = act
if hasattr(arm.animation_data, "action_slot") and act.slots:
    arm.animation_data.action_slot = act.slots[0]
scene.frame_set(12)
dg = bpy.context.evaluated_depsgraph_get()
ev = mesh.evaluated_get(dg)
me = ev.to_mesh()
pts = [ev.matrix_world @ v.co for v in me.vertices]
ev.to_mesh_clear()
lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
c = (lo + hi) / 2
size = max(hi.y - lo.y, (hi.z - lo.z) * 1.5, (hi.x - lo.x))
cd = bpy.data.cameras.new("cam")
cd.lens = 70
cam = bpy.data.objects.new("cam", cd)
scene.collection.objects.link(cam)
scene.camera = cam
d = Vector((-1.0, -0.42, 0.22)).normalized()
cam.location = c + d * size * 2.25
cam.rotation_euler = (c - cam.location).to_track_quat('-Z', 'Y').to_euler()
scene.render.filepath = os.path.abspath(out)
bpy.ops.render.render(write_still=True)
