from ollama import Client
from pydantic import BaseModel, Field
from pathlib import Path
from typing import Literal

MODEL = "qwen3.5:4b"


class RockAsset(BaseModel):
    name: str
    asset_type: Literal["rock"]
    width: float = Field(ge=0.1, le=3.0)
    depth: float = Field(ge=0.1, le=3.0)
    height: float = Field(ge=0.1, le=3.0)
    roughness: float = Field(ge=0, le=1)
    color: Literal["gray", "moss_green", "brown"]
    seed: int = Field(ge=0, le=99999)


task = input("Asset request: ")

response = Client(host="http://127.0.0.1:11434", timeout=180, trust_env=False).chat(
    model=MODEL,
    messages=[
        {
            "role": "system",
            "content": """
You are a 3D asset planner for a creative project.

Design natural, stylized low-poly rocks.
All dimensions are in meters.
Return a valid asset specification.
""",
        },
        {"role": "user", "content": task},
    ],
    format=RockAsset.model_json_schema(),
    think=False,
    options={"temperature": 0.3, "num_ctx": 4096},
)

asset = RockAsset.model_validate_json(response.message.content)

output_dir = Path(__file__).parent / "outputs"
output_dir.mkdir(exist_ok=True)

output_file = output_dir / "rock_plan.json"

output_file.write_text(asset.model_dump_json(indent=4), encoding="utf-8")

print("\n=== CREATIVE ASSET PLAN ===")
print(asset.model_dump_json(indent=4))
print(f"\nSaved to: {output_file}")
