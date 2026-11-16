"""独立 C++ 工程与 PX4 模块导出，以及显式构建入口。

运行：``python artifacts.py [--output 目录] [--build-cpp] [--px4-root PX4路径]``。
默认只生成源码并打印产物清单；``--build-cpp`` 额外调用 CMake 配置并构建，
``--px4-root`` 在指定 PX4-Autopilot checkout 中执行 SITL 构建。
预期：打印 CasADi 后端程序信息、C++ 与 PX4 工程的文件清单和构建提示，
最后打印一条 ``flyruler.codegen.backend_capability`` 能力错误（CasADi 不支持
stop_gradient），退出码为 0。
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import fly_ruler_core as fr

# ResourceMap 则将完整资源路径映射到固定 payload 数据。
from fly_ruler_core.codegen import BackendCapabilityError, ResourceMap


# 一阶对象：输入是速率，状态是位置，因此 state' = command。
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
    # 系统层只做连接与导出，保证两种代码生成目标看到同一份 IR。
    command = fr.input("command", (1,), unit="m/s")
    plant = RatePlant("plant")
    command >> plant.command
    fr.export(position=plant.position)


def run(output: Path, *, build_cpp: bool, px4_root: Path | None) -> None:
    """导出 C++ 与 PX4 工程，并按需触发真实构建。"""
    output.mkdir(parents=True, exist_ok=True)
    # dt=0.01 与 rk4 组合用于飞行控制这类高频回路；这里只生成源码，不做积分。
    settings = fr.ModelSettings(integrator="rk4", dt=0.01)
    options = fr.CompileOptions()
    context = fr.OperationContext(
        store=output / "cache", cache="reuse", verbosity="summary", color=False
    )
    source = RateSystem.build("Root")
    program = fr.compiler.prepare(source, settings=settings, context=context)
    casadi_target_program = fr.compiler.compile(
        program, target=fr.targets.casadi, options=options, context=context
    )
    model = fr.runtime.bind(casadi_target_program)
    # 这个积分器没有查表或稀疏模式资源，因此实际映射为空。
    resource_map: ResourceMap = {}
    # 生成闭包与绑定资源分开查看，不构造第二份“后端模型”。
    print(
        f"target={model.target_program.path}; "
        f"runtime functions={model.bound.functions}; "
        f"resource map={resource_map}"
    )

    cpp_dir = output / "cpp-project"
    # #region 05-codegen-1
    # CppTarget 生成独立 CMake 工程，project_name 决定工程与目标名。
    # inherit 不设置线程浮点模式；需要 FTZ/DAZ 的 x86_64 应显式改为 flush_to_zero。
    cpp_target = fr.targets.CppTarget(
        project_name="rate_controller", denormal_mode="inherit"
    )
    assert cpp_target.resource_mode == "external_npz"
    cpp = fr.projects.export(
        model.program, target=cpp_target, output_dir=cpp_dir, context=context
    )
    # 导出结果必须带 artifact，否则调用方拿不到落盘的文件清单。
    if cpp.artifact is None:
        raise RuntimeError("C++ project export did not persist its artifact")
    assert cpp.compilation_report is not None
    print(
        f"C++ project={cpp.output_dir}; project_name={cpp_target.project_name}; "
        f"target={cpp.target}; "
        f"build_hint={cpp.build_hint}; files={cpp.artifact.files}; "
        f"cache={cpp.artifact.cache_hit}; report={cpp.compilation_report.operation}/"
        f"{cpp.compilation_report.name}/{cpp.compilation_report.target}/"
        f"{cpp.compilation_report.total_seconds:.3f}s/"
        f"{len(cpp.compilation_report.events)} events"
    )
    # #region project-restoration
    # 工程保留相对目录；恢复不需要原缓存或原 Python 算子提供者。
    saved_cpp = fr.artifacts.save(cpp, output_dir=output / "saved-cpp", overwrite=True)
    restored_cpp = fr.artifacts.read_project(saved_cpp)
    assert restored_cpp.program.settings == program.settings
    assert restored_cpp.description == cpp.description
    assert restored_cpp.compilation_report is None
    print(
        f"restored project={restored_cpp.output_dir}; "
        f"dt={restored_cpp.program.settings.dt}"
    )
    # #endregion project-restoration
    if build_cpp:
        # #endregion 05-codegen-1
        # 构建是可选项，缺 cmake 时直接报错而不是静默跳过。
        cmake = shutil.which("cmake")
        if cmake is None:
            raise FileNotFoundError("C++ 验收需要 PATH 中可用的 cmake。")
        # 先配置再构建；-S 是源码目录，-B 是构建目录。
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
    # #region 05-codegen-2
    # Px4Target 额外要求 module_name，生成可放进 EXTERNAL_MODULES_LOCATION 的模块。
    px4_target = fr.targets.Px4Target(
        project_name="rate_controller_px4",
        module_name="rate_controller",
        denormal_mode="inherit",  # PX4 当前只允许 inherit。
    )
    assert px4_target.resource_mode == "embedded"
    px4 = fr.projects.export(
        model.program, target=px4_target, output_dir=px4_dir, context=context
    )
    if px4.artifact is None:
        raise RuntimeError("PX4 project export did not persist its artifact")
    assert px4.compilation_report is not None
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
        # #endregion 05-codegen-2
        # 在 PX4 checkout 里以外部模块方式构建 SITL 目标，需要 PATH 中有 make。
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

    # 后端能力具有明确边界；CasADi SX 不支持 stop_gradient。
    @fr.block
    def UnsupportedCallBlock() -> None:
        """展示声明有效、目标后端不支持的操作错误。"""
        input_signal = fr.input("input", (1,))
        result = fr.math.stop_gradient(input_signal)
        fr.output("output", result)

    @fr.system
    def UnsupportedCallSystem() -> None:
        input_signal = fr.input("input", (1,))
        block = UnsupportedCallBlock("custom")
        input_signal >> block.input
        fr.export(output=block.output)

    try:
        # #region 05-codegen-3
        # 这一步预期抛出 BackendCapabilityError，属于演示内容而不是失败。
        program = fr.compiler.prepare(
            UnsupportedCallSystem.build("unsupported"),
            settings=settings,
            context=context,
        )
        target_program = fr.compiler.compile(
            program, target=fr.targets.casadi, options=options, context=context
        )
        fr.runtime.bind(target_program)
    except BackendCapabilityError as error:
        # 结构化错误带有 code/backend/operation/path/reason，便于定位到具体声明。
        print(
            f"capability error: {error.code}; backend={error.backend}; "
            f"operation={error.operation}; path={error.path}; reason={error.reason}"
        )
    else:
        # #endregion 05-codegen-3
        raise RuntimeError("CasADi unexpectedly accepted stop_gradient")


def main() -> None:
    """解析参数，准备产物目录后运行导出流程。"""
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
