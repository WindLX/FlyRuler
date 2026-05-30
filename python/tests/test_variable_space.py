from __future__ import annotations

from typing import Any

import numpy as np
from fly_ruler_core.compiler import Compiler, CompilerSpec
from fly_ruler_core.core.backend import MathBackend
from fly_ruler_core.core.block import ConfiglessBlock
from fly_ruler_core.core.interface import BlockConfig, BlockDefinition
from fly_ruler_core.core.system import System
from fly_ruler_core.core.types import SymbolGroup
from fly_ruler_core.integrator import ContinuousODE, Integrator


class _NumpyMiniBackend(MathBackend[Any]):
    @staticmethod
    def vector(data: Any) -> np.ndarray:
        return np.asarray(data).flatten()

    @staticmethod
    def matrix(data: Any) -> np.ndarray:
        return np.asarray(data)

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> np.ndarray:
        return np.zeros(shape)

    @staticmethod
    def flatten(x: Any) -> np.ndarray:
        return np.asarray(x).flatten()

    @staticmethod
    def concatenate(arrays: list[np.ndarray], axis: int = 0) -> np.ndarray:
        return np.concatenate(arrays, axis=axis)


_NumpyMiniBackend.__abstractmethods__ = frozenset()


class _PassthroughIntegrator(Integrator[Any]):
    def step(self, t: Any, x: Any, ode_fn: ContinuousODE[Any]) -> Any:
        return x


class _VariableBlock(ConfiglessBlock[Any]):
    @classmethod
    def define(cls, config: BlockConfig) -> BlockDefinition:
        return (
            BlockDefinition()
            .declare_input("u", dim=(1,), unit="N", desc="Input")
            .declare_output("y", dim=(1,), unit="m", desc="Output")
            .declare_state("x", dim=(1,), unit="m", desc="State")
            .declare_discrete_state("mem", dim=(1,), desc="Memory")
            .declare_param("gain", dim=(1,), default=[2.0], desc="Gain")
        )

    def compute_input_dep_outputs(
        self,
        t: Any,
        x: SymbolGroup[Any],
        xd: SymbolGroup[Any],
        u: SymbolGroup[Any],
        p: SymbolGroup[Any],
    ) -> SymbolGroup[Any]:
        return SymbolGroup(y=u.u)

    def compute_derivatives(
        self,
        t: Any,
        x: SymbolGroup[Any],
        xd: SymbolGroup[Any],
        u: SymbolGroup[Any],
        p: SymbolGroup[Any],
    ) -> SymbolGroup[Any]:
        return SymbolGroup(x=u.u)

    def compute_next_step(
        self,
        t: Any,
        x: SymbolGroup[Any],
        xd: SymbolGroup[Any],
        u: SymbolGroup[Any],
        p: SymbolGroup[Any],
    ) -> SymbolGroup[Any]:
        return SymbolGroup(mem=xd.mem)


class _SO3Block(ConfiglessBlock[Any]):
    @classmethod
    def define(cls, config: BlockConfig) -> BlockDefinition:
        return BlockDefinition().declare_state(
            "quat", dim=(4,), manifold="SO3", desc="SO3 attitude"
        )

    def compute_derivatives(
        self,
        t: Any,
        x: SymbolGroup[Any],
        xd: SymbolGroup[Any],
        u: SymbolGroup[Any],
        p: SymbolGroup[Any],
    ) -> SymbolGroup[Any]:
        return SymbolGroup(quat=np.array([0.0, 0.0, 1.0]))


def _compile(system: System[Any]) -> Any:
    compiler = Compiler(CompilerSpec(integrator_cls=_PassthroughIntegrator, dt=0.01))
    return compiler.compile(system)


def test_variable_spaces_collect_top_level_names_and_metadata() -> None:
    system = System(_NumpyMiniBackend, name="vars")  # type: ignore[type-abstract]
    block = system.add_block(_VariableBlock, "block")
    system.expose_input("command", block.inputs["u"])
    system.expose_output("position", block.outputs["y"])

    model = _compile(system)

    assert model.u.names() == ["command"]
    assert model.y.names() == ["position"]
    assert model.x.names() == ["x"]
    assert model.xd.names() == ["mem"]
    assert model.p.names() == ["gain"]
    assert model.p["gain"].path == block.params["gain"].path
    assert model.y["position"].unit == "m"


def test_so3_state_has_tangent_variable_space() -> None:
    system = System(_NumpyMiniBackend, name="so3")  # type: ignore[type-abstract]
    block = system.add_block(_SO3Block, "rb")

    model = _compile(system)

    assert model.x["quat"].dim == (4,)
    assert model.xdot["quat"].dim == (3,)
    xdot, _xd, _y, _mon = model.continuous_fn(
        np.array([0.0]),
        model.x.build({"quat": np.array([1.0, 0.0, 0.0, 0.0])}),
        model.xd.build({}),
        model.u.build({}),
        model.p.build({}),
    )
    np.testing.assert_allclose(xdot, np.array([0.0, 0.0, 1.0]))
    assert model.xdot["quat"].path == block.states["quat"].path


def test_variable_space_build_and_read_match_legacy_methods() -> None:
    system = System(_NumpyMiniBackend, name="vars")  # type: ignore[type-abstract]
    block = system.add_block(_VariableBlock, "block")
    system.expose_input("command", block.inputs["u"])
    system.expose_output("position", block.outputs["y"])

    model = _compile(system)

    np.testing.assert_allclose(
        model.u.build({"command": np.array([3.0])}),
        model.build_u({system.exposed_input_ports["command"].path: np.array([3.0])}),
    )
    np.testing.assert_allclose(
        model.x.build({"x": np.array([4.0])}),
        model.build_x({block.states["x"].path: np.array([4.0])}),
    )
    np.testing.assert_allclose(
        model.xd.build({"mem": np.array([5.0])}),
        model.build_xd({block.discrete_states["mem"].path: np.array([5.0])}),
    )
    np.testing.assert_allclose(
        model.p.build({"gain": np.array([6.0])}),
        model.build_p({block.params["gain"].path: np.array([6.0])}),
    )

    np.testing.assert_allclose(
        model.x.read(model.x.build({"x": np.array([4.0])}))["x"],
        np.array([4.0]),
    )


def test_variable_space_qualifies_conflicting_auto_names() -> None:
    system = System(_NumpyMiniBackend, name="vars")  # type: ignore[type-abstract]
    a = system.add_block(_VariableBlock, "a")
    b = system.add_block(_VariableBlock, "b")
    system.expose_input("a_command", a.inputs["u"])
    system.expose_input("b_command", b.inputs["u"])

    model = _compile(system)

    assert model.x.names() == ["a.x", "b.x"]
    assert model.p.names() == ["a.gain", "b.gain"]
    np.testing.assert_allclose(
        model.p.build({"a.gain": [1.0], "b.gain": [3.0]}),
        model.build_p({a.params["gain"].path: [1.0], b.params["gain"].path: [3.0]}),
    )


def test_interface_alias_overrides_auto_name() -> None:
    system = System(_NumpyMiniBackend, name="vars")  # type: ignore[type-abstract]
    block = system.add_block(_VariableBlock, "block")
    system.expose_input("command", block.inputs["u"])
    system.interface.alias("position_state", block.states["x"])

    model = _compile(system)

    assert model.x.names() == ["position_state"]
    np.testing.assert_allclose(
        model.x.build({"position_state": [7.0]}),
        model.build_x({block.states["x"].path: [7.0]}),
    )


def test_interface_alias_can_group_multiple_variables_for_building() -> None:
    system = System(_NumpyMiniBackend, name="vars")  # type: ignore[type-abstract]
    a = system.add_block(_VariableBlock, "a")
    b = system.add_block(_VariableBlock, "b")
    system.expose_input("a_command", a.inputs["u"])
    system.expose_input("b_command", b.inputs["u"])
    system.interface.alias("shared_gain", a.params["gain"], b.params["gain"])

    model = _compile(system)

    assert model.p.names() == ["shared_gain"]
    np.testing.assert_allclose(
        model.p.build({"shared_gain": [9.0]}),
        model.build_p({a.params["gain"].path: [9.0], b.params["gain"].path: [9.0]}),
    )
