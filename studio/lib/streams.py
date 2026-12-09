"""Named, independent random streams. Pure Python so both the host and Blender's Python import it.

A component's seed depends only on the scene seed and the stream's name, never on call order, so changing or
regenerating one component cannot shift another. The recipe may pin any stream explicitly (seeds.overrides).
"""
import hashlib


def stream_seed(scene_seed, name):
    digest = hashlib.sha256(f"postcards-studio/v1/{int(scene_seed)}/{name}".encode()).digest()
    return int.from_bytes(digest[:8], "little")


def resolve(recipe, name):
    overrides = recipe.get("seeds", {}).get("overrides", {})
    return int(overrides[name]) if name in overrides else stream_seed(recipe["seeds"]["scene"], name)
