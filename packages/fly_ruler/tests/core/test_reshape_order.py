"""非对称矩阵重塑须在三后端保持 FlyRuler 的行主序契约。"""

from pathlib import Path
from typing import Literal

import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets


@fr.block
def ReshapeBlock() -> None:
    matrix = fr.input("matrix", (2, 3))
    vector = fr.input("vector", (6,))
    flat = fr.math.reshape(matrix, (6,))
    fr.output("flat", flat)
    fr.output("repartitioned", fr.math.reshape(matrix, (3, 2)))
    fr.output("restored", fr.math.reshape(flat, (2, 3)))
    fr.output("from_vector", fr.math.reshape(vector, (2, 3)))
    fr.output("scalar", fr.math.reshape(fr.math.scalar(7.0), (1,)))


@fr.system
def ReshapeSystem() -> None:
    matrix = fr.input("matrix", (2, 3))
    vector = fr.input("vector", (6,))
    block = ReshapeBlock("reshape")
    matrix >> block.matrix
    vector >> block.vector
    fr.export(
        flat=block.flat,
        repartitioned=block.repartitioned,
        restored=block.restored,
        from_vector=block.from_vector,
        scalar=block.scalar,
    )


def _assert_reshape[ArrayT](model: runtime.RuntimeInstance[ArrayT]) -> None:
    matrix = np.arange(1.0, 7.0).reshape(2, 3)
    vector = np.arange(11.0, 17.0)
    inputs = model.u.build({"Root::matrix": matrix, "Root::vector": vector})
    result = model.continuous_fn(
        0.0, model.x.build(), model.xd.build(), inputs, model.p.default()
    )
    outputs = model.y.read(result.y, by="path")
    np.testing.assert_array_equal(
        model.to_numpy(outputs["Root::flat"]).reshape(-1), matrix.reshape(-1)
    )
    np.testing.assert_array_equal(
        model.to_numpy(outputs["Root::repartitioned"]), matrix.reshape(3, 2)
    )
    np.testing.assert_array_equal(model.to_numpy(outputs["Root::restored"]), matrix)
    np.testing.assert_array_equal(
        model.to_numpy(outputs["Root::from_vector"]), vector.reshape(2, 3)
    )
    np.testing.assert_array_equal(
        model.to_numpy(outputs["Root::scalar"]).reshape(-1), [7.0]
    )


@pytest.mark.parametrize("backend", ("numpy", "casadi", "jax"))
def test_reshape_preserves_row_major_order(
    backend: Literal["numpy", "casadi", "jax"], tmp_path: Path
) -> None:
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(),
    )
    source = ReshapeSystem.build("Root")
    match backend:
        case "numpy":
            _assert_reshape(
                runtime.bind(
                    core.compiler.compile(
                        core.compiler.prepare(
                            source, settings=compiler_settings, context=compiler_context
                        ),
                        target=targets.numpy,
                        options=compiler_options,
                        context=compiler_context,
                    )
                )
            )
        case "casadi":
            pytest.importorskip("casadi")
            _assert_reshape(
                runtime.bind(
                    core.compiler.compile(
                        core.compiler.prepare(
                            source, settings=compiler_settings, context=compiler_context
                        ),
                        target=targets.casadi,
                        options=compiler_options,
                        context=compiler_context,
                    )
                )
            )
        case "jax":
            pytest.importorskip("jax")
            _assert_reshape(
                runtime.bind(
                    core.compiler.compile(
                        core.compiler.prepare(
                            source, settings=compiler_settings, context=compiler_context
                        ),
                        target=targets.jax,
                        options=compiler_options,
                        context=compiler_context,
                    )
                )
            )
