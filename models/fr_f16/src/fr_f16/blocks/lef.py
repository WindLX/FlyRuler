"""以 SI 输入、弧度状态实现的前缘襟翼动力学。"""

from __future__ import annotations

import fly_ruler_core as fr
from fly_ruler_std.libs.units import Angle

from fr_f16.config import F16Config
from fr_f16.model import AtmosResult, atmos76_si, pyf16_atmos_si


def _atmosphere(
    cfg: F16Config, altitude_m: fr.Signal, tas_mps: fr.Signal
) -> AtmosResult:
    """按配置选择 pyf16 或 atmos76 大气模型。

    Args:
        cfg: F-16 配置，``atmosphere`` 决定使用哪套空气数据模型。
        altitude_m: 海拔高度 ``[m]``。
        tas_mps: 真空速 ``[m/s]``。

    Returns:
        含马赫数、动压和静压的 ``AtmosResult``。

    Raises:
        ValueError: 配置了不支持的大气模型名称。
    """
    if cfg.atmosphere == "pyf16":
        return pyf16_atmos_si(altitude_m, tas_mps)
    if cfg.atmosphere == "atmos76":
        return atmos76_si(altitude_m, tas_mps)
    raise ValueError(f"unsupported F-16 atmosphere model: {cfg.atmosphere}")


@fr.block
def LeadingEdgeFlap(cfg: F16Config) -> None:
    """复现 pyf16 的前缘襟翼反馈与作动动力学。

    对外空气数据输入是 SI/弧度，但经验反馈律使用度和原始的动压/静压比值。
    存储的 LEF 状态保持弧度，``feedback_state`` 保持度，以免改变源律的数值
    状态定义。

    Args:
        cfg: F-16 配置，提供大气模型选择。
    """

    altitude = fr.input("altitude", (1,), unit="m")
    velocity = fr.input("velocity", (1,), unit="m/s")
    alpha = fr.input("alpha", (1,), unit="rad")

    lef = fr.state("lef", (1,), unit="rad")
    feedback_state = fr.state("feedback_state", (1,), unit="deg")

    # The reference feedback combines a filtered alpha term with the current
    # alpha before forming the scheduled flap command.
    alpha_deg = alpha[0] * Angle.RAD_TO_DEG
    atmosphere = _atmosphere(cfg, altitude[0], velocity[0])
    feedback = feedback_state[0] + 2.0 * alpha_deg
    feedback_state_dot = (alpha_deg - feedback) * 7.25
    command_deg = 1.45 + 1.38 * feedback - 9.05 * atmosphere.qbar_pa / atmosphere.ps_pa
    command_deg = fr.math.clip(command_deg, 0.0, 25.0)
    command_rad = command_deg * Angle.DEG_TO_RAD
    # First-order 0.136 s actuator with the pyf16 25 deg/s rate limit.
    lef_dot = fr.math.clip(
        (command_rad - lef[0]) / 0.136,
        -25.0 * Angle.DEG_TO_RAD,
        25.0 * Angle.DEG_TO_RAD,
    )

    fr.output("lef_out", lef, dim=(1,), unit="rad")
    fr.output(
        "lef_deg", fr.math.vector([lef[0] * Angle.RAD_TO_DEG]), dim=(1,), unit="deg"
    )
    fr.output("lef_command", fr.math.vector([command_rad]), dim=(1,), unit="rad")
    fr.dynamics(
        {
            lef: fr.math.vector([lef_dot]),
            feedback_state: fr.math.vector([feedback_state_dot]),
        }
    )
