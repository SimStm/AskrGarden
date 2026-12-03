---
type: Playbook
title: Local environment stays inside the repo
description: The venv, the pip cache, npm packages and generated files live in the repo and are git-ignored.
tags: [agents, rules, environment, windows, macos]
---

# Local environment stays inside the repo

- Do use the repo venv: `.venv\Scripts\python` (Windows) or `.venv/bin/python` (macOS, Linux).
- Do set `PIP_CACHE_DIR` to `.cache/pip` inside the repo before any `pip install`.
- Do install npm packages only inside `web/` (`web/node_modules/`), never globally.
- Do keep generated files under `out/` (git-ignored).
- Do not install programs globally (Blender, SDKs, global npm/pip packages) or download more than 50 MB without the
  owner's yes.
- Do keep the launchers working on Windows (`.cmd`, CRLF) and macOS/Linux (`.sh`, LF); see `.gitattributes`.
