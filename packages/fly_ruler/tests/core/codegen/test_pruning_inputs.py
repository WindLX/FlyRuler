"""依赖裁切保留直接连接到系统输出的根输入。"""

from __future__ import annotations

from typing import Literal

import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets


@fr.system
def IdentitySystem() -> None:
    value = fr.input("value", (1,))
    fr.export(response=value)


@pytest.mark.parametrize(
    "backend",
    ("numpy", "casadi", "jax"),
    ids=("numpy", "casadi", "jax"),
)
def test_pruned_empty_system_preserves_direct_input_output_route(
    backend: Literal["numpy", "casadi", "jax"],
) -> None:
    builder = IdentitySystem.build("Root")
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(),
    )
    if backend == "numpy":
        numpy_model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    builder, settings=compiler_settings, context=compiler_context
                ),
                target=targets.numpy,
                options=compiler_options,
                context=compiler_context,
            )
        )
        result = numpy_model.continuous_fn(
            0.0,
            numpy_model.x.build(),
            numpy_model.xd.build(),
            numpy_model.u.build({"Root::value": [2.5]}),
            numpy_model.p.build(),
        )
        response = numpy_model.y.read(result.y, by="path")["Root::response"]
        np.testing.assert_allclose(numpy_model.to_numpy(response).reshape(-1), [2.5])
        assert numpy_model.optimization.enabled
        assert numpy_model.x.keys == []
        assert numpy_model.xd.keys == []
        assert numpy_model.p.keys == []
        assert numpy_model.u.keys == ["Root::value"]
    elif backend == "casadi":
        casadi_model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    builder, settings=compiler_settings, context=compiler_context
                ),
                target=targets.casadi,
                options=compiler_options,
                context=compiler_context,
            )
        )
        casadi_result = casadi_model.continuous_fn(
            0.0,
            casadi_model.x.build(),
            casadi_model.xd.build(),
            casadi_model.u.build({"Root::value": [2.5]}),
            casadi_model.p.build(),
        )
        casadi_response = casadi_model.y.read(casadi_result.y, by="path")[
            "Root::response"
        ]
        np.testing.assert_allclose(
            casadi_model.to_numpy(casadi_response).reshape(-1), [2.5]
        )
        assert casadi_model.optimization.enabled
        assert casadi_model.x.keys == []
        assert casadi_model.xd.keys == []
        assert casadi_model.p.keys == []
        assert casadi_model.u.keys == ["Root::value"]
    else:
        jax_model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    builder, settings=compiler_settings, context=compiler_context
                ),
                target=targets.jax,
                options=compiler_options,
                context=compiler_context,
            )
        )
        jax_result = jax_model.continuous_fn(
            0.0,
            jax_model.x.build(),
            jax_model.xd.build(),
            jax_model.u.build({"Root::value": [2.5]}),
            jax_model.p.build(),
        )
        jax_response = jax_model.y.read(jax_result.y, by="path")["Root::response"]
        np.testing.assert_allclose(jax_model.to_numpy(jax_response).reshape(-1), [2.5])
        assert jax_model.optimization.enabled
        assert jax_model.x.keys == []
        assert jax_model.xd.keys == []
        assert jax_model.p.keys == []
        assert jax_model.u.keys == ["Root::value"]
