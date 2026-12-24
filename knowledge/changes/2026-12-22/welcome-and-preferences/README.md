---
type: Change
title: Welcome window, preferences and automatic draft
description: The editor opens with a welcome window, keeps an automatic draft, lists the other Forge apps, and shows messages as toasts.
tags: [editor, welcome, preferences, forge, draft]
---

# Welcome window, preferences and automatic draft

- Task: owner's request (2026-12-22): the welcome wizard and style of YmirLand in AskrGarden.

## What changed

- **Welcome** (`Welcome.tsx`): new, open, import, continue; six ready trees; recent projects. The document loads behind it.
- **Draft** (`treegen/draft.py`, `/api/draft`): the unsaved tree is kept apart four seconds after an edit; **Recover draft**.
- **Preferences** in four tabs. **Forge apps** (`/api/apps`) replaces the PBrokkR field in Files: every Forge app found, how,
  its version, and a link for one in another place.
- **Toasts** with title, detail and an optional button.
- Docs: [`web-editor.md`](../../../product/web-editor.md), [`forge-apps.md`](../../../product/forge-apps.md).

## Checks

- `tests/test_welcome.py`; UI smoke.

## Not done

- The packaged programs were not rebuilt.
