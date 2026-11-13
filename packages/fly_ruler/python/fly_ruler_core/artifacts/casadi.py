"""同一序列化流保存和恢复函数依赖身份。"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    import casadi as ca

from fly_ruler_core._filesystem import _filesystem_path
from fly_ruler_core.artifacts import ArtifactFile


@dataclass(frozen=True)
class CasadiGraph:
    """符号入口图，不持有数值适配器或当前仿真状态。"""

    continuous: ca.Function
    constrain: ca.Function
    discrete: ca.Function
    flow: ca.Function | None = None
    observe: ca.Function | None = None


def _persist_graph(functions: CasadiGraph, directory: Path) -> dict[ArtifactFile, Path]:
    """把符号函数及共享依赖保存为图文件，交付文件角色映射；不创建数值工作区。"""
    import casadi as ca

    directory = _filesystem_path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    raw_functions: list[tuple[ArtifactFile, str, ca.Function]] = [
        (ArtifactFile.CONTINUOUS_FUNCTION, "continuous.casadi", functions.continuous),
        (ArtifactFile.CONSTRAIN_FUNCTION, "constrain.casadi", functions.constrain),
        (ArtifactFile.DISCRETE_FUNCTION, "discrete.casadi", functions.discrete),
    ]
    if functions.flow is not None:
        raw_functions.append(
            (ArtifactFile.FLOW_FUNCTION, "flow.casadi", functions.flow)
        )
    if functions.observe is not None:
        raw_functions.append(
            (ArtifactFile.OBSERVE_FUNCTION, "observe.casadi", functions.observe)
        )
    files: dict[ArtifactFile, Path] = {}
    for role, name, function in raw_functions:
        path = directory / name
        staging = path.with_name(f".{path.name}.{os.getpid()}.tmp")
        serializer = ca.StringSerializer()
        serializer.pack(function)
        staging.write_text(serializer.encode(), encoding="ascii")
        staging.replace(path)
        files[role] = path
    graph_path = directory / "function_graph.casadi"
    graph_staging = graph_path.with_name(f".{graph_path.name}.{os.getpid()}.tmp")
    serializer = ca.StringSerializer()
    serializer.pack([function for _, _, function in raw_functions])
    graph_staging.write_text(serializer.encode(), encoding="ascii")
    graph_staging.replace(graph_path)
    files[ArtifactFile.CASADI_FUNCTION_GRAPH] = graph_path
    return files


def _graph_serializations(
    functions: CasadiGraph,
) -> tuple[str, ...]:
    """按稳定入口顺序序列化符号函数，用于记录完整图身份及依赖。"""
    serializations: tuple[str, ...] = (
        functions.continuous.serialize(),
        functions.constrain.serialize(),
        functions.discrete.serialize(),
    )
    if functions.flow is not None:
        serializations = (*serializations, functions.flow.serialize())
    if functions.observe is not None:
        serializations = (
            *serializations,
            functions.observe.serialize(),
        )
    return serializations


def _read_graph(
    files: Mapping[ArtifactFile, Path],
) -> CasadiGraph:
    """按文件角色加载已保存的 CasADi 图并恢复共享依赖；缺少主图时明确失败。"""
    import casadi as ca

    graph_path = files.get(ArtifactFile.CASADI_FUNCTION_GRAPH)
    if graph_path is None:
        raise ValueError(
            "CasADi artifact requires a shared function graph; recompile this model"
        )
    raw: object = ca.StringDeserializer(
        _filesystem_path(graph_path).read_text(encoding="ascii")
    ).unpack()
    if not isinstance(raw, list) or not all(isinstance(f, ca.Function) for f in raw):
        raise ValueError("CasADi function graph must contain a Function vector")
    roots = cast(list[ca.Function], raw)
    has_flow = ArtifactFile.FLOW_FUNCTION in files
    has_observe = ArtifactFile.OBSERVE_FUNCTION in files
    expected_count = 3 + int(has_flow) + int(has_observe)
    if len(roots) != expected_count:
        raise ValueError("CasADi function graph has an invalid entry count")
    return CasadiGraph(
        roots[0],
        roots[1],
        roots[2],
        roots[3] if has_flow else None,
        roots[3 + int(has_flow)] if has_observe else None,
    )
