"""
FlyRuler 标准单位换算库。

换算因子取自 NIST / ISO 定义。本模块是“对外 SI”约定的显式例外：函数在英制
与 SI 单位之间做显式换算，输入与输出单位由函数名给出。

Python int/float 返回 float；普通实数 Sequence（含规则嵌套序列）返回
float64 NumPy 数组。已有数值数组和 Signal 使用原生算术，保留后端、
形状及微分/符号语义，dtype 服从原生类型提升，不做原地修改。
序列中不接受字符串、符号值或混合后端对象；含 Signal 的序列先显式
构造成 fr.math.vector/matrix。温度方法转换绝对温度，不转换温差。
"""

from __future__ import annotations

from math import pi
from typing import overload

from fly_ruler_core.model.numeric import (
    RealSequence,
    SupportsAdd,
    SupportsDivide,
    SupportsMultiply,
    SupportsSubtract,
    add,
    divide,
    multiply,
    subtract,
)
from fly_ruler_core.runtime import NumpyArray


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
    @overload
    def ft_to_m(ft: float) -> float: ...

    @staticmethod
    @overload
    def ft_to_m(ft: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def ft_to_m[R](ft: SupportsMultiply[R]) -> R: ...

    @staticmethod
    def ft_to_m[R](
        ft: float | RealSequence | SupportsMultiply[R],
    ) -> float | NumpyArray | R:
        """英尺换算为米。

        Args:
            ft: 英尺数值。

        Returns:
            米数值。
        """
        return multiply(ft, Length.FT_TO_M)

    @staticmethod
    @overload
    def m_to_ft(m: float) -> float: ...

    @staticmethod
    @overload
    def m_to_ft(m: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def m_to_ft[R](m: SupportsDivide[R]) -> R: ...

    @staticmethod
    def m_to_ft[R](
        m: float | RealSequence | SupportsDivide[R],
    ) -> float | NumpyArray | R:
        """米换算为英尺。

        Args:
            m: 米数值。

        Returns:
            英尺数值。
        """
        return divide(m, Length.FT_TO_M)

    @staticmethod
    @overload
    def in_to_m(inch: float) -> float: ...

    @staticmethod
    @overload
    def in_to_m(inch: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def in_to_m[R](inch: SupportsMultiply[R]) -> R: ...

    @staticmethod
    def in_to_m[R](
        inch: float | RealSequence | SupportsMultiply[R],
    ) -> float | NumpyArray | R:
        """英寸换算为米。

        Args:
            inch: 英寸数值。

        Returns:
            米数值。
        """
        return multiply(inch, Length.IN_TO_M)

    @staticmethod
    @overload
    def nmi_to_m(nmi: float) -> float: ...

    @staticmethod
    @overload
    def nmi_to_m(nmi: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def nmi_to_m[R](nmi: SupportsMultiply[R]) -> R: ...

    @staticmethod
    def nmi_to_m[R](
        nmi: float | RealSequence | SupportsMultiply[R],
    ) -> float | NumpyArray | R:
        """海里换算为米。

        Args:
            nmi: 海里数值。

        Returns:
            米数值。
        """
        return multiply(nmi, Length.NMI_TO_M)

    @staticmethod
    @overload
    def m_to_nmi(m: float) -> float: ...

    @staticmethod
    @overload
    def m_to_nmi(m: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def m_to_nmi[R](m: SupportsDivide[R]) -> R: ...

    @staticmethod
    def m_to_nmi[R](
        m: float | RealSequence | SupportsDivide[R],
    ) -> float | NumpyArray | R:
        """米换算为海里。

        Args:
            m: 米数值。

        Returns:
            海里数值。
        """
        return divide(m, Length.NMI_TO_M)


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
    @overload
    def kts_to_mps(kts: float) -> float: ...

    @staticmethod
    @overload
    def kts_to_mps(kts: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def kts_to_mps[R](kts: SupportsMultiply[R]) -> R: ...

    @staticmethod
    def kts_to_mps[R](
        kts: float | RealSequence | SupportsMultiply[R],
    ) -> float | NumpyArray | R:
        """节换算为 m/s。

        Args:
            kts: 节数值。

        Returns:
            m/s 数值。
        """
        return multiply(kts, Speed.KTS_TO_MPS)

    @staticmethod
    @overload
    def mps_to_kts(mps: float) -> float: ...

    @staticmethod
    @overload
    def mps_to_kts(mps: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def mps_to_kts[R](mps: SupportsDivide[R]) -> R: ...

    @staticmethod
    def mps_to_kts[R](
        mps: float | RealSequence | SupportsDivide[R],
    ) -> float | NumpyArray | R:
        """m/s 换算为节。

        Args:
            mps: m/s 数值。

        Returns:
            节数值。
        """
        return divide(mps, Speed.KTS_TO_MPS)

    @staticmethod
    @overload
    def fps_to_mps(fps: float) -> float: ...

    @staticmethod
    @overload
    def fps_to_mps(fps: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def fps_to_mps[R](fps: SupportsMultiply[R]) -> R: ...

    @staticmethod
    def fps_to_mps[R](
        fps: float | RealSequence | SupportsMultiply[R],
    ) -> float | NumpyArray | R:
        """ft/s 换算为 m/s。

        Args:
            fps: ft/s 数值。

        Returns:
            m/s 数值。
        """
        return multiply(fps, Speed.FPS_TO_MPS)

    @staticmethod
    @overload
    def mps_to_fps(mps: float) -> float: ...

    @staticmethod
    @overload
    def mps_to_fps(mps: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def mps_to_fps[R](mps: SupportsDivide[R]) -> R: ...

    @staticmethod
    def mps_to_fps[R](
        mps: float | RealSequence | SupportsDivide[R],
    ) -> float | NumpyArray | R:
        """m/s 换算为 ft/s。

        Args:
            mps: m/s 数值。

        Returns:
            ft/s 数值。
        """
        return divide(mps, Speed.FPS_TO_MPS)

    @staticmethod
    @overload
    def kmh_to_mps(kmh: float) -> float: ...

    @staticmethod
    @overload
    def kmh_to_mps(kmh: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def kmh_to_mps[R](kmh: SupportsMultiply[R]) -> R: ...

    @staticmethod
    def kmh_to_mps[R](
        kmh: float | RealSequence | SupportsMultiply[R],
    ) -> float | NumpyArray | R:
        """km/h 换算为 m/s。

        Args:
            kmh: km/h 数值。

        Returns:
            m/s 数值。
        """
        return multiply(kmh, Speed.KMH_TO_MPS)


class Mass:
    """质量单位换算。"""

    # Factors to kg (SI)
    SLUG_TO_KG: float = 14.5939029  # 1 slug defined by weight
    """斯勒格到 kg 的换算因子。"""
    LB_TO_KG: float = 0.45359237  # 1 pound-mass (lbm) -> kg (Exact)
    """磅质量 (lbm) 到 kg 的换算因子，精确值。"""

    @staticmethod
    @overload
    def slug_to_kg(slug: float) -> float: ...

    @staticmethod
    @overload
    def slug_to_kg(slug: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def slug_to_kg[R](slug: SupportsMultiply[R]) -> R: ...

    @staticmethod
    def slug_to_kg[R](
        slug: float | RealSequence | SupportsMultiply[R],
    ) -> float | NumpyArray | R:
        """斯勒格换算为 kg。

        Args:
            slug: 斯勒格数值。

        Returns:
            kg 数值。
        """
        return multiply(slug, Mass.SLUG_TO_KG)

    @staticmethod
    @overload
    def kg_to_slug(kg: float) -> float: ...

    @staticmethod
    @overload
    def kg_to_slug(kg: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def kg_to_slug[R](kg: SupportsDivide[R]) -> R: ...

    @staticmethod
    def kg_to_slug[R](
        kg: float | RealSequence | SupportsDivide[R],
    ) -> float | NumpyArray | R:
        """kg 换算为斯勒格。

        Args:
            kg: kg 数值。

        Returns:
            斯勒格数值。
        """
        return divide(kg, Mass.SLUG_TO_KG)

    @staticmethod
    @overload
    def lbm_to_kg(lbm: float) -> float: ...

    @staticmethod
    @overload
    def lbm_to_kg(lbm: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def lbm_to_kg[R](lbm: SupportsMultiply[R]) -> R: ...

    @staticmethod
    def lbm_to_kg[R](
        lbm: float | RealSequence | SupportsMultiply[R],
    ) -> float | NumpyArray | R:
        """磅质量 (lbm) 换算为 kg。

        Args:
            lbm: 磅质量数值。

        Returns:
            kg 数值。
        """
        return multiply(lbm, Mass.LB_TO_KG)

    @staticmethod
    @overload
    def kg_to_lbm(kg: float) -> float: ...

    @staticmethod
    @overload
    def kg_to_lbm(kg: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def kg_to_lbm[R](kg: SupportsDivide[R]) -> R: ...

    @staticmethod
    def kg_to_lbm[R](
        kg: float | RealSequence | SupportsDivide[R],
    ) -> float | NumpyArray | R:
        """kg 换算为磅质量 (lbm)。

        Args:
            kg: kg 数值。

        Returns:
            磅质量数值。
        """
        return divide(kg, Mass.LB_TO_KG)

    @staticmethod
    @overload
    def weight_lbs_to_mass_slugs(weight_lbs: float) -> float: ...

    @staticmethod
    @overload
    def weight_lbs_to_mass_slugs(weight_lbs: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def weight_lbs_to_mass_slugs[R](weight_lbs: SupportsDivide[R]) -> R: ...

    @staticmethod
    def weight_lbs_to_mass_slugs[R](
        weight_lbs: float | RealSequence | SupportsDivide[R],
    ) -> float | NumpyArray | R:
        """以 lbf 计的重量换算为以 slug 计的质量。

        按 `m [slug] = W [lbf] / g0` 计算，其中 `g0 = 32.1740485564 ft/s²`。

        Args:
            weight_lbs: 以 lbf 计的重量数值。

        Returns:
            质量数值 (slug)。
        """
        return divide(weight_lbs, 32.1740485564)

    @staticmethod
    @overload
    def weight_lbs_to_mass_kg(weight_lbs: float) -> float: ...

    @staticmethod
    @overload
    def weight_lbs_to_mass_kg(weight_lbs: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def weight_lbs_to_mass_kg[R](weight_lbs: SupportsMultiply[R]) -> R: ...

    @staticmethod
    def weight_lbs_to_mass_kg[R](
        weight_lbs: float | RealSequence | SupportsMultiply[R],
    ) -> float | NumpyArray | R:
        """以 lbf 计的重量换算为以 kg 计的质量。

        采用航空常用约定：在标准重力下 1 lbf 重量对应 0.45359237 kg 质量。

        Args:
            weight_lbs: 以 lbf 计的重量数值。

        Returns:
            质量数值 (kg)。
        """
        return multiply(weight_lbs, Mass.LB_TO_KG)


class Force:
    """力单位换算。"""

    # Factors to Newtons (SI)
    LBF_TO_N: float = 4.4482216152605  # Pound-force -> N
    """磅力 (lbf) 到 N 的换算因子。"""

    @staticmethod
    @overload
    def lbf_to_n(lbf: float) -> float: ...

    @staticmethod
    @overload
    def lbf_to_n(lbf: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def lbf_to_n[R](lbf: SupportsMultiply[R]) -> R: ...

    @staticmethod
    def lbf_to_n[R](
        lbf: float | RealSequence | SupportsMultiply[R],
    ) -> float | NumpyArray | R:
        """磅力 (lbf) 换算为 N。

        Args:
            lbf: 磅力数值。

        Returns:
            N 数值。
        """
        return multiply(lbf, Force.LBF_TO_N)

    @staticmethod
    @overload
    def n_to_lbf(n: float) -> float: ...

    @staticmethod
    @overload
    def n_to_lbf(n: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def n_to_lbf[R](n: SupportsDivide[R]) -> R: ...

    @staticmethod
    def n_to_lbf[R](
        n: float | RealSequence | SupportsDivide[R],
    ) -> float | NumpyArray | R:
        """N 换算为磅力 (lbf)。

        Args:
            n: N 数值。

        Returns:
            磅力数值。
        """
        return divide(n, Force.LBF_TO_N)


class Moment:
    """力矩单位换算。"""

    # Factors to Newton-meters (SI)
    LBF_FT_TO_NM: float = 1.3558179483314  # lbf·ft -> N·m
    """磅力英尺 (lbf·ft) 到 N·m 的换算因子。"""

    @staticmethod
    @overload
    def lbf_ft_to_nm(lbf_ft: float) -> float: ...

    @staticmethod
    @overload
    def lbf_ft_to_nm(lbf_ft: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def lbf_ft_to_nm[R](lbf_ft: SupportsMultiply[R]) -> R: ...

    @staticmethod
    def lbf_ft_to_nm[R](
        lbf_ft: float | RealSequence | SupportsMultiply[R],
    ) -> float | NumpyArray | R:
        """磅力英尺 (lbf·ft) 换算为 N·m。

        Args:
            lbf_ft: 磅力英尺数值。

        Returns:
            N·m 数值。
        """
        return multiply(lbf_ft, Moment.LBF_FT_TO_NM)

    @staticmethod
    @overload
    def nm_to_lbf_ft(nm: float) -> float: ...

    @staticmethod
    @overload
    def nm_to_lbf_ft(nm: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def nm_to_lbf_ft[R](nm: SupportsDivide[R]) -> R: ...

    @staticmethod
    def nm_to_lbf_ft[R](
        nm: float | RealSequence | SupportsDivide[R],
    ) -> float | NumpyArray | R:
        """N·m 换算为磅力英尺 (lbf·ft)。

        Args:
            nm: N·m 数值。

        Returns:
            磅力英尺数值。
        """
        return divide(nm, Moment.LBF_FT_TO_NM)


class Inertia:
    """转动惯量单位换算。"""

    # Factors to kg·m² (SI)
    SLUG_FT2_TO_KG_M2: float = 1.3558179483314  # slug·ft² -> kg·m²
    """slug·ft² 到 kg·m² 的换算因子。"""

    @staticmethod
    @overload
    def slug_ft2_to_kg_m2(slug_ft2: float) -> float: ...

    @staticmethod
    @overload
    def slug_ft2_to_kg_m2(slug_ft2: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def slug_ft2_to_kg_m2[R](slug_ft2: SupportsMultiply[R]) -> R: ...

    @staticmethod
    def slug_ft2_to_kg_m2[R](
        slug_ft2: float | RealSequence | SupportsMultiply[R],
    ) -> float | NumpyArray | R:
        """slug·ft² 换算为 kg·m²。

        Args:
            slug_ft2: 以 slug·ft² 计的转动惯量数值。

        Returns:
            以 kg·m² 计的转动惯量数值。
        """
        return multiply(slug_ft2, Inertia.SLUG_FT2_TO_KG_M2)

    @staticmethod
    @overload
    def kg_m2_to_slug_ft2(kg_m2: float) -> float: ...

    @staticmethod
    @overload
    def kg_m2_to_slug_ft2(kg_m2: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def kg_m2_to_slug_ft2[R](kg_m2: SupportsDivide[R]) -> R: ...

    @staticmethod
    def kg_m2_to_slug_ft2[R](
        kg_m2: float | RealSequence | SupportsDivide[R],
    ) -> float | NumpyArray | R:
        """kg·m² 换算为 slug·ft²。

        Args:
            kg_m2: 以 kg·m² 计的转动惯量数值。

        Returns:
            以 slug·ft² 计的转动惯量数值。
        """
        return divide(kg_m2, Inertia.SLUG_FT2_TO_KG_M2)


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
    @overload
    def psf_to_pa(psf: float) -> float: ...

    @staticmethod
    @overload
    def psf_to_pa(psf: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def psf_to_pa[R](psf: SupportsMultiply[R]) -> R: ...

    @staticmethod
    def psf_to_pa[R](
        psf: float | RealSequence | SupportsMultiply[R],
    ) -> float | NumpyArray | R:
        """psf 换算为 Pa。

        Args:
            psf: 以 lb/ft² 计的压力数值。

        Returns:
            Pa 数值。
        """
        return multiply(psf, Pressure.PSF_TO_PA)

    @staticmethod
    @overload
    def pa_to_psf(pa: float) -> float: ...

    @staticmethod
    @overload
    def pa_to_psf(pa: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def pa_to_psf[R](pa: SupportsDivide[R]) -> R: ...

    @staticmethod
    def pa_to_psf[R](
        pa: float | RealSequence | SupportsDivide[R],
    ) -> float | NumpyArray | R:
        """Pa 换算为 psf。

        Args:
            pa: Pa 数值。

        Returns:
            以 lb/ft² 计的压力数值。
        """
        return divide(pa, Pressure.PSF_TO_PA)

    @staticmethod
    @overload
    def inhg_to_pa(inhg: float) -> float: ...

    @staticmethod
    @overload
    def inhg_to_pa(inhg: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def inhg_to_pa[R](inhg: SupportsMultiply[R]) -> R: ...

    @staticmethod
    def inhg_to_pa[R](
        inhg: float | RealSequence | SupportsMultiply[R],
    ) -> float | NumpyArray | R:
        """英寸汞柱 (inHg) 换算为 Pa。

        Args:
            inhg: 以 inHg 计的压力数值。

        Returns:
            Pa 数值。
        """
        return multiply(inhg, Pressure.INHG_TO_PA)

    @staticmethod
    @overload
    def pa_to_inhg(pa: float) -> float: ...

    @staticmethod
    @overload
    def pa_to_inhg(pa: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def pa_to_inhg[R](pa: SupportsDivide[R]) -> R: ...

    @staticmethod
    def pa_to_inhg[R](
        pa: float | RealSequence | SupportsDivide[R],
    ) -> float | NumpyArray | R:
        """Pa 换算为英寸汞柱 (inHg)。

        Args:
            pa: Pa 数值。

        Returns:
            以 inHg 计的压力数值。
        """
        return divide(pa, Pressure.INHG_TO_PA)

    @staticmethod
    @overload
    def psi_to_pa(psi: float) -> float: ...

    @staticmethod
    @overload
    def psi_to_pa(psi: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def psi_to_pa[R](psi: SupportsMultiply[R]) -> R: ...

    @staticmethod
    def psi_to_pa[R](
        psi: float | RealSequence | SupportsMultiply[R],
    ) -> float | NumpyArray | R:
        """psi 换算为 Pa。

        Args:
            psi: 以 lb/in² 计的压力数值。

        Returns:
            Pa 数值。
        """
        return multiply(psi, Pressure.PSI_TO_PA)

    @staticmethod
    @overload
    def pa_to_psi(pa: float) -> float: ...

    @staticmethod
    @overload
    def pa_to_psi(pa: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def pa_to_psi[R](pa: SupportsDivide[R]) -> R: ...

    @staticmethod
    def pa_to_psi[R](
        pa: float | RealSequence | SupportsDivide[R],
    ) -> float | NumpyArray | R:
        """Pa 换算为 psi。

        Args:
            pa: Pa 数值。

        Returns:
            以 lb/in² 计的压力数值。
        """
        return divide(pa, Pressure.PSI_TO_PA)

    @staticmethod
    @overload
    def atm_to_pa(atm: float) -> float: ...

    @staticmethod
    @overload
    def atm_to_pa(atm: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def atm_to_pa[R](atm: SupportsMultiply[R]) -> R: ...

    @staticmethod
    def atm_to_pa[R](
        atm: float | RealSequence | SupportsMultiply[R],
    ) -> float | NumpyArray | R:
        """标准大气压换算为 Pa。

        Args:
            atm: 以标准大气压计的数值。

        Returns:
            Pa 数值。
        """
        return multiply(atm, Pressure.ATM_TO_PA)

    @staticmethod
    @overload
    def pa_to_atm(pa: float) -> float: ...

    @staticmethod
    @overload
    def pa_to_atm(pa: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def pa_to_atm[R](pa: SupportsDivide[R]) -> R: ...

    @staticmethod
    def pa_to_atm[R](
        pa: float | RealSequence | SupportsDivide[R],
    ) -> float | NumpyArray | R:
        """Pa 换算为标准大气压。

        Args:
            pa: Pa 数值。

        Returns:
            以标准大气压计的数值。
        """
        return divide(pa, Pressure.ATM_TO_PA)


class Temperature:
    """温度单位换算，以开尔文为 SI 基准。"""

    @staticmethod
    @overload
    def celsius_to_kelvin(c: float) -> float: ...

    @staticmethod
    @overload
    def celsius_to_kelvin(c: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def celsius_to_kelvin[R](c: SupportsAdd[R]) -> R: ...

    @staticmethod
    def celsius_to_kelvin[R](
        c: float | RealSequence | SupportsAdd[R],
    ) -> float | NumpyArray | R:
        """摄氏度换算为开尔文。

        Args:
            c: 摄氏度数值。

        Returns:
            开尔文数值。
        """
        return add(c, 273.15)

    @staticmethod
    @overload
    def kelvin_to_celsius(k: float) -> float: ...

    @staticmethod
    @overload
    def kelvin_to_celsius(k: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def kelvin_to_celsius[R](k: SupportsSubtract[R]) -> R: ...

    @staticmethod
    def kelvin_to_celsius[R](
        k: float | RealSequence | SupportsSubtract[R],
    ) -> float | NumpyArray | R:
        """开尔文换算为摄氏度。

        Args:
            k: 开尔文数值。

        Returns:
            摄氏度数值。
        """
        return subtract(k, 273.15)

    @staticmethod
    @overload
    def fahrenheit_to_kelvin(f: float) -> float: ...

    @staticmethod
    @overload
    def fahrenheit_to_kelvin(f: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def fahrenheit_to_kelvin[R](
        f: SupportsSubtract[SupportsMultiply[SupportsAdd[R]]],
    ) -> R: ...

    @staticmethod
    def fahrenheit_to_kelvin[R](
        f: float | RealSequence | SupportsSubtract[SupportsMultiply[SupportsAdd[R]]],
    ) -> float | NumpyArray | R:
        """华氏度换算为开尔文。

        Args:
            f: 华氏度数值。

        Returns:
            开尔文数值。
        """
        shifted: float | NumpyArray | SupportsMultiply[SupportsAdd[R]] = subtract(
            f, 32.0
        )
        return shifted * (5.0 / 9.0) + 273.15

    @staticmethod
    @overload
    def kelvin_to_fahrenheit(k: float) -> float: ...

    @staticmethod
    @overload
    def kelvin_to_fahrenheit(k: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def kelvin_to_fahrenheit[R](
        k: SupportsSubtract[SupportsMultiply[SupportsAdd[R]]],
    ) -> R: ...

    @staticmethod
    def kelvin_to_fahrenheit[R](
        k: float | RealSequence | SupportsSubtract[SupportsMultiply[SupportsAdd[R]]],
    ) -> float | NumpyArray | R:
        """开尔文换算为华氏度。

        Args:
            k: 开尔文数值。

        Returns:
            华氏度数值。
        """
        shifted: float | NumpyArray | SupportsMultiply[SupportsAdd[R]] = subtract(
            k, 273.15
        )
        return shifted * 1.8 + 32.0

    @staticmethod
    @overload
    def rankine_to_kelvin(r: float) -> float: ...

    @staticmethod
    @overload
    def rankine_to_kelvin(r: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def rankine_to_kelvin[R](r: SupportsMultiply[R]) -> R: ...

    @staticmethod
    def rankine_to_kelvin[R](
        r: float | RealSequence | SupportsMultiply[R],
    ) -> float | NumpyArray | R:
        """兰氏度换算为开尔文。

        Args:
            r: 兰氏度数值。

        Returns:
            开尔文数值。
        """
        return multiply(r, 5.0 / 9.0)


class Angle:
    """角度单位换算。

    Note:
        本类支持标量、Sequence、原生数组与 Signal；Block 内也可使用
        `fr.math.radians` 与 `fr.math.degrees` 构造角度换算表达式。
    """

    DEG_TO_RAD: float = pi / 180.0  # π/180
    """度到弧度的换算因子，即 π/180。"""
    RAD_TO_DEG: float = 180.0 / pi  # 180/π
    """弧度到度的换算因子，即 180/π。"""

    @staticmethod
    @overload
    def deg_to_rad(deg: float) -> float: ...

    @staticmethod
    @overload
    def deg_to_rad(deg: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def deg_to_rad[R](deg: SupportsMultiply[R]) -> R: ...

    @staticmethod
    def deg_to_rad[R](
        deg: float | RealSequence | SupportsMultiply[R],
    ) -> float | NumpyArray | R:
        """度换算为弧度。

        Args:
            deg: 度数值。

        Returns:
            弧度数值。
        """
        return multiply(deg, Angle.DEG_TO_RAD)

    @staticmethod
    @overload
    def rad_to_deg(rad: float) -> float: ...

    @staticmethod
    @overload
    def rad_to_deg(rad: RealSequence) -> NumpyArray: ...

    @staticmethod
    @overload
    def rad_to_deg[R](rad: SupportsMultiply[R]) -> R: ...

    @staticmethod
    def rad_to_deg[R](
        rad: float | RealSequence | SupportsMultiply[R],
    ) -> float | NumpyArray | R:
        """弧度换算为度。

        Args:
            rad: 弧度数值。

        Returns:
            度数值。
        """
        return multiply(rad, Angle.RAD_TO_DEG)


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
