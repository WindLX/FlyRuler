"""生成、缓存、构建、恢复并加载 native Python 模块。

这里是 native 目标的完整实现。`api.py` 只做分发，`builder.py` 负责 CMake
进程边界，`ArtifactStore` 负责 manifest、校验和与文件锁。把这条生命周期放在
一起，冷路径与热路径都能直接看清，无需引入按目标分层的类继承。

生成的 wrapper 暴露扁平的 C 兼容 ABI。FlyRuler 的公开向量是行主序，而 CasADi
内部按列主序存储矩阵；该转换已经在编译出的 CasADi 函数里完成，因此 wrapper
只需原样转发扁平缓冲区，不必重新解释模型形状。
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import platform
import shutil
import subprocess
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path
from time import perf_counter
from typing import Protocol, cast

import casadi as ca
import numpy as np
import pybind11
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from numpy.typing import NDArray

import fly_ruler_core as fr
from fly_ruler_core import Artifact, ArtifactFile, CompiledModel, Compiler

from ...artifact_store import _ArtifactStore
from ...artifacts import ConstrainFn, DiscreteFn, GeneratedModule, StepFn
from ...progress import _CompilationReporter
from ...runtime.backend import CasadiArray
from .builder import build_native_module, native_toolchain_info
from .functions import load_or_create_casadi_functions
from .spec import NativeCodegenSpec

_NATIVE_TEMPLATE_DIR = Path(__file__).resolve().parent / "templates" / "native_python"
type NativeArray = NDArray[np.float64]


class _NativeModule(Protocol):
    """pybind11 wrapper 导出的三个函数的类型视图。"""

    def continuous_fn(
        self, t: object, x: NativeArray, xd: NativeArray, u: NativeArray, p: NativeArray
    ) -> tuple[NativeArray, NativeArray, NativeArray, NativeArray]: ...

    def discrete_fn(
        self, t: object, x: NativeArray, xd: NativeArray, u: NativeArray, p: NativeArray
    ) -> tuple[NativeArray, NativeArray, NativeArray, NativeArray]: ...

    def constrain_fn(
        self, t: object, x: NativeArray, xd: NativeArray, u: NativeArray, p: NativeArray
    ) -> NativeArray: ...


def generate_native_code(
    model: CompiledModel[CasadiArray],
    spec: NativeCodegenSpec,
    output_dir: Path,
    module_name: str | None = None,
    reporter: _CompilationReporter | None = None,
) -> Path:
    """落盘构建一个 native Python 模块所需的全部源码。

    生成源码写入 `output_dir` 并返回该目录。CasADi 为每个生成函数报告整数与
    浮点工作区大小；wrapper 模板持有这些固定大小的空间，模型单步因此无需堆分配，
    批处理工作线程也各有一份独立空间。

    Args:
        model: CasADi 后端的已编译模型。
        spec: native 构建配置，提供批大小、线程、构建类型与报告详细程度。
        output_dir: 生成源码的落地目录，不存在时创建。
        module_name: 扩展模块名，默认 `None` 表示按模型 routing 的内容摘要
            生成 `_fly_ruler_native_` 加 8 位十六进制。
        reporter: 编译报告器，默认 `None` 表示按 `spec` 新建一个。

    Returns:
        生成源码所在的 `output_dir`。
    """
    reporter = reporter or _CompilationReporter(
        "codegen", "native", "native_python", spec.verbosity, spec.color
    )
    output_dir.mkdir(parents=True, exist_ok=True)

    started = perf_counter()
    continuous, constrain, discrete = load_or_create_casadi_functions(model)
    reporter.event(
        "casadi_fn",
        "completed",
        elapsed_seconds=perf_counter() - started,
        details={
            "continuous_nodes": int(continuous.n_nodes()),
            "discrete_nodes": int(discrete.n_nodes()),
        },
    )

    # 单个翻译单元便于 C 编译器优化共享的 CasADi
    # 运行时辅助函数，也让 native artifact 更易于检查。
    started = perf_counter()
    generator = ca.CodeGenerator(
        "combined.c",
        {
            "with_header": True,
            "with_mem": True,
            "main": False,
            # 同样地，除非设置 force_canonical，否则 CasADi 3.8 会拒绝 with_mem。
            "force_canonical": True,
        },
    )
    generator.add(continuous)
    generator.add(constrain)
    generator.add(discrete)
    generator.generate(f"{output_dir}/")
    generated_c = output_dir / "combined.c"
    reporter.event(
        "casadi_c",
        "completed",
        elapsed_seconds=perf_counter() - started,
        details={"bytes": generated_c.stat().st_size},
    )

    if module_name is None:
        routing = model.plan.routing.dump() if model.plan.routing else ""
        identity = hashlib.sha256(str(routing).encode()).hexdigest()[:8]
        module_name = f"_fly_ruler_native_{identity}"

    started = perf_counter()
    dimensions = {
        "n_x": model.n_x,
        "n_xdot": model.n_xdot,
        "n_xd": model.n_xd,
        "n_u": model.n_u,
        "n_p": model.n_p,
        "n_y": model.n_y,
        "n_e": model.n_e,
        "batch_size": spec.batch_size,
        "num_threads": spec.num_threads,
        "build_type": spec.build_type,
    }
    (output_dir / "model_info.json").write_text(
        json.dumps(dimensions, indent=2), encoding="utf-8"
    )

    templates = Environment(
        loader=FileSystemLoader(_NATIVE_TEMPLATE_DIR),
        undefined=StrictUndefined,
        autoescape=False,
        keep_trailing_newline=True,
    )
    template_values = {
        "MODULE_NAME": module_name,
        "N_X": model.n_x,
        "N_XDOT": model.n_xdot,
        "N_XD": model.n_xd,
        "N_U": model.n_u,
        "N_P": model.n_p,
        "N_Y": model.n_y,
        "N_E": model.n_e,
        "BATCH_SIZE": spec.batch_size,
        "NUM_THREADS": spec.num_threads or 0,
        "DT": repr(float(model.dt)),
    }
    (output_dir / "wrapper.cpp").write_text(
        templates.get_template("wrapper.cpp.jinja2").render(**template_values),
        encoding="utf-8",
    )

    # pybind11 与 CasADi 在构建期提供头文件。它们解析后的路径
    # 直接记录进 CMake，这样还原出的源 artifact 就不依赖
    # 隐式的 CMAKE_PREFIX_PATH 状态。
    (output_dir / "CMakeLists.txt").write_text(
        templates.get_template("CMakeLists.txt.jinja2").render(
            MODULE_NAME=module_name,
            BUILD_TYPE=spec.build_type,
            PYBIND11_CMAKE_DIR=str(Path(pybind11.get_cmake_dir())),
            ENABLE_OPENMP="ON" if spec.batch_size > 1 else "OFF",
            OUTPUT_DIR=str(output_dir),
            CASADI_INCLUDE=str(Path(ca.__file__).parent / "include"),
        ),
        encoding="utf-8",
    )
    reporter.event(
        "wrapper",
        "completed",
        elapsed_seconds=perf_counter() - started,
        details={"directory": str(output_dir)},
    )
    return output_dir


def _load_native_module(module_path: Path, module_name: str) -> _NativeModule:
    """从确切的扩展路径加载模块，不搜索 `sys.path`。

    Args:
        module_path: 扩展模块文件的完整路径。
        module_name: 注册到 `sys.modules` 的模块名。

    Returns:
        加载后的扩展模块。

    Raises:
        RuntimeError: 无法为该路径构造模块加载器。
    """
    module_spec = importlib.util.spec_from_file_location(module_name, module_path)
    if module_spec is None or module_spec.loader is None:
        raise RuntimeError(f"Failed to load native module from {module_path}")
    module = importlib.util.module_from_spec(module_spec)
    sys.modules[module_name] = module
    module_spec.loader.exec_module(module)
    return cast(_NativeModule, module)


def _wrap_native_model(
    source: CompiledModel[CasadiArray],
    native: _NativeModule,
    artifact: Artifact | None,
) -> CompiledModel[NativeArray]:
    """让扩展拥有与其它后端一致的显式运行时表面。

    pybind11 接受多种缓冲区对象，但接受任意步长会让 native 行为与生成的 NumPy
    代码产生差异，因此这道边界把每个输入统一转成连续的 float64。返回的模型复用
    CasADi plan，两个编译阶段的按路径变量视图与向量切片因此完全一致。

    Args:
        source: 作为依赖的 CasADi 后端已编译模型。
        native: 已加载的扩展模块。
        artifact: 关联的 native artifact；`None` 表示不落盘。

    Returns:
        NumPy 后端的已编译模型。
    """

    def array(value: object) -> NativeArray:
        return cast(
            NativeArray, np.ascontiguousarray(np.asarray(value, dtype=np.float64))
        )

    def continuous(
        t: object, x: NativeArray, xd: NativeArray, u: NativeArray, p: NativeArray
    ) -> tuple[NativeArray, NativeArray, NativeArray, NativeArray]:
        return native.continuous_fn(array(t), array(x), array(xd), array(u), array(p))

    def discrete(
        t: object, x: NativeArray, xd: NativeArray, u: NativeArray, p: NativeArray
    ) -> tuple[NativeArray, NativeArray, NativeArray, NativeArray]:
        return native.discrete_fn(array(t), array(x), array(xd), array(u), array(p))

    def constrain(
        t: object, x: NativeArray, xd: NativeArray, u: NativeArray, p: NativeArray
    ) -> NativeArray:
        return native.constrain_fn(array(t), array(x), array(xd), array(u), array(p))

    module: GeneratedModule[NativeArray] = GeneratedModule(
        source_code="",
        continuous_fn=cast(StepFn[NativeArray], continuous),
        discrete_fn=cast(DiscreteFn[NativeArray], discrete),
        constrain_fn=cast(ConstrainFn[NativeArray], constrain),
        n_x=source.n_x,
        n_xdot=source.n_xdot,
        n_xd=source.n_xd,
        n_p=source.n_p,
        n_u=source.n_u,
        n_y=source.n_y,
        n_e=source.n_e,
    )
    return CompiledModel(module, source.plan, fr.backends.numpy, source.dt, artifact)


def _restore_native_artifact(path: Path) -> CompiledModel[NativeArray]:
    """按一份 manifest 恢复扩展模块及其上游 CasADi 模型。

    Args:
        path: native artifact 的 manifest 路径。

    Returns:
        包装了扩展模块的 NumPy 后端已编译模型。

    Raises:
        ValueError: manifest 元数据里没有 `module_name`。
    """
    artifact = _ArtifactStore(path.parent).open(path, expected_kind="native")
    source = Compiler.load_artifact(
        artifact.dependency("backend").manifest_path,
        backend=fr.backends.casadi,
    )
    module_name = artifact.metadata.get("module_name")
    if not isinstance(module_name, str):
        raise ValueError(f"Native artifact has no module_name metadata: {path}")
    native = _load_native_module(artifact.file(ArtifactFile.NATIVE_MODULE), module_name)
    return _wrap_native_model(source, native, artifact)


def codegen_native(
    model: CompiledModel[CasadiArray], spec: NativeCodegenSpec
) -> CompiledModel[NativeArray]:
    """把 CasADi 模型编译或恢复成 pybind11 扩展。

    缓存查找刻意放在 `load_or_create_casadi_functions` 与 `ca.CodeGenerator`
    之前。热路径只读取后端 manifest 与共享库，GTM 这类大模型不必重建符号图与
    C 源码。

    Args:
        model: CasADi 后端的已编译模型。
        spec: native 构建配置，决定 ABI、缓存策略与报告详细程度。

    Returns:
        NumPy 后端的已编译模型，其可调用对象由扩展模块实现。

    Raises:
        ValueError: 缓存策略要求持久化，但模型没有 CasADi 后端 artifact。
        FileNotFoundError: `"readonly"` 策略下缓存未命中。
        RuntimeError: CMake 构建失败，源码与日志已移入 failed 目录。
    """
    if model.artifact is None:
        model_name = "in_memory"
    else:
        system_artifact = model.artifact.dependency("system")
        declared_name = system_artifact.metadata.get("name")
        model_name = (
            declared_name
            if isinstance(declared_name, str)
            else system_artifact.key[:12]
        )
    reporter = _CompilationReporter(
        "codegen", model_name, "native_python", spec.verbosity, spec.color
    )

    # 阶段 1：确定完整的 native ABI。除版本外，内容键还包含
    # 源码与模板内容，因为可编辑的检出目录
    # 可以在不改动包版本的情况下改变生成的代码。
    implementation = Path(__file__).resolve().parent
    identity_store = _ArtifactStore(Path("build/flyruler"))
    model_key = (
        model.artifact.key
        if model.artifact is not None
        else identity_store.content_key(model.module.source_code)
    )
    started = perf_counter()
    native_key = identity_store.content_key(
        {
            "model": model_key,
            "batch_size": spec.batch_size,
            "num_threads": spec.num_threads,
            "build_type": spec.build_type,
            "python_abi": sys.implementation.cache_tag,
            "platform": platform.system(),
            "machine": platform.machine(),
            "casadi": version("casadi"),
            "pybind11": pybind11.__version__,
            "toolchain": native_toolchain_info(),
        },
        tuple(sorted(implementation.rglob("*.py")))
        + tuple(sorted(implementation.rglob("*.jinja2"))),
    )
    reporter.event(
        "identity",
        "completed",
        elapsed_seconds=perf_counter() - started,
        details={"native_key": native_key[:12]},
        level="debug",
    )

    if spec.cache_policy == "off":
        reporter.event(
            "native", "cache_miss", message="cache disabled", level="summary"
        )
        # 阶段 2a：off 模式有意保持临时性。它走同一套
        # 源码生成器与 CMake 构建，但不发布 manifest，
        # 因为临时源码/构建树会随本次调用一起消失。
        with tempfile.TemporaryDirectory(prefix="flyruler-native-") as directory:
            source_dir = Path(directory)
            module_name = f"_fly_ruler_native_{native_key[:16]}"
            generate_native_code(model, spec, source_dir, module_name, reporter)
            module_path = build_native_module(
                source_dir, source_dir / "build", spec, reporter=reporter
            )
            started = perf_counter()
            result = _wrap_native_model(
                model, _load_native_module(module_path, module_name), None
            )
            reporter.event(
                "module",
                "completed",
                elapsed_seconds=perf_counter() - started,
                details={"bytes": module_path.stat().st_size},
            )
            result.compilation_report = reporter.finish(
                details={"cache": "off", "module_bytes": module_path.stat().st_size}
            )
            return result

    if model.artifact is None:
        raise ValueError(
            "Persistent codegen requires a CasADi backend artifact; compile with "
            "CompilerSpec(cache_policy='reuse') or use "
            "NativeCodegenSpec(cache_policy='off')."
        )

    # 阶段 2b：在 system 与 backend 依赖旁边定位持久的 native artifact。
    # backend artifact 位于
    # <root>/<model>/<system>/backends/<backend>/<backend-key>。
    # 该目录结构由 ArtifactStore 创建，而 artifact 内部的路径
    # 仍然全部来自其 manifest，这里不做猜测。
    system_dir = model.artifact.dependency("system").path.parent
    store = _ArtifactStore(system_dir)
    native_dir = system_dir / "native" / native_key
    manifest_path = native_dir / "manifest.json"
    if spec.cache_policy in ("reuse", "readonly") and manifest_path.is_file():
        reporter.event("native", "cache_hit", message=str(native_dir), level="summary")
        started = perf_counter()
        result = _restore_native_artifact(manifest_path)
        reporter.event(
            "restore",
            "completed",
            elapsed_seconds=perf_counter() - started,
            details={
                "module_bytes": result.artifact.file(ArtifactFile.NATIVE_MODULE)
                .stat()
                .st_size
                if result.artifact
                else 0
            },
        )
        result.compilation_report = reporter.finish(details={"cache": "hit"})
        return result
    reporter.event("native", "cache_miss", message=str(native_dir), level="summary")
    if spec.cache_policy == "readonly":
        reporter.event(
            "native",
            "failed",
            message="readonly cache miss",
            level="summary",
        )
        raise FileNotFoundError(f"FlyRuler readonly native cache miss: {manifest_path}")

    reporter.event(
        "lock",
        "waiting",
        message=str(native_dir.parent / f".{native_key}.lock"),
        level="debug",
    )
    started = perf_counter()
    with store.lock(native_dir.parent / f".{native_key}.lock"):
        reporter.event(
            "lock",
            "completed",
            elapsed_seconds=perf_counter() - started,
        )
        if spec.cache_policy == "reuse" and manifest_path.is_file():
            reporter.event(
                "native",
                "cache_hit",
                message="published by another process",
                level="summary",
            )
            started = perf_counter()
            result = _restore_native_artifact(manifest_path)
            reporter.event(
                "restore", "completed", elapsed_seconds=perf_counter() - started
            )
            result.compilation_report = reporter.finish(details={"cache": "hit"})
            return result
        if native_dir.exists() and spec.cache_policy == "rebuild":
            shutil.rmtree(native_dir)

        # 阶段 3：在持有内容键锁的情况下生成并构建。
        # 第二个进程会在执行代价高昂的 CasADi C 生成之前，
        # 重新检查上方的 manifest。
        source_dir = native_dir / "src"
        build_dir = native_dir / "build"
        module_name = f"_fly_ruler_native_{native_key[:16]}"
        generate_native_code(model, spec, source_dir, module_name, reporter)
        try:
            built_module = build_native_module(
                source_dir,
                build_dir,
                spec,
                configure_log=native_dir / "configure.log",
                build_log=native_dir / "build.log",
                reporter=reporter,
            )
        except (subprocess.CalledProcessError, RuntimeError) as error:
            failed_dir = system_dir / "failed" / native_key
            failed_dir.parent.mkdir(parents=True, exist_ok=True)
            if failed_dir.exists():
                shutil.rmtree(failed_dir)
            native_dir.replace(failed_dir)
            reporter.event(
                "native",
                "failed",
                message=f"sources and logs retained at {failed_dir}",
                level="summary",
            )
            raise RuntimeError(
                f"Native build failed; sources and logs were retained at {failed_dir}."
            ) from error

        stored_module = native_dir / built_module.name
        shutil.copy2(built_module, stored_module)
        files = {
            ArtifactFile.NATIVE_MODULE: stored_module,
            ArtifactFile.GENERATED_C_SOURCE: source_dir / "combined.c",
            ArtifactFile.GENERATED_C_HEADER: source_dir / "combined.h",
            ArtifactFile.WRAPPER_SOURCE: source_dir / "wrapper.cpp",
            ArtifactFile.CMAKE_PROJECT: source_dir / "CMakeLists.txt",
            ArtifactFile.MODEL_INFO: source_dir / "model_info.json",
            ArtifactFile.CONFIGURE_LOG: native_dir / "configure.log",
            ArtifactFile.BUILD_LOG: native_dir / "build.log",
        }
        # 阶段 4：把模块、源码、日志、依赖与工具链指纹
        # 作为一个可还原的 artifact 完整发布。
        started = perf_counter()
        artifact = store.publish(
            native_dir,
            kind="native",
            key=native_key,
            metadata={
                "module_name": module_name,
                "toolchain": {
                    "casadi": version("casadi"),
                    "pybind11": pybind11.__version__,
                    "python_abi": sys.implementation.cache_tag,
                    "platform": platform.system(),
                    "machine": platform.machine(),
                    **native_toolchain_info(),
                },
                "config": {
                    "batch_size": spec.batch_size,
                    "num_threads": spec.num_threads,
                    "build_type": spec.build_type,
                },
            },
            dependencies={"backend": model.artifact},
            files=files,
        )
        reporter.event(
            "artifact",
            "completed",
            elapsed_seconds=perf_counter() - started,
            message=str(artifact.path),
            details={"files": len(artifact.files)},
        )

    started = perf_counter()
    result = _wrap_native_model(
        model, _load_native_module(stored_module, module_name), artifact
    )
    reporter.event(
        "module",
        "completed",
        elapsed_seconds=perf_counter() - started,
        details={"bytes": stored_module.stat().st_size},
    )
    result.compilation_report = reporter.finish(
        details={"cache": "miss", "module_bytes": stored_module.stat().st_size}
    )
    return result
