"""The random numbers behind the parts of an imported tree, so the import grows the tree of the file.

A fixed table of 9,999 numbers, read at a place that depends on a seed of the generator, on where the part stands in the
family of its ancestors, and on which property asks.
"""

from __future__ import annotations

import math
import os
from functools import lru_cache

import numpy as np

SIZE = 9999
FAMILY = 100_000  # the weight of a part's own number; that of its parent is a third of it, and so on up to the tree
BELL_AGAIN, BELL_OTHER, BELL_WIDTH = 133, 527, 2.0 / 7.0  # steps to the next pairs of a bell, and how wide it is
CELLS = (5, 10, 20, 40)  # cells of each octave of the noise, over one unit

# property -> (random seed of the generator, step in the table)
PLACES = {
    "Spine:Length:Absolute": ("Spine", 0),
    "Spine:Orientation:Start angle": ("Spine", 1),
    "Spine:Break:Chance": ("Spine", 2),
    "Spine:Break:Spot": ("Spine", 3),
    "Spine:Break:Seed": ("Spine", 4),
    "Spine:Orientation:Roll": ("Spine", 6),
    "Spine:Shape:Twist": ("Spine", 7),
    "Spine:Length:+ % of parent": ("Spine", 12),
    "Spine:Noise:Early:Amount": ("Spine", 14),
    "Spine:Noise:Late:Amount": ("Spine", 17),
    "Spine:Noise:Seed": ("Spine", 21),
    "Spine:Shape:Gravity": ("Spine", 34),
    "Spine:Jink:Seed": ("Spine", 50),
    "Spine:Orientation:Start roll": ("Spine", 58),
    "Spine:Shape:Zigzag:Intensity": ("Spine", 71),
    "Skin:Radius:Absolute": ("Branch", 0),
    "Skin:Radius:+ % of parent": ("Branch", 1),
    "Leaves:Size": ("Leaves", 0),
    "Leaves:Type": ("Leaves", 0),
    "Local Orientation:Sky influence": ("Leaves", 2),
    "Local Orientation:Fold": ("Leaves", 3),
    "Local Orientation:Align": ("Leaves", 4),
    "Local Orientation:Face": ("Leaves", 5),
    "Final Adjustments:Up": ("Leaves", 8),
    "Final Adjustments:Right": ("Leaves", 9),
    "Final Adjustments:Out": ("Leaves", 10),
    "Deformation:Fold": ("Leaves", 11),
    "Deformation:Curl": ("Leaves", 12),
    "Deformation:Scale:X": ("Leaves", 13),
    "Deformation:Scale:Y": ("Leaves", 14),
    "Deformation:Twist": ("Leaves", 43),
    "Shape:Scale:Width": ("Leaves", 3),
    "Shape:Fold": ("Leaves", 5),
    "Shape:Curl": ("Leaves", 6),
    "Shape:Gravity": ("Leaves", 23),
    "Shape:Roll": ("Leaves", 24),
}

@lru_cache(maxsize=1)
def table() -> np.ndarray:
    """The 9,999 numbers in 0-1: a Mersenne Twister of 32 bits seeded with 0, without its first number. The last word of
    each block of 624 mixes a constant instead of the first word of the block."""
    state = [0]
    for i in range(1, 624):
        state.append((1812433253 * (state[-1] ^ state[-1] >> 30) + i) & 0xFFFFFFFF)
    out: list[int] = []
    while len(out) <= SIZE:
        for i in range(624):
            low = state[i + 1] if i < 623 else 0x12FF34 if out else 0x403028
            y = state[i] & 0x80000000 | low & 0x7FFFFFFF
            state[i] = state[(i + 397) % 624] ^ y >> 1 ^ (0x9908B0DF if y & 1 else 0)
        for y in state:
            y ^= y >> 11
            y ^= y << 7 & 0x9D2C5680
            y ^= y << 15 & 0xEFC60000
            out.append((y ^ y >> 18) & 0xFFFFFFFF)
    numbers = np.array(out[1:SIZE + 1]) / 2.0 ** 32
    numbers.flags.writeable = False
    return numbers


# ---- the numbers a generator draws while it places its parts ----------------------------------------------------------
# They come one after the other from the same table, now of 10,000 numbers: the first number of the twister is its last.

ROW = SIZE + 1
STEP_START = 4  # draws before those of the first step
OF_THE_TREE = 1  # the seed of the Tree itself


@lru_cache(maxsize=1)
def _row() -> np.ndarray:
    return np.r_[table(), 0.5488135039273248]


@lru_cache(maxsize=1)
def _seeds() -> np.ndarray:
    """The seed a part gets by its place in the row, modulo SIZE. A table of 10,000 values."""
    return np.fromfile(os.path.join(os.path.dirname(os.path.abspath(__file__)), "spm_seeds.bin"), "<u2")


class Draws:
    """What a generator draws for its ``count`` parts on one parent. ``seed``: its Random Seeds:Generation.
    ``parent``: the seed of the parent, ``OF_THE_TREE`` or what ``part_seed`` gave for it."""

    def __init__(self, seed: int, parent: int, count: int) -> None:
        self.start, self.count = (int(seed) + int(parent)) % SIZE, count

    def part_seed(self, n: int) -> int:
        """The seed of part ``n``, for what grows on it."""
        return int(_seeds()[(self.start + self.count + 3 * n) % ROW])

    def turn(self, n: int, bell: bool = False, outliers: float = 0.0) -> float:
        """The number of the random part of Shared:Rotation, as ``drawn`` gives it."""
        return _shaped(lambda more: float(_row()[(self.start + self.count + 3 * n + more) % ROW]), bell, outliers)

    def turned(self) -> bool:
        """Whether the parts of this parent start on the other side (Align style 1)."""
        return float(_row()[(self.start + STEP_START - 1) % ROW]) < 0.5

    def step(self, i: int, before: int) -> float:
        """The number of step ``i``, that has ``before`` parts ahead of it: how many parts it has, or its random side."""
        return float(_row()[(self.start + STEP_START + i + before) % ROW])


def family_key(numbers: list[int]) -> int:
    """``numbers``: which child a part is of its parent, which one that is of its own, ..., up to the tree itself."""
    return sum((n + 1) * (FAMILY // 3 ** i) for i, n in enumerate(numbers))


def number(seed: int, key: int, step: int) -> float:
    """The number in 0-1 of one part for one property."""
    return float(table()[(int(seed) * key % 2 ** 32 + step) % SIZE])


def drawn(seed: int, key: int, step: int, bell: bool = False, outliers: float = 0.0) -> float:
    """The number of one part for one property the way the property wants it: even in 0-1, or from a ``bell`` around the
    middle; ``outliers`` pushes it away from the middle."""
    return _shaped(lambda more: number(seed, key, step + more), bell, outliers)


def _shaped(at, bell: bool, outliers: float) -> float:
    """``at(k)``: the number ``k`` places farther than that of the property."""
    if not bell and outliers <= 0.0:
        return at(0)
    x = 2.0 * at(0) - 1.0
    if bell:  # Marsaglia's polar method, a new pair until one falls inside the circle
        for turn in range(64):
            a = x if turn == 0 else 2.0 * at(BELL_AGAIN + turn) - 1.0
            b = 2.0 * at(BELL_OTHER + turn) - 1.0
            size = a * a + b * b
            if 0.0 < size < 1.0:
                x = BELL_WIDTH * a * math.sqrt(-2.0 * math.log(size) / size)
                break
    if outliers > 0.0:
        x = math.copysign(outliers + (1.0 - outliers) * abs(x), x)
    return 0.5 + 0.5 * x


def seeded(seed: int) -> float:
    """The number in 0-1 that a seed of its own (Break:Seed) stands for."""
    return float(table()[int(seed) % SIZE])


def _cells() -> list[np.ndarray]:
    """Where each octave of the noise finds its values: they were drawn cell by cell, all octaves in turn."""
    out: list[list[int]] = [[] for _ in CELLS]
    n = 0
    for cell in range(CELLS[-1]):
        for row, count in zip(out, CELLS):
            if cell < count:
                row.append(n)
                n += 1
    return [np.array(row) for row in out]


CELL_PLACES = _cells()


def noise(x: np.ndarray, start: int) -> np.ndarray:
    """Four octaves of straight lines between drawn values, the same again after every whole ``x``. Within +-1.875."""
    x = np.asarray(x, float)
    total = np.zeros(x.shape)
    for octave, (count, places) in enumerate(zip(CELLS, CELL_PLACES)):
        values = 2.0 * table()[(start + places) % SIZE] - 1.0
        cell = np.floor(x * count).astype(int)
        part = x * count - cell
        total += (values[cell % count] * (1.0 - part) + values[(cell + 1) % count] * part) / 2 ** octave
    return total
