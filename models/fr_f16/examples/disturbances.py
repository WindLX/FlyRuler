"""Evaluate F-16 wind, Dryden, sensor-noise and uncertainty inputs."""

from collections.abc import Mapping
from typing import Any, cast

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core import VariableInfo

from fr_f16 import F16Config, F16System, build_initial_state, build_input


def main() -> None:
    cfg = F16Config.default()
    model = fr.Compiler(
        fr.CompilerSpec(backend=fr.backends.numpy, integrator="rk4", dt=0.01)
    ).compile(cast(fr.PyIrBuilder, F16System(cfg, name="Root")))
    x = build_initial_state(model, cfg)
    xd = model.xd.build()
    nominal_u = build_input(model, cfg.initial.control)
    nominal_p = model.p.default()

    parameters = model.p.read(nominal_p, by="path")
    parameters["Root.wind.params::wind_speed"] = np.array([12.0])
    parameters["Root.wind.params::wind_direction"] = np.array([np.deg2rad(35.0)])
    steady_p = model.p.build(cast(Mapping[str | VariableInfo, Any], parameters))

    parameters = model.p.read(nominal_p, by="path")
    parameters["Root.wind.params::wind_speed"] = np.array([12.0])
    parameters["Root.wind.params::wind_direction"] = np.array([np.deg2rad(35.0)])
    parameters["Root.wind.params::turbulence_level"] = np.array([3.0])
    dryden_p = model.p.build(cast(Mapping[str | VariableInfo, Any], parameters))
    dryden_u = build_input(
        model,
        cfg.initial.control,
        dryden_noise=np.array([0.4, -0.2, 0.3, -0.1]),
    )
    dryden_x, _, _, _ = model.discrete_fn(0.0, x, xd, dryden_u, dryden_p)

    sensor_u = build_input(
        model,
        cfg.initial.control,
        sensor_noise=np.linspace(-1.0, 1.0, 23),
    )

    parameters = model.p.read(nominal_p, by="path")
    parameters["Root.mass::mass_unc"] = np.array([0.10])
    parameters["Root.mass::inertia_unc"] = np.array([0.10, 0.0, 0.0, 0.0, 0.0, 0.0])
    parameters["Root.aero::coefficient_unc"] = np.array([0.10, 0.0, 0.0, 0.0, 0.0, 0.0])
    parameters["Root.propulsion::thrust_unc"] = np.array([0.10])
    uncertain_p = model.p.build(cast(Mapping[str | VariableInfo, Any], parameters))

    cases = [
        ("nominal", x, nominal_u, nominal_p),
        ("steady wind", x, nominal_u, steady_p),
        ("Dryden", dryden_x, dryden_u, dryden_p),
        ("sensor noise", x, sensor_u, nominal_p),
        ("uncertainty", x, nominal_u, uncertain_p),
    ]
    for label, case_x, case_u, case_p in cases:
        _, _, y, _ = model.continuous_fn(0.01, case_x, xd, case_u, case_p)
        output = model.y.read(y, by="path")
        print(f"{label}:")
        print("  TAS/mach:", output["Root::tas"], output["Root::mach"])
        print(
            "  steady/gust wind:",
            output["Root::wind_steady"],
            output["Root::wind_gust"],
        )
        print("  mass/thrust:", output["Root::mass"], output["Root::thrust_force"])
        print(
            "  sensor delta norm:",
            np.linalg.norm(output["Root::y"] - output["Root::clean_y"]),
        )


if __name__ == "__main__":
    main()
