from dataclasses import FrozenInstanceError

import pytest
from fly_ruler_core import targets


def test_builtin_targets_are_typed_values() -> None:
    assert targets.numpy.name == "numpy"
    assert targets.jax.name == "jax"
    assert targets.casadi.name == "casadi"


def test_native_scalar_and_batch_targets_have_distinct_abis() -> None:
    scalar = targets.NativeTarget()
    batch = targets.NativeBatchTarget(batch_size=1)

    assert type(scalar) is not type(batch)
    with pytest.raises(FrozenInstanceError):
        scalar.num_threads = 2  # type: ignore[misc]


def test_native_batch_target_rejects_invalid_dimensions() -> None:
    with pytest.raises(ValueError, match="batch_size"):
        targets.NativeBatchTarget(batch_size=0)
