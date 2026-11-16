"""产物与部署工程共用的完整 JSON 描述投影。"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import asdict
from typing import cast

from fly_ruler_core.model.program import ModelProgram

_MODEL_PROGRAM_VERSION = 5


def _describe_program(
    program: ModelProgram,
    *,
    target: Mapping[str, object] | None = None,
) -> dict[str, object]:
    """把模型事实与可选目标事实投影为可序列化描述，不创建执行函数或工作区。"""
    description = program.layout
    plan = program.plan
    defaults = {
        kind: {
            path: value.tolist()
            for path, value in program.initialization.defaults(kind).items()
        }
        for kind in ("x", "xd", "p")
    }
    initial_values = {
        kind: program.initialization.vector(kind).tolist() for kind in ("x", "xd", "p")
    }
    deployed_project = target is not None and target.get("target") in (
        "cpp_project",
        "px4_module",
    )
    spaces = {
        kind: {
            "kind": space.kind,
            "total_size": space.total_size,
            "variables": [asdict(info) for info in space.infos],
        }
        for kind, space in description.spaces.items()
    }
    optimization = (
        cast(Mapping[str, object], target["optimization"])
        if target is not None
        else None
    )
    calls: object = json.loads(
        plan._operator_calls_json(
            prune_unused=bool(optimization["enabled"])
            if optimization is not None
            else False
        )
    )
    target_description = {
        key: value
        for key, value in (target or {}).items()
        if key
        not in (
            "name",
            "settings",
            "program_key",
            "plan_key",
            "model_program_version",
            "effects_layout",
            "execution",
        )
    }
    lowered = (
        deployed_project
        or target_description.get("target") in ("native", "native_batch")
        or target_description.get("backend") == "casadi"
    )
    runtime_operators: object = (
        [] if lowered else target_description.get("operators", [])
    )
    runtime_environment = {
        key: value
        for key, value in target_description.items()
        if key
        in (
            "backend",
            "backend_options",
            "target",
            "batch_size",
            "platform",
            "machine",
            "python_abi",
        )
    }
    return {
        "name": program.name,
        "program_key": program.program_key,
        "plan_key": program.plan_key,
        "model_program_version": _MODEL_PROGRAM_VERSION,
        "settings": asdict(program.settings),
        "execution_order": list(description.execution_order),
        "spaces": spaces,
        "analysis": {
            "roots": [asdict(root) for root in sorted(program.analysis.roots)],
            "entries": {
                name: [asdict(root) for root in sorted(roots)]
                for name, roots in program.analysis.entries.items()
            },
        },
        "defaults": defaults,
        "initial_values": initial_values,
        "model_capabilities": {
            "continuous": True,
            "discrete": True,
            "flow": True,
            "constrain": True,
            "observe": plan.has_output_slice,
        },
        "state_pairs": [asdict(pair) for pair in description.state_pairs],
        "requirements": {
            "generation": {"operators": calls},
            "runtime": {
                "operators": runtime_operators,
                "environment": runtime_environment,
            },
        },
        "execution": (target or {}).get("execution"),
        "target": target_description,
    }


def _effects_layout(program: ModelProgram) -> list[dict[str, object]]:
    """投影规范 effects 槽位身份及存储顺序。"""
    return [
        {
            "path": info.path,
            "start": info.start,
            "size": info.size,
            "dim": list(info.dim),
        }
        for info in program.layout.spaces["effects"].infos
    ]


def _validate_effects_layout(
    program: ModelProgram, metadata: Mapping[str, object]
) -> None:
    """核对当前格式必须保存的 effects 布局身份，包括空空间。"""
    actual = _effects_layout(program)
    stored = metadata.get("effects_layout")
    if stored is None:
        raise ValueError(
            "Target effects ABI has no layout identity; read the model with "
            "artifacts.read_program() and regenerate it with compiler.compile()"
        )
    if stored != actual:
        raise ValueError("Target effects ABI layout does not match the model program")


def _model_layout(program: ModelProgram) -> dict[str, object]:
    """序列化规范空间及变量切片；保存和恢复对照同一投影。"""
    return {
        kind: {
            "kind": space.kind,
            "total_size": space.total_size,
            "variables": [
                {
                    **{
                        key: value
                        for key, value in asdict(info).items()
                        if key != "dim"
                    },
                    "shape": info.dim,
                }
                for info in space.infos
            ],
        }
        for kind, space in program.layout.spaces.items()
    }
