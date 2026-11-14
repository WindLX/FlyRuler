"""Windows DLL 载入使用扩展路径；公开 artifact 路径不变。"""

from pathlib import Path

import pytest
from fly_ruler_core._filesystem import _windows_extended_path
from fly_ruler_core.runtime import native


@pytest.mark.parametrize(
    "source,expected",
    [
        (r"C:\models\library.pyd", r"\\?\C:\models\library.pyd"),
        (r"\\server\share\library.pyd", r"\\?\UNC\server\share\library.pyd"),
        (r"\\?\C:\models\library.pyd", r"\\?\C:\models\library.pyd"),
    ],
)
def test_windows_library_load_uses_extended_absolute_path(
    source, expected, monkeypatch
):
    locations = []

    def capture(name, location):
        locations.append((name, location))
        return None

    with monkeypatch.context() as scope:
        scope.setattr(native.sys, "platform", "win32")
        scope.setattr(native.importlib.machinery, "EXTENSION_SUFFIXES", [".pyd"])
        scope.setattr(
            native, "_filesystem_path", lambda path: _windows_extended_path(source)
        )
        scope.setattr(native.importlib.util, "spec_from_file_location", capture)
        with pytest.raises(RuntimeError, match="Failed to load native module"):
            native._load_native_functions(Path("library.pyd"), None, batch_size=None)
    assert locations == [("library", expected)]
