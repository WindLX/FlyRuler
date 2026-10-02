from dataclasses import FrozenInstanceError

import fly_ruler_core as fr
import pytest


def test_builtin_targets_are_typed_values() -> None:
    assert fr.targets.numpy.name == "numpy"
    assert fr.targets.jax.name == "jax"
    assert fr.targets.casadi.name == "casadi"


def test_native_scalar_and_batch_targets_have_distinct_abis() -> None:
    scalar = fr.targets.NativeTarget()
    batch = fr.targets.NativeBatchTarget(batch_size=1)

    assert type(scalar) is not type(batch)
    with pytest.raises(FrozenInstanceError):
        scalar.num_threads = 2  # type: ignore[misc]


def test_native_batch_target_rejects_invalid_dimensions() -> None:
    with pytest.raises(ValueError, match="batch_size"):
        fr.targets.NativeBatchTarget(batch_size=0)
