---
type: Reference
title: OKF change bundles
description: One folder per implementation set, named by date and feature or fix.
tags: [okf, changes]
---

# OKF change bundles

Spec: [Open Knowledge Format (OKF)](https://github.com/GoogleCloudPlatform/knowledge-catalog/blob/main/okf/SPEC.md).

```
knowledge/changes/<yyyy-MM-dd>/<feature-or-fix-name>/
  README.md
  *.md
```

1. One directory = one implementation set. Follow-ups stay in the same directory.
2. Cross-repo work (for example a change that touches PBRGenerator too) uses the same `<feature-or-fix-name>` in every
   affected repository.
3. The bundle `README.md` lists issues/tasks (id and URL when known) and affected repositories.
4. Every file has OKF frontmatter (`type` required; prefer `title`, `description`, `tags`).
