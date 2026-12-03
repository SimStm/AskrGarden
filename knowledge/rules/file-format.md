---
type: Playbook
title: Native file format changes
description: The .treegen.json format is versioned; changes need a schema bump, a migration and a fixture.
tags: [agents, rules, file-format]
---

# Native file format changes

- Do bump `schema_version` only when an older reader would misread the new file; add `migrate_<n>_to_<n+1>` and a
  fixture under `tests/fixtures/projects/v<n+1>/`.
- Do keep paths relative with forward slashes; refuse absolute paths on save.
- Do keep editor-only state under `editor`.
- Do not change key order, indentation or float rounding of the writer without updating every fixture in the same
  change.
- See also: `knowledge/product/file-format.md`.
