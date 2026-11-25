"""将规范模型事实投影为 C++ 静态元数据，初值沿现有资源存储交付。"""

from __future__ import annotations

import numpy as np

from fly_ruler_core.artifacts.project import ProjectDescription
from fly_ruler_core.artifacts.target import (
    _EXECUTION_CONTRACT_VERSION,
    ArgumentContract,
)
from fly_ruler_core.model.initialization import InitialSpace
from fly_ruler_core.model.program import ModelProgram

from .native_resources import _NativeResourcePlan

type _InitialCopies = dict[InitialSpace, tuple[tuple[int, int, int], ...]]


def _initialization_resources(
    program: ModelProgram, kernel: _NativeResourcePlan | None
) -> tuple[_NativeResourcePlan | None, _InitialCopies]:
    """追加显式非零初值，不变更内核资源前缀，也不另存缺省零切片。"""
    result = kernel
    extended = False
    copies: _InitialCopies = {}
    sources = {
        "x": program.plan.state_defaults,
        "xd": program.plan.discrete_state_defaults,
        "p": program.plan.param_defaults,
    }
    for space in ("x", "xd", "p"):
        rows = []
        defaults = program.initialization.defaults(space)
        for info in program.layout.spaces[space].infos:
            if info.path not in defaults:
                continue
            value = defaults[info.path]
            # Preserve signed zero; only an all-positive-zero default needs no bytes.
            if np.all(value == 0) and not np.any(np.signbit(value)):
                continue
            if not extended:
                result = (
                    kernel.copy_unsealed()
                    if kernel is not None
                    else _NativeResourcePlan()
                )
                extended = True
            assert result is not None
            entry = result.add(
                info.path, f"initial_{space}", value, source=sources[space][info.path]
            )
            rows.append((info.start, entry.offset, entry.count))
        copies[space] = tuple(rows)
    if extended:
        assert result is not None
        result.seal()
    return result, copies


def _cpp_string(value: str) -> str:
    """生成保留 UTF-8、控制字符及嵌入 NUL 的有长度字符串常量。"""
    encoded = value.encode("utf-8")
    text = "".join(
        chr(byte) if 32 <= byte < 127 and byte not in (34, 92) else f"\\{byte:03o}"
        for byte in encoded
    )
    return f'std::string_view{{"{text}", {len(encoded)}}}'


class _CppModelEmitter:
    """集中静态表的存储和引用，C++ 查询无需 JSON、堆容器或运行期解析。"""

    def __init__(self) -> None:
        """建立本次工程的静态表与引用命名空间。"""
        self.lines: list[str] = []
        self._counter = 0

    def view(self, type_name: str, values: list[str]) -> str:
        """登记有稳定地址的数组，返回对应只读视图表达式。"""
        name = f"metadata_{self._counter}"
        self._counter += 1
        self.lines.append(
            f"constexpr std::array<{type_name}, {len(values)}> {name}{{{{"
            + ",".join(values)
            + "}};"
        )
        return f"types::ArrayView<const {type_name}>{{{name}.data(), {name}.size()}}"

    def shape(self, values: tuple[int, ...]) -> str:
        """生成行优先逻辑维度，空元组仍与空向量区分。"""
        return self.view("std::size_t", [str(value) for value in values])

    def argument(self, value: ArgumentContract) -> str:
        """引用规范空间而不是再生成变量布局。"""
        space = "none" if value.space is None else value.space
        return (
            "{"
            + ",".join(
                (
                    _cpp_string(value.name),
                    f"types::VariableSpace::{space}",
                    self.shape(value.shape),
                    self.shape(value.shared_shape or ()),
                    "true" if value.shared_shape is not None else "false",
                    _cpp_string(value.dtype),
                    _cpp_string(value.unit or ""),
                )
            )
            + "}"
        )


def _cpp_model_values(
    program: ModelProgram,
    project: ProjectDescription,
    identity: str,
    copies: _InitialCopies,
) -> dict[str, object]:
    """同一模型与有效工程描述产生全部 C++ 只读事实和初始化复制指令。"""
    emit = _CppModelEmitter()
    settings = program.settings
    emit.lines.append(
        "constexpr types::ModelSettings model_settings{"
        + ",".join(
            (
                repr(settings.dt),
                _cpp_string(settings.integrator),
                _cpp_string(settings.so3_integrator),
            )
        )
        + "};"
    )
    spaces = []
    variable_refs: dict[tuple[str, str], str] = {}
    for key, space in program.layout.spaces.items():
        rows = []
        for info in space.infos:
            rows.append(
                "{"
                + ",".join(
                    (
                        f"types::VariableSpace::{key}",
                        _cpp_string(info.name),
                        _cpp_string(info.path),
                        _cpp_string(info.kind),
                        emit.shape(info.dim),
                        str(info.start),
                        str(info.size),
                        _cpp_string(info.dtype),
                        _cpp_string(info.unit),
                        _cpp_string(info.description),
                        "true" if info.has_default else "false",
                        _cpp_string(info.manifold or ""),
                        _cpp_string(info.representation or ""),
                    )
                )
                + "}"
            )
        view = emit.view("types::VariableInfo", rows)
        array_name = f"metadata_{emit._counter - 1}"
        for index, info in enumerate(space.infos):
            variable_refs[key, info.path] = f"&{array_name}[{index}]"
        spaces.append(
            "{"
            + f"types::VariableSpace::{key},"
            + _cpp_string(space.kind)
            + f",{space.total_size},{view}"
            + "}"
        )
    order = emit.view(
        "std::string_view",
        [_cpp_string(path) for path in program.layout.execution_order],
    )
    space_view = emit.view("types::VariableSpaceLayout", spaces)
    pairs = emit.view(
        "types::StatePairInfo",
        [
            "{"
            + variable_refs["x", pair.storage.path]
            + ","
            + variable_refs["xdot", pair.tangent.path]
            + "}"
            for pair in program.layout.state_pairs
        ],
    )
    emit.lines.append(
        "constexpr types::ModelLayout model_layout{"
        + ",".join((_cpp_string(program.name), order, space_view, pairs))
        + "};"
    )
    catalog = program.effect_catalog
    catalog_value = (
        "std::nullopt"
        if catalog is None
        else emit.view(
            "types::EffectCatalogEntry",
            [
                "{" + _cpp_string(path) + "," + _cpp_string(group) + "}"
                for path, group in catalog.items()
            ],
        )
    )
    emit.lines.append(
        f"constexpr types::EffectCatalog model_effect_catalog = {catalog_value};"
    )
    entries = []
    checked = []
    for name, entry in project.entries.items():
        arguments = emit.view(
            "types::ArgumentContract",
            [emit.argument(value) for value in entry.arguments],
        )
        results = emit.view(
            "types::ArgumentContract",
            [emit.argument(value) for value in entry.results],
        )
        entries.append(
            "{"
            + ",".join(
                (
                    _cpp_string(name),
                    "true" if entry.available else "false",
                    _cpp_string(entry.symbol),
                    arguments,
                    results,
                    _cpp_string(entry.time_semantics),
                    _cpp_string(entry.duration_constraint),
                )
            )
            + "}"
        )
        if entry.available:
            checked.append(
                {
                    "name": name,
                    "outputs": [
                        {
                            "name": value.name,
                            "size": program.layout.spaces[value.space].total_size,
                        }
                        for value in entry.results
                        if value.space is not None
                    ],
                }
            )
    entry_view = emit.view("types::EntryContract", entries)
    emit.lines.append(
        f"constexpr types::ExecutionContract model_execution{{"
        f"{_EXECUTION_CONTRACT_VERSION},{entry_view}}};"
    )

    def root(path: str, kind: str, name: str) -> str:
        """将完整三元身份编码为根引用。"""
        return "{" + ",".join(map(_cpp_string, (path, kind, name))) + "}"

    removed = emit.view(
        "types::ExpressionRoot",
        [
            root(value.block_path, value.kind, value.name)
            for value in project.optimization.removed_roots
        ],
    )
    optimization_entries = []
    for optimized in project.optimization.entries:
        roots = emit.view(
            "types::ExpressionRoot",
            [
                root(value.block_path, value.kind, value.name)
                for value in optimized.roots
            ],
        )
        optimization_entries.append(
            "{"
            + ",".join(
                (
                    _cpp_string(optimized.entry),
                    _cpp_string(optimized.strategy),
                    str(optimized.total),
                    roots,
                )
            )
            + "}"
        )
    optimization = (
        "{"
        + ",".join(
            (
                "true" if project.optimization.enabled else "false",
                removed,
                emit.view("types::EntryOptimization", optimization_entries),
            )
        )
        + "}"
    )
    blocks = emit.view(
        "types::BlockRepresentation",
        [
            "{"
            + ",".join(
                (
                    _cpp_string(block.path),
                    _cpp_string(block.mode),
                    _cpp_string(block.source),
                    _cpp_string(block.reason),
                    str(block.cost),
                    str(block.budget),
                    "true" if block.pruned else "false",
                )
            )
            + "}"
            for block in project.block_decisions
        ],
    )
    emit.lines.append(
        "constexpr types::GenerationInfo model_generation{"
        + ",".join(
            (
                *map(
                    _cpp_string,
                    (
                        program.program_key,
                        program.plan_key,
                        identity,
                        project.kind,
                        project.name,
                        project.library_target,
                        project.module_name or "",
                        project.build_system,
                        project.cmake_minimum or "",
                    ),
                ),
                str(project.cxx_standard),
                _cpp_string(project.resource_mode),
                _cpp_string(project.denormal_mode),
                str(project.resource_abi_version),
                _cpp_string(project.generator_version),
                _cpp_string(project.casadi_version),
                _cpp_string(project.source_target_key or ""),
                optimization,
                blocks,
            )
        )
        + "};"
    )
    return {
        "MODEL_METADATA": "\n".join(emit.lines),
        "INITIAL_COPIES": copies,
        "CHECKED_ENTRIES": checked,
    }
