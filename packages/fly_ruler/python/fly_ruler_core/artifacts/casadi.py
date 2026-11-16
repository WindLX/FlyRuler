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
    flow: ca.Function
    observe: ca.Function | None = None


def _persist_graph(functions: CasadiGraph, directory: Path) -> dict[ArtifactFile, Path]:
    """把符号函数及共享依赖保存为图文件，交付文件角色映射；不创建数值工作区。"""
    import casadi as ca

    directory = _filesystem_path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    roots = [
        functions.continuous,
        functions.constrain,
        functions.discrete,
        functions.flow,
    ]
    if functions.observe is not None:
        roots.append(functions.observe)
    graph_path = directory / "function_graph.casadi"
    graph_staging = graph_path.with_name(f".{graph_path.name}.{os.getpid()}.tmp")
    serializer = ca.StringSerializer()
    serializer.pack(roots)
    graph_staging.write_text(serializer.encode(), encoding="ascii")
    graph_staging.replace(graph_path)
    return {ArtifactFile.CASADI_FUNCTION_GRAPH: graph_path}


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
    entries = {function.name(): function for function in roots}
    required = {"continuous_fn", "constrain_fn", "discrete_fn", "flow_fn"}
    if (
        len(entries) != len(roots)
        or not required <= entries.keys()
        or entries.keys() - required - {"observe_fn"}
    ):
        raise ValueError("CasADi graph requires four entries and optional observe")
    return CasadiGraph(
        entries["continuous_fn"],
        entries["constrain_fn"],
        entries["discrete_fn"],
        entries["flow_fn"],
        entries.get("observe_fn"),
    )
