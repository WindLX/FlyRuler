"""fr_evtol 默认配置与惯量一致性的回归测试。"""

import numpy as np
import pytest

from fr_evtol.config import eVTOLConfig, eVTOLPlantConstants


def test_default_config_has_consistent_inertia_and_control_limits() -> None:
    """校验默认配置的惯量互逆、RPMMax 缺省与四通道限幅长度。"""
    config = eVTOLConfig.default()

    assert config.constants.RPMMax is None
    inertia = np.asarray(config.constants.inertia)
    inertia_inv = np.asarray(config.constants.inertia_inv)
    np.testing.assert_allclose(inertia @ inertia_inv, np.eye(3), atol=1.0e-12)
    assert len(config.limits.lower) == 4
    assert len(config.limits.upper) == 4


def test_rpm_max_can_be_set_when_propulsion_data_is_available() -> None:
    """校验推进数据可用时可显式设置最大转速 RPMMax。"""
    constants = eVTOLPlantConstants(RPMMax=2400.0)

    assert constants.RPMMax == 2400.0


def test_default_thrust_limits_are_scaled_to_the_evtol_plant() -> None:
    """校验推力限幅按整机推力标定，而不是沿用 F16 量级。"""
    config = eVTOLConfig.default()
    constants = config.constants

    total_tmax = sum(constants.Tmax)
    total_tmin = sum(constants.Tmin)
    assert config.limits.thrust_cmd_limit_top == pytest.approx(total_tmax)
    assert config.limits.thrust_cmd_limit_bottom == pytest.approx(total_tmin)
    assert config.limits.thrust_rate_limit == pytest.approx(2.0 * total_tmax)
    # 推重比应在 2 左右，既有足够爬升余量又不至于离谱。
    assert 1.5 < total_tmax / (constants.mass * 9.8) < 3.0


def test_default_initial_condition_is_ground_hover() -> None:
    """校验默认初值为地面静止与悬停推力。"""
    config = eVTOLConfig.default()

    assert config.initial.pos_ned == [0.0, 0.0, 0.0]
    assert config.initial.vel_body == [0.0, 0.0, 0.0]
    assert config.initial.control == pytest.approx(
        [config.constants.mass * 9.8, 0.0, 0.0, 0.0]
    )
