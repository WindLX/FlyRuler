"""单位换算：逐类验证 SI 与航空常用英制标量、向量转换。

运行：``python packages/fly_ruler/examples/std/units.py``，不需要命令行参数。
预期：每条断言都通过后打印一行“单位换算验证通过”，退出码为 0；任何一条
断言失败都会直接抛出异常，脚本以非零退出码结束。

覆盖 Length、Speed、Mass、Force、Moment、Inertia、Pressure、Temperature
与 Angle 九类：先验证换算因子与双向方法互为逆运算，再验证数组与
普通数值 Sequence 的输入输出约定。
本例只调用 ``fly_ruler_std.libs.units`` 的静态常量与方法，不涉及编译与后端。
"""

from __future__ import annotations

import math

import numpy as np
from fly_ruler_std.libs.units import (
    Angle,
    Force,
    Inertia,
    Length,
    Mass,
    Moment,
    Pressure,
    Speed,
    Temperature,
)


def main() -> None:
    """验证全部公开换算方法和常量，SI 方向以方法名为准。"""
    # ===== 长度：SI 基准是米 =====
    # 方法名写明换算方向：ft_to_m 把英尺换成米，m_to_ft 方向相反。
    # ft、in、nmi、mile 到米的因子都是精确定义值，因此用 rtol=1e-12
    # 核对到十二位有效数字；1 ft = 12 in，1 国际海里 = 1852 m。
    np.testing.assert_allclose(Length.ft_to_m(1.0), 0.3048, rtol=1e-12)
    np.testing.assert_allclose(12.0 * Length.IN_TO_M, 0.3048, rtol=1e-12)
    np.testing.assert_allclose(Length.NMI_TO_M, 1852.0, rtol=1e-12)
    # 先转出去再转回来应当还原原值，用来检查正反两个因子互为倒数。
    np.testing.assert_allclose(Length.m_to_ft(Length.ft_to_m(125.0)), 125.0)
    np.testing.assert_allclose(Length.in_to_m(12.0), 0.3048, rtol=1e-12)
    np.testing.assert_allclose(Length.nmi_to_m(1.0), 1852.0, rtol=1e-12)
    np.testing.assert_allclose(Length.m_to_nmi(1852.0), 1.0, rtol=1e-12)
    np.testing.assert_allclose(Length.MILE_TO_M * 2.0, 3218.688, rtol=1e-12)
    np.testing.assert_allclose(Length.KM_TO_M * 3.0, 3000.0, rtol=1e-12)
    # 换算方法对 NumPy 数组逐元素作用，输出形状与输入一致。
    feet = np.array([1.0, 10.0, 100.0])
    np.testing.assert_allclose(Length.ft_to_m(feet), feet * Length.FT_TO_M)

    # ===== 速度：统一换算到 m/s =====
    # 1 kn = 1 nmi/h = 1852/3600 m/s；ft/s 与 ft 共用 0.3048；
    # mph 与 km/h 先把长度换成米，再除以 3600 s。
    np.testing.assert_allclose(Speed.kts_to_mps(1.0), 1852.0 / 3600.0)
    np.testing.assert_allclose(Speed.mps_to_kts(Speed.kts_to_mps(120.0)), 120.0)
    np.testing.assert_allclose(Speed.fps_to_mps(1.0), 0.3048, rtol=1e-12)
    np.testing.assert_allclose(Speed.mps_to_fps(Speed.fps_to_mps(50.0)), 50.0)
    np.testing.assert_allclose(Speed.kmh_to_mps(36.0), 10.0, rtol=1e-12)
    np.testing.assert_allclose(72.0 * Speed.MPH_TO_MPS, 32.18688, rtol=1e-12)
    # 同一输入分别走方法调用与常量相乘两条路径，结果应当一致。
    np.testing.assert_allclose(Speed.kts_to_mps(5.0), 5.0 * Speed.KTS_TO_MPS)
    np.testing.assert_allclose(Speed.fps_to_mps(5.0), 5.0 * Speed.FPS_TO_MPS)
    np.testing.assert_allclose(Speed.kmh_to_mps(5.0), 5.0 * Speed.KMH_TO_MPS)

    # ===== 质量：SI 基准是 kg =====
    # 英制工程里 slug 表示质量、lbf 表示力，两者量纲不同：
    # 重量换算要用标准重力加速度 g0 作为桥梁，见下面两行。
    np.testing.assert_allclose(Mass.slug_to_kg(1.0), Mass.SLUG_TO_KG)
    np.testing.assert_allclose(Mass.kg_to_slug(Mass.slug_to_kg(8.0)), 8.0)
    np.testing.assert_allclose(Mass.lbm_to_kg(1.0), Mass.LB_TO_KG)
    np.testing.assert_allclose(Mass.kg_to_lbm(Mass.lbm_to_kg(30.0)), 30.0)
    # 重量是 lbf、质量是 slug；此换算采用函数文档中的标准重力 g0。
    # 输入 32.1740485564 lbf 恰好是 1 slug 在 g0 下的重量，故结果为 1 slug。
    np.testing.assert_allclose(Mass.weight_lbs_to_mass_slugs(32.1740485564), 1.0)
    np.testing.assert_allclose(Mass.weight_lbs_to_mass_kg(10.0), 10.0 * Mass.LB_TO_KG)

    # ===== 力、力矩、转动惯量 =====
    # 力用 N、力矩用 N·m、转动惯量用 kg·m²；lbf·ft 与 slug·ft² 的数值因子
    # 相同，因为两者都只有“英尺换米”和“磅力换牛顿或磅质量换千克”的乘积。
    np.testing.assert_allclose(Force.lbf_to_n(1.0), Force.LBF_TO_N)
    np.testing.assert_allclose(Force.n_to_lbf(Force.lbf_to_n(25.0)), 25.0)
    np.testing.assert_allclose(Moment.lbf_ft_to_nm(1.0), Moment.LBF_FT_TO_NM)
    np.testing.assert_allclose(Moment.nm_to_lbf_ft(Moment.lbf_ft_to_nm(12.0)), 12.0)
    np.testing.assert_allclose(
        Inertia.slug_ft2_to_kg_m2(1.0), Inertia.SLUG_FT2_TO_KG_M2
    )
    np.testing.assert_allclose(
        Inertia.kg_m2_to_slug_ft2(Inertia.slug_ft2_to_kg_m2(7.0)), 7.0
    )

    # ===== 压力：SI 基准是 Pa =====
    # 航空结构常用 psf 与 psi，座舱与空速表常用 inHg，气象报文常用
    # hPa（百帕，等价于毫巴）；1013.25 hPa 就是标准大气海平面气压。
    np.testing.assert_allclose(Pressure.psf_to_pa(1.0), Pressure.PSF_TO_PA)
    np.testing.assert_allclose(Pressure.pa_to_psf(Pressure.psf_to_pa(3.0)), 3.0)
    np.testing.assert_allclose(Pressure.inhg_to_pa(1.0), Pressure.INHG_TO_PA)
    np.testing.assert_allclose(Pressure.pa_to_inhg(Pressure.inhg_to_pa(2.0)), 2.0)
    np.testing.assert_allclose(Pressure.psi_to_pa(1.0), Pressure.PSI_TO_PA)
    np.testing.assert_allclose(Pressure.pa_to_psi(Pressure.psi_to_pa(15.0)), 15.0)
    np.testing.assert_allclose(Pressure.atm_to_pa(1.0), Pressure.ATM_TO_PA)
    np.testing.assert_allclose(Pressure.pa_to_atm(Pressure.atm_to_pa(2.0)), 2.0)
    np.testing.assert_allclose(1013.25 * Pressure.HPA_TO_PA, 101325.0)

    # ===== 温度：SI 基准是 K =====
    # 摄氏换开氏加 273.15；华氏先减 32 再乘 5/9，最后加 273.15；
    # 兰氏度（°R）与开氏度只差 5/9 的缩放，冰点 491.67 °R = 273.15 K。
    # 往返换算回到原值，同时检查 -40 这类较大负温下的浮点精度。
    np.testing.assert_allclose(Temperature.celsius_to_kelvin(0.0), 273.15)
    np.testing.assert_allclose(Temperature.kelvin_to_celsius(273.15), 0.0)
    np.testing.assert_allclose(Temperature.fahrenheit_to_kelvin(32.0), 273.15)
    np.testing.assert_allclose(Temperature.kelvin_to_fahrenheit(273.15), 32.0)
    np.testing.assert_allclose(Temperature.rankine_to_kelvin(491.67), 273.15)
    np.testing.assert_allclose(
        Temperature.kelvin_to_celsius(Temperature.celsius_to_kelvin(-40.0)), -40.0
    )

    # ===== 角度：SI 基准是弧度 =====
    # 180° 对应 π rad，DEG_TO_RAD 就是 π/180；飞行动力学内部的姿态角、
    # 攻角与航迹角都用弧度，只有人机接口和地理坐标用度。
    np.testing.assert_allclose(Angle.deg_to_rad(180.0), math.pi)
    np.testing.assert_allclose(Angle.rad_to_deg(math.pi), 180.0)
    np.testing.assert_allclose(Angle.deg_to_rad(45.0), 45.0 * Angle.DEG_TO_RAD)
    np.testing.assert_allclose(Angle.rad_to_deg(math.pi / 4.0), 45.0)
    # 与长度、速度相同，角度换算也支持整段航迹的数组输入。
    degrees = np.array([0.0, 90.0, 180.0])
    np.testing.assert_allclose(Angle.deg_to_rad(degrees), degrees * Angle.DEG_TO_RAD)

    # ===== 普通序列：无需先手工构造 NumPy 数组 =====
    # 列表、元组、range 与规则嵌套序列返回 float64 数组；不是返回原容器。
    # #region sequences
    altitude_m = Length.ft_to_m([0, 1000, 10000])
    speeds_mps = Speed.kts_to_mps((60, 120))
    temperature_k = Temperature.fahrenheit_to_kelvin([[32, 212], [-40, 68]])
    # #endregion sequences
    np.testing.assert_allclose(altitude_m, [0.0, 304.8, 3048.0])
    np.testing.assert_allclose(speeds_mps, [30.866666666666667, 61.733333333333334])
    np.testing.assert_allclose(temperature_k, [[273.15, 373.15], [233.15, 293.15]])
    np.testing.assert_allclose(Length.ft_to_m(range(3)), [0.0, 0.3048, 0.6096])
    assert altitude_m.dtype == np.float64
    assert temperature_k.shape == (2, 2)
    assert isinstance(Length.ft_to_m(1), float)

    print(
        "单位换算验证通过：Length、Speed、Mass、Force、Moment、Inertia、"
        "Pressure、Temperature、Angle；数组保持形状，Sequence 返回 float64 数组。"
    )


if __name__ == "__main__":
    main()
