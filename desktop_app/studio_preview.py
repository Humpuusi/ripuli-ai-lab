"""Render a GLB in a separate disposable scene. Never modifies the original asset."""
import bpy
import sys
from pathlib import Path
from mathutils import Vector
folder = Path(sys.argv[sys.argv.index('--') + 1]).resolve()
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
bpy.ops.import_scene.gltf(filepath=str(folder/('scene.glb' if (folder/'scene_plan.json').is_file() else 'nature.glb' if (folder/'nature_plan.json').is_file() else 'rock.glb')))
points = [o.matrix_world @ Vector(c) for o in bpy.context.scene.objects if o.type=='MESH' for c in o.bound_box]
if not points: raise RuntimeError('No mesh found')
lo=Vector(tuple(min(p[i] for p in points) for i in range(3)))
hi=Vector(tuple(max(p[i] for p in points) for i in range(3)))
center=(lo+hi)/2
size=max(hi-lo)
if size<=0:raise RuntimeError('Invalid mesh bounds')
scene=bpy.context.scene
# CPU render keeps GPU memory available and works without a desktop GL context.
scene.render.engine='CYCLES'
scene.cycles.device='CPU';scene.cycles.samples=16
scene.cycles.use_denoising=True
scene.render.resolution_x=720;scene.render.resolution_y=480;scene.render.resolution_percentage=100
scene.world=bpy.data.worlds.new('Studio World');scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.16,.22,.28,1)
scene.world.node_tree.nodes['Background'].inputs[1].default_value=.5
bpy.ops.mesh.primitive_plane_add(size=size*200, location=(center.x,center.y,lo.z-size*.008))
plane=bpy.context.object
mat=bpy.data.materials.new('Studio floor')
if mat.node_tree is None:mat.use_nodes=True
mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(.035,.055,.075,1)
plane.data.materials.append(mat)
def aim(obj,target):obj.rotation_euler=(target-obj.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.camera_add(location=center+Vector((2.5,-3.3,2.1))*size)
cam=bpy.context.object;aim(cam,center);cam.data.type='ORTHO';cam.data.ortho_scale=size*2.15;cam.data.clip_end=size*250;scene.camera=cam
for pos,power,tint in [((2,-3,4),380,(1,.89,.76)),((-3,-1,2),220,(.65,.85,1)),((0,3,3),320,(.64,1,.87))]:
    bpy.ops.object.light_add(type='AREA',location=center+Vector(pos)*size)
    light=bpy.context.object;aim(light,center);light.data.energy=power*size**2;light.data.size=size*2;light.data.color=tint
scene.render.image_settings.file_format='PNG';scene.render.filepath=str(folder/'preview_pending.png')
bpy.ops.render.render(write_still=True)
(folder/'preview_pending.png').replace(folder/'preview.png')
