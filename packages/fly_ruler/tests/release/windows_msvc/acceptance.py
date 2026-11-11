"""在已安装源码 wheel 的 Windows 容器中验收 MSVC native 与搬迁恢复。"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

import fly_ruler_core as core
import numpy as np
from fly_ruler_core import api as fr
from fly_ruler_core import artifacts, runtime, targets


def system():
    """同一模型覆盖 linear/cubic、固定稀疏矩阵及可变参数。"""

    @fr.block
    def Plant():
        u = fr.input("u", 4)
        x = fr.state("x", 1, default=[0.2])
        history = fr.dstate("history", 1, default=[0.1])
        gain = fr.param("gain", default=[0.7])
        nodes = np.linspace(-1, 2, 26)
        linear = fr.resource.interpolator(
            "linear", [nodes], np.sin(nodes[:, None] + np.arange(64)[None, :] * 0.1)
        )
        matrices = np.zeros((26, 3, 3))
        matrices[:, 0, 0] = np.cos(nodes)
        matrices[:, 1, 2] = nodes**3
        matrices[:, 2, 1] = 2 + nodes
        cubic = fr.resource.matrix_table(
            "cubic", [nodes], matrices, sparse=True, method="cubic"
        )
        fixed = fr.math.matrix([[2.0, 0, 1], [0, -1, 0], [3, 0, 4]], sparse=True)
        q = u[0] + x * x
        table = linear(q) * gain
        fr.output("table", table)
        fr.output("product", cubic(q) @ u[1:])
        fr.output("fixed", fixed @ u[1:])
        fr.dynamics({x: 0.001 * fr.math.sum(table) + gain * u[0] + history})
        fr.next_step({history: history + 1})
        fr.constrain({x: fr.math.clip(x, -1, 1)})

    @fr.system
    def System():
        u = fr.input("u", 4)
        plant = Plant("plant")
        u >> plant.u
        fr.export(table=plant.table, product=plant.product, fixed=plant.fixed)

    return System.build("MsvcResources")


def evaluate(model, arguments):
    """显式消费所有公开数值入口，不依赖生成器内部函数名。"""
    continuous = model.continuous_fn(0.0, *arguments)
    discrete = model.discrete_fn(0.0, *arguments)
    return {
        **{f"continuous_{i}": np.asarray(v) for i, v in enumerate(continuous)},
        **{f"discrete_{i}": np.asarray(v) for i, v in enumerate(discrete)},
        "constrain": np.asarray(model.constrain_fn(0.0, *arguments)),
        "observe": np.asarray(model.observe_fn(0.0, *arguments)),
        "flow_zero": np.asarray(model.flow_fn(0.0, *arguments, 0.0)),
        "flow_nonzero": np.asarray(model.flow_fn(0.0, *arguments, 0.07)),
    }


def target(mode, batch_size, build=None):
    if batch_size is None:
        return targets.NativeTarget(
            resource_mode=mode, build=build or targets.NativeBuildOptions()
        )
    return targets.NativeBatchTarget(
        batch_size,
        num_threads=2,
        resource_mode=mode,
        build=build or targets.NativeBuildOptions(),
    )


def assert_msvc(log: str) -> None:
    for language in ("C", "CXX"):
        if f"The {language} compiler identification is MSVC" not in log:
            raise AssertionError(f"{language} was not built with MSVC")


def prepare_case(output, reference, mode, batch_size, build, *, require_msvc=True):
    """生成并对拍单个目标，保存搬迁包和期望值；退出后才能删除 Windows DLL。"""
    label = f"{mode}-{'scalar' if batch_size is None else 'batch'}"
    directory = output / label
    directory.mkdir()
    cache = directory / "cache"
    compiler_context = core.OperationContext(
        store=cache, parallel_jobs=2, build_verbose=True
    )
    model = runtime.bind(
        core.compiler.compile(
            reference.program,
            target=target(mode, batch_size, build),
            context=compiler_context,
            options=reference.target_program.options,
        )
    )
    assert model.artifact is not None
    log = model.artifact.file(artifacts.ArtifactFile.CONFIGURE_LOG).read_text(
        encoding="utf-8"
    )
    if require_msvc:
        assert_msvc(log)
    (directory / "configure.log").write_text(log, encoding="utf-8")
    shutil.copy2(
        model.artifact.file(artifacts.ArtifactFile.BUILD_LOG), directory / "build.log"
    )
    cases = []
    for gain in (0.7, 1.3):
        rows = [
            (
                np.array([0.2]),
                np.array([0.1]),
                np.array([q, 1.0, 2.0, 3.0]),
                np.array([gain]),
            )
            for q in (-1.3, 2.5)[: batch_size or 1]
        ]
        expected_rows = [evaluate(reference, row) for row in rows]
        arguments = (
            tuple(np.stack([row[i] for row in rows]) for i in range(4))
            if batch_size is not None
            else rows[0]
        )
        expected = {
            key: np.concatenate([row[key].reshape(-1) for row in expected_rows])
            for key in expected_rows[0]
        }
        actual = evaluate(model, arguments)
        for key, value in expected.items():
            np.testing.assert_allclose(
                actual[key].reshape(-1), value, atol=1e-10, rtol=1e-10
            )
        cases.append(
            {
                "arguments": [a.tolist() for a in arguments],
                "expected": {key: value.tolist() for key, value in expected.items()},
            }
        )
    saved = core.artifacts.save(
        model.target_program, output_dir=directory / "original-bundle"
    )
    moved = directory / "relocated bundle"
    shutil.move(saved, moved)
    expectation = directory / "expected.json"
    expectation.write_text(
        json.dumps({"mode": mode, "batch_size": batch_size, "cases": cases})
    )
    return {"mode": mode, "batch_size": batch_size, "status": "passed"}


def verify_relocated(directory, mode):
    """生产进程结束后删除原缓存，再在新进程检验搬迁和资源缺失。"""
    shutil.rmtree(directory / "cache")
    moved = directory / "relocated bundle"
    expectation = directory / "expected.json"
    # This process owns a different extension context and cannot reuse model's
    # loaded module or resources. The path deliberately contains spaces.
    command = [
        sys.executable,
        str(Path(__file__).resolve()),
        "--probe",
        str(moved),
        "--expected",
        str(expectation),
    ]
    subprocess.run(command, cwd=directory, check=True)
    if mode == "external_npz":
        package = core.artifacts.open(moved).file(
            artifacts.ArtifactFile.NATIVE_RESOURCES
        )
        package.rename(package.with_suffix(".missing"))
        missing = subprocess.run(command, cwd=directory, capture_output=True, text=True)
        if missing.returncode == 0:
            raise AssertionError("A fresh process accepted a missing external resource")
        (directory / "missing-resource.log").write_text(missing.stdout + missing.stderr)
        package.with_suffix(".missing").rename(package)
    else:
        assert not core.artifacts.open(moved).has_file(
            artifacts.ArtifactFile.NATIVE_RESOURCES
        )


def verify_case(output, reference, mode, batch_size, build, *, require_msvc=True):
    """Linux 预演入口；Windows 的生产和删除由 main 分属不同进程。"""
    report = prepare_case(
        output, reference, mode, batch_size, build, require_msvc=require_msvc
    )
    label = f"{mode}-{'scalar' if batch_size is None else 'batch'}"
    verify_relocated(output / label, mode)
    return report


def probe(bundle, expected_path):
    expected = json.loads(expected_path.read_text())
    model = runtime.bind(bundle)
    for case in expected["cases"]:
        arguments = tuple(np.asarray(a, dtype=float) for a in case["arguments"])
        actual = evaluate(model, arguments)
        for key, value in case["expected"].items():
            np.testing.assert_allclose(
                actual[key].reshape(-1), value, atol=1e-10, rtol=1e-10
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--probe", type=Path)
    parser.add_argument("--expected", type=Path)
    parser.add_argument("--prepare-mode", choices=("external_npz", "embedded"))
    parser.add_argument("--batch-size", type=int, choices=(2,))
    args = parser.parse_args()
    if args.probe is not None:
        if args.expected is None:
            parser.error("--probe requires --expected")
        probe(args.probe, args.expected)
        return
    if args.output is None:
        parser.error("--output is required")
    args.output.mkdir(parents=True, exist_ok=True)
    if args.prepare_mode is not None:
        if sys.platform != "win32":
            raise RuntimeError("MSVC preparation requires Windows")
        objcopy = Path(os.environ["FLYRULER_COFF_OBJCOPY"])
        if not objcopy.is_file():
            raise FileNotFoundError(objcopy)
        build = targets.NativeBuildOptions(
            generator="Ninja",
            cmake_defines={
                "CMAKE_C_COMPILER": "cl",
                "CMAKE_CXX_COMPILER": "cl",
                "CMAKE_OBJCOPY": objcopy.as_posix(),
            },
        )
        reference = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(system()),
                target=targets.casadi,
            )
        )
        prepare_case(args.output, reference, args.prepare_mode, args.batch_size, build)
        return
    report = {
        "status": "failed",
        "platform": platform.system(),
        "python": sys.version,
        "fly_ruler": importlib.metadata.version("fly-ruler"),
        "cases": [],
    }
    try:
        if sys.platform != "win32":
            raise RuntimeError(
                "MSVC acceptance requires Windows; no other compiler is substituted"
            )
        for mode in ("external_npz", "embedded"):
            for batch_size in (None, 2):
                command = [
                    sys.executable,
                    str(Path(__file__).resolve()),
                    "--output",
                    str(args.output),
                    "--prepare-mode",
                    mode,
                ]
                if batch_size is not None:
                    command += ["--batch-size", str(batch_size)]
                subprocess.run(command, check=True)
                label = f"{mode}-{'scalar' if batch_size is None else 'batch'}"
                verify_relocated(args.output / label, mode)
                report["cases"].append(
                    {"mode": mode, "batch_size": batch_size, "status": "passed"}
                )
        report["status"] = "passed"
    finally:
        (args.output / "report.json").write_text(
            json.dumps(report, indent=2), encoding="utf-8"
        )
        resolved = Path(__file__).with_name("requirements-resolved.txt")
        if resolved.is_file():
            shutil.copy2(resolved, args.output / resolved.name)


if __name__ == "__main__":
    main()
