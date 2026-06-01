from typing import Type

import numpy as np
from fly_ruler_core import (
    Block,
    BlockConfig,
    BlockDefinition,
    Interpolator,
    MathBackend,
    Symbol,
    SymbolGroup,
    System,
)
from pydantic import Field

from fly_ruler_std.libs.rotation import Quaternion
from fly_ruler_std.libs.units import Length, Speed

from ..registry import register


class _DrydenConfig(BlockConfig):
    wind_speed_low: float | None = Field(
        None, description="Low altitude wind speed (m/s, overrides default)"
    )
    scale_length_high: float | None = Field(
        None, description="High altitude scale length in meters"
    )
    wing_span: float | None = Field(None, description="Wing span in meters")


@register(category="Wind")
class DrydenTurbulence(Block[_DrydenConfig, Symbol]):
    """
    Dryden Turbulence Model Block.
    Implements MIL-F-8785C Dryden Turbulence Model.
    Dryden 湍流模型 Block。
    实现 MIL-F-8785C Dryden 湍流模型。
    """

    Config = _DrydenConfig

    def __init__(
        self,
        backend: Type[MathBackend[Symbol]],
        name: str = "dryden_turbulence",
        *,
        parent: System,
        config: _DrydenConfig | None = None,
    ):
        super().__init__(
            backend, name=name, parent=parent, config=config or _DrydenConfig()
        )

        # Internal constants
        self.max_height_low = 1000  # feet
        self.min_height_high = 2000  # feet

        self._interpolator = self._get_interpolator()

    @classmethod
    def define(cls, config: _DrydenConfig) -> BlockDefinition:
        bd = (
            BlockDefinition()
            .declare_input(
                "noise",
                dim=(4,),
                unit="dimensionless",
                desc="Band-limited white noise [nu, nv, nw, np]",
            )
            .declare_input("airspeed", dim=(1,), unit="m/s", desc="True airspeed")
            .declare_input("altitude", dim=(1,), unit="m", desc="Altitude")
            .declare_input(
                "wind_direction", dim=(1,), unit="rad", desc="Wind direction"
            )
            .declare_input(
                "turb_prob",
                dim=(1,),
                unit="dimensionless",
                desc="Turbulence probability/intensity",
            )
            .declare_input(
                "quat",
                dim=(4,),
                unit="dimensionless",
                desc="Quaternion (Body to Earth)",
            )
            .declare_output(
                "gust_vel_body",
                dim=(3,),
                unit="m/s",
                desc="Gust velocity in body frame [u, v, w]",
                source="input",
            )
            .declare_output(
                "gust_omega_body",
                dim=(3,),
                unit="rad/s",
                desc="Gust angular velocity in body frame [p, q, r]",
                source="input",
            )
            .declare_state("u_gw", dim=(1,), desc="State for u-gust")
            .declare_state("v_gw", dim=(2,), desc="State for v-gust")
            .declare_state("w_gw", dim=(2,), desc="State for w-gust")
            .declare_state("p_gw", dim=(1,), desc="State for p-gust")
            .declare_state("q_gw", dim=(1,), desc="State for q-gust")
            .declare_state("r_gw", dim=(1,), desc="State for r-gust")
            .declare_param(
                "wind_speed_low",
                dim=(1,),
                unit="m/s",
                desc="Low altitude wind speed",
                default=[config.wind_speed_low]
                if config.wind_speed_low is not None
                else [15.0],
            )
            .declare_param(
                "scale_length_high",
                dim=(1,),
                unit="m",
                desc="High altitude scale length (1750 ft)",
                default=[config.scale_length_high]
                if config.scale_length_high is not None
                else [533.4],
            )
            .declare_param(
                "wing_span",
                dim=(1,),
                unit="m",
                desc="Wing span",
                default=[config.wing_span] if config.wing_span is not None else [10.0],
            )
        )
        return bd

    def _get_interpolator(self) -> Interpolator[Symbol]:
        backend = self.backend

        h_vec = (
            np.array([0.5, 1.75, 3.75, 7.5, 15, 25, 35, 45, 55, 65, 75, 80]) * 1000
        )  # feet
        sigma_vec = np.array(
            [
                [0] * 12,  # No turbulence
                [3.2, 2.2, 1.5, 0, 0, 0, 0, 0, 0, 0, 0, 0],  # ft/sec
                [4.2, 3.6, 3.3, 1.6, 0, 0, 0, 0, 0, 0, 0, 0],
                # Light
                [6.6, 6.9, 7.4, 6.7, 4.6, 2.7, 0.4, 0, 0, 0, 0, 0],
                # Moderate
                [8.6, 9.6, 10.6, 10.1, 8.0, 6.6, 5.0, 4.2, 2.7, 0, 0, 0],
                [11.8, 13.0, 16.0, 15.1, 11.6, 9.7, 8.1, 8.2, 7.9, 4.9, 3.2, 2.1],
                # Severe
                [15.6, 17.6, 23.0, 23.6, 22.1, 20.0, 16.0, 15.1, 12.1, 7.9, 6.2, 5.1],
                [18.7, 21.5, 28.4, 30.2, 30.7, 31.0, 25.2, 23.1, 17.5, 10.7, 8.4, 7.2],
            ]
        ).T  # Shape: (12, 8)
        turb_prob_vec = np.array([0, 1, 2, 3, 4, 5, 6, 7])

        interp = backend.create_interpolator(
            [h_vec, turb_prob_vec],
            sigma_vec,
        )

        return interp

    def _calc_low_alt_params(
        self, alt_ft: Symbol, wind_speed_low_fps: Symbol
    ) -> tuple[Symbol, Symbol, Symbol, Symbol, Symbol, Symbol]:
        backend = self.backend

        # Low altitude scale lengths
        alt_ft_clip = backend.clip(alt_ft, 0, self.max_height_low)
        L_ug = alt_ft_clip / backend.power(0.177 + 0.000823 * alt_ft_clip, 1.2)
        L_vg = L_ug
        L_wg = alt_ft_clip

        # Low altitude intensity
        alt_ft_clip = backend.clip(alt_ft, 0, self.max_height_low)
        low_altitude_intensity = 1 / backend.power(0.177 + 0.000823 * alt_ft_clip, 0.4)
        sigma_wg = backend.vector([0.1 * wind_speed_low_fps])
        sigma_ug = sigma_wg * low_altitude_intensity
        sigma_vg = sigma_ug

        return L_ug, L_vg, L_wg, sigma_ug, sigma_vg, sigma_wg

    def _calc_high_alt_params(
        self,
        alt_ft: Symbol,
        turb_prob: Symbol,
        scale_length_high_ft: Symbol,
    ) -> tuple[Symbol, Symbol, Symbol, Symbol, Symbol, Symbol]:
        backend = self.backend

        # High altitude scale lengths
        L = backend.vector([scale_length_high_ft])

        # High altitude intensity
        interp = self._interpolator
        sigma = interp([alt_ft, turb_prob])

        return L, L, L, sigma, sigma, sigma

    def _velocities_filter(
        self,
        x_u_gw: Symbol,
        x_v_gw: Symbol,
        x_w_gw: Symbol,
        noise: Symbol,
        V: Symbol,
        L_ug: Symbol,
        L_vg: Symbol,
        L_wg: Symbol,
        sigma_ug: Symbol,
        sigma_vg: Symbol,
        sigma_wg: Symbol,
    ) -> tuple[dict[str, Symbol], Symbol, Symbol, Symbol]:
        """计算速度滤波器输出"""
        backend = self.backend

        # V is already in FPS if passed from _compute_core, or MPS?
        # In original code, V was passed as MPS but divided by FPS_TO_MPS inside.
        # Here I will handle unit conversion in _compute_core and pass V in FPS.

        u_gw = sigma_ug * x_u_gw
        v_gw = sigma_vg * x_v_gw[1]
        w_gw = sigma_wg * x_w_gw[1]

        d_ugw = (backend.sqrt((2 * L_ug) / (np.pi * V)) * noise[0] - x_u_gw) / (
            L_ug / V
        )

        d_vgw_0 = (backend.sqrt(L_vg / (np.pi * V)) * noise[1] - x_v_gw[0]) / (L_vg / V)
        d_vgw_1 = (x_v_gw[0] - x_v_gw[1] + d_vgw_0 * L_vg / V * np.sqrt(3)) / (L_vg / V)

        d_wgw_0 = (backend.sqrt(L_wg / (np.pi * V)) * noise[2] - x_w_gw[0]) / (L_wg / V)
        d_wgw_1 = (x_w_gw[0] - x_w_gw[1] + d_wgw_0 * L_wg / V * np.sqrt(3)) / (L_wg / V)

        d_states = {
            "u_gw": d_ugw,
            "v_gw": backend.vector([d_vgw_0, d_vgw_1]),
            "w_gw": backend.vector([d_wgw_0, d_wgw_1]),
        }

        return d_states, u_gw, v_gw, w_gw

    def _angular_rates_filter(
        self,
        x_p_gw: Symbol,
        x_q_gw: Symbol,
        x_r_gw: Symbol,
        noise: Symbol,
        V: Symbol,
        v_gw: Symbol,
        w_gw: Symbol,
        L_wg: Symbol,
        sigma_wg: Symbol,
        wing_span_ft: Symbol,
    ) -> tuple[dict[str, Symbol], Symbol, Symbol, Symbol]:
        """计算角速度滤波器输出"""
        backend = self.backend

        # V in FPS

        p_gw = sigma_wg * x_p_gw
        d_pgw = (
            np.pi
            * V
            / 4
            / wing_span_ft
            * (
                (
                    backend.sqrt(0.8 / V)
                    / (backend.power(L_wg, 1 / 3))
                    * backend.power(np.pi / 4 / wing_span_ft, 1 / 6)
                    * noise[3]
                )
                - x_p_gw
            )
        )

        d_qgw = V * np.pi / 4 / wing_span_ft * (w_gw / V - x_q_gw)
        q_gw = d_qgw

        d_rgw = V * np.pi / 3 / wing_span_ft * (v_gw / V - x_r_gw)
        r_gw = d_rgw

        d_states = {
            "p_gw": d_pgw,
            "q_gw": d_qgw,
            "r_gw": d_rgw,
        }

        return d_states, p_gw, q_gw, r_gw

    def _compute_core(
        self,
        x: SymbolGroup,
        u: SymbolGroup,
        p: SymbolGroup,
    ) -> tuple[SymbolGroup, Symbol, Symbol]:
        backend = self.backend

        # Extract inputs
        noise = u["noise"]
        V_mps = u["airspeed"]
        alt_m = u["altitude"]
        wind_dir = u["wind_dir"]
        turb_prob = u["turb_prob"]
        quat = u["quat"]

        # Extract params
        wind_speed_low_mps = p["wind_speed_low"]
        scale_length_high_m = p["scale_length_high"]
        wing_span_m = p["wing_span"]

        # Conversions
        alt_ft = Length.m_to_ft(alt_m)
        V_fps = Speed.mps_to_fps(V_mps)
        wind_speed_low_fps = Speed.mps_to_fps(wind_speed_low_mps)
        scale_length_high_ft = Length.m_to_ft(scale_length_high_m)
        wing_span_ft = Length.m_to_ft(wing_span_m)

        # Calculate low and high altitude parameters
        L_ug_low, L_vg_low, L_wg_low, sigma_ug_low, sigma_vg_low, sigma_wg_low = (
            self._calc_low_alt_params(alt_ft, wind_speed_low_fps)
        )
        L_ug_high, L_vg_high, L_wg_high, sigma_ug_high, sigma_vg_high, sigma_wg_high = (
            self._calc_high_alt_params(alt_ft, turb_prob, scale_length_high_ft)
        )

        # Low altitude calculation
        d_states_low, u_gw_low, v_gw_low, w_gw_low = self._velocities_filter(
            x["u_gw"],
            x["v_gw"],
            x["w_gw"],
            noise,
            V_fps,
            L_ug_low,
            L_vg_low,
            L_wg_low,
            sigma_ug_low,
            sigma_vg_low,
            sigma_wg_low,
        )
        d_states_pqr_low, p_gw_low, q_gw_low, r_gw_low = self._angular_rates_filter(
            x["p_gw"],
            x["q_gw"],
            x["r_gw"],
            noise,
            V_fps,
            v_gw_low,
            w_gw_low,
            L_wg_low,
            sigma_wg_low,
            wing_span_ft,
        )

        # Rotate low altitude gusts
        gust_wind_low = backend.vector([u_gw_low, v_gw_low, w_gw_low])
        cos_dir = backend.cos(wind_dir)
        sin_dir = backend.sin(wind_dir)
        R_wind_to_earth = backend.matrix(
            [[cos_dir, -sin_dir, 0], [sin_dir, cos_dir, 0], [0, 0, 1]]
        )
        gust_earth_low = backend.matmul(R_wind_to_earth, gust_wind_low)
        gust_body_low = Quaternion.rotate_vector(backend, quat, gust_earth_low)

        # High altitude calculation
        d_states_high, u_gw_high, v_gw_high, w_gw_high = self._velocities_filter(
            x["u_gw"],
            x["v_gw"],
            x["w_gw"],
            noise,
            V_fps,
            L_ug_high,
            L_vg_high,
            L_wg_high,
            sigma_ug_high,
            sigma_vg_high,
            sigma_wg_high,
        )
        d_states_pqr_high, p_gw_high, q_gw_high, r_gw_high = self._angular_rates_filter(
            x["p_gw"],
            x["q_gw"],
            x["r_gw"],
            noise,
            V_fps,
            v_gw_high,
            w_gw_high,
            L_wg_high,
            sigma_wg_high,
            wing_span_ft,
        )

        # High altitude gusts are isotropic
        gust_body_high = backend.vector([u_gw_high, v_gw_high, w_gw_high])

        # Interpolation
        alpha = backend.clip(
            (alt_ft - self.max_height_low)
            / (self.min_height_high - self.max_height_low),
            0,
            1,
        )

        # Combine derivatives
        d_states = {}
        for key in d_states_low:
            d_states[key] = d_states_low[key] * (1 - alpha) + d_states_high[key] * alpha
        for key in d_states_pqr_low:
            d_states[key] = (
                d_states_pqr_low[key] * (1 - alpha) + d_states_pqr_high[key] * alpha
            )

        # Combine outputs
        gust_body = gust_body_low * (1 - alpha) + gust_body_high * alpha
        p_gw = p_gw_low * (1 - alpha) + p_gw_high * alpha
        q_gw = q_gw_low * (1 - alpha) + q_gw_high * alpha
        r_gw = r_gw_low * (1 - alpha) + r_gw_high * alpha
        gust_omega = backend.vector([p_gw, q_gw, r_gw])

        # Handle turbulence off case
        is_turb_off = turb_prob <= 1e-3

        for key in d_states:
            d_states[key] = backend.if_else(
                is_turb_off, backend.zeros_like(d_states[key]), d_states[key]
            )

        gust_body = backend.if_else(
            is_turb_off, backend.zeros_like(gust_body), gust_body
        )
        gust_omega = backend.if_else(
            is_turb_off, backend.zeros_like(gust_omega), gust_omega
        )

        return SymbolGroup(d_states), Speed.fps_to_mps(gust_body), gust_omega

    def compute_derivatives(
        self,
        t: Symbol,
        x: SymbolGroup,
        xd: SymbolGroup,
        u: SymbolGroup,
        p: SymbolGroup,
    ) -> SymbolGroup:
        d_states, _, _ = self._compute_core(x, u, p)
        return d_states

    def compute_input_dep_outputs(
        self,
        t: Symbol,
        x: SymbolGroup,
        xd: SymbolGroup,
        u: SymbolGroup,
        p: SymbolGroup,
    ) -> SymbolGroup:
        _, gust_vel, gust_omega = self._compute_core(x, u, p)
        return SymbolGroup(
            gust_vel_body=gust_vel,
            gust_omega_body=gust_omega,
        )
