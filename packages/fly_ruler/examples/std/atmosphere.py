"""编译大气 Block，逐字段验证 atmos76 返回的 AtmResult。"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.libs.atmosphere import AtmResult, atmos76

T0_K = 288.15
P0_PA = 101_325.0
RHO0_KG_M3 = 1.225
R_AIR_J_KG_K = 287.05287
GAMMA_AIR = 1.4


@fr.block
def StandardAtmosphere() -> None:
    """从几何高度 (m) 生成 SI 大气量与无量纲比值。"""

    altitude = fr.input("altitude", (1,), unit="m", description="几何高度")
    atmosphere: AtmResult = atmos76(altitude[0])
    fr.output("density", atmosphere.density, dim=(1,), unit="kg/m^3")
    fr.output("pressure", atmosphere.pressure, dim=(1,), unit="Pa")
    fr.output("temperature", atmosphere.temperature, dim=(1,), unit="K")
    fr.output("speed_of_sound", atmosphere.speed_of_sound, dim=(1,), unit="m/s")
    fr.output("pressure_ratio", atmosphere.pressure_ratio, dim=(1,))
    fr.output("density_ratio", atmosphere.density_ratio, dim=(1,))
    fr.output("sqrt_density_ratio", atmosphere.sqrt_density_ratio, dim=(1,))
    fr.output("temp_ratio", atmosphere.temp_ratio, dim=(1,))


@fr.system
def AtmosphereSystem() -> None:
    altitude = fr.input("altitude", (1,), unit="m")
    standard_atmosphere = StandardAtmosphere("standard_atmosphere")
    altitude >> standard_atmosphere.altitude
    fr.export(
        density=standard_atmosphere.density,
        pressure=standard_atmosphere.pressure,
        temperature=standard_atmosphere.temperature,
        speed_of_sound=standard_atmosphere.speed_of_sound,
        pressure_ratio=standard_atmosphere.pressure_ratio,
        density_ratio=standard_atmosphere.density_ratio,
        sqrt_density_ratio=standard_atmosphere.sqrt_density_ratio,
        temp_ratio=standard_atmosphere.temp_ratio,
    )


def evaluate[ArrayT](
    model: fr.CompiledModel[ArrayT], altitude_m: float
) -> dict[str, np.ndarray]:
    u = model.u.build({"Root::altitude": [altitude_m]})
    result = model.continuous_fn(
        0.0, model.x.build(), model.xd.build(), u, model.p.default()
    )
    values = model.y.read(result.y, by="path")
    return {
        "density": model.to_numpy(values["Root::density"]).reshape(-1),
        "pressure": model.to_numpy(values["Root::pressure"]).reshape(-1),
        "temperature": model.to_numpy(values["Root::temperature"]).reshape(-1),
        "speed_of_sound": model.to_numpy(values["Root::speed_of_sound"]).reshape(-1),
        "pressure_ratio": model.to_numpy(values["Root::pressure_ratio"]).reshape(-1),
        "density_ratio": model.to_numpy(values["Root::density_ratio"]).reshape(-1),
        "sqrt_density_ratio": model.to_numpy(
            values["Root::sqrt_density_ratio"]
        ).reshape(-1),
        "temp_ratio": model.to_numpy(values["Root::temp_ratio"]).reshape(-1),
    }


def run_backend[ArrayT](
    backend: str,
    model: fr.CompiledModel[ArrayT],
    output: Path,
) -> None:
    output.mkdir(parents=True, exist_ok=True)
    sea_level = evaluate(model, 0.0)
    mid_troposphere = evaluate(model, 5_000.0)
    assert set(sea_level) == set(AtmResult._fields)
    assert set(mid_troposphere) == set(AtmResult._fields)
    assert all(np.isfinite(value).all() for value in sea_level.values())
    assert all(np.isfinite(value).all() for value in mid_troposphere.values())

    np.testing.assert_allclose(sea_level["temperature"], [T0_K], atol=1e-10)
    np.testing.assert_allclose(sea_level["pressure"], [P0_PA], atol=1e-8)
    np.testing.assert_allclose(sea_level["density"], [RHO0_KG_M3], atol=1e-7)
    np.testing.assert_allclose(
        sea_level["speed_of_sound"],
        [np.sqrt(GAMMA_AIR * R_AIR_J_KG_K * T0_K)],
        atol=1e-9,
    )
    for ratio_name in (
        "pressure_ratio",
        "density_ratio",
        "sqrt_density_ratio",
        "temp_ratio",
    ):
        np.testing.assert_allclose(sea_level[ratio_name], [1.0], atol=1e-7)

    assert mid_troposphere["temperature"][0] < sea_level["temperature"][0]
    assert 0.0 < mid_troposphere["pressure_ratio"][0] < 1.0
    assert 0.0 < mid_troposphere["density_ratio"][0] < 1.0
    np.testing.assert_allclose(
        mid_troposphere["pressure_ratio"],
        mid_troposphere["pressure"] / P0_PA,
        atol=1e-12,
    )
    np.testing.assert_allclose(
        mid_troposphere["density_ratio"],
        mid_troposphere["density"] / RHO0_KG_M3,
        atol=1e-12,
    )
    np.testing.assert_allclose(
        mid_troposphere["sqrt_density_ratio"] ** 2,
        mid_troposphere["density_ratio"],
        atol=1e-12,
    )
    np.testing.assert_allclose(
        mid_troposphere["temp_ratio"],
        mid_troposphere["temperature"] / T0_K,
        atol=1e-12,
    )
    print(
        f"{backend}：0 m 与 5000 m 的 AtmResult 八字段验证通过；"
        f"rho(0)={sea_level['density'][0]:.9f} kg/m³, "
        f"p(5000)={mid_troposphere['pressure'][0]:.3f} Pa"
    )
    print(f"  输出目录：{output}")


def run(backend: str, output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    source = AtmosphereSystem.build("Root")
    if backend in ("numpy", "all"):
        numpy_output = output / "numpy"
        compiler = fr.Compiler(
            fr.CompilerSpec(
                artifact_dir=numpy_output / "artifacts", cache_policy="rebuild"
            )
        )
        numpy_model = compiler.compile(source, target=fr.targets.numpy)
        run_backend("numpy", numpy_model, numpy_output)
    if backend in ("casadi", "all"):
        casadi_output = output / "casadi"
        compiler = fr.Compiler(
            fr.CompilerSpec(
                artifact_dir=casadi_output / "artifacts", cache_policy="rebuild"
            )
        )
        casadi_model = compiler.compile(source, target=fr.targets.casadi)
        run_backend("casadi", casadi_model, casadi_output)
    if backend in ("jax", "all"):
        jax_output = output / "jax"
        compiler = fr.Compiler(
            fr.CompilerSpec(
                artifact_dir=jax_output / "artifacts", cache_policy="rebuild"
            )
        )
        jax_model = compiler.compile(source, target=fr.targets.jax)
        run_backend("jax", jax_model, jax_output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--backend",
        choices=("numpy", "casadi", "jax", "all"),
        default="numpy",
        help="执行后端；all 按 NumPy、CasADi、CPU JAX 顺序运行。",
    )
    parser.add_argument(
        "--output", type=Path, help="保留编译 artifact 的目录；省略时清理临时目录。"
    )
    args = parser.parse_args()
    if args.backend == "jax" or args.backend == "all":
        fr.configure_jax_runtime(
            fr.JaxRuntimePolicy(platforms=("cpu",), enable_x64=True, preallocate=False)
        )
    if args.output is not None:
        run(args.backend, args.output)
        return
    with TemporaryDirectory(prefix="flyruler-atmosphere-") as directory:
        run(args.backend, Path(directory))


if __name__ == "__main__":
    main()
