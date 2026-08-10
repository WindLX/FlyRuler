"""Tests for lazy ImportError proxies when optional backends are missing."""

from __future__ import annotations

from importlib.util import find_spec

import fly_ruler_core as fr
import pytest


class TestLazyMissingBackend:
    """Calling a missing optional backend raises a clear ImportError."""

    @pytest.mark.skipif(
        find_spec("jax") is not None,
        reason="jax is installed; cannot test missing proxy",
    )
    def test_jax_proxy_raises_on_codegen(self):
        with pytest.raises(ImportError, match="pip install fly-ruler-core\\[jax\\]"):
            fr.backends.jax.create_codegen()

    @pytest.mark.skipif(
        find_spec("casadi") is not None,
        reason="casadi is installed; cannot test missing proxy",
    )
    def test_casadi_proxy_raises_on_runtime(self):
        with pytest.raises(ImportError, match="pip install fly-ruler-core\\[casadi\\]"):
            _ = fr.backends.casadi.runtime

    @pytest.mark.skipif(
        find_spec("jax") is not None,
        reason="jax is installed; cannot test missing proxy",
    )
    def test_jax_proxy_raises_on_array_ops(self):
        with pytest.raises(ImportError, match="Backend 'jax' is not available"):
            fr.backends.jax.zeros((3,))

    @pytest.mark.skipif(
        find_spec("casadi") is not None,
        reason="casadi is installed; cannot test missing proxy",
    )
    def test_casadi_proxy_raises_on_array_ops(self):
        with pytest.raises(ImportError, match="Backend 'casadi' is not available"):
            fr.backends.casadi.array([1.0, 2.0], (2,))


class TestBackendTypes:
    """Public backend objects are typed as Backend instances."""

    def test_numpy_is_backend(self):
        assert isinstance(fr.backends.numpy, fr.Backend)

    def test_jax_is_backend(self):
        if find_spec("jax") is not None:
            assert isinstance(fr.backends.jax, fr.Backend)
        else:
            assert not isinstance(fr.backends.jax, fr.Backend)

    def test_casadi_is_backend(self):
        if find_spec("casadi") is not None:
            assert isinstance(fr.backends.casadi, fr.Backend)
        else:
            assert not isinstance(fr.backends.casadi, fr.Backend)
