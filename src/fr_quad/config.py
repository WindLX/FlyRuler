"""Quadrotor configuration loader.

Translates the source ``quad`` project's TOML layout into
:class:`QuadRotorConfig` and :class:`RigidBody6DOF` parameter dicts.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import rtoml

from fr_quad.blocks import QuadRotorConfig


def load_config(path: str | Path) -> tuple[QuadRotorConfig, dict[str, np.ndarray]]:
    """Load a ``config.toml`` and return (rotor_config, rigid_body_params).

    Args:
        path: Path to the TOML configuration file.

    Returns:
        ``(rotor_config, rigid_body_params)`` where *rigid_body_params*
        is a ``dict`` suitable for :meth:`CompiledModel.build_p`.
    """
    with open(path, "r", encoding="utf-8") as fh:
        raw = rtoml.load(fh.read())

    uav = raw["uav_model"]
    fm = raw["fm_model"]

    # inertia matrix in row-major [Ixx, -Ixy, -Ixz, -Ixy, Iyy, -Iyz, -Ixz, -Iyz, Izz]
    inertia = np.array(uav["inertia"], dtype=np.float64).reshape(3, 3)
    inertia_inv = np.linalg.inv(inertia)

    rotor_cfg = QuadRotorConfig(
        pwm_to_rpm_breakpoints=fm["pwm_to_rpm_breakpoints"],
        pwm_to_rpm_values=fm["pwm_to_rpm_table"],
        rpm_to_thrust_breakpoints=fm["rpm_to_thrust_breakpoints"],
        rpm_to_thrust_values=fm["rpm_to_thrust_table"],
        motor_time_constant=fm["motor_time_constant"],
        initial_rpm=fm["initial_rpm"],
        cmd_min=fm["cmd_min"],
        cmd_max=fm["cmd_max"],
        pwm_min=fm["pwm_min"],
        pwm_max=fm["pwm_max"],
        pwm_saturation_min=fm["pwm_saturation_min"],
        pwm_saturation_max=fm["pwm_saturation_max"],
        thrust_saturation_max=fm["thrust_saturation_max"],
        arm_length=fm["arm_length"],
        rpm_to_rads_gain=fm["rpm_to_rads_gain"],
        z_torque_coefficient=fm["z_torque_coefficient"],
        motor_directions=fm["motor_directions"],
        drag_coefficient=fm["drag_coefficient"],
    )

    rigid_body_params = {
        "mass": np.array([uav["mass"]]),
        "inertia": inertia,
        "inertia_inv": inertia_inv,
        "ref_lla": np.array([0.0, 0.0, 0.0]),
        "init_pos_ned": np.array([0.0, 0.0, 0.0]),
        "init_vel_body": np.array([0.0, 0.0, 0.0]),
        "init_euler_angles": np.array([0.0, 0.0, 0.0]),
        "init_omega_body": np.array([0.0, 0.0, 0.0]),
    }

    return rotor_cfg, rigid_body_params
