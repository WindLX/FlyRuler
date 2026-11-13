"""配置并构建生成的 native Python 扩展。

目标身份、缓存与发布编排归compiler._generation；本模块负责CMake进程、
短工作区、构建日志，并返回共享库与实际构建事实。
"""

from __future__ import annotations

import platform
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from fly_ruler_core._filesystem import (
    _copy_file,
    _copy_tree,
    _filesystem_path,
    _normalized_path,
)
from fly_ruler_core.operation import OperationContext, _CompilationReporter
from fly_ruler_core.targets import NativeBatchTarget, NativeTarget

from ._cmake import (
    _native_build_facts,
    _NativeConfiguration,
    _verify_native_configuration,
)


def _build_native_module(
    source_dir: Path,
    build_dir: Path,
    config: NativeTarget | NativeBatchTarget,
    *,
    output_dir: Path | None = None,
    configure_log: Path | None = None,
    build_log: Path | None = None,
    reporter: _CompilationReporter,
    configuration: _NativeConfiguration,
    context: OperationContext | None = None,
) -> tuple[Path, dict[str, str]]:
    """配置并构建 native 扩展模块。

    支持 Linux、macOS 与 Windows（MSVC / MinGW）。

    Args:
        source_dir: 含 `CMakeLists.txt` 与生成源码的目录。
        build_dir: CMake 构建目录；Windows 使用独立的短临时工作区，
            避免内容寻址路径叠加 CMake/PDB 路径超过 MSVC 限制。
        output_dir: 正式模块目录；在临时编译目录回收前完成单次复制。
        config: native目标，提供构建类型。
        configuration: 身份计算时已固定的configure参数、环境及工具链。
        context: 并发数与日志控制；省略采用默认操作设置。
        configure_log: configure 阶段的日志路径，默认 `None` 表示写入
            `source_dir/configure.log`。
        build_log: build 阶段的日志路径，默认 `None` 表示写入
            `source_dir/build.log`。
        reporter: 本次编译报告器。

    Returns:
        编译出的共享库路径及实际CMake配置事实。

    Raises:
        RuntimeError: PATH 上找不到 cmake，或构建结束后找不到扩展模块。
        subprocess.CalledProcessError: CMake 的 configure 或 build 阶段返回非零。
    """
    context = context or OperationContext()
    source_dir = _normalized_path(source_dir)
    build_dir = _normalized_path(build_dir)
    destination = _normalized_path(output_dir) if output_dir is not None else source_dir
    configure_log = configure_log or source_dir / "configure.log"
    build_log = build_log or source_dir / "build.log"
    if platform.system() == "Windows":
        # MSVC 的 PDB 路径限制不随 Python 的长路径支持解除。完整源码仍在
        # artifact 中；只把一次性编译放到短目录，装载前复制回正式产物路径。
        with TemporaryDirectory(prefix="fr-native-") as temporary:
            workspace = Path(temporary)
            staged_source = workspace / "src"
            _copy_tree(source_dir, staged_source, stage="stage_native_sources")
            module = _build_native_in_place(
                staged_source,
                workspace / "build",
                config,
                configure_log=configure_log,
                build_log=build_log,
                reporter=reporter,
                context=context,
                configuration=configuration,
            )
            cache = _native_build_facts(workspace / "build")
            result = destination / module.name
            _copy_file(module, result, stage="publish_native_module")
        return result, cache
    module = _build_native_in_place(
        source_dir,
        build_dir,
        config,
        configure_log=configure_log,
        build_log=build_log,
        reporter=reporter,
        context=context,
        configuration=configuration,
    )
    result = destination / module.name
    if result != module:
        _copy_file(module, result, stage="publish_native_module")
        _filesystem_path(module).unlink()
    return result, _native_build_facts(build_dir)


def _build_native_in_place(
    source_dir: Path,
    build_dir: Path,
    config: NativeTarget | NativeBatchTarget,
    *,
    configure_log: Path,
    build_log: Path,
    reporter: _CompilationReporter,
    context: OperationContext,
    configuration: _NativeConfiguration,
) -> Path:
    """在指定工作区执行 CMake，日志归调用方的正式 artifact 所有。"""
    build_dir.mkdir(parents=True, exist_ok=True)
    configure_cmd = configuration.command(source_dir, build_dir)
    cmake = configuration.cmake

    build_cmd = [cmake, "--build", str(build_dir), "--config", config.build_type]
    if context.parallel_jobs is not None:
        build_cmd.extend(["--parallel", str(context.parallel_jobs)])
    if context.build_verbose:
        build_cmd.append("--verbose")
    commands = (
        ("configure", configure_cmd, configure_log),
        ("build", build_cmd, build_log),
    )
    for stage, command, log_path in commands:
        reporter.event(
            f"cmake_{stage}",
            "started",
            details={"command": " ".join(command)},
            level="debug",
        )
        started = perf_counter()
        log_path = _filesystem_path(log_path)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("w", encoding="utf-8") as output:
            if context.stream_output or reporter.verbosity == "debug":
                process = subprocess.Popen(
                    command,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    cwd=configuration.cwd,
                    env=configuration.environment,
                )
                assert process.stdout is not None
                for line in process.stdout:
                    output.write(line)
                    output.flush()
                    if context.stream_output:
                        print(line, end="", flush=True)
                    else:
                        reporter.debug_output(line)
                return_code = process.wait()
            else:
                result = subprocess.run(
                    command,
                    check=False,
                    stdout=output,
                    stderr=subprocess.STDOUT,
                    text=True,
                    cwd=configuration.cwd,
                    env=configuration.environment,
                )
                return_code = result.returncode
        elapsed = perf_counter() - started
        if return_code != 0:
            tail = "\n".join(
                log_path.read_text(encoding="utf-8", errors="replace").splitlines()[
                    -20:
                ]
            )
            reporter.event(
                f"cmake_{stage}",
                "failed",
                elapsed_seconds=elapsed,
                message=f"log={log_path}\n{tail}",
                level="summary",
                # 默认 verbosity 是 "quiet"，且日志目录位于随后会被清理的
                # 临时目录中；失败原因必须无条件可见，否则用户与 CI 都只能
                # 看到一句退出码。
                always=True,
            )
            error = subprocess.CalledProcessError(return_code, command)
            error.add_note(
                f"FlyRuler stage=cmake_{stage}; log={_normalized_path(log_path)}"
            )
            raise error
        if stage == "configure":
            _verify_native_configuration(configuration, _native_build_facts(build_dir))
        reporter.event(
            f"cmake_{stage}",
            "completed",
            elapsed_seconds=elapsed,
            details={"log": str(log_path)},
            level="detailed",
        )

    # 多配置生成器通常把扩展放在 build_dir 之下；
    # 单配置生成器则可能采用模板中显式的输出路径。
    # 因此只在确定位置查找，而不是递归接受上一次构建残留的无关扩展。
    # 多配置生成器仍可能插入一层配置子目录（Release/ 等），
    # 因此对两个目录各多查一层配置目录，深度依然受限。
    ext = ".pyd" if platform.system() == "Windows" else ".so"
    pattern = f"_fly_ruler_native_*{ext}"
    candidates = sorted(build_dir.glob(pattern))
    if not candidates:
        candidates = sorted(build_dir.glob(f"*/{pattern}"))
    if not candidates:
        candidates = sorted(source_dir.glob(pattern))
    if not candidates:
        candidates = sorted(source_dir.glob(f"*/{pattern}"))

    if not candidates:
        raise RuntimeError(
            "CMake build completed but no native extension module was found."
        )

    # 模块名包含内容键。出现多个候选只可能来自残留的本地输出，
    # 因此这里采用稳定的排序顺序即可。
    return candidates[-1]
