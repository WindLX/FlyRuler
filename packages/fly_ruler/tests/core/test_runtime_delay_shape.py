from __future__ import annotations

from typing import TypeVar

import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets
from fly_ruler_std.blocks.discrete import Delay, DelayConfig

ArrayT = TypeVar("ArrayT")


def _assert_delay_runtime(
    model: runtime.RuntimeInstance[ArrayT],
    shape: tuple[int, ...],
    initial_value: np.ndarray,
) -> None:
    flat_dim = int(np.prod(shape))
    initial_buffer = model.xd.read(model.xd.build(), by="path")["Root.delay::buffer"]
    expected_initial = np.repeat(initial_value.reshape(1, flat_dim), 2, axis=0)
    np.testing.assert_array_equal(model.to_numpy(initial_buffer), expected_initial)

    xd = model.xd.build()
    inputs = [
        np.arange(1.0, flat_dim + 1.0).reshape(shape),
        np.arange(3.0, flat_dim + 3.0).reshape(shape),
        np.arange(5.0, flat_dim + 5.0).reshape(shape),
    ]
    expected_outputs = [initial_value, initial_value, inputs[0]]
    for value, expected_output in zip(inputs, expected_outputs, strict=True):
        result = model.discrete_fn(
            0.0,
            model.x.build(),
            xd,
            model.u.build({"Root::u": value}),
            model.p.default(),
        )
        actual_output = model.to_numpy(result.y).reshape(shape)
        np.testing.assert_array_equal(actual_output, expected_output)
        xd = result.xd_next


@pytest.mark.parametrize("shape", [(2,), (1, 2)])
@pytest.mark.parametrize("backend", ["numpy", "casadi", "jax"])
def test_multidimensional_delay_preserves_buffer_shape_and_sample_order(
    shape: tuple[int, ...], backend: str
) -> None:
    if backend == "jax":
        pytest.importorskip("jax")

    flat_dim = int(np.prod(shape))
    initial_value = np.arange(10.0, 10.0 + flat_dim).reshape(shape)

    @fr.system
    def DelaySystem() -> None:
        u = fr.input("u", shape)
        delay = Delay(
            "delay",
            DelayConfig(steps=2, shape=shape, initial_value=initial_value.tolist()),
        )
        u >> delay.u
        fr.export(y=delay.y)

    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(integrator="euler", dt=0.01),
        core.CompileOptions(),
        core.OperationContext(),
    )
    builder = DelaySystem.build("Root")
    if backend == "numpy":
        _assert_delay_runtime(
            runtime.bind(
                core.compiler.compile(
                    core.compiler.prepare(
                        builder, settings=compiler_settings, context=compiler_context
                    ),
                    target=targets.numpy,
                    options=compiler_options,
                    context=compiler_context,
                )
            ),
            shape,
            initial_value,
        )
    elif backend == "casadi":
        _assert_delay_runtime(
            runtime.bind(
                core.compiler.compile(
                    core.compiler.prepare(
                        builder, settings=compiler_settings, context=compiler_context
                    ),
                    target=targets.casadi,
                    options=compiler_options,
                    context=compiler_context,
                )
            ),
            shape,
            initial_value,
        )
    else:
        _assert_delay_runtime(
            runtime.bind(
                core.compiler.compile(
                    core.compiler.prepare(
                        builder, settings=compiler_settings, context=compiler_context
                    ),
                    target=targets.jax,
                    options=compiler_options,
                    context=compiler_context,
                )
            ),
            shape,
            initial_value,
        )
