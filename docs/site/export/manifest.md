# The export manifest

Every export writes `<name>_export.json` beside the model: a description of what was written and what each number means. An engine import script reads it to wire what a format cannot carry by itself (translucency, height, the impostor, wind channel meanings).

## TL;DR

1. Keep `<name>_export.json` next to the model: the engine packages read it.
2. Read `lods` for the screen size of each level and the names of its meshes.
3. Read `materials` and `textures` to link the maps, with their colour spaces and channels.
4. Read `impostor` for the values its shader needs.
5. Do not edit the numbers by hand: export again.

## Top-level keys {#keys}

| Key | Content |
| --- | --- |
| `format`, `generator` | `"treegen-export"` and the treegen version |
| `name`, `species` | the tree's name and species tag |
| `units`, `up_axis` | `"meters"`, `"+Y"` |
| `height_m`, `crown_radius_m`, `trunk_base_radius_m`, `bounds` | placement data for scatter tools |
| `lods` | per LOD: index, detail, suggested screen size, triangles, vertices, mesh names |
| `wind` | the layout name and the meaning of each channel |
| `collision_capsules` | capsules along the trunk and main boughs: two points and a radius |
| `wind_fade_distance_hint` | a reminder to fade wind out before the last LOD switch |
| `impostor` | grid, frame size, sphere, pivot, atlas files and channels, strip bounds, card names per format… (when exported) |
| `files` | every file written |
| `materials` | each material's slots with their source files, colour spaces and channels |
| `textures` | each texture written: file, material, slot, colour space, packed channels, format |
| `formats` | the formats of this export |
| `variant` | class, seed, age and weights of this tree (with `--variants`; see [Several trees](./variants)) |
| `leaf_instances` | per LOD: each leaf shape, its copies and triangles (with **Leaves as instances**) |
| `atlas` | regions, size, wrap and UV rule (with `--atlas`) |
| `cards` | planes, frame size, UV frames, azimuths, files, material and wind notes (with `--cards`) |

## An excerpt {#excerpt}

From an export of `samples/broadleaf_textured.askrgarden` (shortened):

```json
{
  "format": "treegen-export",
  "generator": "treegen 1.0.0",
  "name": "broadleaf_textured",
  "units": "meters",
  "up_axis": "+Y",
  "lods": [
    { "index": 0, "detail": 1.0, "screen_size": 0.5, "triangles": 11865, "vertices": 10803,
      "meshes": ["broadleaf_textured_LOD0_bark", "broadleaf_textured_LOD0_leaves"] },
    { "index": 1, "detail": 0.5, "screen_size": 0.225, "triangles": 3147, "vertices": 3818, "meshes": ["…"] },
    { "index": 2, "detail": 0.2, "screen_size": 0.02, "triangles": 800, "vertices": 1230, "meshes": ["…"] }
  ],
  "wind": {
    "layout": "treegen_wind_v1",
    "COLOR_0.r": "detail flutter weight: at most 0.35 on wood, 0.5 where a leaf leaves its twig, 1 at its tip",
    "COLOR_0.g": "phase, random per stem (per leaf on cards), 0-1",
    "COLOR_0.b": "branch bend weight, 0 at the stem base, grows to the tip",
    "COLOR_0.a": "crown ambient occlusion, darker inside",
    "TEXCOORD_1.xy": "pivot of the stem this vertex bends around: x, y (object space, meters)",
    "TEXCOORD_2.x": "pivot z",
    "TEXCOORD_2.y": "hierarchy level, normalized: 0 trunk, 1 deepest"
  },
  "textures": [
    { "file": "broadleaf_textured_bark_metallic_roughness.png", "material": "bark", "slot": "metallic_roughness",
      "color_space": "linear", "channels": { "G": "roughness", "B": "metallic" }, "format": "glb" }
  ]
}
```

The glTF and GLB files also carry the tree data in `extras.treegen` (LODs, wind, impostor), so a GLB alone is enough for a loader that reads extras.

## Troubleshooting

| What you see | Why | Fix |
| --- | --- | --- |
| The package does not set the tree up | The json was not copied with the model | Copy the whole export folder |
| There is no `impostor` key | The impostor was not exported | Export with **Include impostor** |
| `textures` is empty | The export has no textures | Remove `--no-textures` |
| You only have the GLB | Its `extras.treegen` carries the LODs, wind and impostor | Read the extras in your loader |

## Related

- [The export dialog](dialog.md)
- [Several trees and leaf instances](variants.md)
- [Engine shaders](../engines/shaders.md)
- [Impostors](../building/impostors.md)
