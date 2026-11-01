"""已交付示例的真实进程验收，隔离输出和编译缓存。"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


@pytest.mark.parametrize(
    ("script", "arguments"),
    [
        ("mainline/hybrid_system.py", ("--backend", "all", "--output", "output")),
        ("std/workflow.py", ("--output", "output")),
        ("std/graph.py", ()),
        ("core/compilation_resources.py", ("--output", "output")),
        ("core/casadi_blocks.py", ("--output", "output")),
        ("core/sparse.py", ("--output", "output")),
    ],
)
def test_delivered_example_runs_without_repository_outputs(
    script: str, arguments: tuple[str, ...]
) -> None:
    with TemporaryDirectory(prefix="flyruler-example-") as directory:
        result = subprocess.run(
            [sys.executable, str(EXAMPLES / script), *arguments],
            cwd=directory,
            env=os.environ | {"JAX_PLATFORMS": "cpu", "JAX_ENABLE_X64": "true"},
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
    assert result.returncode == 0, result.stdout + result.stderr
    if script == "core/sparse.py":
        values = json.loads(result.stdout)
        assert values["value"] == [0.5, 6.0]
        assert values["query_jvp"] == [1.0, 2.0]
        assert values["scheduled_hessian"] == [2.0, 4.0]


def test_graph_example_saves_then_views_existing_artifact(tmp_path: Path) -> None:
    """教学源同时覆盖保存后查看，以及不重新编译的磁盘查看。"""
    artifact = tmp_path / "graph-model"
    for arguments in (("--save", str(artifact)), ("--artifact", str(artifact))):
        result = subprocess.run(
            [sys.executable, str(EXAMPLES / "std/graph.py"), *arguments],
            cwd=tmp_path,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert "GraphExample http://127.0.0.1:" in result.stdout
    assert (artifact / "manifest.json").is_file()
