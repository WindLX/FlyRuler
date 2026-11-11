"""Bind an already generated numerical Python module without lowering a plan."""

from __future__ import annotations

from typing import cast

from fly_ruler_core.artifacts.types import ArtifactFile
from fly_ruler_core.model.operators import _bind_calls, _restore_requirements
from fly_ruler_core.model.program import TargetProgram
from fly_ruler_core.runtime.bound import BoundProgram
from fly_ruler_core.runtime.functions import (
    ConstrainFn,
    DefaultPFn,
    DiscreteFn,
    FlowFn,
    ObserveFn,
    RuntimeFunctions,
    StepFn,
)


def bind_source[ArrayT](target: TargetProgram[object]) -> BoundProgram[ArrayT]:
    namespace: dict[str, object] = {"_EXTERNAL_PAYLOADS": dict(target.program.assets)}
    source = target.artifact.file(ArtifactFile.BACKEND_SOURCE).read_text(
        encoding="utf-8"
    )
    exec(
        compile(source, str(target.artifact.file(ArtifactFile.BACKEND_SOURCE)), "exec"),
        namespace,
    )
    namespace["_CALLS"] = _bind_calls(
        _restore_requirements(namespace.get("_OPERATOR_REQUIREMENTS", ()))
    )
    continuous = namespace.get("continuous_fn")
    if continuous is None:
        raise ValueError("Generated Python module has no continuous_fn")
    return BoundProgram(
        RuntimeFunctions(
            continuous_fn=cast(StepFn[ArrayT], continuous),
            discrete_fn=cast(DiscreteFn[ArrayT], namespace["discrete_fn"]),
            constrain_fn=cast(ConstrainFn[ArrayT], namespace["constrain_fn"]),
            default_p_fn=cast(DefaultPFn[ArrayT], namespace["default_p"]),
            flow_fn=cast(FlowFn[ArrayT] | None, namespace.get("flow_fn")),
            observe_fn=cast(
                ObserveFn[ArrayT] | None,
                namespace.get("observe_fn")
                if target.description.observe_available
                else None,
            ),
        )
    )


__all__: list[str] = []
