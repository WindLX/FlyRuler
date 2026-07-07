"""Packaged F-16 aerodynamic table loading helpers."""

from __future__ import annotations

from functools import lru_cache
from importlib import resources

import numpy as np
from numpy.typing import NDArray


@lru_cache(maxsize=None)
def load_vector(name: str) -> NDArray[np.float64]:
    """Load a one-dimensional ``.dat`` vector from package resources."""

    text = resources.files("fr_f16.data").joinpath(name).read_text()
    return np.fromstring(text, sep=" ", dtype=np.float64)


@lru_cache(maxsize=None)
def load_table(name: str, shape: tuple[int, ...]) -> NDArray[np.float64]:
    """Load a pyf16 tensor using the source C column-major indexing convention."""

    raw = load_vector(name)
    expected = int(np.prod(shape))
    if raw.size != expected:
        raise ValueError(f"{name}: expected {expected} values, found {raw.size}")
    return raw.reshape(shape, order="F")


ALPHA1 = "ALPHA1.dat"
ALPHA2 = "ALPHA2.dat"
BETA1 = "BETA1.dat"
DH1 = "DH1.dat"
DH2 = "DH2.dat"
