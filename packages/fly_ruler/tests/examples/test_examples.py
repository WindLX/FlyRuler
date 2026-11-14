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
        ("std/plot.py", ()),
        ("std/plot_record.py", ()),
        ("core/compilation_resources.py", ("--output", "output")),
        ("core/casadi_blocks.py", ("--output", "output")),
        ("core/sparse.py", ("--output", "output")),
        ("core/error_contracts.py", ()),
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


def test_plot_record_example_restores_data_and_python_presentation(
    tmp_path: Path,
) -> None:
    """真实进程覆盖Record落盘、无模型读取与生成Python配置重新应用。"""
    import runpy

    from fly_ruler_std.runtime import plot

    output = tmp_path / "plot-record"
    result = subprocess.run(
        [sys.executable, str(EXAMPLES / "std/plot_record.py"), "--output", str(output)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    report = json.loads(result.stdout.splitlines()[-1])
    assert report["curves"] == 2
    assert report["samples"] == 51
    assert report["presentation_roundtrip"] is True
    assert report["baseline_final_height"] == pytest.approx(5.1)
    assert (output / "climb.parquet").is_file()
    assert (output / "climb_metadata.json").is_file()
    namespace = runpy.run_path(str(output / "appearance.py"))
    presentation = namespace["presentation"]
    assert isinstance(presentation, plot.Presentation)
    assert presentation.curves["baseline.height"].step == "end"
    assert presentation.curves["baseline.height"].marker is True
    assert presentation.panels[0].title == "爬升比较 · 配置复用"


@pytest.mark.parametrize("gains", [(1.0, 2.0), (1.0, 3.0)])
def test_first_lesson_copied_source_compares_parameter_trajectories(
    tmp_path: Path, gains: tuple[float, float]
) -> None:
    """复制页面引用的完整代码运行，核对全部步进和初态，而非仅检查末行文本。"""
    import numpy as np

    source = (EXAMPLES / "mainline/first_order.py").read_text()
    lesson = source.split("# #region lesson\n", 1)[1].split("# #endregion lesson", 1)[0]
    script = tmp_path / "first_order.py"
    script.write_text(lesson)
    output = tmp_path / "samples"
    result = subprocess.run(
        [
            sys.executable,
            str(script),
            "--gain",
            *map(str, gains),
            "--output",
            str(output),
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    samples = np.loadtxt(output / "first_order.csv", delimiter=",")
    assert samples.shape == (51, 3)
    np.testing.assert_allclose(samples[:, 0], np.arange(51) * 0.1, atol=1e-12, rtol=0)
    for index, gain in enumerate(gains):
        expected = gain * (1.0 - 0.9 ** np.arange(51))
        np.testing.assert_allclose(samples[:, index + 1], expected, atol=1e-12, rtol=0)
        assert f"gain={gain:g}, t=5.0, x={expected[-1]:.6f}" in result.stdout
