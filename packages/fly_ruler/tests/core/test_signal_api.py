from __future__ import annotations

from typing import Any

import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core._core import PyCompiler


class _NumpyMiniBackend:
    @staticmethod
    def asarray(data: Any) -> np.ndarray:
        return np.asarray(data)

    @staticmethod
    def scalar(value: float) -> np.ndarray:
        return np.asarray([value], dtype=float)

    @staticmethod
    def vector(data: Any) -> np.ndarray:
        return np.asarray(data, dtype=float).flatten()

    @staticmethod
    def matrix(data: Any) -> np.ndarray:
        return np.asarray(data, dtype=float)

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> np.ndarray:
        return np.zeros(shape)

    @staticmethod
    def zeros_like(x: Any) -> np.ndarray:
        return np.zeros_like(x)

    @staticmethod
    def ones(shape: tuple[int, ...]) -> np.ndarray:
        return np.ones(shape)

    @staticmethod
    def ones_like(x: Any) -> np.ndarray:
        return np.ones_like(x)

    @staticmethod
    def eye(n: int) -> np.ndarray:
        return np.eye(n)

    @staticmethod
    def reshape(x: Any, shape: tuple[int, ...]) -> np.ndarray:
        return np.reshape(x, shape)

    @staticmethod
    def concatenate(arrays: list[np.ndarray], axis: int = 0) -> np.ndarray:
        return np.concatenate(arrays, axis=axis)

    @staticmethod
    def stack(arrays: list[np.ndarray], axis: int = 0) -> np.ndarray:
        return np.stack(arrays, axis=axis)

    @staticmethod
    def flatten(x: Any) -> np.ndarray:
        return np.asarray(x).flatten()

    @staticmethod
    def split(
        x: Any, indices_or_sections: int | list[int], axis: int = 0
    ) -> list[np.ndarray]:
        return np.split(x, indices_or_sections, axis=axis)

    @staticmethod
    def squeeze(x: Any, axis: int | None = None) -> np.ndarray:
        return np.squeeze(x, axis=axis)

    @staticmethod
    def unsqueeze(x: Any, axis: int) -> np.ndarray:
        return np.expand_dims(x, axis)

    @staticmethod
    def expand_dims(x: Any, axis: int) -> np.ndarray:
        return np.expand_dims(x, axis)

    @staticmethod
    def clip(x: Any, lower: Any, upper: Any) -> np.ndarray:
        return np.clip(x, lower, upper)


def _compile(
    builder: fr.PyIrBuilder, backend: type = _NumpyMiniBackend
) -> fr.CompiledModel[Any]:
    return fr.Compiler(fr.CompilerSpec(dt=0.01)).compile(
        builder, target=fr.targets.numpy
    )


def test_algebraic_loop_error_is_human_readable() -> None:
    @fr.block
    def A():
        u = fr.input("u", 1)
        fr.output("y", u)

    @fr.block
    def B():
        u = fr.input("u", 1)
        fr.output("y", u)

    @fr.system
    def Sys():
        a = A("a")
        b = B("b")
        a.y >> b.u
        b.y >> a.u
        fr.export(y=a.y)

    with pytest.raises(ValueError) as exc_info:
        fr.Compiler().compile(Sys.build("Sys"))

    message = str(exc_info.value)
    assert "flyruler::compiler::algebraic_loop" in message
    assert "Root.b -> Root.a" in message
    assert "Diagnostic {" not in message
    assert "install miette with the `fancy` feature" not in message


def test_old_public_imports_are_absent() -> None:
    assert not hasattr(fr, "System")
    assert hasattr(fr, "block")
    assert hasattr(fr, "BlockDefinition")
    assert hasattr(fr, "BlockHandle")


def test_signal_bool_is_invalid() -> None:
    with pytest.raises(TypeError, match="Signal cannot be used"):
        bool(fr.math.vector([1.0]))


def test_component_requires_explicit_key_and_stable_paths() -> None:
    @fr.block
    def Gain():
        u = fr.input("u", (1,))
        fr.output("y", u)

    @fr.system
    def Bad():
        Gain()
        fr.export()

    with pytest.raises(TypeError, match="instance_name"):
        Bad.build("Bad")

    @fr.system
    def Good():
        g = Gain("g")
        fr.export(y=g.y)

    sys = Good.build("good")
    d = sys._artifact_schema()
    assert d["blocks"]["Root.g"]["outputs"]["y"]["path"] == "Root.g::y"


def test_system_ir_can_compile_through_rust_owned_object_entry() -> None:
    @fr.block
    def Gain():
        u = fr.input("u", (1,))
        fr.output("y", u + 1.0)

    @fr.system
    def Sys():
        u = fr.input("u", (1,))
        g = Gain("g")
        fr.connect(u, g.u)
        fr.export(y=g.y)

    sys = Sys.build("rust_ir_entry")
    builder = sys  # Now returns PyIrBuilder
    plan = PyCompiler.compile_from_builder(builder)

    assert builder.name == "rust_ir_entry"
    assert builder.block_count == 1
    assert plan.block_programs
    program = next(iter(plan.block_programs.values()))
    assert program.path == "Root.g"
    assert "y" in program.input_outputs
    assert program.input_outputs["y"].kind == "signal"


def test_stateless_system_expression_compiles_and_traces_effect() -> None:
    @fr.block
    def Sum():
        a = fr.input("a", (1,))
        b = fr.input("b", (1,))
        y = a + b
        fr.output("y", y)
        fr.effects(sum_value=y)

    @fr.system
    def Sys():
        a = fr.input("a", (1,))
        b = fr.input("b", (1,))
        s = Sum("sum")
        fr.connect(a, s.a)
        fr.connect(b, s.b)
        fr.export(y=s.y)

    model = _compile(Sys.build("sum"))
    u = model.u.build({"a": np.array([2.0]), "b": np.array([3.0])})
    _, _, y_flat, effects = model.continuous_fn(
        np.array([0.0]), model.x.build(), model.xd.build(), u, model.p.build()
    )

    np.testing.assert_allclose(model.y.read(y_flat)["y"], np.array([5.0]))
    assert any(path.endswith("sum::sum_value") for path in model.effects.keys)
    effect_key = next(
        path for path in model.effects.keys if path.endswith("sum::sum_value")
    )
    np.testing.assert_allclose(
        model.effects.read(effects, by="path")[effect_key], [5.0]
    )


def test_continuous_dynamics_and_param_defaults_compile() -> None:
    @fr.block
    def GainIntegrator():
        x = fr.state("x", (1,))
        u = fr.input("u", (1,))
        gain = fr.param("gain", default=[2.0])
        fr.output("y", x)
        fr.dynamics({x: gain * u})

    @fr.system
    def Sys():
        u = fr.input("u", (1,))
        block = GainIntegrator("plant")
        fr.connect(u, block.u)
        fr.export(y=block.y)

    model = _compile(Sys.build("plant"))
    u = model.u.build({"u": np.array([4.0])})
    xdot, _, y_flat, _ = model.continuous_fn(
        np.array([0.0]),
        model.x.build({"x": np.array([7.0])}),
        model.xd.build(),
        u,
        model.p.build(),
    )

    np.testing.assert_allclose(model.xdot.read(xdot)["x"], np.array([8.0]))
    np.testing.assert_allclose(model.y.read(y_flat)["y"], np.array([7.0]))
