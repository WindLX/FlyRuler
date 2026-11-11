"""Standard declarations expose their exact configuration model and base interface."""

from __future__ import annotations

import inspect

import pytest
from fly_ruler_core import api as fr
from fly_ruler_core.api import ConfiguredBlockDefinition, ConfiguredSystemDefinition
from fly_ruler_std.blocks import discrete as discrete_blocks
from fly_ruler_std.blocks.actuator import SimpleActuator, SimpleActuatorConfig
from fly_ruler_std.blocks.continous import (
    BoundedIntegrator,
    BoundedIntegratorConfig,
    Derivative,
    DerivativeConfig,
    LPVStateSpace,
    LPVStateSpaceConfig,
    StateSpace,
    StateSpaceConfig,
    TransferFunction,
    TransferFunctionConfig,
    ZeroPole,
    ZeroPoleConfig,
)
from fly_ruler_std.blocks.discrete import Delay, DelayConfig, Memory, MemoryConfig
from fly_ruler_std.blocks.physics import (
    ConstantGravity,
    ConstantGravityConfig,
    GroundContact,
    GroundContactConfig,
    GroundContactPoint,
    GroundContactPointConfig,
    RigidBody6DOFConfig,
    RigidBody6DOFMatrix,
    RigidBody6DOFQuaternion,
    WGS84Gravity,
    WGS84GravityConfig,
)
from fly_ruler_std.blocks.wind import (
    DrydenConfig,
    DrydenTurbulence,
    SteadyWind,
    SteadyWindConfig,
    WindShear,
    WindShearConfig,
)
from pydantic import BaseModel


@pytest.mark.parametrize(
    ("definition", "config"),
    [
        (BoundedIntegrator, BoundedIntegratorConfig),
        (Derivative, DerivativeConfig),
        (StateSpace, StateSpaceConfig),
        (LPVStateSpace, LPVStateSpaceConfig),
        (discrete_blocks.StateSpace, StateSpaceConfig),
        (discrete_blocks.LPVStateSpace, LPVStateSpaceConfig),
        (TransferFunction, TransferFunctionConfig),
        (ZeroPole, ZeroPoleConfig),
        (Delay, DelayConfig),
        (Memory, MemoryConfig),
        (SimpleActuator, SimpleActuatorConfig),
        (ConstantGravity, ConstantGravityConfig),
        (WGS84Gravity, WGS84GravityConfig),
        (RigidBody6DOFQuaternion, RigidBody6DOFConfig),
        (RigidBody6DOFMatrix, RigidBody6DOFConfig),
        (GroundContactPoint, GroundContactPointConfig),
        (GroundContact, GroundContactConfig),
        (DrydenTurbulence, DrydenConfig),
        (WindShear, WindShearConfig),
        (SteadyWind, SteadyWindConfig),
    ],
)
def test_standard_declaration_config(
    definition: object, config: type[BaseModel]
) -> None:
    assert isinstance(
        definition, ConfiguredBlockDefinition | ConfiguredSystemDefinition
    )
    assert definition.Config is config
    assert definition.description == inspect.cleandoc(definition.fn.__doc__ or "")
    parameters = list(inspect.signature(definition).parameters.values())
    assert parameters[0].name == "instance_name"
    assert parameters[0].kind is inspect.Parameter.POSITIONAL_ONLY
    assert parameters[1].name == "cfg"
    if isinstance(definition, ConfiguredBlockDefinition):
        assert isinstance(definition, fr.BlockDefinition)
        assert definition.type_id == definition.fn.__name__
    else:
        assert isinstance(definition, fr.SystemDefinition)
        assert callable(definition.build)
