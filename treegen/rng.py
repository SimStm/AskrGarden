"""Seeded random streams.

Every node gets its own stream from a stable hash of ``(graph seed, node id, stream version)``, so editing one node
never re-rolls another (knowledge/rules/determinism.md). Sub-streams (per stem, per leaf) derive from the node stream
seed plus integer keys, never from the order in which other code consumed numbers.
"""

from __future__ import annotations

import hashlib

import numpy as np

STREAM_VERSION = 1


def node_seed(seed: int, node_id: str, seed_offset: int = 0, version: int = STREAM_VERSION) -> int:
    """64-bit integer seed of one node's stream."""
    text = f"treegen/{version}/{int(seed)}/{node_id}/{int(seed_offset)}"
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "little")


def stream(base_seed: int, *keys: int) -> np.random.Generator:
    """A numpy Generator for ``base_seed`` refined by non-negative integer ``keys`` (stem index, leaf index...)."""
    entropy = [int(base_seed) & 0xFFFFFFFFFFFFFFFF] + [int(k) & 0xFFFFFFFFFFFFFFFF for k in keys]
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(entropy)))


def sub_seed(base_seed: int, *keys: int) -> int:
    """A derived 64-bit seed, stored on stems so later stages can make their own streams."""
    text = "/".join(str(int(k)) for k in (base_seed, *keys))
    return int.from_bytes(hashlib.sha256(text.encode("ascii")).digest()[:8], "little")
