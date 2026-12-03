"""Render a side-view contact sheet of every action (4 frames each) for checking poses.
usage: blender -b <anim.blend> --python posesheet.py -- <out_dir> [action,action,...]
"""
import bpy, math, sys, os
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
out_dir = argv[0]
only = argv[1].split(",") if len(argv) > 1 else None
os.makedirs(out_dir, exist_ok=True)
scene = bpy.context.scene
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
mesh = next(o for o in bpy.data.objects if o.type == 'MESH')
try:
    scene.render.engine = 'BLENDER_EEVEE_NEXT'
except TypeError:
    scene.render.engine = 'BLENDER_EEVEE'
scene.render.resolution_x, scene.render.resolution_y = 360, 240
scene.render.film_transparent = False
scene.view_settings.view_transform = 'AgX'
if hasattr(scene, "eevee"):
    scene.eevee.taa_render_samples = 16
world = scene.world or bpy.data.worlds.new("w")
scene.world = world
world.use_nodes = True
bg = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
bg.inputs[0].default_value = (0.62, 0.78, 0.9, 1)
for o in [o for o in bpy.data.objects if o.type in ('LIGHT', 'CAMERA')]:
    bpy.data.objects.remove(o)
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", 'SUN'))
sun.data.energy = 3.2
sun.rotation_euler = (math.radians(40), math.radians(-25), math.radians(20))
scene.collection.objects.link(sun)
cd = bpy.data.cameras.new("cam")
cam = bpy.data.objects.new("cam", cd)
scene.collection.objects.link(cam)
scene.camera = cam
arm.animation_data.action = None
for pb in arm.pose.bones:
    pb.location = (0, 0, 0); pb.rotation_euler = (0, 0, 0); pb.scale = (1, 1, 1)
bpy.context.view_layer.update()
pts = [mesh.matrix_world @ Vector(c) for c in mesh.bound_box]
lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
c = (lo + hi) / 2
size = max(hi.y - lo.y, (hi.z - lo.z) * 1.5) * 1.45
cd.type = 'ORTHO'
cd.ortho_scale = size
cam.location = c + Vector((-1, 0, 0)) * size * 3
cam.rotation_euler = (math.radians(90), 0, math.radians(-90))
# a thin ground line so the height reads
for tr in arm.animation_data.nla_tracks:
    tr.mute = True
acts = [a for a in bpy.data.actions if (only is None or a.name in only)]
for act in sorted(acts, key=lambda a: a.name):
    arm.animation_data.action = act
    if hasattr(arm.animation_data, "action_slot") and act.slots:
        arm.animation_data.action_slot = act.slots[0]
    L = act.frame_range[1]
    for j, t in enumerate((0.2, 0.4, 0.6, 0.85)):
        f = L * t
        scene.frame_set(int(f), subframe=f - int(f))
        scene.render.filepath = os.path.join(out_dir, "%s_%d.png" % (act.name, j))
        bpy.ops.render.render(write_still=True)
print("done", len(acts))
