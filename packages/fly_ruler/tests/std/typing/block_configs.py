"""Static IDE contracts for standard configuration constructors and declarations."""

from typing import assert_type

import numpy as np
from fly_ruler_core.api.types import BlockHandle, ModelDeclaration, SubsystemHandle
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


def check_standard_config_types() -> None:
    assert_type(BoundedIntegrator.Config, type[BoundedIntegratorConfig])
    assert_type(BoundedIntegrator.description, str)
    assert_type(BoundedIntegrator.type_id, str)
    assert_type(Derivative.Config, type[DerivativeConfig])
    assert_type(Derivative.description, str)
    assert_type(Derivative.type_id, str)
    assert_type(discrete_blocks.StateSpace.Config, type[StateSpaceConfig])
    assert_type(discrete_blocks.LPVStateSpace.Config, type[LPVStateSpaceConfig])
    assert_type(LPVStateSpace.Config, type[LPVStateSpaceConfig])
    assert_type(StateSpace.Config, type[StateSpaceConfig])
    assert_type(StateSpace.description, str)
    assert_type(StateSpace.type_id, str)
    assert_type(TransferFunction.Config, type[TransferFunctionConfig])
    assert_type(TransferFunction.description, str)
    assert_type(TransferFunction.type_id, str)
    assert_type(ZeroPole.Config, type[ZeroPoleConfig])
    assert_type(ZeroPole.description, str)
    assert_type(ZeroPole.type_id, str)
    assert_type(Delay.Config, type[DelayConfig])
    assert_type(Delay.description, str)
    assert_type(Delay.type_id, str)
    assert_type(Memory.Config, type[MemoryConfig])
    assert_type(Memory.description, str)
    assert_type(Memory.type_id, str)
    assert_type(SimpleActuator.Config, type[SimpleActuatorConfig])
    assert_type(SimpleActuator.description, str)
    assert_type(SimpleActuator.type_id, str)
    assert_type(ConstantGravity.Config, type[ConstantGravityConfig])
    assert_type(ConstantGravity.description, str)
    assert_type(ConstantGravity.type_id, str)
    assert_type(WGS84Gravity.Config, type[WGS84GravityConfig])
    assert_type(WGS84Gravity.description, str)
    assert_type(WGS84Gravity.type_id, str)
    assert_type(RigidBody6DOFQuaternion.Config, type[RigidBody6DOFConfig])
    assert_type(RigidBody6DOFQuaternion.description, str)
    assert_type(RigidBody6DOFQuaternion.type_id, str)
    assert_type(RigidBody6DOFMatrix.Config, type[RigidBody6DOFConfig])
    assert_type(RigidBody6DOFMatrix.description, str)
    assert_type(RigidBody6DOFMatrix.type_id, str)
    assert_type(GroundContactPoint.Config, type[GroundContactPointConfig])
    assert_type(GroundContactPoint.description, str)
    assert_type(GroundContactPoint.type_id, str)
    assert_type(GroundContact.Config, type[GroundContactConfig])
    assert_type(GroundContact.description, str)
    assert_type(DrydenTurbulence.Config, type[DrydenConfig])
    assert_type(DrydenTurbulence.description, str)
    assert_type(DrydenTurbulence.type_id, str)
    assert_type(WindShear.Config, type[WindShearConfig])
    assert_type(WindShear.description, str)
    assert_type(WindShear.type_id, str)
    assert_type(SteadyWind.Config, type[SteadyWindConfig])
    assert_type(SteadyWind.description, str)
    assert_type(SteadyWind.type_id, str)

    # Omitted Pydantic defaults must also remain optional in Pyright/Pylance.
    StateSpace.Config(xdim=2)
    BoundedIntegrator.Config()
    Derivative.Config()
    ZeroPole.Config()
    Delay.Config(steps=2)
    Memory.Config()
    SimpleActuator.Config(adim=2)
    ConstantGravity.Config()
    WGS84Gravity.Config()
    RigidBody6DOFQuaternion.Config()
    RigidBody6DOFMatrix.Config()
    DrydenTurbulence.Config()
    WindShear.Config()
    SteadyWind.Config()
    TransferFunction.Config(num=[1.0], den=[1.0, 1.0])

    point = GroundContactPoint.Config(
        name="nose",
        point_body=[1.0, 0.0, 0.5],
        normal_stiffness=1000.0,
        normal_damping=100.0,
        max_normal_force=10000.0,
    )
    ground = GroundContact.Config(contacts=[point])
    assert_type(StateSpace("plant"), BlockHandle)
    assert_type(StateSpace("plant", cfg=StateSpace.Config(xdim=2)), BlockHandle)
    assert_type(GroundContactPoint("nose", point, 0.1, enabled=True), BlockHandle)
    assert_type(GroundContact("ground", ground), SubsystemHandle)
    assert_type(GroundContact.build("Root", cfg=ground), ModelDeclaration)
    assert_type(
        LPVStateSpace(
            "lpv",
            LPVStateSpace.Config(
                grids=(np.array([0.0, 1.0]),),
                A=np.array([[[0.0]], [[1.0]]]),
                B=np.array([[[1.0]], [[1.0]]]),
                C=np.array([[[1.0]], [[1.0]]]),
                D=np.array([[[0.0]], [[0.0]]]),
                sparse=True,
            ),
        ),
        BlockHandle,
    )
    StateSpace.Config(A=[[0.0]], B=[[1.0]], C=[[1.0]], D=[[0.0]], sparse=True)
    assert_type(discrete_blocks.StateSpace("sampled", StateSpace.Config()), BlockHandle)
    StateSpace.fn(cfg=StateSpace.Config())
    GroundContact.fn(cfg=ground)
