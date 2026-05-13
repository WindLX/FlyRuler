"""Tests for configuration loading."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from fr_quad.blocks import QuadRotorConfig
from fr_quad.config import load_config


@pytest.fixture
def config_path() -> Path:
    return Path(__file__).parent.parent / "config.toml"


class TestLoadConfig:
    """Configuration loading from TOML."""

    def test_loads_without_error(self, config_path: Path) -> None:
        rotor_cfg, rb_params = load_config(config_path)
        assert isinstance(rotor_cfg, QuadRotorConfig)
        assert isinstance(rb_params, dict)

    def test_rotor_config_fields(self, config_path: Path) -> None:
        rotor_cfg, _ = load_config(config_path)
        assert rotor_cfg.motor_time_constant > 0
        assert len(rotor_cfg.pwm_to_rpm_breakpoints) == len(rotor_cfg.pwm_to_rpm_values)
        assert len(rotor_cfg.rpm_to_thrust_breakpoints) == len(
            rotor_cfg.rpm_to_thrust_values
        )
        assert len(rotor_cfg.motor_directions) == 4

    def test_rigid_body_params(self, config_path: Path) -> None:
        _, rb_params = load_config(config_path)
        assert "mass" in rb_params
        assert "inertia" in rb_params
        assert "inertia_inv" in rb_params
        assert "ref_lla" in rb_params
        assert rb_params["mass"].shape == (1,)
        assert rb_params["inertia"].shape == (3, 3)
        assert rb_params["inertia_inv"].shape == (3, 3)
        assert rb_params["ref_lla"].shape == (3,)

    def test_inertia_consistency(self, config_path: Path) -> None:
        _, rb_params = load_config(config_path)
        inertia = rb_params["inertia"]
        inertia_inv = rb_params["inertia_inv"]
        np.testing.assert_allclose(np.dot(inertia, inertia_inv), np.eye(3), atol=1e-6)
