"""Tests for configuration loading."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from fr_quad.blocks import QuadRotorConfig
from fr_quad.config import (
    GroundContactConfig,
    GroundContactPointConfig,
    SensorNoiseConfig,
    UncertaintyConfig,
    load_config,
)


@pytest.fixture
def config_path() -> Path:
    return Path(__file__).parent.parent / "config.toml"


class TestLoadConfig:
    """Configuration loading from TOML."""

    def test_loads_without_error(self, config_path: Path) -> None:
        rotor_cfg = load_config(config_path)
        assert isinstance(rotor_cfg, QuadRotorConfig)

    def test_rotor_config_fields(self, config_path: Path) -> None:
        rotor_cfg = load_config(config_path)
        assert rotor_cfg.motor_time_constant > 0
        assert len(rotor_cfg.pwm_to_rpm_breakpoints) == len(rotor_cfg.pwm_to_rpm_values)
        assert len(rotor_cfg.rpm_to_thrust_breakpoints) == len(
            rotor_cfg.rpm_to_thrust_values
        )
        assert len(rotor_cfg.motor_directions) == 4

    def test_rigid_body_params(self, config_path: Path) -> None:
        rotor_cfg = load_config(config_path)
        assert rotor_cfg.mass > 0
        assert np.asarray(rotor_cfg.inertia).shape == (3, 3)
        assert np.asarray(rotor_cfg.inertia_inv).shape == (3, 3)

    def test_inertia_consistency(self, config_path: Path) -> None:
        rotor_cfg = load_config(config_path)
        inertia = np.asarray(rotor_cfg.inertia)
        inertia_inv = np.asarray(rotor_cfg.inertia_inv)
        np.testing.assert_allclose(np.dot(inertia, inertia_inv), np.eye(3), atol=1e-6)

    def test_extended_config_shapes(self, config_path: Path) -> None:
        config = load_config(config_path)
        contact_points = np.asarray(
            [contact.point_body for contact in config.ground.contacts]
        )
        default_points = np.asarray(
            [contact.point_body for contact in QuadRotorConfig().ground.contacts]
        )
        assert contact_points.shape == (4, 3)
        np.testing.assert_allclose(contact_points, default_points)
        assert config.ground.enabled
        assert config.uncertainty.relative_limit == pytest.approx(0.5)
        assert len(config.sensor_noise.flat_std()) == 19

    def test_extended_config_rejects_invalid_shapes(self) -> None:
        with pytest.raises(ValueError, match="3 finite FRD coordinates"):
            GroundContactConfig(
                contacts=[
                    GroundContactPointConfig(
                        name="invalid",
                        point_body=[0.0, 0.0],
                        normal_stiffness=1.0,
                        normal_damping=0.0,
                        max_normal_force=1.0,
                    )
                ]
            )
        with pytest.raises(ValueError, match="3 nonnegative"):
            SensorNoiseConfig(position_std=[0.1, 0.1])
        with pytest.raises(ValueError, match="4 nonnegative"):
            SensorNoiseConfig(rpm_std=[1.0, 1.0, 1.0])
        with pytest.raises(ValueError):
            UncertaintyConfig(relative_limit=0.51)
