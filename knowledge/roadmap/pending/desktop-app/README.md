---
type: Reference
title: desktop-app
description: Desktop app around the local editor (design only).
tags: [roadmap, pending]
---

# desktop-app

**Status:** pending · **Priority:** — · **Created:** 2026-12-03 · **Updated:** 2026-12-03 · **Depends on:** web-editor · **Origin:** Owner's future list / research, 2026-12-03

## Goal

Desktop app around the local editor (design only).

## What exists today

The editor is a static build served by the Python server.

## Proposal

- Tauri (small, uses the system web view) as the first choice, Electron as fallback; the shell starts the Python server as a sidecar and opens the editor.
- Packaging Python: an embedded/portable Python with numpy, or PyInstaller for the server.

## Acceptance (draft)

Out of scope now (owner, 2026-12-03).
