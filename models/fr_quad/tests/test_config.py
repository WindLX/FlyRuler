"""配置加载测试。"""

from __future__ import annotations

import re
from collections.abc import Callable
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
    """从 TOML 加载配置。"""

    def test_loads_without_error(self, config_path: Path) -> None:
        rotor_cfg = load_config(config_path)
        assert isinstance(rotor_cfg, QuadRotorConfig)

    def test_rotor_config_fields(self, config_path: Path) -> None:
        rotor_cfg = load_config(config_path)
        assert rotor_cfg.motor_time_constant > 0
        assert len(rotor_cfg.pwm_to_rpm_breakpoints) == len(rotor_cfg.pwm_to_rpm_table)
        assert len(rotor_cfg.rpm_to_thrust_breakpoints) == len(
            rotor_cfg.rpm_to_thrust_table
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

    def test_loader_preserves_drag_speed_epsilon(
        self, config_path: Path, tmp_path: Path
    ) -> None:
        source = config_path.read_text(encoding="utf-8")
        modified = source.replace(
            "drag_coefficient = 0.073\n",
            "drag_coefficient = 0.073\ndrag_speed_epsilon = 0.25\n",
        )
        path = tmp_path / "quad.toml"
        path.write_text(modified, encoding="utf-8")

        config = load_config(path)

        assert config.drag_speed_epsilon == pytest.approx(0.25)

    @pytest.mark.parametrize(
        "inertia_values",
        [
            [-1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0],
            [1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0],
        ],
        ids=["non-positive-definite", "singular"],
    )
    def test_loader_rejects_invalid_inertia_with_value_error(
        self, config_path: Path, tmp_path: Path, inertia_values: list[float]
    ) -> None:
        source = config_path.read_text(encoding="utf-8")
        inertia_text = "inertia = [" + ", ".join(map(str, inertia_values)) + "]"
        modified, replacements = re.subn(
            r"(?ms)^inertia = \[.*?^\]",
            inertia_text,
            source,
            count=1,
        )
        assert replacements == 1
        path = tmp_path / "invalid-inertia.toml"
        path.write_text(modified, encoding="utf-8")

        with pytest.raises(ValueError, match="inertia"):
            load_config(path)

    @pytest.mark.parametrize(
        ("field", "make_config"),
        [
            (
                "pwm_to_rpm_breakpoints",
                lambda: QuadRotorConfig(pwm_to_rpm_breakpoints=[1000.0, 1100.0]),
            ),
            ("pwm_to_rpm_table", lambda: QuadRotorConfig(pwm_to_rpm_table=[1000.0])),
            (
                "rpm_to_thrust_breakpoints",
                lambda: QuadRotorConfig(
                    rpm_to_thrust_breakpoints=[1000.0, float("nan")]
                ),
            ),
            (
                "rpm_to_thrust_table",
                lambda: QuadRotorConfig(rpm_to_thrust_table=[1.0, float("inf")]),
            ),
            ("motor_time_constant", lambda: QuadRotorConfig(motor_time_constant=0.0)),
            ("initial_rpm", lambda: QuadRotorConfig(initial_rpm=-1.0)),
            ("cmd_max", lambda: QuadRotorConfig(cmd_max=-1.0)),
            ("pwm_max", lambda: QuadRotorConfig(pwm_max=1000.0)),
            ("pwm_saturation_max", lambda: QuadRotorConfig(pwm_saturation_max=0.0)),
            ("mass", lambda: QuadRotorConfig(mass=0.0)),
            ("arm_length", lambda: QuadRotorConfig(arm_length=0.0)),
        ],
    )
    def test_constructor_rejects_invalid_model_invariants(
        self, field: str, make_config: Callable[[], QuadRotorConfig]
    ) -> None:
        with pytest.raises(ValueError):
            make_config()

    def test_constructor_rejects_nonincreasing_calibration_axis(self) -> None:
        with pytest.raises(ValueError, match="strictly increasing"):
            QuadRotorConfig(pwm_to_rpm_breakpoints=[1000.0] * 10)

    def test_constructor_rejects_inconsistent_explicit_inverse(self) -> None:
        with pytest.raises(ValueError, match="inertia_inv"):
            QuadRotorConfig(inertia_inv=np.eye(3).tolist())

    def test_constructor_accepts_any_four_rotor_sign_assignment(self) -> None:
        config = QuadRotorConfig(motor_directions=[1.0, 1.0, 1.0, -1.0])

        assert config.motor_directions == [1.0, 1.0, 1.0, -1.0]
