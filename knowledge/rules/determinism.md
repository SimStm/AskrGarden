---
type: Playbook
title: Deterministic builds
description: Same document, same tree, byte for byte; randomness only from seeded per-node streams.
tags: [agents, rules, determinism]
---

# Deterministic builds

- Do take randomness only from `treegen.rng` streams derived from the graph seed and the node id.
- Do not use `random`, `numpy.random` global state, time, dict/set iteration order of unsorted data, or the cache
  state to decide geometry.
- Do keep node ids stable; never renumber them on load or save.
- Do bump the stream version in `treegen.rng` (and add a migration note) if a change must alter existing trees.
- Impostor pictures are the one exception: the graphics card draws them when there is one, and cards round differently. Set
  `TREEGEN_GPU=0` wherever bytes are compared or shipped (tests, samples, library).
