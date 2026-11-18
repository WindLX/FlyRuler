"""配置按物理所有者校验，加载后的结构不能破坏既有派生关系。"""

from pathlib import Path

import numpy as np
import pytest
from pydantic import ValidationError

from fr_quad import (
    MassConfig,
    MotorConfig,
    QuadRotorConfig,
    RotorLoadsConfig,
    SensorNoiseConfig,
    load_config,
)


def test_toml_matches_nominal_defaults() -> None:
    cfg = load_config(Path(__file__).parent.parent / "config.toml")
    assert cfg == QuadRotorConfig()
    assert cfg.mass.mass > 0.0
    assert len(cfg.ground.contacts) == 4
    assert len(cfg.sensor_noise.flat_std()) == 19


@pytest.mark.parametrize(
    "values",
    [
        {"pwm_to_rpm_breakpoints": [1000.0, 1100.0]},
        {"pwm_to_rpm_table": [1000.0]},
        {"pwm_to_rpm_table": [float("nan")] * 10},
        {"pwm_to_rpm_breakpoints": [1000.0] * 10},
        {"motor_time_constant": 0.0},
        {"cmd_max": -1.0},
        {"pwm_max": 1000.0},
        {"pwm_saturation_max": 0.0},
        {"pwm_min": float("inf")},
    ],
)
def test_motor_rejects_invalid_configuration(values: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        MotorConfig.model_validate(values)


@pytest.mark.parametrize(
    "values",
    [
        {"rpm_to_thrust_breakpoints": [0.0, float("nan")]},
        {"rpm_to_thrust_table": [1.0, float("inf")]},
        {"rpm_to_thrust_breakpoints": [1000.0] * 10},
        {"arm_length": 0.0},
        {"drag_speed_epsilon": 0.0},
        {"motor_directions": [1.0, 1.0, 1.0]},
        {"z_torque_coefficient": -1.0},
        {"relative_limit": 0.51},
    ],
)
def test_loads_reject_invalid_configuration(values: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        RotorLoadsConfig.model_validate(values)


@pytest.mark.parametrize(
    "inertia",
    [
        [[1.0, 0.0, 0.0], [0.0, -1.0, 0.0], [0.0, 0.0, 1.0]],
        [[1.0, 0.0, 0.0], [0.0, 0.0, 0.0], [0.0, 0.0, 1.0]],
        [[1.0, 0.1, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
        [[float("nan"), 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
    ],
)
def test_mass_rejects_invalid_inertia(inertia: list[list[float]]) -> None:
    with pytest.raises(ValueError):
        MassConfig.model_validate({"inertia": inertia})


def test_inertia_is_the_only_source_of_truth() -> None:
    with pytest.raises(ValueError, match="inertia_inv"):
        MassConfig.model_validate({"inertia_inv": np.eye(3).tolist()})
    cfg = MassConfig()
    with pytest.raises(ValidationError):
        cfg.mass = 2.0
    with pytest.raises(TypeError):
        cfg.inertia[0][0] = 1.0  # type: ignore[index]


def test_sensor_rejects_invalid_scales() -> None:
    for values in (
        {"position_std": [0.0, 0.0]},
        {"rpm_std": [0.0] * 3},
        {"gyro_std": [-1.0] * 3},
    ):
        with pytest.raises(ValueError):
            SensorNoiseConfig.model_validate(values)


def test_local_changes_do_not_mutate_other_components() -> None:
    cfg = QuadRotorConfig()
    changed = QuadRotorConfig(motor=MotorConfig(motor_time_constant=0.04))
    assert changed.aero == cfg.aero
    assert changed.mass == cfg.mass
    assert changed.motor.motor_time_constant == 0.04
    assert isinstance(cfg.motor.pwm_to_rpm_table, tuple)
    assert isinstance(cfg.sensor_noise.rpm_std, tuple)
    assert RotorLoadsConfig(
        motor_directions=(1.0, 1.0, 1.0, -1.0)
    ).motor_directions == (1.0, 1.0, 1.0, -1.0)


def test_loader_reports_unknown_fields_and_uses_local_validation(
    tmp_path: Path,
) -> None:
    path = tmp_path / "quad.toml"
    path.write_text("[aero]\ndrag_speed_epsilon = 0.25\n")
    assert load_config(path).aero.drag_speed_epsilon == 0.25
    path.write_text("[mass]\ninertia = [[1,0,0],[0,-1,0],[0,0,1]]\n")
    with pytest.raises(ValueError, match="inertia"):
        load_config(path)
    path.write_text("[motor]\nmotor_time_constnt = 0.2\n")
    with pytest.raises(ValueError, match="motor_time_constnt"):
        load_config(path)
