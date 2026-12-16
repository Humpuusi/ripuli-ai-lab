import bpy
import json
import random

from pathlib import Path
from uuid import uuid4

# Load the AI-generated asset specification
ROOT = Path(__file__).resolve().parent
PLAN = ROOT / "outputs" / "rock_plan.json"

asset = json.loads(PLAN.read_text(encoding="utf-8"))

# Create a separate directory for each generated asset
output_dir = ROOT / "outputs" / uuid4().hex[:12]
output_dir.mkdir()

# Start with an empty scene
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

# Reproducible random geometry
rng = random.Random(asset["seed"])

# Create base geometry
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1)

rock = bpy.context.object
rock.name = asset["name"]

# Modify vertices to create an irregular shape
for vertex in rock.data.vertices:
    vertex.co *= rng.uniform(0.75, 1.25)

# Update geometry before applying dimensions
rock.data.update()
bpy.context.view_layer.update()

# Apply dimensions specified by Qwen
rock.dimensions = (asset["width"], asset["depth"], asset["height"])

bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

# Position the bottom of the rock at ground level
bottom = min(v.co.z for v in rock.data.vertices)

for vertex in rock.data.vertices:
    vertex.co.z -= bottom

rock.data.update()

# Material palette
colors = {
    "gray": (0.25, 0.27, 0.29, 1),
    "moss_green": (0.19, 0.28, 0.12, 1),
    "brown": (0.26, 0.18, 0.12, 1),
}

material = bpy.data.materials.new("Creative_Rock")
material.diffuse_color = colors[asset["color"]]
material.use_nodes = True

shader = material.node_tree.nodes.get("Principled BSDF")
shader.inputs["Base Color"].default_value = material.diffuse_color
shader.inputs["Roughness"].default_value = asset["roughness"]

rock.data.materials.append(material)

# Geometry report
rock.data.calc_loop_triangles()

print("\n=== CREATIVE ASSET REPORT ===")
print(f"Name: {rock.name}")
print(f"Vertices: {len(rock.data.vertices)}")
print(f"Triangles: {len(rock.data.loop_triangles)}")
print(f"Dimensions: {tuple(rock.dimensions)}")

# Save editable Blender project
bpy.ops.wm.save_as_mainfile(filepath=str(output_dir / "rock.blend"))

# Export game-ready file format
bpy.ops.export_scene.gltf(
    filepath=str(output_dir / "rock.glb"), export_format="GLB", use_selection=True
)

print(f"\nAsset saved to: {output_dir}")
