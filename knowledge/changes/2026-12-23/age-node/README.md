---
type: Change
title: Age node
description: A modifier that shows the finished tree at any moment of its life.
tags: [nodes, modifiers, growth]
---

# Age node

- Task: growth stages of a tree.

A modifier, `age`, works on the
skeleton of any tree: drag it to scrub, or export once per age for growth stages.

## Rules

- A stem reaches its length in `height_first` (0.6) of the life it has left when it is born.
- Each stretch thickens from the moment it is made, so the tip of a young stem is thin and a fork stays continuous.
- `crown_rises` (0.8) mixes two ways to place branches: 0 waits until the parent reaches the final place, 1 climbs with the
  parent. The first try had only the former: a young forked oak was a bare, blunt post.
- Stems not born yet are hidden, not removed: random numbers stay with their stems.

## Limits

- Leaves are placed again at each age, so they do not keep their places. No animation is exported.
- The `.spm` writer passes the node through with a warning.
