"""Optional FBX route through Blender (``askrgarden-cli export --fbx-via blender``).

Only for when an engine rejects something our own FBX writer cannot fix quickly
(knowledge/product/export-and-import.md). Blender runs as an external process (never bundled): it imports our GLB
and writes FBX with its own exporter. Blender is found through ``TREEGEN_BLENDER`` or ``blender`` on the PATH;
installing it needs the owner's yes.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile

_SCRIPT = r"""
import bpy, sys
src, dst = sys.argv[sys.argv.index("--") + 1:][:2]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
bpy.ops.export_scene.fbx(filepath=dst, use_selection=False, apply_unit_scale=True, apply_scale_options="FBX_SCALE_UNITS",
                         axis_forward="-Z", axis_up="Y", path_mode="RELATIVE", mesh_smooth_type="OFF",
                         use_mesh_modifiers=False, add_leaf_bones=False, bake_anim=False)
"""


def find_blender() -> str | None:
    env = os.environ.get("TREEGEN_BLENDER")
    if env and os.path.isfile(env):
        return env
    return shutil.which("blender")


def fbx_via_blender(result, base: str, out_dir: str, textures: bool = True) -> list[str]:
    blender = find_blender()
    if blender is None:
        raise RuntimeError("--fbx-via blender needs Blender: set TREEGEN_BLENDER or put blender on the PATH "
                           "(or use the built-in writer, the default)")
    import dataclasses

    from ..textures import TextureExporter
    from .gltf import write_glb

    tex = TextureExporter(prefix=result.name, target="gltf") if textures else None
    # the impostor card is not routed through Blender: its name would not end in _LOD<n>, so Unity would not group it
    # FBX holds no instances, and Blender may refuse the glTF extension: every leaf goes into the mesh
    result = dataclasses.replace(result, impostor=None, bones=None, settings={**result.settings, "leaf_instances": False})
    with tempfile.TemporaryDirectory() as tmp:
        glb = write_glb(result, os.path.join(tmp, result.name + ".glb"), tex)
        script = os.path.join(tmp, "to_fbx.py")
        with open(script, "w", encoding="utf-8") as fh:
            fh.write(_SCRIPT)
        dst = base + ".fbx"
        proc = subprocess.run([blender, "-b", "--factory-startup", "--python", script, "--", glb, dst],
                              capture_output=True, text=True, timeout=600)
        if proc.returncode != 0 or not os.path.isfile(dst):
            raise RuntimeError("Blender FBX export failed:\n" + (proc.stderr or proc.stdout)[-2000:])
    return [dst] + (tex.write(out_dir) if tex is not None else [])
