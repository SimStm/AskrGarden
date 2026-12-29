---
type: Change
title: Unity package name
description: The Unity package is br.dev.sims.askrgarden.forest, and an install removes the one with the old name.
tags: [change, okf, unity, engines]
---

# Unity package name

- `com.askrgarden.unity` became `br.dev.sims.askrgarden.forest`: packages of these apps are called `br.dev.sims.<app>.<asset>`.
- File GUIDs, assemblies and shader names did not change, so scenes, materials and prefabs keep working. For the same reason
  Unity refuses both packages in one project.
- `install_engine_package` removes `Packages/com.askrgarden.unity` after it wrote the new folder, only when the `package.json`
  in it has the old name. With `overwrite=False` the old one counts as a conflict.
- The guide starts with the install from GitHub: `https://github.com/SimStm/AskrGarden.git?path=/engine/unity`.

Test: `test_an_install_takes_the_place_of_the_old_package_name` in `tests/test_engines.py`.
