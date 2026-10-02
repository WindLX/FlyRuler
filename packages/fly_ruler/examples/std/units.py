"""单位换算：逐类验证 SI 与航空常用英制标量、向量转换。"""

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
    np.testing.assert_allclose(Length.ft_to_m(1.0), 0.3048, rtol=1e-12)
    np.testing.assert_allclose(12.0 * Length.IN_TO_M, 0.3048, rtol=1e-12)
    np.testing.assert_allclose(Length.NMI_TO_M, 1852.0, rtol=1e-12)
    np.testing.assert_allclose(Length.m_to_ft(Length.ft_to_m(125.0)), 125.0)
    np.testing.assert_allclose(Length.in_to_m(12.0), 0.3048, rtol=1e-12)
    np.testing.assert_allclose(Length.nmi_to_m(1.0), 1852.0, rtol=1e-12)
    np.testing.assert_allclose(Length.m_to_nmi(1852.0), 1.0, rtol=1e-12)
    np.testing.assert_allclose(Length.MILE_TO_M * 2.0, 3218.688, rtol=1e-12)
    np.testing.assert_allclose(Length.KM_TO_M * 3.0, 3000.0, rtol=1e-12)
    feet = np.array([1.0, 10.0, 100.0])
    np.testing.assert_allclose(Length.ft_to_m(feet), feet * Length.FT_TO_M)

    np.testing.assert_allclose(Speed.kts_to_mps(1.0), 1852.0 / 3600.0)
    np.testing.assert_allclose(Speed.mps_to_kts(Speed.kts_to_mps(120.0)), 120.0)
    np.testing.assert_allclose(Speed.fps_to_mps(1.0), 0.3048, rtol=1e-12)
    np.testing.assert_allclose(Speed.mps_to_fps(Speed.fps_to_mps(50.0)), 50.0)
    np.testing.assert_allclose(Speed.kmh_to_mps(36.0), 10.0, rtol=1e-12)
    np.testing.assert_allclose(72.0 * Speed.MPH_TO_MPS, 32.18688, rtol=1e-12)
    np.testing.assert_allclose(Speed.kts_to_mps(5.0), 5.0 * Speed.KTS_TO_MPS)
    np.testing.assert_allclose(Speed.fps_to_mps(5.0), 5.0 * Speed.FPS_TO_MPS)
    np.testing.assert_allclose(Speed.kmh_to_mps(5.0), 5.0 * Speed.KMH_TO_MPS)

    np.testing.assert_allclose(Mass.slug_to_kg(1.0), Mass.SLUG_TO_KG)
    np.testing.assert_allclose(Mass.kg_to_slug(Mass.slug_to_kg(8.0)), 8.0)
    np.testing.assert_allclose(Mass.lbm_to_kg(1.0), Mass.LB_TO_KG)
    np.testing.assert_allclose(Mass.kg_to_lbm(Mass.lbm_to_kg(30.0)), 30.0)
    # 重量是 lbf、质量是 slug；此换算采用函数文档中的标准重力 g0。
    np.testing.assert_allclose(Mass.weight_lbs_to_mass_slugs(32.1740485564), 1.0)
    np.testing.assert_allclose(Mass.weight_lbs_to_mass_kg(10.0), 10.0 * Mass.LB_TO_KG)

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

    np.testing.assert_allclose(Pressure.psf_to_pa(1.0), Pressure.PSF_TO_PA)
    np.testing.assert_allclose(Pressure.pa_to_psf(Pressure.psf_to_pa(3.0)), 3.0)
    np.testing.assert_allclose(Pressure.inhg_to_pa(1.0), Pressure.INHG_TO_PA)
    np.testing.assert_allclose(Pressure.pa_to_inhg(Pressure.inhg_to_pa(2.0)), 2.0)
    np.testing.assert_allclose(Pressure.psi_to_pa(1.0), Pressure.PSI_TO_PA)
    np.testing.assert_allclose(Pressure.pa_to_psi(Pressure.psi_to_pa(15.0)), 15.0)
    np.testing.assert_allclose(Pressure.atm_to_pa(1.0), Pressure.ATM_TO_PA)
    np.testing.assert_allclose(Pressure.pa_to_atm(Pressure.atm_to_pa(2.0)), 2.0)
    np.testing.assert_allclose(1013.25 * Pressure.HPA_TO_PA, 101325.0)

    np.testing.assert_allclose(Temperature.celsius_to_kelvin(0.0), 273.15)
    np.testing.assert_allclose(Temperature.kelvin_to_celsius(273.15), 0.0)
    np.testing.assert_allclose(Temperature.fahrenheit_to_kelvin(32.0), 273.15)
    np.testing.assert_allclose(Temperature.kelvin_to_fahrenheit(273.15), 32.0)
    np.testing.assert_allclose(Temperature.rankine_to_kelvin(491.67), 273.15)
    np.testing.assert_allclose(
        Temperature.kelvin_to_celsius(Temperature.celsius_to_kelvin(-40.0)), -40.0
    )

    np.testing.assert_allclose(Angle.deg_to_rad(180.0), math.pi)
    np.testing.assert_allclose(Angle.rad_to_deg(math.pi), 180.0)
    np.testing.assert_allclose(Angle.deg_to_rad(45.0), 45.0 * Angle.DEG_TO_RAD)
    np.testing.assert_allclose(Angle.rad_to_deg(math.pi / 4.0), 45.0)
    degrees = np.array([0.0, 90.0, 180.0])
    np.testing.assert_allclose(Angle.deg_to_rad(degrees), degrees * Angle.DEG_TO_RAD)

    print(
        "单位换算验证通过：Length、Speed、Mass、Force、Moment、Inertia、"
        "Pressure、Temperature、Angle；数组换算保持输入形状。"
    )


if __name__ == "__main__":
    main()
