"""F-16 HIFI 气动载荷块。"""

from __future__ import annotations

from typing import NamedTuple

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core.api.types import Signal
from fly_ruler_std.libs.coordinates import body_vel_to_aero_regularized
from fly_ruler_std.libs.units import Length, Speed
from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..resources import ALPHA1, ALPHA2, BETA1, DH1, DH2, load_axis, load_table
from .airdata import F16AtmosphereModel, atmosphere_si

__all__ = [
    "F16AeroConfig",
    "F16Aero",
    "aero_loads",
    "hifi_coefficients",
    "AeroLoads",
    "AeroCoefficients",
]


class F16AeroConfig(BaseModel):
    """HIFI 参考几何、气动包线、大气与系数扰动上界。

    Attributes:
        b: 翼展，m。
        s: 参考面积，m²。
        c_bar: 平均气动弦长，m。
        x_cg_r: 气动参考点，以平均弦长归一化。
        x_cg: 重心位置，以平均弦长归一化。
        alpha_limit_top: 最大迎角，rad。
        alpha_limit_bottom: 最小迎角，rad。
        beta_limit_top: 最大侧滑角，rad。
        beta_limit_bottom: 最小侧滑角，rad。
        atmosphere: pyf16 或 atmos76。
        relative_limit: 六个系数的相对扰动上界。
    """

    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)
    """冻结物理参数并拒绝未知字段。"""
    b: float = Field(default=Length.ft_to_m(30.0), gt=0.0)
    s: float = Field(default=Length.ft_to_m(1.0) ** 2 * 300.0, gt=0.0)
    c_bar: float = Field(default=Length.ft_to_m(11.32), gt=0.0)
    x_cg_r: float = 0.35
    x_cg: float = 0.30
    alpha_limit_top: float = float(np.deg2rad(45.0))
    alpha_limit_bottom: float = float(np.deg2rad(-20.0))
    beta_limit_top: float = float(np.deg2rad(30.0))
    beta_limit_bottom: float = float(np.deg2rad(-30.0))
    atmosphere: F16AtmosphereModel = "pyf16"
    relative_limit: float = Field(default=0.5, gt=0.0, le=0.5)

    @model_validator(mode="after")
    def validate_envelope(self) -> F16AeroConfig:
        """校验迎角与侧滑角区间。

        Returns:
            通过检查的气动配置。

        Raises:
            ValueError: 角度区间未递增。
        """
        if (
            self.alpha_limit_bottom >= self.alpha_limit_top
            or self.beta_limit_bottom >= self.beta_limit_top
        ):
            raise ValueError("aerodynamic angle intervals must be increasing")
        return self


class AeroCoefficients(NamedTuple):
    """pyf16 使用的 F-16 气动系数顺序。

    Attributes:
        c_x: 轴向力系数 CX。
        c_z: 法向力系数 CZ。
        c_m: 俯仰力矩系数 Cm。
        c_y: 侧向力系数 CY。
        c_n: 偏航力矩系数 Cn。
        c_l: 滚转力矩系数 Cl。
    """

    c_x: Signal
    c_z: Signal
    c_m: Signal
    c_y: Signal
    c_n: Signal
    c_l: Signal


class AeroLoads(NamedTuple):
    """SI 单位的 F-16 气动载荷与派生大气数据。

    Attributes:
        coefficients: 6 元系数向量 ``[CX, CZ, Cm, CY, Cn, Cl]``。
        force_body: FRD 机体力 ``[N]``。
        moment_body: FRD 机体力矩 ``[N*m]``。
        mach: 马赫数。
        qbar_pa: 动压 ``[Pa]``。
        ps_pa: 静压 ``[Pa]``。
        tas: 真空速 ``[m/s]``。
        alpha: 迎角 ``[rad]``。
        beta: 侧滑角 ``[rad]``。
    """

    coefficients: Signal
    force_body: Signal
    moment_body: Signal
    mach: Signal
    qbar_pa: Signal
    ps_pa: Signal
    tas: Signal
    alpha: Signal
    beta: Signal


def _interp(
    name: str,
    axes: list[str],
    file_name: str,
    shape: tuple[int, ...],
    *args: Signal | float,
) -> Signal:
    """声明并调用一张标量插值表。

    Args:
        name: 插值器名称，需在模型中唯一。
        axes: 各插值轴的 ``.dat`` 文件名列表，顺序与查表维度一致。
        file_name: 表值文件名。
        shape: 表值张量形状，元素总数为表值个数。
        *args: 按轴顺序传入的查询坐标，单位与表轴一致。

    Returns:
        标量插值结果 ``Signal``。
    """
    return fr.resource.interpolator(
        name,
        grid_points=[load_axis(axis) for axis in axes],
        values=load_table(file_name, shape),
        method="linear",
    )(*args)[0]


def _hifi_base(
    alpha_deg: Signal, beta_deg: Signal, elevator_deg: Signal | float
) -> tuple[Signal, ...]:
    """查表得到基准六分量系数 ``(CX, CZ, Cm, CY, Cn, Cl)``。

    Args:
        alpha_deg: 迎角 ``[deg]``。
        beta_deg: 侧滑角 ``[deg]``。
        elevator_deg: 升降舵偏角 ``[deg]``；取 0 时用于生成 LEF 增量基准。

    Returns:
        基准系数元组 ``(cx, cz, cm, cy, cn, cl)``。
    """
    cx = _interp(
        "cx0120",
        [ALPHA1, BETA1, DH1],
        "CX0120_ALPHA1_BETA1_DH1_201.dat",
        (20, 19, 5),
        alpha_deg,
        beta_deg,
        elevator_deg,
    )
    cz = _interp(
        "cz0120",
        [ALPHA1, BETA1, DH1],
        "CZ0120_ALPHA1_BETA1_DH1_301.dat",
        (20, 19, 5),
        alpha_deg,
        beta_deg,
        elevator_deg,
    )
    cm = _interp(
        "cm0120",
        [ALPHA1, BETA1, DH1],
        "CM0120_ALPHA1_BETA1_DH1_101.dat",
        (20, 19, 5),
        alpha_deg,
        beta_deg,
        elevator_deg,
    )
    cy = _interp(
        "cy0320",
        [ALPHA1, BETA1],
        "CY0320_ALPHA1_BETA1_401.dat",
        (20, 19),
        alpha_deg,
        beta_deg,
    )
    cn = _interp(
        "cn0120",
        [ALPHA1, BETA1, DH2],
        "CN0120_ALPHA1_BETA1_DH2_501.dat",
        (20, 19, 3),
        alpha_deg,
        beta_deg,
        elevator_deg,
    )
    cl = _interp(
        "cl0120",
        [ALPHA1, BETA1, DH2],
        "CL0120_ALPHA1_BETA1_DH2_601.dat",
        (20, 19, 3),
        alpha_deg,
        beta_deg,
        elevator_deg,
    )
    return cx, cz, cm, cy, cn, cl


def hifi_coefficients(
    cfg: F16AeroConfig,
    tas_mps: Signal,
    alpha_rad: Signal,
    beta_rad: Signal,
    omega_body: Signal,
    control: Signal,
    d_lef_rad: Signal,
) -> AeroCoefficients:
    """由 SI 状态与控制信号计算 HIFI 系数。

    查表前把弧度换算为度，并按 pyf16 的 LEF、阻尼、副翼、方向舵和 ``eta``
    修正项组合成总系数。

    Args:
        cfg: F-16 配置，提供几何常数与重心纵向位置。
        tas_mps: 真空速 ``[m/s]``。
        alpha_rad: 迎角 ``[rad]``。
        beta_rad: 侧滑角 ``[rad]``。
        omega_body: FRD 机体角速度 ``[rad/s]``，顺序 ``[p, q, r]``。
        control: 实际控制 ``[thrust_N, elevator_rad, aileron_rad, rudder_rad]``。
        d_lef_rad: 前缘襟翼偏角 ``[rad]``，对应 0~25 deg 行程。

    Returns:
        六分量气动系数 ``AeroCoefficients``。
    """

    const = cfg
    alpha_deg = fr.math.degrees(alpha_rad)
    beta_deg = fr.math.degrees(beta_rad)
    elevator = fr.math.degrees(control[1])
    aileron = fr.math.degrees(control[2])
    rudder = fr.math.degrees(control[3])
    d_lef_deg = fr.math.degrees(d_lef_rad)
    p, q, r = omega_body[0], omega_body[1], omega_body[2]

    cx, cz, cm, cy, cn, cl = _hifi_base(alpha_deg, beta_deg, elevator)
    cx0, cz0, cm0, cy0, cn0, cl0 = _hifi_base(alpha_deg, beta_deg, 0.0)
    damping = fr.math.vector(
        [
            _interp("cx1120", [ALPHA1], "CX1120_ALPHA1_204.dat", (20,), alpha_deg),
            _interp("cy1320", [ALPHA1], "CY1320_ALPHA1_406.dat", (20,), alpha_deg),
            _interp("cy1220", [ALPHA1], "CY1220_ALPHA1_408.dat", (20,), alpha_deg),
            _interp("cz1120", [ALPHA1], "CZ1120_ALPHA1_304.dat", (20,), alpha_deg),
            _interp("cl1320", [ALPHA1], "CL1320_ALPHA1_606.dat", (20,), alpha_deg),
            _interp("cl1220", [ALPHA1], "CL1220_ALPHA1_608.dat", (20,), alpha_deg),
            _interp("cm1120", [ALPHA1], "CM1120_ALPHA1_104.dat", (20,), alpha_deg),
            _interp("cn1320", [ALPHA1], "CN1320_ALPHA1_506.dat", (20,), alpha_deg),
            _interp("cn1220", [ALPHA1], "CN1220_ALPHA1_508.dat", (20,), alpha_deg),
        ]
    )

    cx_lef = _interp(
        "cx0820",
        [ALPHA2, BETA1],
        "CX0820_ALPHA2_BETA1_202.dat",
        (14, 19),
        alpha_deg,
        beta_deg,
    )
    cz_lef = _interp(
        "cz0820",
        [ALPHA2, BETA1],
        "CZ0820_ALPHA2_BETA1_302.dat",
        (14, 19),
        alpha_deg,
        beta_deg,
    )
    cm_lef = _interp(
        "cm0820",
        [ALPHA2, BETA1],
        "CM0820_ALPHA2_BETA1_102.dat",
        (14, 19),
        alpha_deg,
        beta_deg,
    )
    cy_lef = _interp(
        "cy0820",
        [ALPHA2, BETA1],
        "CY0820_ALPHA2_BETA1_402.dat",
        (14, 19),
        alpha_deg,
        beta_deg,
    )
    cn_lef = _interp(
        "cn0820",
        [ALPHA2, BETA1],
        "CN0820_ALPHA2_BETA1_502.dat",
        (14, 19),
        alpha_deg,
        beta_deg,
    )
    cl_lef = _interp(
        "cl0820",
        [ALPHA2, BETA1],
        "CL0820_ALPHA2_BETA1_602.dat",
        (14, 19),
        alpha_deg,
        beta_deg,
    )
    lef_coeff = fr.math.vector(
        [
            cx_lef - cx0,
            cz_lef - cz0,
            cm_lef - cm0,
            cy_lef - cy0,
            cn_lef - cn0,
            cl_lef - cl0,
        ]
    )
    damping_lef = fr.math.vector(
        [
            _interp("cx1420", [ALPHA2], "CX1420_ALPHA2_205.dat", (14,), alpha_deg),
            _interp("cy1620", [ALPHA2], "CY1620_ALPHA2_407.dat", (14,), alpha_deg),
            _interp("cy1520", [ALPHA2], "CY1520_ALPHA2_409.dat", (14,), alpha_deg),
            _interp("cz1420", [ALPHA2], "CZ1420_ALPHA2_305.dat", (14,), alpha_deg),
            _interp("cl1620", [ALPHA2], "CL1620_ALPHA2_607.dat", (14,), alpha_deg),
            _interp("cl1520", [ALPHA2], "CL1520_ALPHA2_609.dat", (14,), alpha_deg),
            _interp("cm1420", [ALPHA2], "CM1420_ALPHA2_105.dat", (14,), alpha_deg),
            _interp("cn1620", [ALPHA2], "CN1620_ALPHA2_507.dat", (14,), alpha_deg),
            _interp("cn1520", [ALPHA2], "CN1520_ALPHA2_509.dat", (14,), alpha_deg),
        ]
    )

    cy_r30 = _interp(
        "cy0720",
        [ALPHA1, BETA1],
        "CY0720_ALPHA1_BETA1_405.dat",
        (20, 19),
        alpha_deg,
        beta_deg,
    )
    cn_r30 = _interp(
        "cn0720",
        [ALPHA1, BETA1],
        "CN0720_ALPHA1_BETA1_503.dat",
        (20, 19),
        alpha_deg,
        beta_deg,
    )
    cl_r30 = _interp(
        "cl0720",
        [ALPHA1, BETA1],
        "CL0720_ALPHA1_BETA1_603.dat",
        (20, 19),
        alpha_deg,
        beta_deg,
    )
    cy_a20_raw = _interp(
        "cy0620",
        [ALPHA1, BETA1],
        "CY0620_ALPHA1_BETA1_403.dat",
        (20, 19),
        alpha_deg,
        beta_deg,
    )
    cy_a20_lef_raw = _interp(
        "cy0920",
        [ALPHA2, BETA1],
        "CY0920_ALPHA2_BETA1_404.dat",
        (14, 19),
        alpha_deg,
        beta_deg,
    )
    cn_a20_raw = _interp(
        "cn0620",
        [ALPHA1, BETA1],
        "CN0620_ALPHA1_BETA1_504.dat",
        (20, 19),
        alpha_deg,
        beta_deg,
    )
    cn_a20_lef_raw = _interp(
        "cn0920",
        [ALPHA2, BETA1],
        "CN0920_ALPHA2_BETA1_505.dat",
        (14, 19),
        alpha_deg,
        beta_deg,
    )
    cl_a20_raw = _interp(
        "cl0620",
        [ALPHA1, BETA1],
        "CL0620_ALPHA1_BETA1_604.dat",
        (20, 19),
        alpha_deg,
        beta_deg,
    )
    cl_a20_lef_raw = _interp(
        "cl0920",
        [ALPHA2, BETA1],
        "CL0920_ALPHA2_BETA1_605.dat",
        (14, 19),
        alpha_deg,
        beta_deg,
    )
    delta_cnbeta = _interp(
        "cn9999", [ALPHA1], "CN9999_ALPHA1_brett.dat", (20,), alpha_deg
    )
    delta_clbeta = _interp(
        "cl9999", [ALPHA1], "CL9999_ALPHA1_brett.dat", (20,), alpha_deg
    )
    delta_cm = _interp("cm9999", [ALPHA1], "CM9999_ALPHA1_brett.dat", (20,), alpha_deg)
    eta_el = _interp("eta_dh1", [DH1], "ETA_DH1_brett.dat", (5,), elevator)

    cy_r30 = cy_r30 - cy0
    cn_r30 = cn_r30 - cn0
    cl_r30 = cl_r30 - cl0
    cy_a20 = cy_a20_raw - cy0
    cy_a20_lef = cy_a20_lef_raw - cy_lef - cy_a20
    cn_a20 = cn_a20_raw - cn0
    cn_a20_lef = cn_a20_lef_raw - cn_lef - cn_a20
    cl_a20 = cl_a20_raw - cl0
    cl_a20_lef = cl_a20_lef_raw - cl_lef - cl_a20

    dail = aileron / 21.5
    drud = rudder / 30.0
    dlef = 1.0 - d_lef_deg / 25.0
    vt = fr.math.max(tas_mps, Speed.FPS_TO_MPS * 0.01)
    cbar_2vt = const.c_bar / (2.0 * vt)
    b_2vt = const.b / (2.0 * vt)

    cx_tot = (
        cx + lef_coeff[0] * dlef + cbar_2vt * (damping[0] + damping_lef[0] * dlef) * q
    )
    cz_tot = (
        cz + lef_coeff[1] * dlef + cbar_2vt * (damping[3] + damping_lef[3] * dlef) * q
    )
    cm_tot = (
        cm * eta_el
        + cz_tot * (const.x_cg_r - const.x_cg)
        + lef_coeff[2] * dlef
        + cbar_2vt * (damping[6] + damping_lef[6] * dlef) * q
        + delta_cm
    )
    cy_tot = (
        cy
        + lef_coeff[3] * dlef
        + (cy_a20 + cy_a20_lef * dlef) * dail
        + cy_r30 * drud
        + b_2vt * (damping[1] + damping_lef[1] * dlef) * r
        + b_2vt * (damping[2] + damping_lef[2] * dlef) * p
    )
    cn_tot = (
        cn
        + lef_coeff[4] * dlef
        - cy_tot * (const.x_cg_r - const.x_cg) * (const.c_bar / const.b)
        + (cn_a20 + cn_a20_lef * dlef) * dail
        + cn_r30 * drud
        + b_2vt * (damping[7] + damping_lef[7] * dlef) * r
        + b_2vt * (damping[8] + damping_lef[8] * dlef) * p
        + delta_cnbeta * beta_deg
    )
    cl_tot = (
        cl
        + lef_coeff[5] * dlef
        + (cl_a20 + cl_a20_lef * dlef) * dail
        + cl_r30 * drud
        + b_2vt * (damping[4] + damping_lef[4] * dlef) * r
        + b_2vt * (damping[5] + damping_lef[5] * dlef) * p
        + delta_clbeta * beta_deg
    )
    return AeroCoefficients(cx_tot, cz_tot, cm_tot, cy_tot, cn_tot, cl_tot)


def aero_loads(
    cfg: F16AeroConfig,
    vel_air_body: Signal,
    omega_air_body: Signal,
    altitude_m: Signal,
    control: Signal,
    d_lef_rad: Signal,
    coefficient_scale: Signal,
) -> AeroLoads:
    """由空气相对 FRD 运动计算含不确定度的 HIFI 载荷。

    Args:
        cfg: F-16 配置，提供气动参考量与迎角/侧滑角限幅。
        vel_air_body: 空气相对速度，FRD ``[m/s]``。
        omega_air_body: 空气相对角速度，FRD ``[rad/s]``。
        altitude_m: 海拔高度 ``[m]``。
        control: 实际控制 ``[thrust_N, elevator_rad, aileron_rad, rudder_rad]``。
        d_lef_rad: 前缘襟翼偏角 ``[rad]``。
        coefficient_scale: 六分量系数的逐项相对缩放因子。

    Returns:
        SI 单位的载荷与大气数据 ``AeroLoads``。
    """

    tas, alpha, beta = body_vel_to_aero_regularized(vel_air_body, speed_epsilon=1.0e-3)
    alpha = fr.math.clip(alpha, cfg.alpha_limit_bottom, cfg.alpha_limit_top)
    beta = fr.math.clip(beta, cfg.beta_limit_bottom, cfg.beta_limit_top)
    atmosphere = atmosphere_si(cfg.atmosphere, altitude_m, tas)
    coeff = hifi_coefficients(cfg, tas, alpha, beta, omega_air_body, control, d_lef_rad)
    coefficients = (
        fr.math.vector(
            [coeff.c_x, coeff.c_z, coeff.c_m, coeff.c_y, coeff.c_n, coeff.c_l]
        )
        * coefficient_scale
    )

    qbar_s = atmosphere.qbar_pa * cfg.s
    # Public coefficient order follows pyf16: [CX, CZ, Cm, CY, Cn, Cl].
    # Force/moment assembly maps that order back to FRD [X,Y,Z]/[L,M,N].
    force = fr.math.vector([coefficients[0], coefficients[3], coefficients[1]]) * qbar_s
    moment = fr.math.vector(
        [
            coefficients[5] * qbar_s * cfg.b,
            coefficients[2] * qbar_s * cfg.c_bar,
            coefficients[4] * qbar_s * cfg.b,
        ]
    )
    return AeroLoads(
        coefficients=coefficients,
        force_body=force,
        moment_body=moment,
        mach=atmosphere.mach,
        qbar_pa=atmosphere.qbar_pa,
        ps_pa=atmosphere.ps_pa,
        tas=tas,
        alpha=alpha,
        beta=beta,
    )


@fr.block(config=F16AeroConfig)
def F16Aero(cfg: F16AeroConfig) -> None:
    """由空气相对运动计算含不确定度的 F-16 HIFI 力与力矩。

    六个相对系数扰动遵循导出的 pyf16 顺序 ``[CX, CZ, Cm, CY, Cn, Cl]``；
    零扰动精确保留标称 HIFI 查表结果。

    Args:
        cfg: F-16 配置，提供大气模型、几何常数与不确定度上界。

    Note:
        输入 ``control`` 顺序为 ``[thrust_N, ele_rad, ail_rad, rud_rad]``；
        力/力矩装配把系数顺序映射回 FRD ``[X, Y, Z]``/``[L, M, N]``。
    """

    vel_body = fr.input("vel_body", (3,), unit="m/s")
    omega_body = fr.input("omega_body", (3,), unit="rad/s")
    wind_uvw = fr.input("wind_uvw", (3,), unit="m/s")
    wind_omega = fr.input("wind_omega", (3,), unit="rad/s")
    altitude = fr.input("altitude", (1,), unit="m")
    control = fr.input(
        "control", (4,), description="[thrust_N, ele_rad, ail_rad, rud_rad]"
    )
    d_lef = fr.input("d_lef", (1,), unit="rad")
    coefficient_scale = 1.0 + fr.math.clip(
        fr.param(
            "coefficient_unc",
            (6,),
            default=[0.0] * 6,
            description="Relative coefficient uncertainty [CX, CZ, Cm, CY, Cn, Cl]",
        ),
        -cfg.relative_limit,
        cfg.relative_limit,
    )

    loads = aero_loads(
        cfg,
        vel_body - wind_uvw,
        omega_body - wind_omega,
        altitude[0],
        control,
        d_lef[0],
        coefficient_scale,
    )

    fr.output("force_body", loads.force_body, dim=(3,), unit="N")
    fr.output("moment_body", loads.moment_body, dim=(3,), unit="N*m")
    fr.output("coefficients", loads.coefficients, dim=(6,))
    fr.output("mach", fr.math.vector([loads.mach]), dim=(1,))
    fr.output("qbar_pa", fr.math.vector([loads.qbar_pa]), dim=(1,), unit="Pa")
    fr.output("ps_pa", fr.math.vector([loads.ps_pa]), dim=(1,), unit="Pa")
    fr.output("tas", fr.math.vector([loads.tas]), dim=(1,), unit="m/s")
    fr.output("alpha", fr.math.vector([loads.alpha]), dim=(1,), unit="rad")
    fr.output("beta", fr.math.vector([loads.beta]), dim=(1,), unit="rad")
    fr.output(
        "alpha_deg",
        fr.math.vector([fr.math.degrees(loads.alpha)]),
        dim=(1,),
        unit="deg",
    )
    fr.output(
        "beta_deg", fr.math.vector([fr.math.degrees(loads.beta)]), dim=(1,), unit="deg"
    )

    fr.effect("force_body", loads.force_body, unit="N", description="HIFI force_body")

    fr.effect(
        "moment_body", loads.moment_body, unit="N*m", description="HIFI moment_body"
    )

    fr.effect(
        "coefficients", loads.coefficients, unit="", description="HIFI coefficients"
    )

    fr.effect("mach", fr.math.vector([loads.mach]), unit="", description="HIFI mach")

    fr.effect(
        "qbar_pa",
        fr.math.vector([loads.qbar_pa]),
        unit="Pa",
        description="HIFI qbar_pa",
    )

    fr.effect(
        "ps_pa", fr.math.vector([loads.ps_pa]), unit="Pa", description="HIFI ps_pa"
    )

    fr.effect("tas", fr.math.vector([loads.tas]), unit="m/s", description="HIFI tas")

    fr.effect(
        "alpha", fr.math.vector([loads.alpha]), unit="rad", description="HIFI alpha"
    )

    fr.effect("beta", fr.math.vector([loads.beta]), unit="rad", description="HIFI beta")
