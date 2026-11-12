"""状态初值的声明、IR 元数据与编译计划契约。"""

from __future__ import annotations

from collections.abc import Mapping

import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets
from fly_ruler_core.model.assets import _PAYLOADS


def _mapping(value: object) -> Mapping[str, object]:
    assert isinstance(value, Mapping)
    return {key: item for key, item in value.items() if isinstance(key, str)}


@fr.block
def StateDefaults() -> None:
    position = fr.state("position", (2,), default=[1.5, -2.0], unit="m")
    altitude = fr.state("altitude", (1,), default=0.0, unit="m")
    counter = fr.dstate("counter", (2,), default=np.array([3.0, 4.0]))
    no_position_default = fr.state("no_position_default", (1,))
    no_counter_default = fr.dstate("no_counter_default", (1,))
    fr.param("gain", (1,), default=[2.0])
    fr.dynamics(
        {
            position: position * 0.0,
            altitude: altitude * 0.0,
            no_position_default: no_position_default * 0.0,
        }
    )
    fr.next_step(
        {
            counter: counter,
            no_counter_default: no_counter_default,
        }
    )


@fr.system
def StateDefaultsSystem() -> None:
    StateDefaults("plant")
    fr.export()


def test_state_defaults_are_separate_path_maps_and_port_metadata() -> None:
    builder = StateDefaultsSystem.build("Root")
    schema = _mapping(_PAYLOADS.for_json(builder.ir._artifact_schema(), mode="inline"))
    blocks = _mapping(schema["blocks"])
    block = _mapping(blocks["Root.plant"])
    states = _mapping(block["states"])
    discrete_states = _mapping(block["discrete_states"])
    params = _mapping(block["params"])
    assert _mapping(states["position"])["default_value"] == [1.5, -2.0]
    assert _mapping(states["altitude"])["default_value"] == 0.0
    assert "default_value" not in _mapping(states["no_position_default"])
    assert _mapping(discrete_states["counter"])["default_value"] == [3.0, 4.0]
    assert "default_value" not in _mapping(discrete_states["no_counter_default"])
    assert _mapping(params["gain"])["default_value"] == [2.0]

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(builder),
            target=targets.numpy,
        )
    )
    plan = model.program.plan
    assert _PAYLOADS.for_json(plan.state_defaults, mode="inline") == {
        "Root.plant::position": [1.5, -2.0],
        "Root.plant::altitude": 0.0,
    }
    assert _PAYLOADS.for_json(plan.discrete_state_defaults, mode="inline") == {
        "Root.plant::counter": [3.0, 4.0]
    }
    assert _PAYLOADS.for_json(plan.param_defaults, mode="inline") == {
        "Root.plant::gain": [2.0]
    }

    position_metadata = plan.port_metadata("Root.plant::position")
    counter_metadata = plan.port_metadata("Root.plant::counter")
    no_default_metadata = plan.port_metadata("Root.plant::no_position_default")
    altitude_metadata = plan.port_metadata("Root.plant::altitude")
    assert position_metadata is not None
    assert altitude_metadata is not None
    assert counter_metadata is not None
    assert no_default_metadata is not None
    assert _PAYLOADS.for_json(position_metadata.default_value, mode="inline") == [
        1.5,
        -2.0,
    ]
    assert altitude_metadata.default_value == 0.0
    assert _PAYLOADS.for_json(counter_metadata.default_value, mode="inline") == [
        3.0,
        4.0,
    ]
    assert no_default_metadata.default_value is None
    assert model.x.info("Root.plant::position").has_default
    assert model.xd.info("Root.plant::counter").has_default
    assert not model.x.info("Root.plant::no_position_default").has_default
    assert not model.xd.info("Root.plant::no_counter_default").has_default
    assert model.param_defaults == {"Root.plant::gain": [2.0]}


@pytest.mark.parametrize(
    ("dim", "default", "expected"),
    [
        ((2, 1), [[1.0], [2.0]], [1.0, 2.0]),
        ((1, 2), ((3.0, 4.0),), [3.0, 4.0]),
        ((1, 1), [[5.0]], [5.0]),
    ],
)
def test_state_defaults_preserve_singleton_matrix_axes(
    dim: tuple[int, ...], default: object, expected: list[float]
) -> None:
    @fr.block
    def MatrixStateDefault() -> None:
        state = fr.state("matrix", dim, default=default)
        fr.dynamics({state: state * 0.0})

    @fr.system
    def MatrixStateSystem() -> None:
        MatrixStateDefault("plant")
        fr.export()

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(MatrixStateSystem.build("Root")),
            target=targets.numpy,
        )
    )
    np.testing.assert_array_equal(model.x.build(), expected)


def test_state_defaults_share_large_payload_externalization() -> None:
    large_initial = np.arange(2_000.0)

    @fr.block
    def LargeStateDefault() -> None:
        state = fr.state("history", (2_000,), default=large_initial)
        fr.dynamics({state: state * 0.0})

    @fr.system
    def LargeStateSystem() -> None:
        LargeStateDefault("plant")
        fr.export()

    builder = LargeStateSystem.build("Root")
    schema = _mapping(_PAYLOADS.for_json(builder.ir._artifact_schema()))
    blocks = _mapping(schema["blocks"])
    block = _mapping(blocks["Root.plant"])
    states = _mapping(block["states"])
    reference = _mapping(_mapping(states["history"])["default_value"])
    assert reference["__flyruler_payload__"] == "external_array"
    assert reference["size"] == 2_000

    plan = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(builder),
            target=targets.numpy,
        )
    ).program.plan
    plan_reference = plan.state_defaults["Root.plant::history"]
    assert isinstance(plan_reference, dict)
    plan_reference_without_summary = {
        key: value for key, value in plan_reference.items() if key != "summary"
    }
    schema_reference_without_summary = {
        key: value for key, value in reference.items() if key != "summary"
    }
    assert plan_reference_without_summary == schema_reference_without_summary
    payloads = _PAYLOADS.collect(plan.state_defaults, assets=builder.assets)
    asset_key = reference["asset_key"]
    assert isinstance(asset_key, str)
    np.testing.assert_array_equal(payloads[asset_key], large_initial)


def test_state_default_rejects_signal_expressions() -> None:
    @fr.block
    def InvalidSignalDefault() -> None:
        expression = fr.input("expression", (1,))
        fr.state("position", (1,), default=expression)

    @fr.system
    def InvalidSignalSystem() -> None:
        InvalidSignalDefault("plant")
        fr.export()

    with pytest.raises(TypeError, match="numeric constant, not a Signal"):
        InvalidSignalSystem.build("Root")


@pytest.mark.parametrize(
    ("value", "dim", "error", "message"),
    [
        ([1.0], (2,), ValueError, r"shape \(1,\), expected \(2,\)"),
        ([[1.0], [2.0, 3.0]], (2, 2), TypeError, "ragged"),
        (np.ones((1, 2, 3)), (1, 2), TypeError, "only scalar/vector/matrix"),
        (np.array([1.0 + 2.0j]), (1,), TypeError, "numeric values"),
        ("not-numeric", (1,), TypeError, "numeric values"),
    ],
)
def test_state_defaults_reject_invalid_values_and_shapes(
    value: object,
    dim: tuple[int, ...],
    error: type[Exception],
    message: str,
) -> None:
    @fr.block
    def InvalidDefault() -> None:
        fr.state("position", dim, default=value)

    @fr.system
    def InvalidStateSystem() -> None:
        InvalidDefault("plant")
        fr.export()

    with pytest.raises(error, match=message):
        InvalidStateSystem.build("Root")


def test_discrete_state_default_rejects_mismatched_shape() -> None:
    @fr.block
    def InvalidDiscreteDefault() -> None:
        fr.dstate("history", (3,), default=[1.0, 2.0])

    @fr.system
    def InvalidDiscreteSystem() -> None:
        InvalidDiscreteDefault("plant")
        fr.export()

    with pytest.raises(ValueError, match=r"shape \(2,\), expected \(3,\)"):
        InvalidDiscreteSystem.build("Root")
