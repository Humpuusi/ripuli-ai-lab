"""Blender scene builder; copies local assets into a separate scene."""
import json,sys,math
from pathlib import Path
import bpy
from mathutils import Matrix,Vector
folder=Path(sys.argv[sys.argv.index('--')+1]).resolve()
plan=json.loads((folder/'scene_plan.json').read_text(encoding='utf-8'));manifest=json.loads((folder/'inputs.json').read_text(encoding='utf-8'))
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
for i,p in enumerate(plan['placements']):
    before=set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(folder/'inputs'/manifest[p['source']]))
    new=set(bpy.data.objects)-before
    if not any(o.type=='MESH' for o in new):raise RuntimeError('No mesh imported')
    transform=Matrix.Translation(Vector((p['x'],p['y'],0))) @ Matrix.Rotation(math.radians(p['rotation_deg']),4,'Z') @ Matrix.Scale(p['scale'],4)
    for o in new:
        if o.parent not in new:o.matrix_world=transform @ o.matrix_world
    bpy.context.view_layer.update()
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(folder/'scene.blend'))
bpy.ops.export_scene.gltf(filepath=str(folder/'scene.glb'),export_format='GLB',use_selection=False)
