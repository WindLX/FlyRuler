"""文件操作使用 extended 路径；诊断和清单仍使用普通绝对路径。"""

import pytest
from fly_ruler_core._filesystem import (
    _copy_file,
    _normalized_path,
    _windows_extended_path,
)


@pytest.mark.parametrize(
    "source,expected",
    [
        (r"C:\models\a\..\library.pyd", r"\\?\C:\models\library.pyd"),
        (r"\\server\share\library.pyd", r"\\?\UNC\server\share\library.pyd"),
        (r"\\?\C:\models\library.pyd", r"\\?\C:\models\library.pyd"),
        (r"\\?\UNC\server\share\library.pyd", r"\\?\UNC\server\share\library.pyd"),
    ],
)
def test_windows_extended_paths(source, expected):
    assert _windows_extended_path(source) == expected


def test_normalized_path_expands_relative_segments(tmp_path):
    assert (
        _normalized_path(tmp_path / "space 中文" / ".." / "file") == tmp_path / "file"
    )


def test_copy_failure_keeps_original_error_and_stage(tmp_path):
    source, target = tmp_path / "missing", tmp_path / "destination" / "file"
    with pytest.raises(FileNotFoundError) as raised:
        _copy_file(source, target, stage="publish_native")
    notes = "\n".join(raised.value.__notes__)
    assert "publish_native" in notes and str(source) in notes and str(target) in notes
    assert "length=" in notes and "parent_exists=" in notes and "winerror=" in notes
