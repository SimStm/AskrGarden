---
type: Reference
title: unity-forest-rendering
description: Move the instanced forest renderer, distance cross-fade, grass fade and wind fixes proven in a real scene into the Unity package.
tags: [roadmap, pending, unity, shaders, lod, instancing, wind]
---

# unity-forest-rendering

**Status:** pending · **Priority:** — · **Created:** 2026-12-07 · **Updated:** 2026-12-07 · **Depends on:** unity-wind-shader, unity-impostor-shader · **Origin:** Owner, 2026-12-07, after the first real scene built with the package (Driver2Driving, `MangroveMarina`): "everything done there on shaders, LOD, tree and grass instancing related to AskrGarden must be part of the Unity package"

## Progress

2026-12-08: step 4 started (wind). Done in `engine/unity`: the flutter knee and frequency scale (`flutterKnee`,
`flutterFrequencyScale`, global `_AskrWindFlutter`, off by default) and `AskrWind.Source.External` with
`AskrWind.Publish(...)`. Still open: the twist about the stem, steps 1-3 (fade in the package shaders, `AskrForest`,
editor support), grass. The game project now holds the package as `Assets/SIMSDEV/AskrGarden/` (copy of this
`engine/unity`); the installer here still writes `Packages/com.askrgarden.unity` (an option for `Assets/SIMSDEV/AskrGarden`
is open).

## Goal

The Unity package draws a whole forest of AskrGarden trees by itself: tens of thousands of trees at 60 fps, with
LODs that dissolve into each other instead of popping, grass that fades at its draw distance, and wind that stays
believable in a storm. Today all of that lives in one scene of a game project, as scripts and shader copies written
around the package.

## What exists today

In this repository, `engine/unity/` (package `com.askrgarden.unity`): `Shaders/AskrVegetation.shader`,
`Shaders/AskrImpostor.shader`, their pass files and `Shaders/AskrWind.hlsl`; `Runtime/AskrWind.cs`;
`Editor/AskrTreeSetup.cs`. One renderer per tree and a LOD Group; no instancing component, no cross-fade that works
without a LOD Group, no grass mode.

In the game project (Driver2Driving, `Assets/Playgrounds/MangroveMarina/`, not in this repository; the scene holds
47 157 trees of 15 models, 44 270 of them Terrain Trees):

- `Scripts/MarinaForestInstancer.cs`: draws Terrain Trees and tree GameObjects with `Graphics.RenderMeshInstanced`.
  LOD rings around the camera (110 / 170 / 230 m for a 25 m tree, scaled by the model's size), the octahedral
  impostor beyond; 160 m chunks, far blocks of 4 x 4 chunks with impostor matrices baked once; only the chunks that
  touch the LOD circle pick a LOD per tree each frame; shadow-only proxies one LOD coarser; a reflection camera
  draws the coarsest mesh and impostors. Measured there: 1.8 ms of script per frame, about 600 trees as meshes and
  46 500 as impostors from the reference view.
- `Rendering/MarinaLodFade.hlsl` with `MarinaAskrVegetationFade.shader` and `MarinaAskrImpostorFade.shader`: copies
  of the package's shader wrappers that add a per-pixel distance cross-fade. `unity_LODFade` cannot be set for
  `RenderMeshInstanced` draws, so the fade comes from the distance between the camera and the instance origin (in
  the object matrix) against a range per material; a screen-door noise picks the pixels, the two LODs of a band use
  the same noise, and the shadow caster pass fades the same way. Popping cells in a 10 s flyover: 3 596 with hard
  switches, 534 with the fade.
- The same fade on the Terrain grass at its detail distance (`Scripts/Editor/MarinaBuilder.Ground.cs`).
- Runtime material copies (one per model, LOD and use) that carry the fade range, re-copied in the Editor when the
  source material is edited.
- `Scripts/Editor/MarinaForestPicker.cs`: a Scene view picking pass, since the instanced trees have no visible
  renderer to click.
- Debug tools (owner, 2026-12-07: "a way to see how the LOD is applied, with the trees per camera range"): a debug
  view that paints every tree in the colour of its LOD (and washes the dissolve bands towards white) through
  `MarinaLodDebugTint` in the fade include; Scene view gizmos around a chosen camera (LOD rings where they meet the
  ground, a label per ring with its trees, triangles in view, the cells, a dot per tree); the counts of the last frame
  drawn (`LastStats`) and of all trees per ring (`TakeCensus`); a top-down map of the rings
  (`Scripts/Editor/MarinaForestDebugMap.cs`) that saves as a PNG with a text file of the counts.
- `Scripts/Editor/MarinaForestInstancerEditor.cs`: an Inspector in the look of the owner's Arcade Weather Physics
  inspectors (about box, Field Descriptions switch, search, Expand / Collapse All, collapsible cards with a help
  button). It does not depend on the AWP code, on purpose, so it can move here.
- Auto Rebuild in the Editor: `ObjectChangeEvents` reads the trees again 0.4 s after a tree under the groups or a
  Terrain's TerrainData changes (a rebuild of the 47 157 trees takes about 0.5 s).
- `Tools~/shaders/make_fade_shaders.py`: makes the two shader copies from this package's wrappers.

Findings from that scene that the package should absorb:

- The fade noise may move every frame only for a camera with TAA, which blends it. Without TAA a moving noise
  flickers in the fade bands (mean second difference between frames with a still camera: 3.34 moving, 1.74 still).
- URP's TAA at its default base blend factor (0.90) shimmers on thin alpha-tested foliage; 0.95 removed most of it
  (pixels changing by more than 12/255: 0.30 % to 0.06 %) with the same detail when still.
- Leaf flutter in `AskrWind.hlsl` grows linearly with the wind strength at a fixed frequency (about 5 Hz with the
  default 2.5). With a strong wind (strength 0.9, gust amount 1) every leaf card shifts up to 5 cm along its
  normal five times a second: the cards tear apart and tremble up close. The scene divides the amplitude by
  `1 + strength / 0.25` and lowers the frequency to 72 %; pixels flashing in a 3 s close-up went from 1.06 % to
  0.02 %.
- URP depth priming and the vegetation shader do not agree in that project (recorded in the scene's notes); to be
  reproduced here.

## Where to find it (handover)

The work above is not in this repository. In the game project it was committed on 2026-12-07 (Driver2Driving
`main`, commit `37b56a3e`, "MangroveMarina: cena de teste dos MCPs…"); later commits there may have changed it, so
read `git log -- Assets/Playgrounds/MangroveMarina` first. The owner wants this item done in its own session (hub
thread record under `projects/driver2driving/threads/`, title "AskrForest: levar o Forest Instancer para o pacote
Unity do AskrGarden"); the scene keeps using its copy until the package version replaces it.

- **The game project's folder on this machine:** ask the owner's hub, `unity.playbook`:
  `python tools/playbook.py where driver2driving` (the scene is under `Assets/Playgrounds/MangroveMarina/`). Read its
  `AGENTS.md` before opening anything there; its Unity Editor is shared with other sessions.
- **History, measurements and why each choice was made:** the hub's thread
  `projects/driver2driving/threads/2026-12-04-nova-cena-unity-testar-mcps-do-askrgarden-e-pbrokkr-e-montar.md`
  (steps 13 to 18, in Portuguese) and the project memory `projects/driver2driving/memory/scene-assembly-facts.md`.
- **The code itself carries the reasons:** the header comment of `MarinaForestInstancer.cs` and of
  `MarinaLodFade.hlsl` list what was tried, what failed and the numbers.
- **Measuring tools used there:** `Tools~/video/pops.py` (popping cells in captured frames) and the flicker metric
  (mean second difference between frames) described in the thread; the acceptance below reuses them.

## Beyond trees

The owner asked (2026-12-07) whether the component could draw other objects too (rocks, props, anything placed many
times with a LOD Group). The drawing and the LOD rings do not care what the mesh is; what limits it is the shader:

- The dissolve needs the fade in the material's shader. Askr shaders get it from this item. For other objects, either
  a URP Lit wrapper with the fade (one more shader to keep in step with URP), a Shader Graph sub-graph that a user
  adds to a graph, or no dissolve (the LOD switches in one frame, as the scene does today for a shader it does not
  know).
- The impostor is AskrGarden's octahedral impostor. Another object needs one baked (the package's impostor baker
  would have to accept any mesh) or stops at its last mesh LOD.
- The wind, flutter and the debug colours are only for Askr shaders (or the wrapper above).

So: trees and bushes first; a generic "instanced LOD objects" mode after, with a list of supported shaders.

Lessons for the whole scene, not only trees (owner, 2026-12-07: "apply these improvements more generically, to
optimise the whole scene"), measured in the Editor at the reference view: 2 553 draw calls, 506 SetPass, 12.3 M
triangles, main thread 19.3 ms while the GPU took 10.2 ms. The CPU, not the GPU, was the limit, and most of it was
per-renderer work (culling, batching, shadow casters) for props and buildings that are plain GameObjects. What the
package can offer for that, after the forest:

- The same ring LOD and chunk culling for any prefab with a LOD Group, drawn instanced (the generic mode above).
- A note in the guide on URP's GPU Resident Drawer (Forward+, `BatchRendererGroup` underneath) for static props that
  keep their own renderers, and how it interacts with `forceRenderingOff` trees.
- Shadow proxies one LOD coarser and a shorter shadow distance for small objects (the scene's shadow pass was about
  1.7 ms of GPU).
- A debug HUD in the game project (Driver2Driving) shows CPU and GPU frame time, draw calls and trees per LOD in a
  build; reuse its numbers as the before / after for this item.

## Proposal

1. **Fade in the package shaders.** Add the distance cross-fade to `AskrVegetationPasses.hlsl` and
   `AskrImpostorPasses.hlsl` behind a keyword, every pass including the shadow caster, so no shader copy is needed.
   Keep LOD Group cross-fade working for non-instanced trees.
2. **`AskrForest` component** (Runtime): the instanced renderer, generalised from `MarinaForestInstancer` — sources
   (Terrains, parent transforms), LOD radii, band width, chunk and block size, shadow proxies, reflection cameras,
   fade noise per camera by TAA, Auto Rebuild. Its Inspector in the package's own look, with the debug section of the
   scene (LOD colours, gizmos, counts per ring, the map). Name without "Marina".
3. **Editor support**: live material edits, Scene view picking, a "Rebuild" action, and a short guide in
   `knowledge/product/unity-shaders.md` (TAA settings, shadow distance, when to use the component and when a LOD
   Group is enough).
4. **Wind**: make the flutter saturate with the wind in `AskrWind.hlsl` (a knee property), and replace the rigid
   shift of a card along its normal with a twist about its stem, so a strong wind bends leaves instead of
   splitting cards. Check the motion in calm, rain and storm.
5. **Grass**: the fade at the detail distance belongs to the grass mode still open in `unity-wind-shader`; do it
   there or here, once.

## Open questions

- BatchRendererGroup or GPU Resident Drawer instead of `RenderMeshInstanced`? The scene's approach costs 1.8 ms of
  script for 47 000 trees; a BRG version could cull on worker threads but is more code and URP-version sensitive.
- HDRP: the fade and the component are written for URP only.
- Should the package ship the cross-fade for Shader Graph users too (`Shaders/Graph/`)?
- Per-instance colour variation and wind phase come from the object matrix today; is that enough without
  per-instance properties?

## Acceptance (draft)

- A test scene in this repository's Unity check project with at least 40 000 trees keeps the script cost under
  2 ms per frame and shows no hard LOD switch in a recorded flyover (pop detector under a set threshold).
- The same scene with TAA off shows no flicker in the fade bands.
- Storm wind: no torn leaf cards in a close-up recording.
- Editing a tree material in the Inspector changes the drawn trees at once; clicking a tree in the Scene view
  selects it; moving or adding a tree redraws it without pressing Rebuild.
- The debug view, gizmos, counts and map show the same numbers as the scene's version for the same camera.
- `scripts/unity_shader_check.py` still compiles every pass with no message.
