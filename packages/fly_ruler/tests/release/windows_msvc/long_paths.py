"""Windows/MSVC 长路径验收；生产、缓存读取、归档恢复各在独立进程。

运行：python long_paths.py --output C:/im225-report
使用当前解释器及 SDK；不修改注册表，不需要飞机模型数据。
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shlex
import subprocess
import sys
from pathlib import Path

import fly_ruler_core as core
import numpy as np
from fly_ruler_core import api as fr
from fly_ruler_core import artifacts, runtime, targets


def io_path(path):
    """测试报告的 I/O 不依赖待测 SDK，也不依赖机器长路径策略。"""
    text = str(path.absolute())
    if text.startswith("\\\\?\\"):
        return Path(text)
    return Path(
        "\\\\?\\UNC\\" + text[2:] if text.startswith("\\\\") else "\\\\?\\" + text
    )


def system():
    @fr.block
    def Plant():
        u = fr.input("u", 2)
        x = fr.state("x", 2, default=[0.2, -0.1])
        gain = fr.param("gain", default=[0.7])
        table = fr.resource.matrix_table(
            "matrix",
            [np.array([0.0, 1.0, 2.0])],
            np.array([np.eye(2), 2 * np.eye(2), 3 * np.eye(2)]),
            sparse=True,
        )
        fr.dynamics({x: table(u[0]) @ x + gain * u})
        fr.output("y", x + u)

    @fr.system
    def System():
        u = fr.input("u", 2)
        plant = Plant("plant")
        u >> plant.u
        fr.export(y=plant.y)

    return System.build("LongPaths")


def values(model, batch):
    x, xd, u, p = model.x.build(), model.xd.build(), model.u.build(), model.p.build()
    u = np.array([0.3, -0.2])
    if batch:
        u = np.repeat(u.reshape(1, -1), 2, axis=0)
    result = []
    for step in range(4):
        r = model.discrete_fn(step * 0.01, x, xd, u, p)
        x, xd = r.x_next, r.xd_next
        y = model.observe_fn((step + 1) * 0.01, x, xd, u, p)
        result.append(
            [
                np.asarray(x).reshape(2, -1).tolist()
                if batch
                else np.asarray(x).ravel().tolist(),
                np.asarray(y).reshape(2, -1).tolist()
                if batch
                else np.asarray(y).ravel().tolist(),
            ]
        )
    return result


def worker(args):
    events = []

    def audit(event, operands):
        if event == "subprocess.Popen":
            command = operands[1]
            command = (
                [c.strip('"') for c in shlex.split(command, posix=False)]
                if isinstance(command, str)
                else list(command)
            )
            events.append([str(c) for c in command])
            if args.worker != "cold" and ("-S" in command or "--build" in command):
                raise AssertionError("CMake configure/build on cache/archive restore")
        elif event == "shutil.copyfile":
            src, dst = map(str, operands)
            events.append(
                {
                    "src": src,
                    "dst": dst,
                    "src_length": len(src),
                    "dst_length": len(dst),
                    "src_exists": io_path(Path(src)).exists(),
                    "dst_parent_exists": io_path(Path(dst)).parent.exists(),
                }
            )

    sys.addaudithook(audit)
    batch = args.case == "batch"
    mode = "embedded" if args.case == "embedded" else "external_npz"
    build = targets.NativeBuildOptions(
        cmake_args=(
            *(
                f"-D{key}={value}"
                for key, value in (
                    {"CMAKE_OBJCOPY": os.environ["FLYRULER_COFF_OBJCOPY"]}
                    if mode == "embedded"
                    else {}
                ).items()
            ),
        )
    )
    target = (
        targets.NativeBatchTarget(2, resource_mode=mode, build=build)
        if batch
        else targets.NativeTarget(resource_mode=mode, build=build)
    )
    report = {
        "python": sys.version,
        "platform": platform.platform(),
        "case": args.case,
        "worker": args.worker,
        "events": events,
    }
    try:
        if args.worker == "load":
            model = runtime.bind(args.bundle)
        else:
            compiler_settings, compiler_options, compiler_context = (
                core.ModelSettings(dt=0.01, integrator="euler"),
                core.CompileOptions(),
                core.OperationContext(
                    store=args.cache,
                    cache="reuse" if args.worker == "cold" else args.worker,
                ),
            )
            model = runtime.bind(
                core.compiler.compile(
                    core.compiler.prepare(
                        system(), settings=compiler_settings, context=compiler_context
                    ),
                    target=target,
                    options=compiler_options,
                    context=compiler_context,
                )
            )
        actual = values(model, batch)
        reference = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    system(), settings=core.ModelSettings(dt=0.01, integrator="euler")
                ),
                target=targets.casadi,
            )
        )
        expected = values(reference, False)
        if batch:
            for got, want in zip(actual, expected, strict=True):
                for g, w in zip(got, want, strict=True):
                    np.testing.assert_allclose(
                        g,
                        np.repeat(np.array(w).reshape(1, -1), 2, axis=0),
                        rtol=1e-12,
                        atol=1e-12,
                    )
        else:
            np.testing.assert_allclose(actual, expected, rtol=1e-12, atol=1e-12)
        module = model.artifact.file(artifacts.ArtifactFile.NATIVE_MODULE)
        report.update(
            status="running",
            module=str(module),
            module_length=len(str(module)),
            values=actual,
        )
        assert len(str(module)) > 260
        if args.worker == "cold":
            assert not list(io_path(module.parent / "src").glob("*.pyd"))
            assert (
                artifacts.ArtifactFile.NATIVE_RESOURCES in model.artifact.files
                if mode == "external_npz"
                else artifacts.ArtifactFile.NATIVE_RESOURCES not in model.artifact.files
            )
            core.artifacts.save(model.target_program, output_dir=args.bundle)
            report["configure_log"] = io_path(
                model.artifact.file(artifacts.ArtifactFile.CONFIGURE_LOG)
            ).read_text(encoding="utf-8")
            report["build_log"] = io_path(
                model.artifact.file(artifacts.ArtifactFile.BUILD_LOG)
            ).read_text(encoding="utf-8")
            for language in ("C", "CXX"):
                assert (
                    f"The {language} compiler identification is MSVC"
                    in report["configure_log"]
                )
            runtime_files = {
                p.name for p in io_path(module.parent / "resources").iterdir()
            }
            assert runtime_files == (
                {"native_resources.json", "native_resources.npz"}
                if mode == "external_npz"
                else {"native_resources.json"}
            )
            workspaces = [
                Path(c[c.index("-S") + 1])
                for c in events
                if isinstance(c, list) and "-S" in c
            ]
            assert workspaces and all(not p.exists() for p in workspaces)
            report["short_workspaces_removed"] = [str(p) for p in workspaces]
        report["status"] = "passed"
    except (OSError, RuntimeError, ValueError, AssertionError) as error:
        report.update(status="failed", error=repr(error))
        raise
    finally:
        io_path(args.result).write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    parser.add_argument("--worker", choices=("cold", "reuse", "readonly", "load"))
    parser.add_argument("--case", choices=("external", "embedded", "batch"))
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--bundle", type=Path)
    parser.add_argument("--result", type=Path)
    args = parser.parse_args()
    if args.worker:
        worker(args)
        return
    if sys.platform != "win32" or sys.version_info[:2] != (3, 13):
        raise RuntimeError("Acceptance requires real Windows CPython 3.13")
    import winreg

    with winreg.OpenKey(
        winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\FileSystem"
    ) as key:
        policy, _ = winreg.QueryValueEx(key, "LongPathsEnabled")
    output = args.output.absolute()
    output.mkdir(parents=True, exist_ok=False)
    reports = []
    for case in ("external", "embedded", "batch"):
        deep = output / "space 中文" / ("a" * 65) / ("b" * 65) / ("c" * 65) / case
        cache, bundle = deep / "cache", deep / "saved"
        moved = deep / "moved" / "bundle"
        for phase in ("cold", "reuse", "readonly", "load"):
            if phase == "load":
                io_path(moved).parent.mkdir(parents=True, exist_ok=True)
                io_path(bundle).rename(io_path(moved))
                # No original cache remains at its previous location.
                io_path(cache).rename(io_path(deep / "retired-cache"))
            result = output / f"{case}-{phase}.json"
            command = [
                sys.executable,
                str(Path(__file__).absolute()),
                "--worker",
                phase,
                "--case",
                case,
                "--cache",
                str(cache / ".." / "cache"),
                "--bundle",
                str(moved if phase == "load" else bundle),
                "--result",
                str(result),
            ]
            with (output / f"{case}-{phase}.log").open("w", encoding="utf-8") as log:
                subprocess.run(
                    command, check=True, stdout=log, stderr=subprocess.STDOUT
                )
            reports.append(json.loads(result.read_text(encoding="utf-8")))
    (output / "report.json").write_text(
        json.dumps(
            {
                "status": "passed",
                "long_paths_enabled": policy,
                "generator": os.environ.get("CMAKE_GENERATOR"),
                "cases": reports,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
