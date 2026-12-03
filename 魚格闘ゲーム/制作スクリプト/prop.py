"""Meshy prop -> game prop: join, put the base on the ground at the origin, height 1, smaller JPEG textures.
usage: blender -b --python prop.py -- <in.glb> <out.glb> [tex_px]"""
import bpy, sys, os
from mathutils import Vector, Matrix
argv = sys.argv[sys.argv.index("--") + 1:]
src, dst = argv[0], argv[1]
TEX = int(argv[2]) if len(argv) > 2 else 512
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=os.path.abspath(src))
meshes = [o for o in bpy.data.objects if o.type == 'MESH']
for o in meshes:
    o.data.transform(o.matrix_world); o.parent = None; o.matrix_world = Matrix.Identity(4)
for o in [o for o in bpy.data.objects if o.type != 'MESH']:
    bpy.data.objects.remove(o)
bpy.context.view_layer.objects.active = meshes[0]
for o in meshes: o.select_set(True)
if len(meshes) > 1: bpy.ops.object.join()
ob = bpy.context.view_layer.objects.active
pts = [v.co for v in ob.data.vertices]
lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
s = 1 / (hi.z - lo.z)
c = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
ob.data.transform(Matrix.Scale(s, 4) @ Matrix.Translation(-c))
for img in bpy.data.images:
    if img.size[0] > TEX: img.scale(TEX, TEX)
for m in ob.data.materials:
    b = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if m and m.use_nodes else None
    if b:
        b.inputs['Roughness'].default_value = 0.85
        if not b.inputs['Metallic'].is_linked: b.inputs['Metallic'].default_value = 0
print("size", [round(x * s, 3) for x in (hi - lo)], "faces", len(ob.data.polygons))
bpy.ops.export_scene.gltf(filepath=os.path.abspath(dst), export_format='GLB', export_image_format='JPEG', export_jpeg_quality=82, export_animations=False, export_yup=True)
print("exported", dst, round(os.path.getsize(dst) / 1e6, 2), "MB")
