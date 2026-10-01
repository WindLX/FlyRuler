"""
Standard Unit Conversion Library for FlyRuler.
Constants based on NIST / ISO definitions.
"""

from __future__ import annotations

from typing import Any


class Length:
    """Length conversions."""

    # Factors to Meters (SI)
    FT_TO_M: float = 0.3048  # Exact
    IN_TO_M: float = 0.0254  # Exact
    NMI_TO_M: float = 1852.0  # Exact (International Nautical Mile)
    MILE_TO_M: float = 1609.344  # Exact (Statute Mile)
    KM_TO_M: float = 1000.0

    @staticmethod
    def ft_to_m(ft: Any) -> Any:
        """Feet -> Meters"""
        return ft * Length.FT_TO_M  # type: ignore[no-any-return]

    @staticmethod
    def m_to_ft(m: Any) -> Any:
        """Meters -> Feet"""
        return m / Length.FT_TO_M  # type: ignore[no-any-return]

    @staticmethod
    def in_to_m(inch: Any) -> Any:
        """Inches -> Meters"""
        return inch * Length.IN_TO_M  # type: ignore[no-any-return]

    @staticmethod
    def nmi_to_m(nmi: Any) -> Any:
        """Nautical Miles -> Meters"""
        return nmi * Length.NMI_TO_M  # type: ignore[no-any-return]

    @staticmethod
    def m_to_nmi(m: Any) -> Any:
        """Meters -> Nautical Miles"""
        return m / Length.NMI_TO_M  # type: ignore[no-any-return]


class Speed:
    """Speed conversions."""

    # Factors to m/s (SI)
    KTS_TO_MPS: float = 1852.0 / 3600.0  # Knots -> m/s
    FPS_TO_MPS: float = 0.3048  # ft/s -> m/s
    KMH_TO_MPS: float = 1000.0 / 3600.0  # km/h -> m/s
    MPH_TO_MPS: float = 1609.344 / 3600.0  # mph -> m/s

    @staticmethod
    def kts_to_mps(kts: Any) -> Any:
        """Knots -> m/s"""
        return kts * Speed.KTS_TO_MPS  # type: ignore[no-any-return]

    @staticmethod
    def mps_to_kts(mps: Any) -> Any:
        """m/s -> Knots"""
        return mps / Speed.KTS_TO_MPS  # type: ignore[no-any-return]

    @staticmethod
    def fps_to_mps(fps: Any) -> Any:
        """ft/s -> m/s"""
        return fps * Speed.FPS_TO_MPS  # type: ignore[no-any-return]

    @staticmethod
    def mps_to_fps(mps: Any) -> Any:
        """m/s -> ft/s"""
        return mps / Speed.FPS_TO_MPS  # type: ignore[no-any-return]

    @staticmethod
    def kmh_to_mps(kmh: Any) -> Any:
        """km/h -> m/s"""
        return kmh * Speed.KMH_TO_MPS  # type: ignore[no-any-return]


class Mass:
    """Mass conversions."""

    # Factors to kg (SI)
    SLUG_TO_KG: float = 14.5939029  # 1 slug defined by weight
    LB_TO_KG: float = 0.45359237  # 1 pound-mass (lbm) -> kg (Exact)

    @staticmethod
    def slug_to_kg(slug: Any) -> Any:
        """Slugs -> kg"""
        return slug * Mass.SLUG_TO_KG  # type: ignore[no-any-return]

    @staticmethod
    def kg_to_slug(kg: Any) -> Any:
        """kg -> Slugs"""
        return kg / Mass.SLUG_TO_KG  # type: ignore[no-any-return]

    @staticmethod
    def lbm_to_kg(lbm: Any) -> Any:
        """Pound-mass (lbm) -> kg"""
        return lbm * Mass.LB_TO_KG  # type: ignore[no-any-return]

    @staticmethod
    def kg_to_lbm(kg: Any) -> Any:
        """kg -> Pound-mass (lbm)"""
        return kg / Mass.LB_TO_KG  # type: ignore[no-any-return]

    @staticmethod
    def weight_lbs_to_mass_slugs(weight_lbs: Any) -> Any:
        """
        Convert Weight (lbf) to Mass (slugs).
        m [slugs] = W [lbs] / g0 [ft/s^2] (32.174)
        """
        return weight_lbs / 32.1740485564  # type: ignore[no-any-return]

    @staticmethod
    def weight_lbs_to_mass_kg(weight_lbs: Any) -> Any:
        """
        Convert Weight (lbf) to Mass (kg).
        Standard aviation practice: Convert W(lbs) to Mass(kg).
        1 lb 'weight' corresponds to 0.45359237 kg mass in standard gravity.
        """
        return weight_lbs * Mass.LB_TO_KG  # type: ignore[no-any-return]


class Force:
    """Force conversions."""

    # Factors to Newtons (SI)
    LBF_TO_N: float = 4.4482216152605  # Pound-force -> N

    @staticmethod
    def lbf_to_n(lbf: Any) -> Any:
        """Pound-force (lbf) -> Newtons"""
        return lbf * Force.LBF_TO_N  # type: ignore[no-any-return]

    @staticmethod
    def n_to_lbf(n: Any) -> Any:
        """Newtons -> Pound-force (lbf)"""
        return n / Force.LBF_TO_N  # type: ignore[no-any-return]


class Moment:
    """Moment (Torque) conversions."""

    # Factors to Newton-meters (SI)
    LBF_FT_TO_NM: float = 1.3558179483314  # lbf·ft -> N·m

    @staticmethod
    def lbf_ft_to_nm(lbf_ft: Any) -> Any:
        """Pound-force feet (lbf·ft) -> Newton-meters (N·m)"""
        return lbf_ft * Moment.LBF_FT_TO_NM  # type: ignore[no-any-return]

    @staticmethod
    def nm_to_lbf_ft(nm: Any) -> Any:
        """Newton-meters (N·m) -> Pound-force feet (lbf·ft)"""
        return nm / Moment.LBF_FT_TO_NM  # type: ignore[no-any-return]


class Inertia:
    """Mass Moment of Inertia conversions."""

    # Factors to kg·m² (SI)
    SLUG_FT2_TO_KG_M2: float = 1.3558179483314  # slug·ft² -> kg·m²

    @staticmethod
    def slug_ft2_to_kg_m2(slug_ft2: Any) -> Any:
        """slug·ft² -> kg·m²"""
        return slug_ft2 * Inertia.SLUG_FT2_TO_KG_M2  # type: ignore[no-any-return]

    @staticmethod
    def kg_m2_to_slug_ft2(kg_m2: Any) -> Any:
        """kg·m² -> slug·ft²"""
        return kg_m2 / Inertia.SLUG_FT2_TO_KG_M2  # type: ignore[no-any-return]


class Pressure:
    """Pressure conversions."""

    # Factors to Pascal (SI, Pa = N/m^2)
    PSF_TO_PA: float = 47.8802589  # lb/ft^2 (psf) -> Pa
    PSI_TO_PA: float = 6894.75729  # lb/in^2 (psi) -> Pa
    INHG_TO_PA: float = 3386.38867  # Inches of Mercury (inHg) -> Pa
    HPA_TO_PA: float = 100.0  # Hectopascal / Millibar -> Pa
    ATM_TO_PA: float = 101325.0

    @staticmethod
    def psf_to_pa(psf: Any) -> Any:
        """lb/ft^2 (psf) -> Pa"""
        return psf * Pressure.PSF_TO_PA  # type: ignore[no-any-return]

    @staticmethod
    def pa_to_psf(pa: Any) -> Any:
        """Pa -> lb/ft^2 (psf)"""
        return pa / Pressure.PSF_TO_PA  # type: ignore[no-any-return]

    @staticmethod
    def inhg_to_pa(inhg: Any) -> Any:
        """inHg -> Pa"""
        return inhg * Pressure.INHG_TO_PA  # type: ignore[no-any-return]

    @staticmethod
    def pa_to_inhg(pa: Any) -> Any:
        """Pa -> inHg"""
        return pa / Pressure.INHG_TO_PA  # type: ignore[no-any-return]

    @staticmethod
    def psi_to_pa(psi: Any) -> Any:
        """lb/in^2 (psi) -> Pa"""
        return psi * Pressure.PSI_TO_PA  # type: ignore[no-any-return]

    @staticmethod
    def pa_to_psi(pa: Any) -> Any:
        """Pa -> lb/in^2 (psi)"""
        return pa / Pressure.PSI_TO_PA  # type: ignore[no-any-return]

    @staticmethod
    def atm_to_pa(atm: Any) -> Any:
        """Atmospheres -> Pa"""
        return atm * Pressure.ATM_TO_PA  # type: ignore[no-any-return]

    @staticmethod
    def pa_to_atm(pa: Any) -> Any:
        """Pa -> Atmospheres"""
        return pa / Pressure.ATM_TO_PA  # type: ignore[no-any-return]


class Temperature:
    """Temperature conversions (SI base: Kelvin)."""

    @staticmethod
    def celsius_to_kelvin(c: Any) -> Any:
        """°C → K"""
        return c + 273.15  # type: ignore[no-any-return]

    @staticmethod
    def kelvin_to_celsius(k: Any) -> Any:
        """K → °C"""
        return k - 273.15  # type: ignore[no-any-return]

    @staticmethod
    def fahrenheit_to_kelvin(f: Any) -> Any:
        """°F → K"""
        return (f - 32.0) * (5.0 / 9.0) + 273.15  # type: ignore[no-any-return]

    @staticmethod
    def kelvin_to_fahrenheit(k: Any) -> Any:
        """K → °F"""
        return (k - 273.15) * 1.8 + 32.0  # type: ignore[no-any-return]

    @staticmethod
    def rankine_to_kelvin(r: Any) -> Any:
        """°R → K"""
        return r * (5.0 / 9.0)  # type: ignore[no-any-return]


class Angle:
    """
    Angle conversions.

    Note: MathNamespace.radians() / degrees() should be preferred for
    vectorized operations in @fr.block contexts. These are useful for
    standalone constant conversion.
    """

    DEG_TO_RAD: float = 0.017453292519943295  # π/180
    RAD_TO_DEG: float = 57.29577951308232  # 180/π

    @staticmethod
    def deg_to_rad(deg: Any) -> Any:
        """Degrees → Radians"""
        return deg * Angle.DEG_TO_RAD  # type: ignore[no-any-return]

    @staticmethod
    def rad_to_deg(rad: Any) -> Any:
        """Radians → Degrees"""
        return rad * Angle.RAD_TO_DEG  # type: ignore[no-any-return]
