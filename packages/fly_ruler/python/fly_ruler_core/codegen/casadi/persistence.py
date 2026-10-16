"""同一序列化流保存函数依赖身份，兼容单入口 CasADi 文件。"""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path
from typing import cast

import casadi as ca

from ...artifacts import ArtifactFile
from ...runtime.backend import CasadiDMArray
from ...runtime.functions import CasadiFunctionSet, DefaultPFn
from .functions import _function_set


def persist_casadi_function_set(
    functions: CasadiFunctionSet, directory: Path
) -> dict[ArtifactFile, Path]:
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
        function.save(str(staging))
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


def casadi_function_serializations(
    functions: CasadiFunctionSet,
) -> tuple[str, ...]:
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


def restore_casadi_function_set(
    files: Mapping[ArtifactFile, Path],
    default_p_fn: DefaultPFn[CasadiDMArray] | None,
) -> CasadiFunctionSet:
    graph_path = files.get(ArtifactFile.CASADI_FUNCTION_GRAPH)
    if graph_path is not None:
        raw: object = ca.FileDeserializer(str(graph_path)).unpack()
        if not isinstance(raw, list) or not all(
            isinstance(f, ca.Function) for f in raw
        ):
            raise ValueError("CasADi function graph must contain a Function vector")
        roots = cast(list[ca.Function], raw)
        has_flow = ArtifactFile.FLOW_FUNCTION in files
        has_observe = ArtifactFile.OBSERVE_FUNCTION in files
        expected_count = 3 + int(has_flow) + int(has_observe)
        if len(roots) != expected_count:
            raise ValueError("CasADi function graph has an invalid entry count")
        return _function_set(
            roots[0],
            roots[1],
            roots[2],
            roots[3] if has_flow else None,
            default_p_fn,
            roots[3 + int(has_flow)] if has_observe else None,
        )
    flow_path = files.get(ArtifactFile.FLOW_FUNCTION)
    flow = ca.Function.load(str(flow_path)) if flow_path is not None else None
    return _function_set(
        ca.Function.load(str(files[ArtifactFile.CONTINUOUS_FUNCTION])),
        ca.Function.load(str(files[ArtifactFile.CONSTRAIN_FUNCTION])),
        ca.Function.load(str(files[ArtifactFile.DISCRETE_FUNCTION])),
        flow,
        default_p_fn,
        ca.Function.load(str(files[ArtifactFile.OBSERVE_FUNCTION]))
        if ArtifactFile.OBSERVE_FUNCTION in files
        else None,
    )
