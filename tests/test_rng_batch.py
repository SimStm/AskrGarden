"""``rng.doubles`` is ``rng.stream(...).random`` for many keys: same numbers, to the bit."""
import numpy as np
import pytest

from treegen import rng


@pytest.mark.parametrize("seed", [0, 7, 2**32 - 1, 2**32, 2**64 - 1, rng.node_seed(3, "leaves")])
@pytest.mark.parametrize("width", [1, 2, 5])
def test_doubles_match_the_streams(seed, width):
    keys = np.random.default_rng(1).integers(0, 2**32, (40, width))
    keys[:10] = np.arange(10)[:, None]
    want = np.array([rng.stream(seed, *k).random(6) for k in keys])
    assert np.array_equal(rng.doubles(seed, keys, 6), want)


def test_no_keys_and_no_draws():
    assert rng.doubles(1, np.zeros((0, 2), int), 3).shape == (0, 3)
    assert rng.doubles(1, np.zeros((4, 2), int), 0).shape == (4, 0)
