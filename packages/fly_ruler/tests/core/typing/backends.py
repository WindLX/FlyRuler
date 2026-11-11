"""Backend arrays remain typed independently of artifact generation."""

from typing import assert_type

from fly_ruler_core import backends
from fly_ruler_core.backend_spec import Backend
from fly_ruler_core.runtime.backend import CasadiDMArray, JaxArray, NumpyArray

assert_type(backends.numpy, Backend[NumpyArray])
assert_type(backends.jax, Backend[JaxArray])
assert_type(backends.casadi, Backend[CasadiDMArray])
