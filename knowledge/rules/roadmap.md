---
type: Playbook
title: Roadmap items
description: Future work lives only in knowledge/roadmap/<status>/<item>/; the folder is the item's status.
tags: [agents, rules, roadmap, planning]
---

# Roadmap items

- Do file every piece of future work as `knowledge/roadmap/<status>/<item-name>/README.md` (kebab-case, no date,
  never renamed) and add a row to `knowledge/roadmap/README.md`.
- Status folders: `pending` (proposed, accepted, planned, blocked), `in-progress` (a change bundle exists),
  `in-validation` (implemented, checks running), `recheck-in-future` (delivered, named leftovers open), `done`
  (finished or dropped, with the reason).
- Do start each item README with a status block:
  `**Status:** <status> · **Priority:** <n or —> · **Created:** yyyy-MM-dd · **Updated:** yyyy-MM-dd · **Depends on:** <items or —> · **Origin:** <where it came from>`,
  then goal, what exists today (real file paths), proposal, open questions, draft acceptance.
- Do move the folder (not copy) when the status changes, and update the index the same day.
- Do keep the README's "Known limitations" in step with the open items.
- Do not keep roadmap lists in `product/`, in a change bundle or in chat. Do not invent owner decisions.
- Same convention as the sibling PBRGenerator repository.
