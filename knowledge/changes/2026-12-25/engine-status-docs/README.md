---
type: Change
title: Engine status in the documentation
description: The READMEs and the documentation site say what was checked in Unity and Godot since 1.6.0.
tags: [change, okf, docs, unity, godot]
---

# Engine status in the documentation

The text still described the state before 1.6.0. What changed, in English and Portuguese:

- **Unity**: the package is used in a real scene (a valley with a town and its forests). The trees were looked at in built
  games on 2026-12-24, Unity 6000.6, Windows, Direct3D 12: URP 17.6 with the hand-written shaders and HDRP 17.6 with the
  Shader Graph versions. Before, HDRP was only compiled. The GLB route and the wind motion by eye are still unchecked.
- **Godot**: the main README still said the add-on had never run; it is checked in Godot 4.8 with Forward+
  ([`godot-blender-checked`](../../2026-12-23/godot-blender-checked/README.md)).
- **Forests**: the main README still said the package had no forest renderer; `AskrGpuForest` is there, for URP.

Files: `README.md`, `engine/unity/README.md`, `docs/site/` (`engines/unity-package.md`, `engines/shaders.md`,
`limitations.md` and their `pt-BR` twins). Only documentation: no build, export or shader changed.

Affected repository: AskrGarden.
