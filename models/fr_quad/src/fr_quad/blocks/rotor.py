"""Motor/propeller dynamics and aerodynamic loads for the X-frame quadrotor.

The model uses PX4-compatible FRD body axes: ``+x`` forward, ``+y`` right and
``+z`` down.  Rotor thrust therefore acts along body ``-z``.  The fixed rotor
order used by every four-element signal in this module is::

    0 front-right    1 rear-left    2 front-left    3 rear-right

Keeping this order visible is important: it determines both the roll/pitch arm
signs and the yaw reaction-torque signs consumed by the HITL actuator mapping.
"""

import fly_ruler_core as fr
import numpy as np

from fr_quad.config import QuadRotorConfig

_DEFAULT_CONFIG = QuadRotorConfig()


@fr.block
def QuadRotorMotor(cfg: QuadRotorConfig = _DEFAULT_CONFIG):
    """Map normalized commands to RPM and apply first-order motor dynamics.

    For each rotor, the command path is::

        command [-1, 1] -> nominal PWM -> PWM/RPM table -> target RPM
        d(rpm)/dt = (target_rpm - rpm) / motor_time_constant

    The FlyRuler linear interpolator extrapolates beyond the calibration table.
    ``pwm_saturation_*`` bounds that extrapolation domain.  Low-PWM extrapolation
    is useful for reaching motor-off below the first measured running point, but
    its negative result is clipped to zero before entering the motor dynamics.
    The state constraint provides a second nonnegative guard after integration.

    Ports:
        motor_cmds: ``(4,)`` normalized commands in fixed rotor order.
        motor_rpms: ``(4,)`` nonnegative rotor-speed state, in RPM.
        motor_rpms_out: ``(4,)`` state pass-through used by aero/sensors.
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
        values=np.array(cfg.pwm_to_rpm_values),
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


@fr.block
def QuadRotorAerodynamics(cfg: QuadRotorConfig = _DEFAULT_CONFIG):
    """Convert rotor RPM and relative airspeed into FRD force and moment.

    Per-rotor thrust comes from the measured RPM/thrust table.  Roll and pitch
    moments are ``r_i x F_i`` for an X frame.  Propeller reaction torque uses
    ``Q_i = direction_i * k_Q * omega_i**2``; ``direction_i`` is the sign of
    the torque acting on the *airframe*, not merely a drawing of prop rotation.

    The block also applies a lumped axis-wise quadratic fuselage drag.  It does
    not model rotor inflow, blade flapping, ground effect or gyroscopic rotor
    inertia.  Ground contact is a separate block in :mod:`fr_quad.system`.

    Ports:
        motor_rpms: ``(4,)`` rotor speeds in RPM, in fixed rotor order.
        vel_air_body: ``(3,)`` air-relative FRD velocity in m/s.
        force_body: ``(3,)`` total propeller plus drag force in FRD, N.
        moment_body: ``(3,)`` roll/pitch/yaw moment in FRD, N*m.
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
        values=np.array(cfg.rpm_to_thrust_values),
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
