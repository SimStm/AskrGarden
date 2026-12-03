# Import notes: bark_ropes (Standalone (loose maps))

Written by pbrgen, export profile `standalone`. Normal convention: **opengl**, green +Y (green up: Unity, Blender, Godot, three.js). Row 0 of every PNG is the top of the texture. Machine-readable: `bark_ropes_manifest.json`.

| File | Holds | Channels | Bits | Colour space |
| --- | --- | --- | --- | --- |
| `bark_ropes_Height.png` | height, white = high | gray | 16 | linear |
| `bark_ropes_Normal.png` | tangent-space normal, n * 0.5 + 0.5 | RGB | 8 | linear |
| `bark_ropes_AO.png` | ambient occlusion, white = open, dark = occluded | gray | 8 | linear |
| `bark_ropes_Curvature.png` | curvature, 0.5 flat, bright convex, dark concave | gray | 8 | linear |
| `bark_ropes_Cavity.png` | cavity, white, dark only in crevices | gray | 8 | linear |
| `bark_ropes_Roughness.png` | roughness, 1 = rough | gray | 8 | linear |
| `bark_ropes_MaskMap.png` | channel-packed texture | R metallic, G ao, B 1, A 1-roughness | 8 | linear |

## Material

- Import each map with the colour space listed above: sRGB for the albedo, linear for the rest.
- Normal map: import as a normal map in an engine that matches its convention (see the table).

## Notes

- sRGB on only for the base colour; every packed, normal, AO and height file is linear data.
- Heights are 16-bit greyscale PNG or float EXR: keep them uncompressed, in the format the height row gives.
