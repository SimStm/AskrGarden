# Godot and Blender, run for the first time

**Why:** the Godot add-on and `--fbx-via blender` were written from the documentation and never run.

Godot 4.8 (Forward+), English oak with bones and impostor:

- `plugin.gd` and `askr_builder.gd` did not compile (untyped value; a method named `_set`, which Godot reserves).
- Trees that appeared inside a visibility margin stayed invisible: the levels now switch without margins.
- `askr_impostor.gdshader` read UV2, which the card of the GLB does not have: the frame comes from UV now.
- `askr_wind.gd` asked the rendering server for the list of globals, which only the editor may do: it reads the project settings.

Blender 5.3.1, headless: GLB, FBX, OBJ and USD open with the right size, textures and (GLB, FBX) 25 bones; the FBX made through Blender
is complete.

- Leaves of an OBJ were whole black cards: `map_d` was missing when the base colour carries the alpha, and Blender reads the
  alpha of that file, not its grey. `map_d` is always written now and holds the opacity in both.

Left: Unreal. Rules: [export-and-import](../../../product/export-and-import.md), `engine/godot/README.md`.
