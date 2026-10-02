"""独立 C++ 工程与 PX4 模块导出及显式构建入口。"""

from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import fly_ruler_core as fr
from fly_ruler_core.codegen import BackendCapabilityError, BackendProgram, ResourceMap
from fly_ruler_core.runtime.backend import CasadiDMArray


@fr.block
def RatePlant() -> None:
    """积分器把输入速率累积到位置状态。"""
    command = fr.input("command", (1,), unit="m/s")
    state = fr.state("state", (1,), unit="m")
    fr.output("position", state, unit="m")
    fr.dynamics({state: command})


@fr.system
def RateSystem() -> None:
    """导出一个便于生成 C++/PX4 工程的一阶模型。"""
    command = fr.input("command", (1,), unit="m/s")
    plant = RatePlant("plant")
    command >> plant.command
    fr.export(position=plant.position)


def run(output: Path, *, build_cpp: bool, px4_root: Path | None) -> None:
    output.mkdir(parents=True, exist_ok=True)
    compiler = fr.Compiler(
        fr.CompilerSpec(
            integrator="rk4",
            dt=0.01,
            artifact_dir=output / "cache",
            cache_policy="reuse",
            verbosity="summary",
            color=False,
        )
    )
    source = RateSystem.build("Root")
    model = compiler.compile(source, target=fr.targets.casadi)
    resource_map: ResourceMap = {"Root.plant": {"source": "RatePlant"}}
    backend_program: BackendProgram[CasadiDMArray] = BackendProgram(
        source_code=model.inspect.program_sources["casadi"],
        runtime_functions=model.functions,
        casadi_functions=model.function_set,
    )
    print(
        f"backend program source chars={len(backend_program.source_code)}; "
        f"runtime functions={backend_program.runtime_functions}; "
        f"CasADi functions={backend_program.casadi_functions}; "
        f"resource map={resource_map}"
    )

    cpp_dir = output / "cpp-project"
    cpp_target = fr.targets.CppTarget(project_name="rate_controller")
    cpp = compiler.export(
        model,
        target=cpp_target,
        output_dir=cpp_dir,
    )
    if cpp.artifact is None:
        raise RuntimeError("C++ project export did not persist its artifact")
    print(
        f"C++ project={cpp.output_dir}; project_name={cpp_target.project_name}; "
        f"target={cpp.target}; "
        f"build_hint={cpp.build_hint}; files={cpp.artifact.files}; "
        f"cache={cpp.artifact.cache_hit}; report={cpp.compilation_report.operation}/"
        f"{cpp.compilation_report.name}/{cpp.compilation_report.target}/"
        f"{cpp.compilation_report.total_seconds:.3f}s/"
        f"{len(cpp.compilation_report.events)} events"
    )
    if build_cpp:
        cmake = shutil.which("cmake")
        if cmake is None:
            raise FileNotFoundError("C++ 验收需要 PATH 中可用的 cmake。")
        subprocess.run(
            [cmake, "-S", str(cpp.output_dir), "-B", str(cpp.output_dir / "build")],
            check=True,
        )
        subprocess.run(
            [cmake, "--build", str(cpp.output_dir / "build")],
            check=True,
        )
        print(f"C++ build passed: {cpp.output_dir / 'build'}")

    px4_dir = output / "px4-module"
    px4_target = fr.targets.Px4Target(
        project_name="rate_controller_px4", module_name="rate_controller"
    )
    px4 = compiler.export(
        model,
        target=px4_target,
        output_dir=px4_dir,
    )
    if px4.artifact is None:
        raise RuntimeError("PX4 project export did not persist its artifact")
    print(
        f"PX4 project={px4.output_dir}; project_name={px4_target.project_name}; "
        f"module_name={px4_target.module_name}; target={px4.target}; "
        f"build_hint={px4.build_hint}; files={px4.artifact.files}; "
        f"cache={px4.artifact.cache_hit}; report={px4.compilation_report.operation}/"
        f"{px4.compilation_report.name}/{px4.compilation_report.target}/"
        f"{px4.compilation_report.total_seconds:.3f}s/"
        f"{len(px4.compilation_report.events)} events"
    )
    if px4_root is not None:
        make = shutil.which("make")
        if make is None:
            raise FileNotFoundError("PX4 验收需要 PATH 中可用的 make。")
        subprocess.run(
            [
                make,
                "px4_sitl",
                f"EXTERNAL_MODULES_LOCATION={px4.output_dir}",
            ],
            cwd=px4_root,
            check=True,
        )

    def custom_transform(value: float) -> float:
        return value

    @fr.block
    def UnsupportedCallBlock() -> None:
        """展示不可持久化 Python 函数在声明阶段的具体错误。"""
        input_signal = fr.input("input", (1,))
        result = fr.math.custom_call(custom_transform, [input_signal])
        fr.output("output", result)

    @fr.system
    def UnsupportedCallSystem() -> None:
        input_signal = fr.input("input", (1,))
        block = UnsupportedCallBlock("custom")
        input_signal >> block.input
        fr.export(output=block.output)

    try:
        UnsupportedCallSystem.build("unsupported")
    except BackendCapabilityError as error:
        print(
            f"capability error: {error.code}; backend={error.backend}; "
            f"operation={error.operation}; path={error.path}; reason={error.reason}"
        )
    else:
        raise RuntimeError("custom_call unexpectedly entered the persistent SystemIR")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "导出独立 C++ 工程和 PX4 模块。默认只生成源码；"
            "--build-cpp 会调用 CMake，--px4-root 会在指定 PX4 checkout 中构建。"
        )
    )
    parser.add_argument(
        "--output", type=Path, help="保留项目文件的目录；省略时自动清理临时目录。"
    )
    parser.add_argument(
        "--build-cpp", action="store_true", help="使用 CMake 配置并构建 C++ 项目。"
    )
    parser.add_argument(
        "--px4-root",
        type=Path,
        help="可选 PX4-Autopilot checkout 路径；提供后运行 build_hint 中的 SITL 构建。",
    )
    args = parser.parse_args()
    if args.output is not None:
        run(args.output, build_cpp=args.build_cpp, px4_root=args.px4_root)
        return
    with TemporaryDirectory(prefix="flyruler-codegen-example-") as directory:
        run(Path(directory), build_cpp=args.build_cpp, px4_root=args.px4_root)


if __name__ == "__main__":
    main()
