import pytest
from fly_ruler_core.core.ir.metadata import (
    BaseConfig,
    BlockInterface,
    DiscreteStateSpec,
    Field,
    InputSpec,
    OutputSpec,
    ParamSpec,
    PortSpecBase,
    StateSpec,
)


def test_port_specs_are_plain_metadata() -> None:
    inp = InputSpec(name="u", dim=(2,), unit="m/s", description="velocity")
    out = OutputSpec(name="y", dim=(1,), source="state")
    param = ParamSpec(name="gain", dim=(1,), default=[2.0])

    assert isinstance(inp, PortSpecBase)
    assert inp.model_dump()["dim"] == (2,)
    assert out.source == "state"
    assert param.default == [2.0]


def test_state_spec_validates_so3_storage() -> None:
    assert StateSpec(name="q", dim=(4,), manifold="SO3").manifold == "SO3"
    with pytest.raises(ValueError, match="SO3 states must use dim"):
        StateSpec(name="bad", dim=(3,), manifold="SO3")


def test_block_interface_is_pure_data_model() -> None:
    interface = BlockInterface(
        inputs={"u": InputSpec(name="u", dim=(1,))},
        outputs={"y": OutputSpec(name="y", dim=(1,))},
        states={"x": StateSpec(name="x", dim=(1,))},
        discrete_states={"z": DiscreteStateSpec(name="z", dim=(1,))},
        params={"k": ParamSpec(name="k", dim=(1,), default=[1.0])},
    )

    assert interface.inputs["u"].name == "u"
    assert interface.params["k"].default == [1.0]
    assert not hasattr(interface, "declare_input")
    assert "Block Interface:" in interface.doc


def test_block_interface_dict_defaults_are_independent() -> None:
    a = BlockInterface()
    b = BlockInterface()
    a.inputs["u"] = InputSpec(name="u", dim=(1,))
    assert b.inputs == {}


def test_base_config_dump_respects_field_visibility() -> None:
    class Config(BaseConfig):
        visible: float = 1.0
        hidden: float = Field(2.0, dump=False)

    assert Config().model_dump() == {"visible": 1.0}
    assert Config().model_dump(include_non_dump=True) == {
        "visible": 1.0,
        "hidden": 2.0,
    }
