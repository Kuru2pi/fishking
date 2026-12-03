"""Re-export an animated fish with textures downsized to JPEG (for the single-file game).
usage: blender -b <anim.blend> --python shrink.py -- <out.glb> [tex_px]"""
import bpy, sys, os
argv = sys.argv[sys.argv.index("--") + 1:]
GLB = argv[0]; TEX = int(argv[1]) if len(argv) > 1 else 1024
for img in bpy.data.images:
    if img.size[0] > TEX:
        img.scale(TEX, int(TEX * img.size[1] / img.size[0]))
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
for tr in (arm.animation_data.nla_tracks if arm.animation_data else []):
    tr.mute = True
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
