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


# ---- many streams at once ----------------------------------------------------------------------------------------
# ``doubles`` gives exactly what ``stream(base_seed, *key).random(draws)`` gives for every key, without making one
# Generator per leaf. It follows NumPy's SeedSequence (O'Neill's seed_seq mixing) and PCG64 (XSL-RR), whose streams
# NumPy guarantees not to change. ``Generator.uniform(a, b)`` is ``a + (b - a) * random()``.

_MULT_HI, _MULT_LO = np.uint64(0x2360ED051FC65DA4), np.uint64(0x4385DF649FCCF645)
_LOW32 = np.uint64(0xFFFFFFFF)


def _shift_mix(v: np.ndarray) -> np.ndarray:
    return v ^ (v >> np.uint32(16))


def _mul_hi(a: np.ndarray, b: np.uint64) -> np.ndarray:
    """High 64 bits of the 128-bit product."""
    s = np.uint64(32)
    a0, a1, b0, b1 = a & _LOW32, a >> s, b & _LOW32, b >> s
    p01, p10 = a0 * b1, a1 * b0
    mid = ((a0 * b0) >> s) + (p01 & _LOW32) + (p10 & _LOW32)
    return a1 * b1 + (p01 >> s) + (p10 >> s) + (mid >> s)


def doubles(base_seed: int, keys: np.ndarray, draws: int) -> np.ndarray:
    """``(len(keys), draws)`` numbers in [0, 1): row i holds the first draws of ``stream(base_seed, *keys[i])``.

    ``keys`` is ``(m, k)`` with integers in ``0 .. 2**32 - 1``.
    """
    keys = np.asarray(keys)
    m = len(keys)
    if not m or not draws:
        return np.zeros((m, draws))
    seed = int(base_seed) & 0xFFFFFFFFFFFFFFFF
    words = [seed & 0xFFFFFFFF] + ([seed >> 32] if seed >> 32 else [])
    entropy = [np.full(m, w, np.uint32) for w in words] + [keys[:, j].astype(np.uint32) for j in range(keys.shape[1])]
    with np.errstate(over="ignore"):
        state = 0x43B0D7E5

        def hashed(v):
            nonlocal state
            v = v ^ np.uint32(state)
            state = (state * 0x931E8875) & 0xFFFFFFFF
            return _shift_mix(v * np.uint32(state))

        def mixed(x, y):
            return _shift_mix(np.uint32(0xCA01F9DD) * x - np.uint32(0x4973F715) * y)

        zero = np.zeros(m, np.uint32)
        pool = [hashed(entropy[i] if i < len(entropy) else zero) for i in range(4)]
        for src in range(4):
            for dst in range(4):
                if src != dst:
                    pool[dst] = mixed(pool[dst], hashed(pool[src]))
        for extra in entropy[4:]:
            for dst in range(4):
                pool[dst] = mixed(pool[dst], hashed(extra))
        state, out = 0x8B51F9DD, []
        for i in range(8):
            v = pool[i % 4] ^ np.uint32(state)
            state = (state * 0x58F38DED) & 0xFFFFFFFF
            out.append(_shift_mix(v * np.uint32(state)).astype(np.uint64))
        w = [out[2 * i] | (out[2 * i + 1] << np.uint64(32)) for i in range(4)]
        one = np.uint64(1)
        inc_hi, inc_lo = (w[2] << one) | (w[3] >> np.uint64(63)), (w[3] << one) | one

        def add(ah, al, bh, bl):
            lo = al + bl
            return ah + bh + (lo < al), lo

        def step(hi, lo):
            return add(_mul_hi(lo, _MULT_LO) + hi * _MULT_LO + lo * _MULT_HI, lo * _MULT_LO, inc_hi, inc_lo)

        hi, lo = step(*add(inc_hi, inc_lo, w[0], w[1]))  # state 0 stepped once is inc
        rows = np.empty((m, draws))
        for d in range(draws):
            hi, lo = step(hi, lo)
            x, r = hi ^ lo, hi >> np.uint64(58)
            x = (x >> r) | (x << ((np.uint64(64) - r) & np.uint64(63)))
            rows[:, d] = (x >> np.uint64(11)).astype(np.float64) * (1.0 / 9007199254740992.0)
    return rows
