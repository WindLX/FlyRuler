"""记录元数据只接受有明确 JSON 表示的值，不把未知对象静默字符串化。"""

import pytest
from fly_ruler_std.runtime.record.recorder import _json_value


def test_metadata_preserves_nested_values_and_rejects_unsupported_objects() -> None:
    assert _json_value({"values": (True, 1, 2.5, None), 3: "label"}) == {
        "values": [True, 1, 2.5, None],
        "3": "label",
    }
    with pytest.raises(TypeError, match="Unsupported record metadata value: object"):
        _json_value({"nested": [object()]})
