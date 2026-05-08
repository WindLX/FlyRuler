"""
Pytest configuration and fixtures for fly_ruler_std tests.
"""

import pytest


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
    from fly_ruler_std.backends import JAXBackend

    return JAXBackend


@pytest.fixture(params=["numpy", "casadi", "jax"])
def all_backends(request):
    """Parametrized fixture that provides all backends for consistency tests."""
    from fly_ruler_std.backends import CasADiBackend, JAXBackend, NumpyBackend

    backends = {
        "numpy": NumpyBackend,
        "casadi": CasADiBackend,
        "jax": JAXBackend,
    }
    return backends[request.param]


@pytest.fixture(params=["numpy", "jax"])
def numeric_backends(request):
    """Parametrized fixture for numeric-only backends (not symbolic)."""
    from fly_ruler_std.backends import JAXBackend, NumpyBackend

    backends = {
        "numpy": NumpyBackend,
        "jax": JAXBackend,
    }
    return backends[request.param]
