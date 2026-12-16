"""Opt-in real Blender smoke test, isolated from local data and outputs."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile
from unittest.mock import patch

import core
import nature
import scene_composer
from glb_check import inspect_glb


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blender", default=shutil.which("blender"),
                        help="Path to a trusted installed Blender executable")
    args = parser.parse_args()
    if not args.blender or not Path(args.blender).is_file():
        parser.error("Provide the installed Blender executable using --blender.")
    exe = str(Path(args.blender).resolve())
    with tempfile.TemporaryDirectory(prefix="ripuli-smoke-") as tmp:
        worker = Path(tmp) / "worker"
        with patch.multiple(core, WORKER=worker, OUTPUTS=worker / "outputs"):
            rock = core.RockAsset(name="demo_rock", asset_type="rock", width=.8,
                                  depth=.6, height=.35, roughness=.6,
                                  base_color="gray", material_style="aurora", seed=42)
            def emit(line):
                print(line, end="")
            r = core.build_studio(rock, exe, emit)
            f = nature.build(nature.default_plan("flower"), exe, emit)
            m = nature.build(nature.default_plan("mushroom"), exe, emit)
            placements = [
                scene_composer.Placement(source=kind + ":" + path.name, x=float(i),
                                         y=0., rotation_deg=0., scale=1.)
                for i, (kind, path) in enumerate((("rock", r), ("nature", f), ("nature", m)))
            ]
            s = scene_composer.build(scene_composer.ScenePlan(name="demo_scene", placements=placements), exe, emit)
            reports = {
                "rock": inspect_glb(r / "rock.glb", textured=True),
                "flower": inspect_glb(f / "nature.glb"),
                "mushroom": inspect_glb(m / "nature.glb"),
                "scene": inspect_glb(s / "scene.glb"),
            }
            print(json.dumps({k: v["glb_triangles"] for k, v in reports.items()}, indent=2))
    print("Blender smoke test passed; temporary assets removed.")


if __name__ == "__main__":
    main()
