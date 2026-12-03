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

The editor is a static build served by the Python server. Since `knowledge/changes/2026-12-03/desktop-editor-ux/`
it already behaves like a desktop app inside the browser (menu bar, dock layout, command palette, shortcuts, saved
preferences) and `treegen serve --app` opens it in a chromeless Edge / Chrome window. What is still missing is the
packaging: one installable program that starts the server by itself, with native file dialogs and file
associations.

## Proposal

- Tauri (small, uses the system web view) as the first choice, Electron as fallback; the shell starts the Python server as a sidecar and opens the editor.
- Packaging Python: an embedded/portable Python with numpy, or PyInstaller for the server.

## Acceptance (draft)

Out of scope now (owner, 2026-12-03).
