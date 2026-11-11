"""X 型四旋翼的电机/螺旋桨动力学与气动载荷。

模型使用与 PX4 兼容的 FRD 机体轴：`+x` 向前、`+y` 向右、`+z` 向下，因此
螺旋桨推力沿机体 `-z` 方向。本模块中所有四元素信号一律使用固定旋翼顺序：
`0` 右前（FR）、`1` 左后（RL）、`2` 左前（FL）、`3` 右后（RR）。该顺序同时
决定滚转/俯仰力臂符号与偏航反扭矩符号，必须与 HITL 执行机构映射保持一致。
"""

import numpy as np
from fly_ruler_core import api as fr

from fr_quad.config import QuadRotorConfig

_DEFAULT_CONFIG = QuadRotorConfig()


@fr.block(config=QuadRotorConfig)
def QuadRotorMotor(cfg: QuadRotorConfig = _DEFAULT_CONFIG) -> None:
    """把归一化指令映射为 RPM 并施加一阶电机动力学。

    Args:
        cfg: 四旋翼配置，提供指令与 PWM 区间、PWM 到 RPM 标定表和电机时间常数。

    Note:
        每个旋翼的指令路径为 `command [-1, 1] -> 名义 PWM -> PWM/RPM 标定表
        -> 目标 RPM`，转速按 `d(rpm)/dt = (target_rpm - rpm) /
        motor_time_constant` 演化。

        FlyRuler 线性插值器会在标定表之外外推，`pwm_saturation_min` 与
        `pwm_saturation_max` 限定该外推区间。向低 PWM 外推可用于到达第一个
        实测运行点以下的电机停车状态，但外推得到的负值会在进入电机动力学前
        截断为零；状态约束在积分后再提供第二重非负保护。

        端口：
        - `motor_cmds`：`(4,)` 归一化指令，固定旋翼顺序，取值 `[-1, 1]`。
        - `motor_rpms`：`(4,)` 非负转速状态，rpm。
        - `motor_rpms_out`：`(4,)` 状态直通，供气动与传感器使用，rpm。
    """
    motor_cmds = fr.input(
        "motor_cmds", (4,), description="Normalized motor commands [-1,1]"
    )
    motor_rpms = fr.state("motor_rpms", (4,), description="Motor RPMs")

    # Affine command conversion.  ``cmd_min`` maps to ``pwm_min`` and
    # ``cmd_max`` maps to ``pwm_max`` before applying the wider safety bounds.
    pwm = (motor_cmds - cfg.cmd_min) * (cfg.pwm_max - cfg.pwm_min) / (
        cfg.cmd_max - cfg.cmd_min
    ) + cfg.pwm_min
    pwm = fr.math.clip(pwm, cfg.pwm_saturation_min, cfg.pwm_saturation_max)

    # One shared static calibration curve is evaluated independently for each
    # rotor.  Motor-to-motor differences are represented downstream with the
    # runtime uncertainty parameters rather than four separate tables.
    pwm_interp = fr.resource.interpolator(
        "pwm_to_rpm",
        grid_points=[np.array(cfg.pwm_to_rpm_breakpoints)],
        values=np.array(cfg.pwm_to_rpm_table),
        method="linear",
    )
    t0 = pwm_interp(pwm[0])
    t1 = pwm_interp(pwm[1])
    t2 = pwm_interp(pwm[2])
    t3 = pwm_interp(pwm[3])
    # The calibration starts at a running motor.  Extrapolating toward the
    # motor-off PWM can produce a negative mathematical value, which is not a
    # signed rotor speed in this model and must not become an actuator target.
    target_rpms = fr.math.max(fr.math.vector([t0, t1, t2, t3]), 0.0)

    # First-order actuator lag.  The time constant is the 63.2% step-response
    # time for this simplified model; acceleration and deceleration are equal.
    drpm = (target_rpms - motor_rpms) / cfg.motor_time_constant

    fr.output(
        "motor_rpms_out",
        motor_rpms,
        dim=(4,),
        description="Motor RPMs (measured)",
    )
    fr.dynamics({motor_rpms: drpm})
    fr.constrain({motor_rpms: fr.math.max(motor_rpms, 0.0)})


@fr.block(config=QuadRotorConfig)
def QuadRotorAerodynamics(cfg: QuadRotorConfig = _DEFAULT_CONFIG) -> None:
    """由旋翼转速与相对气流速度计算 FRD 力与力矩。

    Args:
        cfg: 四旋翼配置，提供 RPM 到推力标定表、力臂、反扭矩系数、旋向与阻力系数。

    Note:
        单旋翼推力来自实测 RPM/推力标定表，并在叠加运行时不确定度之前裁剪到
        `[0, thrust_saturation_max]`；X 型的滚转与俯仰力矩为 `r_i x F_i`。
        螺旋桨反扭矩为 `Q_i = direction_i * k_Q * omega_i**2`，其中
        `direction_i` 是作用在机体上的扭矩符号，而不是桨叶旋转方向的图示。

        运行时参数 `thrust_unc`、`drag_unc` 与 `torque_unc` 分别是单旋翼推力、
        按轴阻力与单旋翼反扭矩的相对扰动，默认全零并裁剪到 `±relative_limit`。

        该块还叠加按轴的二次机体阻力，不建模旋翼入流、桨叶挥舞、地面效应与
        旋翼陀螺惯量；地面接触由 `fr_quad.system` 中的独立块处理。

        端口：
        - `motor_rpms`：`(4,)` 旋翼转速，rpm，固定旋翼顺序。
        - `vel_air_body`：`(3,)` 相对气流 FRD 速度，m/s。
        - `force_body`：`(3,)` 螺旋桨推力与阻力合力，FRD，N。
        - `moment_body`：`(3,)` 滚转、俯仰与反扭矩力矩，FRD，N*m。
    """
    motor_rpms = fr.input(
        "motor_rpms", (4,), unit="rpm", description="Rotor speeds in fixed order"
    )
    vel_air_body = fr.input(
        "vel_air_body", (3,), description="Air-relative velocity in body frame (m/s)"
    )
    # Dimensionless runtime perturbations support Monte Carlo and robustness
    # studies without recompiling the symbolic model.  A value of +0.1 means
    # 10% above nominal, and every value is clipped to +/-relative_limit.
    limit = cfg.uncertainty.relative_limit
    thrust_scale = 1.0 + fr.math.clip(
        fr.param(
            "thrust_unc",
            (4,),
            default=[0.0] * 4,
            description="Per-rotor relative thrust uncertainty",
        ),
        -limit,
        limit,
    )
    drag_scale = 1.0 + fr.math.clip(
        fr.param(
            "drag_unc",
            (3,),
            default=[0.0] * 3,
            description="Per-axis relative drag uncertainty",
        ),
        -limit,
        limit,
    )
    torque_scale = 1.0 + fr.math.clip(
        fr.param(
            "torque_unc",
            (4,),
            default=[0.0] * 4,
            description="Per-rotor relative reaction-torque uncertainty",
        ),
        -limit,
        limit,
    )

    # Static propeller calibration: RPM -> nominal thrust [N].  Values outside
    # the measured RPM range are linearly extrapolated and then clipped to
    # [0, thrust_saturation_max].  Runtime uncertainty is intentionally applied
    # afterward, so robustness cases may exceed the nominal thrust cap.
    thrust_interp = fr.resource.interpolator(
        "rpm_to_thrust",
        grid_points=[np.array(cfg.rpm_to_thrust_breakpoints)],
        values=np.array(cfg.rpm_to_thrust_table),
        method="linear",
    )
    th0 = (
        fr.math.clip(thrust_interp(motor_rpms[0]), 0.0, cfg.thrust_saturation_max)
        * thrust_scale[0]
    )
    th1 = (
        fr.math.clip(thrust_interp(motor_rpms[1]), 0.0, cfg.thrust_saturation_max)
        * thrust_scale[1]
    )
    th2 = (
        fr.math.clip(thrust_interp(motor_rpms[2]), 0.0, cfg.thrust_saturation_max)
        * thrust_scale[2]
    )
    th3 = (
        fr.math.clip(thrust_interp(motor_rpms[3]), 0.0, cfg.thrust_saturation_max)
        * thrust_scale[3]
    )
    thrusts = fr.math.vector([th0, th1, th2, th3])

    # In FRD, positive body z points down, so upward lift has a negative z
    # component.  No rotor produces lateral force in this simplified model.
    total_thrust = fr.math.sum(thrusts)
    motor_forces = fr.math.vector([0.0, 0.0, -total_thrust])

    # X-frame rotor positions projected into the body x/y plane.  From
    # M = r x [0, 0, -T], the contribution is Mx = -y*T and My = x*T.
    # The coefficient below is arm_length*sin(45 deg).
    r = cfg.arm_length
    s45 = float(np.sin(np.pi / 4.0))

    # Rotor order and planar locations:
    #   0 front-right (+x,+y) -> (-Mx,+My)
    #   1 rear-left   (-x,-y) -> (+Mx,-My)
    #   2 front-left  (+x,-y) -> (+Mx,+My)
    #   3 rear-right  (-x,+y) -> (-Mx,-My)
    roll_parts = fr.math.vector(
        [
            -s45 * r * th0,
            s45 * r * th1,
            s45 * r * th2,
            -s45 * r * th3,
        ]
    )
    pitch_parts = fr.math.vector(
        [
            s45 * r * th0,
            -s45 * r * th1,
            s45 * r * th2,
            -s45 * r * th3,
        ]
    )
    # Aerodynamic reaction torque.  ``rpm_to_rads_gain`` is 2*pi/60 and
    # ``z_torque_coefficient`` has units N*m/(rad/s)^2.  At equal rotor speeds,
    # the [+,+,-,-] direction vector makes the net yaw moment exactly zero.
    # Clamp again at the load boundary because RK intermediate stages are
    # evaluated before the post-step state constraint.  Squaring an un-clamped
    # negative stage value would otherwise create nonphysical reaction torque.
    omega = fr.math.max(motor_rpms, 0.0) * cfg.rpm_to_rads_gain
    omega_squared = omega**2
    torque_parts = (
        cfg.z_torque_coefficient * torque_scale * omega_squared * cfg.motor_directions
    )

    mb_x = fr.math.sum(roll_parts)
    mb_y = fr.math.sum(pitch_parts)
    total_torque_z = fr.math.sum(torque_parts)

    motor_moments = fr.math.vector([mb_x, mb_y, total_torque_z])

    # Lumped quadratic body drag, evaluated component-wise:
    # F_drag = -0.5 * C_drag * scale * v_air * smooth_abs(v_air).  The smooth
    # magnitude preserves the quadratic law away from zero while giving
    # CasADi/JAX a finite derivative at hover.
    # The effective coefficient includes density/reference-area effects and has
    # units kg/m so the resulting vector is in newtons.
    drag_force = (
        -vel_air_body
        * fr.math.smooth_abs(vel_air_body, epsilon=cfg.drag_speed_epsilon)
        * cfg.drag_coefficient
        * drag_scale
        * 0.5
    )

    fr.output(
        "force_body",
        drag_force + motor_forces,
        dim=(3,),
        unit="N",
        description="Propeller and drag force in FRD body axes",
    )
    fr.output(
        "moment_body",
        motor_moments,
        dim=(3,),
        unit="N*m",
        description="Roll, pitch and reaction-torque moment in FRD body axes",
    )
