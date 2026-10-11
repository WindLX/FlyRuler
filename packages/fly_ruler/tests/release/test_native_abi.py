"""本机安装验收与 manylinux 发布基线的边界。"""

from pathlib import Path
from subprocess import CompletedProcess
from typing import Literal
from unittest.mock import patch

import pytest
from verify_wheel import native_versions


def test_release_rejects_new_glibc_but_local_records_it(tmp_path: Path) -> None:
    core = tmp_path / "fly_ruler_core/_core.abi3.so"
    core.parent.mkdir()
    core.touch()
    versions = CompletedProcess([], 0, stdout="GLIBC_2.17 GLIBC_2.34")
    dependencies = CompletedProcess([], 0, stdout="libc.so.6 => /lib/libc.so.6")
    with (
        patch("verify_wheel.subprocess.run", return_value=versions),
        pytest.raises(RuntimeError, match="GLIBC_2.34, above 2.28"),
    ):
        native_versions(tmp_path)
    with patch("verify_wheel.subprocess.run", side_effect=[versions, dependencies]):
        assert native_versions(tmp_path, profile="local") == {
            "fly_ruler_core/_core.abi3.so": "2.34"
        }


def test_release_accepts_supported_symbols(tmp_path: Path) -> None:
    core = tmp_path / "fly_ruler_core/_core.abi3.so"
    core.parent.mkdir()
    core.touch()
    with patch(
        "verify_wheel.subprocess.run",
        side_effect=[
            CompletedProcess([], 0, stdout="GLIBC_2.9 GLIBC_2.17 GLIBC_2.28"),
            CompletedProcess([], 0, stdout="libc.so.6 => /lib/libc.so.6"),
        ],
    ):
        assert native_versions(tmp_path) == {"fly_ruler_core/_core.abi3.so": "2.28"}


@pytest.mark.parametrize("profile", ["local", "release"])
def test_both_profiles_reject_missing_runtime_dependency(
    tmp_path: Path, profile: Literal["local", "release"]
) -> None:
    core = tmp_path / "fly_ruler_core/_core.abi3.so"
    core.parent.mkdir()
    core.touch()
    with (
        patch(
            "verify_wheel.subprocess.run",
            side_effect=[
                CompletedProcess([], 0, stdout="GLIBC_2.28"),
                CompletedProcess([], 0, stdout="libmissing.so => not found"),
            ],
        ),
        pytest.raises(RuntimeError, match="missing runtime dependency"),
    ):
        native_versions(tmp_path, profile=profile)
