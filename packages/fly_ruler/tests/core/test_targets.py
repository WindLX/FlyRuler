import pytest
from fly_ruler_core import targets


def test_native_batch_target_rejects_invalid_dimensions() -> None:
    with pytest.raises(ValueError, match="batch_size"):
        targets.NativeBatchTarget(batch_size=0)
