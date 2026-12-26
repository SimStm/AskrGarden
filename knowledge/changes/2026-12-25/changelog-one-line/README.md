---
type: Change
title: One line per paragraph in the CHANGELOG and the releases
description: No line breaks inside paragraphs, change bundles in parentheses after each item, and release notes without bundle links.
tags: [change, okf, docs, release]
---

# One line per paragraph in the CHANGELOG and the releases

GitHub keeps the line breaks of a release text, so notes broken at 120 columns showed up as short, ragged lines, with links to change bundles above the text that lead nowhere from a release page.

- `CHANGELOG.md`: every paragraph and item is one line. The bundle of an item stands after it, in parentheses. The whole file was rewritten this way; the wording is the same.
- `scripts/release.py notes`: takes the bundle links out and joins broken lines, so a release is right even if the CHANGELOG is not.
- `tests/test_release.py`: fails when the CHANGELOG has a broken paragraph or an `OKF:` line.
- `AGENTS.md`: the rule.

Releases already published keep their text.
