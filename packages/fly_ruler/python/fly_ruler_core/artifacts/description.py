"""One complete JSON projection shared by artifacts and deployment projects."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import asdict

from fly_ruler_core.compiler.options import CompileOptions
from fly_ruler_core.model.initial import pack_initial, resolve_defaults
from fly_ruler_core.model.program import ModelProgram


def describe_program(
    program: ModelProgram,
    *,
    options: CompileOptions | None = None,
    target: Mapping[str, object] | None = None,
) -> dict[str, object]:
    description = program.description
    plan = program.plan
    resolved = {
        "x": resolve_defaults(plan.state_defaults, program.assets),
        "xd": resolve_defaults(plan.discrete_state_defaults, program.assets),
        "p": resolve_defaults(plan.param_defaults, program.assets),
    }
    defaults = {
        kind: {path: value.tolist() for path, value in values.items()}
        for kind, values in resolved.items()
    }
    initial_values = {
        kind: pack_initial(description.spaces[kind], values).tolist()
        for kind, values in resolved.items()
    }
    deployed_project = target is not None and target.get("kind") in (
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
    calls: object = json.loads(
        plan._operator_calls_json(
            prune_unused=(options.prune_unused if options else False)
        )
    )
    target_description = dict(target or {})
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
        "settings": asdict(program.settings),
        "dt": program.settings.dt,
        "integrator": program.settings.integrator,
        "so3_integrator": program.settings.so3_integrator,
        "execution_order": list(description.execution_order),
        "spaces": spaces,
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
        "functions": {
            "continuous": {
                "available": True,
                "arguments": ["t0", "x0", "xd0", "u", "p"],
                "results": ["xdot", "xd_next", "y", "effects"],
            },
            "discrete": {
                "available": True,
                "arguments": ["t0", "x0", "xd0", "u", "p"],
                "results": ["x_next", "xd_next", "y", "effects"],
            },
            "flow": {
                "available": not deployed_project,
                "arguments": ["t0", "x0", "xd0", "u", "p", "duration_s"],
                "results": ["x"],
            },
            "constrain": {
                "available": True,
                "arguments": ["t0", "x0", "xd0", "u", "p"],
                "results": ["x"],
            },
            "observe": {
                "available": plan.has_output_slice,
                "arguments": ["t0", "x0", "xd0", "u", "p"],
                "results": ["y"],
            },
        },
        "requirements": {
            "generation": {"operators": calls},
            "runtime": {
                "operators": runtime_operators,
                "environment": runtime_environment,
            },
        },
        "compile_options": None
        if options is None
        else {
            "prune_unused": options.prune_unused,
            "casadi_options": options.casadi._metadata(),
        },
        "target": dict(target or {}),
    }
