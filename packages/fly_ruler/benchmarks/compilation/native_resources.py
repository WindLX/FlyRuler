"""Linux 上同数据、Release/O3 比较旧 C 常量和两种 native 资源部署。

从工作区运行本脚本，使用 --output /tmp/fr-native-resources 指定结果目录。
每种模式三个独立冷进程，父进程采样各阶段 RSS；C 单元另行串行编译，
在独立轻量进程中用 wait4 记录编译器与链接器峰值。初始化及热调用在第二个新进程测量。
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import resource
import select
import shlex
import subprocess
import sys
from pathlib import Path
from time import perf_counter

import casadi as ca
import fly_ruler_core as fr
import numpy as np
import pybind11
from fly_ruler_core.artifacts.casadi import _read_graph
from fly_ruler_core.codegen.casadi.native import _cmake_path
from fly_ruler_core.codegen.casadi.native_lowering import _lower_native_program
from fly_ruler_core.codegen.casadi.native_resources import _emit_resource_adapter
from fly_ruler_core.codegen.casadi.units import _emit_c_units
from fly_ruler_core.codegen.python.analysis import _analyze_plan
from fly_ruler_core.compiler._cmake import _resolve_native_configuration
from fly_ruler_core.compiler._native import _build_native_module
from fly_ruler_core.operation import _CompilationReporter
from jinja2 import Environment, FileSystemLoader, StrictUndefined

_MEASURE = (
    "import os, subprocess, sys; from pathlib import Path; "
    "child = subprocess.Popen(sys.argv[2:]); "
    "pid, status, usage = os.wait4(child.pid, 0); "
    "Path(sys.argv[1]).write_text(str(usage.ru_maxrss)); "
    "sys.exit(os.waitstatus_to_exitcode(status))"
)


def event(phase: str) -> None:
    print(json.dumps({"phase": phase}), flush=True)


def measured_child(arguments: list[str]) -> dict:
    """由父进程采样，避免 CasADi 持有 GIL 时漏掉阶段峰值。"""
    child = subprocess.Popen(
        [sys.executable, __file__, *arguments],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    assert child.stdout is not None
    phase = "prepare"
    peaks: dict[str, int] = {}
    result = None
    while True:
        ready, _, _ = select.select([child.stdout], [], [], 0.005)
        try:
            status = Path(f"/proc/{child.pid}/status").read_text()
            for line in status.splitlines():
                if line.startswith("VmRSS:"):
                    peaks[phase] = max(peaks.get(phase, 0), int(line.split()[1]))
                    break
        except FileNotFoundError:
            pass
        if ready:
            line = child.stdout.readline()
            if not line:
                break
            message = json.loads(line)
            if "phase" in message:
                phase = message["phase"]
            else:
                result = message
    _, stderr = child.communicate()
    if child.returncode:
        raise RuntimeError(stderr)
    if result is None:
        raise RuntimeError("Benchmark child returned no result")
    result["sampled_rss_kib"] = peaks
    return result


def build_case(root: Path, mode: str, channels: int, method: str) -> None:
    cold_started = perf_counter()
    root.mkdir(parents=True)
    grid = np.linspace(-1, 2, 26)
    values = np.sin(grid[:, None] * 0.37 + np.arange(channels)[None, :] * 0.1)

    @fr.block
    def Lookup() -> None:
        q = fr.input("q", 1)
        table = fr.resource.interpolator("table", [grid], values, method=method)
        fr.output("y", table(q))

    @fr.system
    def System() -> None:
        q = fr.input("q", 1)
        lookup = Lookup("lookup")
        q >> lookup.q
        fr.export(y=lookup.y)

    program = fr.compiler.prepare(
        System.build("Root"), settings=fr.ModelSettings(), context=fr.OperationContext()
    )
    model_program = fr.compiler.compile(
        program,
        target=fr.targets.casadi,
        options=fr.CompileOptions(),
        context=fr.OperationContext(),
    )
    options = fr.CompileOptions()
    source = root / "src"
    source.mkdir()
    functions = _read_graph(model_program.artifact.files)
    plan = None
    event("lowering")
    started = perf_counter()
    if mode == "legacy" and method == "cubic":
        from fly_ruler_core.codegen.casadi.cubic_kernel import _lower_cubic_program

        functions = _lower_cubic_program(
            program.plan,
            program.layout,
            program.settings,
            functions,
            options=options,
        )
    if mode != "legacy":
        functions, plan = _lower_native_program(
            program.plan,
            program.layout,
            program.settings,
            functions,
            options=options,
            analysis=_analyze_plan(
                program.plan,
                "casadi",
                prune_unused=options.prune_unused,
                assets=program.assets,
                resource_map=program.resources,
            ),
        )
    lowering = perf_counter() - started
    name = "_fly_ruler_native_resource_benchmark_" + mode
    resource_started = perf_counter()
    if plan is not None:
        _emit_resource_adapter(plan, source, identity=name, mode=mode)
    resource_preparation = perf_counter() - resource_started
    event("c_generation")
    started = perf_counter()
    units = _emit_c_units(
        [functions.continuous, functions.constrain, functions.discrete, functions.flow]
        + ([functions.observe] if functions.observe is not None else []),
        source,
        resource_abi_version=1 if plan is not None else 0,
        symbol_prefix="probe_",
    )
    c_generation = perf_counter() - started
    templates = Environment(
        loader=FileSystemLoader(Path(fr.__file__).parent / "codegen/casadi/templates"),
        undefined=StrictUndefined,
        keep_trailing_newline=True,
    )
    resource_values = dict(
        C_SYMBOLS=units.symbols,
        C_SYMBOL_PREFIX="probe_",
        DENORMAL_NAMESPACE="probe_policy",
        DENORMAL_MODE="inherit",
        RESOURCE_NAMESPACE=f"flyruler::generated::r_{name}",
        RESOURCE_HEADER=f"resources/{name}/native_resources.hpp",
        RESOURCE_DIRECTORY=f"resources/{name}",
        RESOURCE_FUNCTION=f"fr_{name}_resources",
    )
    dimensions = {
        "N_" + key.upper(): program.layout.spaces[key].total_size
        for key in ("x", "xdot", "xd", "u", "p", "y", "effects")
    }
    dimensions["N_E"] = dimensions.pop("N_EFFECTS")
    (source / "wrapper.cpp").write_text(
        templates.get_template("native_python/wrapper.cpp.jinja2").render(
            **dimensions,
            **resource_values,
            MODULE_NAME=name,
            BATCH_SIZE=1,
            IS_BATCH="false",
            NUM_THREADS=0,
            DT="0.01",
            HAS_OBSERVE=functions.observe is not None,
            FLOW_NAME=functions.flow.name(),
            HAS_RESOURCES=plan is not None,
        )
    )
    (source / "CMakeLists.txt").write_text(
        templates.get_template("native_python/CMakeLists.txt.jinja2").render(
            MODULE_NAME=name,
            **resource_values,
            BUILD_TYPE="Release",
            ENABLE_OPENMP="OFF",
            C_SOURCES=units.sources,
            OUTPUT_DIR=_cmake_path(source),
            PYBIND11_CMAKE_DIR=_cmake_path(pybind11.get_cmake_dir()),
            CASADI_INCLUDE=_cmake_path(Path(ca.__file__).parent / "include"),
            HAS_RESOURCES=plan is not None,
            RESOURCE_MODE=mode,
        )
    )
    event("build")
    started = perf_counter()
    native_target = fr.targets.NativeTarget(
        build=fr.targets.NativeBuildOptions(
            cmake_args=("-DCMAKE_EXPORT_COMPILE_COMMANDS=ON",)
        )
    )
    module, _ = _build_native_module(
        source,
        root / "build",
        native_target,
        configuration=_resolve_native_configuration(
            native_target.build, native_target.build_type
        ),
        context=fr.OperationContext(parallel_jobs=2),
        reporter=_CompilationReporter("benchmark", "Root", "native", "quiet", False),
    )
    build = perf_counter() - started
    cold_total = perf_counter() - cold_started
    build_rss = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    event("c_compiler")
    compiles = []
    for command in json.loads((root / "build" / "compile_commands.json").read_text()):
        if not command["file"].endswith(".c") or "/units/" not in command["file"]:
            continue
        started = perf_counter()
        rss_file = root / "compiler-rss.txt"
        parts = shlex.split(command["command"])
        with (root / "c-compiler.log").open("a") as log:
            subprocess.run(
                [sys.executable, "-c", _MEASURE, str(rss_file), *parts],
                cwd=command["directory"],
                stdout=log,
                stderr=log,
                check=True,
            )
        object_file = Path(command["directory"]) / parts[parts.index("-o") + 1]
        compiles.append(
            {
                "seconds": perf_counter() - started,
                "max_rss_kib": int(rss_file.read_text().strip()),
                "object_bytes": object_file.stat().st_size,
            }
        )
    link_file = root / "build" / "CMakeFiles" / (name + ".dir") / "link.txt"
    event("linker")
    started = perf_counter()
    with (root / "linker.log").open("w") as log:
        subprocess.run(
            [
                sys.executable,
                "-c",
                _MEASURE,
                str(root / "linker-rss.txt"),
                *shlex.split(link_file.read_text()),
            ],
            cwd=root / "build",
            stdout=log,
            stderr=log,
            check=True,
        )
    link_seconds = perf_counter() - started
    info = {
        "module": str(module),
        "mode": mode,
        "channels": channels,
        "resource": str(source / "resources" / name / "native_resources.npz"),
        "method": method,
    }
    (root / "load.json").write_text(json.dumps(info))
    print(
        json.dumps(
            {
                "mode": mode,
                "lowering_seconds": lowering,
                "c_generation_seconds": c_generation,
                "build_seconds": build,
                "resource_preparation_seconds": resource_preparation,
                "cold_total_seconds": cold_total,
                "build_child_max_rss_kib": build_rss,
                "c_compiler_units": compiles,
                "link_seconds": link_seconds,
                "link_max_rss_kib": int((root / "linker-rss.txt").read_text().strip()),
                "all_object_bytes": sum(
                    p.stat().st_size for p in (root / "build").rglob("*.o")
                ),
                "c_source_bytes": sum(
                    (source / p).stat().st_size for p in units.sources
                )
                + (source / "units" / "model_internal.h").stat().st_size,
                "module_bytes": module.stat().st_size,
                "resource_bytes": sum(
                    p.stat().st_size
                    for p in (source / "resources").rglob("native_resources.*")
                    if p.suffix in (".bin", ".npz")
                ),
            }
        ),
        flush=True,
    )


def load_case(path: Path) -> None:
    info = json.loads(path.read_text())
    module_path = Path(info["module"])
    name = module_path.name.split(".")[0]
    event("initialization")
    started = perf_counter()
    spec = importlib.util.spec_from_file_location(name, module_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    if info["mode"] != "legacy":
        module._initialize_resources(
            info["resource"] if info["mode"] == "external_npz" else ""
        )
    runtime = module._create_runtime()
    initialization = perf_counter() - started
    initialization_rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    event("hot_execution")
    empty = np.empty(0)
    query = np.array([0.41])
    time = np.zeros(1)
    grid = np.linspace(-1, 2, 26)
    index = np.searchsorted(grid, query[0], side="right") - 1
    alpha = (query[0] - grid[index]) / (grid[index + 1] - grid[index])
    phases = np.arange(info["channels"]) * 0.1
    expected = (1 - alpha) * np.sin(grid[index] * 0.37 + phases) + alpha * np.sin(
        grid[index + 1] * 0.37 + phases
    )
    if info["method"] == "cubic":
        from scipy.interpolate import make_interp_spline

        expected = make_interp_spline(
            grid, np.sin(grid[:, None] * 0.37 + phases), axis=0
        )(query[0])
    for _ in range(10):
        result = runtime.continuous_fn(time, empty, empty, query, empty)[2]
    np.testing.assert_allclose(result, expected, atol=2e-14, rtol=2e-14)
    samples = []
    for _ in range(100):
        started = perf_counter()
        runtime.continuous_fn(time, empty, empty, query, empty)
        samples.append(perf_counter() - started)
    print(
        json.dumps(
            {
                "initialization_seconds": initialization,
                "initialization_process_max_rss_kib": initialization_rss,
                "hot_seconds": samples,
            }
        ),
        flush=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--channels", type=int, default=4096)
    parser.add_argument("--method", choices=("linear", "cubic"), default="linear")
    parser.add_argument("--case", choices=("legacy", "external_npz", "embedded"))
    parser.add_argument("--load", type=Path)
    args = parser.parse_args()
    if args.load:
        load_case(args.load)
    elif args.case:
        build_case(args.output, args.case, args.channels, args.method)
    else:
        if args.output is None or platform.system() != "Linux":
            parser.error("Linux and --output are required")
        args.output.mkdir(parents=True, exist_ok=True)
        samples = []
        for iteration in range(3):
            for mode in ("legacy", "external_npz", "embedded"):
                root = args.output.resolve() / f"{iteration}-{mode}"
                built = measured_child(
                    [
                        "--case",
                        mode,
                        "--channels",
                        str(args.channels),
                        "--method",
                        args.method,
                        "--output",
                        str(root),
                    ]
                )
                loaded = measured_child(["--load", str(root / "load.json")])
                samples.append({"iteration": iteration, **built, "runtime": loaded})
                (args.output / "results.json").write_text(
                    json.dumps(
                        {
                            "python": sys.version,
                            "platform": platform.platform(),
                            "cpu": next(
                                line.split(":", 1)[1].strip()
                                for line in Path("/proc/cpuinfo")
                                .read_text()
                                .splitlines()
                                if line.startswith("model name")
                            ),
                            "dtype": "float64",
                            "formula": "sin(grid*0.37 + channel*0.1)",
                            "casadi": ca.__version__,
                            "numpy": np.__version__,
                            "cc": subprocess.check_output(
                                ["cc", "--version"], text=True
                            ).splitlines()[0],
                            "flags": "Release/O3, jobs=2, NO_EXTRAS, no fast-math",
                            "channels": args.channels,
                            "nodes": 26,
                            "method": args.method,
                            "samples": samples,
                        },
                        indent=2,
                    )
                    + "\n"
                )


if __name__ == "__main__":
    main()
