"""统一版本管理脚本的行为回归测试。

脚本只在 ``--dry-run`` 或版本确实不同时才写盘，本文件因此只做只读盘点、幂等
写入与失败路径校验，不修改仓库中的版本来源。
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "version.py"
REPO = SCRIPT.parents[3]

SOURCE_PATHS = (
    "packages/fly_ruler/pyproject.toml",
    "packages/fly_ruler/rust/Cargo.toml",
    "packages/fly_ruler/rust/Cargo.lock",
    "uv.lock",
    "packages/fly_ruler/graph/package.json",
    "packages/fly_ruler/plot/package.json",
)

LOCK_PATHS_WITHOUT_VERSION = [
    "graph/pnpm-lock.yaml",
    "plot/pnpm-lock.yaml",
]


def run_version(*args: str) -> subprocess.CompletedProcess[str]:
    """运行版本管理脚本并捕获输出。

    Args:
        *args: 传给脚本的子命令与选项。

    Returns:
        已完成进程的结果，包含返回码、stdout 与 stderr。
    """
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        check=False,
        capture_output=True,
        text=True,
    )


def read_inventory() -> dict[str, Any]:
    """读取 ``show --json`` 的完整盘点结果。

    Returns:
        解析后的 JSON 对象。

    Raises:
        AssertionError: 脚本未以 0 退出。
    """
    result = run_version("show", "--json")
    assert result.returncode == 0, result.stderr
    payload: dict[str, Any] = json.loads(result.stdout)
    return payload


def test_show_covers_every_source_and_the_locks_without_project_version() -> None:
    """``show`` 列出当前来源与不携带项目版本的锁文件。"""
    result = run_version("show")
    assert result.returncode == 0, result.stderr
    for path in SOURCE_PATHS:
        assert path.removeprefix("packages/fly_ruler/") in result.stdout
    assert "不记录项目版本的锁文件（已核实）：" in result.stdout
    assert "工具版本（只读，来自 package.json 与 workflow pin）：" in result.stdout


def test_show_json_reports_one_consistent_version_and_the_tool_pins() -> None:
    """``show --json`` 给出机器可读的一致性、来源列表与工具版本。"""
    inventory = read_inventory()
    assert inventory["consistent"] is True
    sources = inventory["sources"]
    assert isinstance(sources, list)
    assert [source["path"] for source in sources] == list(SOURCE_PATHS)
    assert {source["value"] for source in sources} == {inventory["version"]}
    assert inventory["locks_without_project_version"] == LOCK_PATHS_WITHOUT_VERSION
    tools = inventory["tools"]
    assert isinstance(tools, list)
    assert {
        "pnpm（Graph）",
        "pnpm（Plot）",
        "node",
        "deno",
        "uv",
        "maturin",
    } <= {tool["tool"] for tool in tools}


def test_check_accepts_the_repository_version_and_a_v_prefixed_expectation() -> None:
    """``check`` 通过当前版本，``--expect`` 接受带 ``v`` 的 tag 名。"""
    version = read_inventory()["version"]
    assert run_version("check").returncode == 0
    result = run_version("check", "--expect", f"v{version}")
    assert result.returncode == 0, result.stderr
    assert f"版本一致：{version}" in result.stdout


def test_check_reports_the_expectation_mismatch_on_stderr() -> None:
    """``check --expect`` 与仓库版本不符时退出 1，且只在 stderr 报出差异。"""
    result = run_version("check", "--expect", "9.9.9")
    assert result.returncode == 1
    assert result.stdout == ""
    assert "期望版本 9.9.9，实际" in result.stderr


def test_set_dry_run_and_idempotent_set_leave_version_files_untouched() -> None:
    """``--dry-run`` 只列文件，重复设置当前版本不写盘。"""
    inventory = read_inventory()
    paths = [REPO / source["path"] for source in inventory["sources"]]
    before = {path: path.read_bytes() for path in paths}

    dry_run = run_version("set", "9.9.9", "--dry-run")
    assert dry_run.returncode == 0, dry_run.stderr
    assert "9.9.9" in dry_run.stdout
    assert len(paths) == len(SOURCE_PATHS)

    same = run_version("set", inventory["version"])
    assert same.returncode == 0, same.stderr
    assert {path: path.read_bytes() for path in paths} == before


def test_set_rejects_a_version_that_is_not_semantic() -> None:
    """非法版本号以退出码 2 拒绝，且不触碰任何版本文件。"""
    result = run_version("set", "1.2")
    assert result.returncode == 2
    assert "非法语义化版本" in result.stderr


def test_real_set_in_isolated_copy_does_not_recommend_studio(tmp_path: Path) -> None:
    """覆盖实际set后的操作提示，不修改工作区的版本字段。"""
    import shutil

    for relative in (*SOURCE_PATHS, "packages/fly_ruler/scripts/version.py"):
        destination = tmp_path / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / relative, destination)
    result = subprocess.run(
        [
            sys.executable,
            str(tmp_path / "packages/fly_ruler/scripts/version.py"),
            "set",
            "9.9.9",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    assert "建议的后续命令" in result.stdout
    assert "cd graph" in result.stdout
    assert "cd plot" in result.stdout
    assert "studio" not in result.stdout.lower()


def test_removed_no_docs_option_is_rejected() -> None:
    """安装示例不再承载版本源，不保留无效的兼容开关。"""
    help_result = run_version("set", "--help")
    assert help_result.returncode == 0
    assert "--no-docs" not in help_result.stdout
    result = run_version("set", "9.9.9", "--dry-run", "--no-docs")
    assert result.returncode == 2
    assert "unrecognized arguments: --no-docs" in result.stderr
