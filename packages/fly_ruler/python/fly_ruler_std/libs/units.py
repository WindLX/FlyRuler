"""
FlyRuler 标准单位换算库。

换算因子取自 NIST / ISO 定义。本模块是“对外 SI”约定的显式例外：函数在英制
与 SI 单位之间做显式换算，输入与输出单位由函数名给出。
"""

from __future__ import annotations

from math import pi
from typing import Any


class Length:
    """长度单位换算。"""

    # Factors to Meters (SI)
    FT_TO_M: float = 0.3048  # Exact
    """英尺到米的换算因子，精确值。"""
    IN_TO_M: float = 0.0254  # Exact
    """英寸到米的换算因子，精确值。"""
    NMI_TO_M: float = 1852.0  # Exact (International Nautical Mile)
    """国际海里到米的换算因子，精确值。"""
    MILE_TO_M: float = 1609.344  # Exact (Statute Mile)
    """法定英里到米的换算因子，精确值。"""
    KM_TO_M: float = 1000.0
    """千米到米的换算因子。"""

    @staticmethod
    def ft_to_m(ft: Any) -> Any:
        """英尺换算为米。

        Args:
            ft: 英尺数值。

        Returns:
            米数值。
        """
        return ft * Length.FT_TO_M  # type: ignore[no-any-return]

    @staticmethod
    def m_to_ft(m: Any) -> Any:
        """米换算为英尺。

        Args:
            m: 米数值。

        Returns:
            英尺数值。
        """
        return m / Length.FT_TO_M  # type: ignore[no-any-return]

    @staticmethod
    def in_to_m(inch: Any) -> Any:
        """英寸换算为米。

        Args:
            inch: 英寸数值。

        Returns:
            米数值。
        """
        return inch * Length.IN_TO_M  # type: ignore[no-any-return]

    @staticmethod
    def nmi_to_m(nmi: Any) -> Any:
        """海里换算为米。

        Args:
            nmi: 海里数值。

        Returns:
            米数值。
        """
        return nmi * Length.NMI_TO_M  # type: ignore[no-any-return]

    @staticmethod
    def m_to_nmi(m: Any) -> Any:
        """米换算为海里。

        Args:
            m: 米数值。

        Returns:
            海里数值。
        """
        return m / Length.NMI_TO_M  # type: ignore[no-any-return]


class Speed:
    """速度单位换算。"""

    # Factors to m/s (SI)
    KTS_TO_MPS: float = 1852.0 / 3600.0  # Knots -> m/s
    """节到 m/s 的换算因子。"""
    FPS_TO_MPS: float = 0.3048  # ft/s -> m/s
    """ft/s 到 m/s 的换算因子。"""
    KMH_TO_MPS: float = 1000.0 / 3600.0  # km/h -> m/s
    """km/h 到 m/s 的换算因子。"""
    MPH_TO_MPS: float = 1609.344 / 3600.0  # mph -> m/s
    """mph 到 m/s 的换算因子。"""

    @staticmethod
    def kts_to_mps(kts: Any) -> Any:
        """节换算为 m/s。

        Args:
            kts: 节数值。

        Returns:
            m/s 数值。
        """
        return kts * Speed.KTS_TO_MPS  # type: ignore[no-any-return]

    @staticmethod
    def mps_to_kts(mps: Any) -> Any:
        """m/s 换算为节。

        Args:
            mps: m/s 数值。

        Returns:
            节数值。
        """
        return mps / Speed.KTS_TO_MPS  # type: ignore[no-any-return]

    @staticmethod
    def fps_to_mps(fps: Any) -> Any:
        """ft/s 换算为 m/s。

        Args:
            fps: ft/s 数值。

        Returns:
            m/s 数值。
        """
        return fps * Speed.FPS_TO_MPS  # type: ignore[no-any-return]

    @staticmethod
    def mps_to_fps(mps: Any) -> Any:
        """m/s 换算为 ft/s。

        Args:
            mps: m/s 数值。

        Returns:
            ft/s 数值。
        """
        return mps / Speed.FPS_TO_MPS  # type: ignore[no-any-return]

    @staticmethod
    def kmh_to_mps(kmh: Any) -> Any:
        """km/h 换算为 m/s。

        Args:
            kmh: km/h 数值。

        Returns:
            m/s 数值。
        """
        return kmh * Speed.KMH_TO_MPS  # type: ignore[no-any-return]


class Mass:
    """质量单位换算。"""

    # Factors to kg (SI)
    SLUG_TO_KG: float = 14.5939029  # 1 slug defined by weight
    """斯勒格到 kg 的换算因子。"""
    LB_TO_KG: float = 0.45359237  # 1 pound-mass (lbm) -> kg (Exact)
    """磅质量 (lbm) 到 kg 的换算因子，精确值。"""

    @staticmethod
    def slug_to_kg(slug: Any) -> Any:
        """斯勒格换算为 kg。

        Args:
            slug: 斯勒格数值。

        Returns:
            kg 数值。
        """
        return slug * Mass.SLUG_TO_KG  # type: ignore[no-any-return]

    @staticmethod
    def kg_to_slug(kg: Any) -> Any:
        """kg 换算为斯勒格。

        Args:
            kg: kg 数值。

        Returns:
            斯勒格数值。
        """
        return kg / Mass.SLUG_TO_KG  # type: ignore[no-any-return]

    @staticmethod
    def lbm_to_kg(lbm: Any) -> Any:
        """磅质量 (lbm) 换算为 kg。

        Args:
            lbm: 磅质量数值。

        Returns:
            kg 数值。
        """
        return lbm * Mass.LB_TO_KG  # type: ignore[no-any-return]

    @staticmethod
    def kg_to_lbm(kg: Any) -> Any:
        """kg 换算为磅质量 (lbm)。

        Args:
            kg: kg 数值。

        Returns:
            磅质量数值。
        """
        return kg / Mass.LB_TO_KG  # type: ignore[no-any-return]

    @staticmethod
    def weight_lbs_to_mass_slugs(weight_lbs: Any) -> Any:
        """以 lbf 计的重量换算为以 slug 计的质量。

        按 `m [slug] = W [lbf] / g0` 计算，其中 `g0 = 32.1740485564 ft/s²`。

        Args:
            weight_lbs: 以 lbf 计的重量数值。

        Returns:
            质量数值 (slug)。
        """
        return weight_lbs / 32.1740485564  # type: ignore[no-any-return]

    @staticmethod
    def weight_lbs_to_mass_kg(weight_lbs: Any) -> Any:
        """以 lbf 计的重量换算为以 kg 计的质量。

        采用航空常用约定：在标准重力下 1 lbf 重量对应 0.45359237 kg 质量。

        Args:
            weight_lbs: 以 lbf 计的重量数值。

        Returns:
            质量数值 (kg)。
        """
        return weight_lbs * Mass.LB_TO_KG  # type: ignore[no-any-return]


class Force:
    """力单位换算。"""

    # Factors to Newtons (SI)
    LBF_TO_N: float = 4.4482216152605  # Pound-force -> N
    """磅力 (lbf) 到 N 的换算因子。"""

    @staticmethod
    def lbf_to_n(lbf: Any) -> Any:
        """磅力 (lbf) 换算为 N。

        Args:
            lbf: 磅力数值。

        Returns:
            N 数值。
        """
        return lbf * Force.LBF_TO_N  # type: ignore[no-any-return]

    @staticmethod
    def n_to_lbf(n: Any) -> Any:
        """N 换算为磅力 (lbf)。

        Args:
            n: N 数值。

        Returns:
            磅力数值。
        """
        return n / Force.LBF_TO_N  # type: ignore[no-any-return]


class Moment:
    """力矩单位换算。"""

    # Factors to Newton-meters (SI)
    LBF_FT_TO_NM: float = 1.3558179483314  # lbf·ft -> N·m
    """磅力英尺 (lbf·ft) 到 N·m 的换算因子。"""

    @staticmethod
    def lbf_ft_to_nm(lbf_ft: Any) -> Any:
        """磅力英尺 (lbf·ft) 换算为 N·m。

        Args:
            lbf_ft: 磅力英尺数值。

        Returns:
            N·m 数值。
        """
        return lbf_ft * Moment.LBF_FT_TO_NM  # type: ignore[no-any-return]

    @staticmethod
    def nm_to_lbf_ft(nm: Any) -> Any:
        """N·m 换算为磅力英尺 (lbf·ft)。

        Args:
            nm: N·m 数值。

        Returns:
            磅力英尺数值。
        """
        return nm / Moment.LBF_FT_TO_NM  # type: ignore[no-any-return]


class Inertia:
    """转动惯量单位换算。"""

    # Factors to kg·m² (SI)
    SLUG_FT2_TO_KG_M2: float = 1.3558179483314  # slug·ft² -> kg·m²
    """slug·ft² 到 kg·m² 的换算因子。"""

    @staticmethod
    def slug_ft2_to_kg_m2(slug_ft2: Any) -> Any:
        """slug·ft² 换算为 kg·m²。

        Args:
            slug_ft2: 以 slug·ft² 计的转动惯量数值。

        Returns:
            以 kg·m² 计的转动惯量数值。
        """
        return slug_ft2 * Inertia.SLUG_FT2_TO_KG_M2  # type: ignore[no-any-return]

    @staticmethod
    def kg_m2_to_slug_ft2(kg_m2: Any) -> Any:
        """kg·m² 换算为 slug·ft²。

        Args:
            kg_m2: 以 kg·m² 计的转动惯量数值。

        Returns:
            以 slug·ft² 计的转动惯量数值。
        """
        return kg_m2 / Inertia.SLUG_FT2_TO_KG_M2  # type: ignore[no-any-return]


class Pressure:
    """压力单位换算。"""

    # Factors to Pascal (SI, Pa = N/m^2)
    PSF_TO_PA: float = 47.8802589  # lb/ft^2 (psf) -> Pa
    """psf 到 Pa 的换算因子。"""
    PSI_TO_PA: float = 6894.75729  # lb/in^2 (psi) -> Pa
    """psi 到 Pa 的换算因子。"""
    INHG_TO_PA: float = 3386.38867  # Inches of Mercury (inHg) -> Pa
    """英寸汞柱 (inHg) 到 Pa 的换算因子。"""
    HPA_TO_PA: float = 100.0  # Hectopascal / Millibar -> Pa
    """百帕 (hPa) 到 Pa 的换算因子。"""
    ATM_TO_PA: float = 101325.0
    """标准大气压到 Pa 的换算因子。"""

    @staticmethod
    def psf_to_pa(psf: Any) -> Any:
        """psf 换算为 Pa。

        Args:
            psf: 以 lb/ft² 计的压力数值。

        Returns:
            Pa 数值。
        """
        return psf * Pressure.PSF_TO_PA  # type: ignore[no-any-return]

    @staticmethod
    def pa_to_psf(pa: Any) -> Any:
        """Pa 换算为 psf。

        Args:
            pa: Pa 数值。

        Returns:
            以 lb/ft² 计的压力数值。
        """
        return pa / Pressure.PSF_TO_PA  # type: ignore[no-any-return]

    @staticmethod
    def inhg_to_pa(inhg: Any) -> Any:
        """英寸汞柱 (inHg) 换算为 Pa。

        Args:
            inhg: 以 inHg 计的压力数值。

        Returns:
            Pa 数值。
        """
        return inhg * Pressure.INHG_TO_PA  # type: ignore[no-any-return]

    @staticmethod
    def pa_to_inhg(pa: Any) -> Any:
        """Pa 换算为英寸汞柱 (inHg)。

        Args:
            pa: Pa 数值。

        Returns:
            以 inHg 计的压力数值。
        """
        return pa / Pressure.INHG_TO_PA  # type: ignore[no-any-return]

    @staticmethod
    def psi_to_pa(psi: Any) -> Any:
        """psi 换算为 Pa。

        Args:
            psi: 以 lb/in² 计的压力数值。

        Returns:
            Pa 数值。
        """
        return psi * Pressure.PSI_TO_PA  # type: ignore[no-any-return]

    @staticmethod
    def pa_to_psi(pa: Any) -> Any:
        """Pa 换算为 psi。

        Args:
            pa: Pa 数值。

        Returns:
            以 lb/in² 计的压力数值。
        """
        return pa / Pressure.PSI_TO_PA  # type: ignore[no-any-return]

    @staticmethod
    def atm_to_pa(atm: Any) -> Any:
        """标准大气压换算为 Pa。

        Args:
            atm: 以标准大气压计的数值。

        Returns:
            Pa 数值。
        """
        return atm * Pressure.ATM_TO_PA  # type: ignore[no-any-return]

    @staticmethod
    def pa_to_atm(pa: Any) -> Any:
        """Pa 换算为标准大气压。

        Args:
            pa: Pa 数值。

        Returns:
            以标准大气压计的数值。
        """
        return pa / Pressure.ATM_TO_PA  # type: ignore[no-any-return]


class Temperature:
    """温度单位换算，以开尔文为 SI 基准。"""

    @staticmethod
    def celsius_to_kelvin(c: Any) -> Any:
        """摄氏度换算为开尔文。

        Args:
            c: 摄氏度数值。

        Returns:
            开尔文数值。
        """
        return c + 273.15  # type: ignore[no-any-return]

    @staticmethod
    def kelvin_to_celsius(k: Any) -> Any:
        """开尔文换算为摄氏度。

        Args:
            k: 开尔文数值。

        Returns:
            摄氏度数值。
        """
        return k - 273.15  # type: ignore[no-any-return]

    @staticmethod
    def fahrenheit_to_kelvin(f: Any) -> Any:
        """华氏度换算为开尔文。

        Args:
            f: 华氏度数值。

        Returns:
            开尔文数值。
        """
        return (f - 32.0) * (5.0 / 9.0) + 273.15  # type: ignore[no-any-return]

    @staticmethod
    def kelvin_to_fahrenheit(k: Any) -> Any:
        """开尔文换算为华氏度。

        Args:
            k: 开尔文数值。

        Returns:
            华氏度数值。
        """
        return (k - 273.15) * 1.8 + 32.0  # type: ignore[no-any-return]

    @staticmethod
    def rankine_to_kelvin(r: Any) -> Any:
        """兰氏度换算为开尔文。

        Args:
            r: 兰氏度数值。

        Returns:
            开尔文数值。
        """
        return r * (5.0 / 9.0)  # type: ignore[no-any-return]


class Angle:
    """角度单位换算。

    Note:
        `@fr.block` 内的向量化运算优先使用 `fr.math.radians` 与
        `fr.math.degrees`；本类适合独立的常数换算。
    """

    DEG_TO_RAD: float = pi / 180.0  # π/180
    """度到弧度的换算因子，即 π/180。"""
    RAD_TO_DEG: float = 180.0 / pi  # 180/π
    """弧度到度的换算因子，即 180/π。"""

    @staticmethod
    def deg_to_rad(deg: Any) -> Any:
        """度换算为弧度。

        Args:
            deg: 度数值。

        Returns:
            弧度数值。
        """
        return deg * Angle.DEG_TO_RAD  # type: ignore[no-any-return]

    @staticmethod
    def rad_to_deg(rad: Any) -> Any:
        """弧度换算为度。

        Args:
            rad: 弧度数值。

        Returns:
            度数值。
        """
        return rad * Angle.RAD_TO_DEG  # type: ignore[no-any-return]


__all__ = [
    "Length",
    "Speed",
    "Mass",
    "Force",
    "Moment",
    "Inertia",
    "Pressure",
    "Temperature",
    "Angle",
]
