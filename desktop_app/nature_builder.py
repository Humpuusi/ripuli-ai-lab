"""Fixed Blender script; no model-supplied Python is executed."""
import sys,json
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from nature_geometry import geometry,PALETTES
from glb_check import inspect_glb
folder=Path(sys.argv[sys.argv.index('--')+1]).resolve()
a=json.loads((folder/'nature_plan.json').read_text(encoding='utf-8'))
v,f,m=geometry(a)
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
mesh=bpy.data.meshes.new(a['name']+'_mesh');mesh.from_pydata(v,[],f)
if mesh.validate(verbose=True):raise ValueError('Generated mesh needed correction.')
mesh.update();obj=bpy.data.objects.new(a['name'],mesh);bpy.context.collection.objects.link(obj)
slots={}
for role in dict.fromkeys(m):
    mat=bpy.data.materials.new('Creative_'+a['palette']+'_'+role);mat.diffuse_color=(*PALETTES[a['palette']][role],1)
    if mat.node_tree is None:mat.use_nodes=True
    shader=mat.node_tree.nodes.get('Principled BSDF');shader.inputs['Base Color'].default_value=mat.diffuse_color;shader.inputs['Roughness'].default_value=.8
    slots[role]=len(mesh.materials);mesh.materials.append(mat)
for poly,role in zip(mesh.polygons,m):poly.material_index=slots[role];poly.use_smooth=False
bpy.context.view_layer.objects.active=obj;obj.select_set(True);mesh.calc_loop_triangles()
dims=[max(p.co[i] for p in mesh.vertices)-min(p.co[i] for p in mesh.vertices) for i in range(3)]
if abs(dims[2]-a['height'])>1e-5 or abs(max(dims[:2])-a['spread'])>1e-5:raise ValueError('Geometry dimension mismatch.')
report=dict(name=a['name'],asset_type=a['asset_type'],palette=a['palette'],vertices=len(mesh.vertices),triangles=len(mesh.loop_triangles),dimensions=dims,material_slots=list(slots),blender=bpy.app.version_string)
bpy.ops.wm.save_as_mainfile(filepath=str(folder/'nature.blend'))
bpy.ops.export_scene.gltf(filepath=str(folder/'nature.glb'),export_format='GLB',use_selection=True)
report.update(inspect_glb(folder/'nature.glb'))
if report['glb_triangles']!=report['triangles']:raise RuntimeError('GLB triangle count mismatch.')
(folder/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report,indent=2),flush=True)
