"""Run only inside Blender, against a new job folder created by the desktop app."""
import bpy
import json
import random
import sys
from pathlib import Path

# Blender's embedded Python does not necessarily add the script directory to sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from material_system import BASE_COLORS, STYLES, make_atlas
from glb_check import inspect_glb

folder = Path(sys.argv[sys.argv.index('--') + 1]).resolve()
a = json.loads((folder / 'rock_plan.json').read_text(encoding='utf-8'))
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1)
rock = bpy.context.object
rock.name = a['name']
rng = random.Random(a['seed'])
for v in rock.data.vertices:
    v.co *= rng.uniform(.75, 1.25)
# Normalize actual vertex bounds, independently of Blender's evaluated dimensions.
for axis, size in enumerate((a['width'], a['depth'], a['height'])):
    lo = min(v.co[axis] for v in rock.data.vertices)
    hi = max(v.co[axis] for v in rock.data.vertices)
    offset = 0 if axis == 2 else size / 2
    for v in rock.data.vertices:
        v.co[axis] = (v.co[axis] - lo) / (hi - lo) * size - offset
rock.data.update()
bpy.context.view_layer.update()
base = a.get('base_color', a.get('color'))
style = a.get('material_style', 'solid')
if base not in BASE_COLORS or style not in STYLES: raise ValueError('Unsupported material plan')
mat = bpy.data.materials.new('Creative_Rock_' + style)
mat.diffuse_color = (*BASE_COLORS[base],1)
if mat.node_tree is None:
    mat.use_nodes = True
shader = mat.node_tree.nodes.get('Principled BSDF')
shader.inputs['Base Color'].default_value = mat.diffuse_color
shader.inputs['Roughness'].default_value = a['roughness']
rock.data.materials.append(mat)
if style != 'solid':
    mesh=rock.data
    faces=[tuple(tuple((mesh.vertices[i].co[j] / a[k] + (.5 if j<2 else 0)) for j,k in enumerate(('width','depth','height'))) for i in poly.vertices) for poly in mesh.polygons]
    png,uvs=make_atlas(faces,style,base,a['seed'])
    texture_path=folder/'base_color.png'
    texture_path.write_bytes(png)
    uv=mesh.uv_layers.active or mesh.uv_layers.new(name='UVMap')
    for poly,coords in zip(mesh.polygons,uvs):
        for loop_index,coord in zip(poly.loop_indices,coords):uv.data[loop_index].uv=coord
    image=bpy.data.images.load(str(texture_path),check_existing=False)
    image.colorspace_settings.name='sRGB';image.pack()
    tex=mat.node_tree.nodes.new('ShaderNodeTexImage');tex.image=image;tex.interpolation='Linear';tex.extension='EXTEND'
    shader.inputs['Base Color'].default_value=(1,1,1,1)
    mat.node_tree.links.new(tex.outputs['Color'],shader.inputs['Base Color'])
    # Deliberately portable opaque surface styles. No view-dependent Blender-only shader.
    mesh.update()
rock.data.calc_loop_triangles()
actual = [max(v.co[i] for v in rock.data.vertices)-min(v.co[i] for v in rock.data.vertices) for i in range(3)]
assert all(abs(x-y)<1e-5 for x,y in zip(actual,(a['width'],a['depth'],a['height'])))
report = dict(name=rock.name, vertices=len(rock.data.vertices), triangles=len(rock.data.loop_triangles), dimensions=actual, color=base, base_color=base, material_style=style, texture_resolution=512 if style!='solid' else None, blender=bpy.app.version_string)
bpy.ops.wm.save_as_mainfile(filepath=str(folder/'rock.blend'))
bpy.ops.export_scene.gltf(filepath=str(folder/'rock.glb'),export_format='GLB',use_selection=True)
report.update(inspect_glb(folder/'rock.glb',textured=style!='solid'))
if report['glb_triangles']!=report['triangles']:raise RuntimeError('GLB triangle count mismatch')
print(json.dumps(report,indent=2),flush=True)
(folder/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
