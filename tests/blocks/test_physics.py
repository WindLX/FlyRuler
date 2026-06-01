"""Tests for physics blocks: ConstantGravity, WGS84Gravity, RigidBody6DOF."""

import numpy as np
import pytest

from fly_ruler_std.backends import NumpyBackend

from .conftest import (
    _add_block,
    _add_configless_block,
    _empty,
    _sg,
)  # noqa: F401

# ============================================================================
# ConstantGravity — definition + compute
# ============================================================================


class TestConstantGravityDefinition:
    def test_definition(self):
        from fly_ruler_std.blocks.physics.gravity import ConstantGravity

        definition = ConstantGravity.define(ConstantGravity.Config())
        assert "g_ned" in definition.outputs
        assert "g0" in definition.params
        assert definition.outputs["g_ned"].dim == (3,)


class TestConstantGravityCompute:
    def test_default_gravity(self, system):
        from fly_ruler_std.blocks.physics.gravity import ConstantGravity

        grav = _add_block(
            system, ConstantGravity, "grav", config=ConstantGravity.Config()
        )
        out = grav.compute_state_dep_outputs(np.array(0.0), _empty, _empty, _empty)
        g_vec = NumpyBackend.asarray(out.g_ned)
        np.testing.assert_array_equal(g_vec, np.array([0.0, 0.0, 9.80665]))

    def test_custom_gravity(self, system):
        from fly_ruler_std.blocks.physics.gravity import ConstantGravity

        grav = _add_block(
            system, ConstantGravity, "grav", config=ConstantGravity.Config()
        )
        p = _sg(g0=np.array([9.81]))
        out = grav.compute_state_dep_outputs(np.array(0.0), _empty, _empty, p)
        g_vec = NumpyBackend.asarray(out.g_ned)
        np.testing.assert_array_equal(g_vec, np.array([0.0, 0.0, 9.81]))


# ============================================================================
# WGS84Gravity — definition + compute
# ============================================================================


class TestWGS84GravityDefinition:
    def test_definition(self):
        from fly_ruler_std.blocks.physics.gravity import WGS84Gravity

        definition = WGS84Gravity.define(WGS84Gravity.Config())
        assert "lla" in definition.inputs
        assert "g_ned" in definition.outputs
        assert definition.inputs["lla"].dim == (3,)
        assert definition.outputs["g_ned"].dim == (3,)


class TestWGS84GravityCompute:
    def test_sea_level_equator(self, system):
        from fly_ruler_std.blocks.physics.gravity import WGS84Gravity

        grav = _add_configless_block(system, WGS84Gravity, "grav")
        u = _sg(lla=np.array([0.0, 0.0, 0.0]))
        out = grav.compute_input_dep_outputs(np.array(0.0), _empty, _empty, u, _empty)
        g_vec = NumpyBackend.asarray(out.g_ned)
        assert g_vec[0] == 0.0 and g_vec[1] == 0.0
        assert g_vec[2] == pytest.approx(9.78033, rel=1e-4)

    def test_sea_level_pole(self, system):
        from fly_ruler_std.blocks.physics.gravity import WGS84Gravity

        grav = _add_configless_block(system, WGS84Gravity, "grav")
        u = _sg(lla=np.array([90.0, 0.0, 0.0]))
        out = grav.compute_input_dep_outputs(np.array(0.0), _empty, _empty, u, _empty)
        g_vec = NumpyBackend.asarray(out.g_ned)
        assert g_vec[2] == pytest.approx(9.832, rel=1e-3)

    def test_altitude_attenuation(self, system):
        from fly_ruler_std.blocks.physics.gravity import WGS84Gravity

        grav = _add_configless_block(system, WGS84Gravity, "grav")
        u_surface = _sg(lla=np.array([0.0, 0.0, 0.0]))
        u_high = _sg(lla=np.array([0.0, 0.0, 10000.0]))
        out_surface = grav.compute_input_dep_outputs(
            np.array(0.0), _empty, _empty, u_surface, _empty
        )
        out_high = grav.compute_input_dep_outputs(
            np.array(0.0), _empty, _empty, u_high, _empty
        )
        g_surface = NumpyBackend.asarray(out_surface.g_ned)[2]
        g_high = NumpyBackend.asarray(out_high.g_ned)[2]
        assert g_high < g_surface


# ============================================================================
# RigidBody6DOF — definition edge cases
# ============================================================================


class TestRigidBody6DOFDefinition:
    def test_output_count(self):
        from fly_ruler_std.blocks.physics.rigid_body_6dof import (
            RigidBody6DOF,
            _RigidBody6DOFConfig,
        )

        config = _RigidBody6DOFConfig(enable_external_mass=False)
        definition = RigidBody6DOF.define(config)
        assert len(definition.outputs) == 12
        assert "pos_lla" in definition.outputs
        assert "euler_angles" in definition.outputs
        assert "DCM" in definition.outputs
        assert "gamma" in definition.outputs
        assert "chi" in definition.outputs

    def test_output_names(self):
        from fly_ruler_std.blocks.physics.rigid_body_6dof import (
            RigidBody6DOF,
            _RigidBody6DOFConfig,
        )

        config = _RigidBody6DOFConfig(enable_external_mass=False)
        definition = RigidBody6DOF.define(config)
        assert "pos_ned_out" in definition.outputs
        assert "vel_body_out" in definition.outputs
        assert "quat_out" in definition.outputs
        assert "omega_body_out" in definition.outputs

    def test_state_names(self):
        from fly_ruler_std.blocks.physics.rigid_body_6dof import (
            RigidBody6DOF,
            _RigidBody6DOFConfig,
        )

        config = _RigidBody6DOFConfig(enable_external_mass=False)
        definition = RigidBody6DOF.define(config)
        assert "pos_ned" in definition.states
        assert "vel_body" in definition.states
        assert "quat" in definition.states
        assert "omega_body" in definition.states

    def test_with_external_mass_has_inputs(self):
        from fly_ruler_std.blocks.physics.rigid_body_6dof import (
            RigidBody6DOF,
            _RigidBody6DOFConfig,
        )

        config = _RigidBody6DOFConfig(enable_external_mass=True)
        definition = RigidBody6DOF.define(config)
        assert "mass" in definition.inputs
        assert "inertia" in definition.inputs
        assert "inertia_inv" in definition.inputs
