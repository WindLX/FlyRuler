"""
Pytest configuration and fixtures for fly_ruler_std tests.
"""

import pytest

from fly_ruler_std.backends import JAXBackend

jax_available = JAXBackend is not None


@pytest.fixture
def numpy_backend():
    """Provide NumPy backend for testing."""
    from fly_ruler_std.backends import NumpyBackend

    return NumpyBackend


@pytest.fixture
def casadi_backend():
    """Provide CasADi backend for testing."""
    from fly_ruler_std.backends import CasADiBackend

    return CasADiBackend


@pytest.fixture
def jax_backend():
    """Provide JAX backend for testing."""
    if not jax_available:
        pytest.skip("JAX is not installed")
    return JAXBackend


@pytest.fixture(
    params=[
        "numpy",
        "casadi",
        pytest.param(
            "jax",
            marks=pytest.mark.skipif(not jax_available, reason="JAX is not installed"),
        ),
    ]
)
def all_backends(request):
    """Parametrized fixture that provides all backends for consistency tests."""
    from fly_ruler_std.backends import CasADiBackend, NumpyBackend

    backends = {
        "numpy": NumpyBackend,
        "casadi": CasADiBackend,
        "jax": JAXBackend,
    }
    return backends[request.param]


@pytest.fixture(
    params=[
        "numpy",
        pytest.param(
            "jax",
            marks=pytest.mark.skipif(not jax_available, reason="JAX is not installed"),
        ),
    ]
)
def numeric_backends(request):
    """Parametrized fixture for numeric-only backends (not symbolic)."""
    from fly_ruler_std.backends import NumpyBackend

    backends = {
        "numpy": NumpyBackend,
        "jax": JAXBackend,
    }
    return backends[request.param]
