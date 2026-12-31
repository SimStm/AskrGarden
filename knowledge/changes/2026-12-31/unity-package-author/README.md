---
type: Change
title: SIMSDEV as the author of the Unity package
description: The Package Manager shows SIMSDEV, with a link to the Forge site, as the author of the Unity package.
tags: [unity, package]
timestamp: 2026-12-31
---

# SIMSDEV as the author of the Unity package

The Package Manager of Unity showed no known author. `engine/unity/package.json` now has the author with a name and a link, in the format of the package manifest of Unity: `"author": { "name": "SIMSDEV", "url": "https://forge.sims.dev.br" }`. Nothing else changes, and the package keeps its name and version.

- **Issues:** asked by the owner in conversation; no issue.
- **Repositories:** askrgarden; the same change goes to ymirland.
