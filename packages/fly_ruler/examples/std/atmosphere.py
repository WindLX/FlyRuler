"""编译大气 Block，逐字段验证 atmos76 返回的 AtmResult。

运行：``python packages/fly_ruler/examples/std/atmosphere.py
[--backend numpy|casadi|jax|all]``，默认只跑 casadi。
预期：打印「casadi：0 m 与 5000 m 的 AtmResult 八字段验证通过；
rho(0)=1.225000018 kg/m³, p(5000)=54048.262 Pa」以及输出目录。
选择 jax 后端需要 CPU JAX，缺失时在编译阶段报错。

海拔单位是米，几何高度会被库裁剪到 0–11000 m；输出全部为 SI，
密度 kg/m³、压强 Pa、温度 K、声速 m/s，四个比值相对海平面基准且无量纲。
"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from fly_ruler_core import ModelSettings, OperationContext, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
from fly_ruler_core.runtime import RuntimeInstance
from fly_ruler_core.runtime.jax_config import JaxRuntimePolicy, configure_jax_runtime
from fly_ruler_std.libs.atmosphere import AtmResult, atmos76

# 国际标准大气 1976 的海平面基准与空气常数。
# T0 = 288.15 K、p0 = 101325 Pa；rho0 = 1.225 kg/m³ 是 p0/(R·T0) 的公开取整值，
# 与库内由状态方程算出的 1.225000018 kg/m³ 有微小差别，因此断言容差取 1e-7。
T0_K = 288.15
P0_PA = 101_325.0
RHO0_KG_M3 = 1.225
R_AIR_J_KG_K = 287.05287
GAMMA_AIR = 1.4


# @fr.block 声明可复用组件：输入一路几何高度，输出八个大气量。
@fr.block
def StandardAtmosphere() -> None:
    """从几何高度 (m) 生成 SI 大气量与无量纲比值。"""

    # Block 内先声明输入，再调用库函数计算，最后用 fr.output 逐个声明输出。
    # dim=(1,) 表示每个输出都是长度 1 的向量；unit 供上层做单位检查，
    # 无量纲比值不写 unit。
    altitude = fr.input("altitude", (1,), unit="m", description="几何高度")
    # atmos76 接收标量高度（这里取向量第 1 个元素），返回八字段的 NamedTuple：
    # 由对流层温度递减率与静力平衡积分得到压强，再由状态方程得到密度。
    atmosphere: AtmResult = atmos76(altitude[0])
    fr.output("density", atmosphere.density, dim=(1,), unit="kg/m^3")
    fr.output("pressure", atmosphere.pressure, dim=(1,), unit="Pa")
    fr.output("temperature", atmosphere.temperature, dim=(1,), unit="K")
    fr.output("speed_of_sound", atmosphere.speed_of_sound, dim=(1,), unit="m/s")
    fr.output("pressure_ratio", atmosphere.pressure_ratio, dim=(1,))
    fr.output("density_ratio", atmosphere.density_ratio, dim=(1,))
    fr.output("sqrt_density_ratio", atmosphere.sqrt_density_ratio, dim=(1,))
    fr.output("temp_ratio", atmosphere.temp_ratio, dim=(1,))


# 顶层系统把根输入接到组件输入，再把八个输出导出，路径因此带上 Root 前缀。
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
    model: RuntimeInstance[ArrayT], altitude_m: float
) -> dict[str, np.ndarray]:
    # continuous_fn 求某一时刻的导数与输出；大气是纯代数环节，没有状态，
    # 因此 x 与 xd 都取空默认值，结果只从返回值的 y 里读取。
    u = model.u.build({"Root::altitude": [altitude_m]})
    result = model.continuous_fn(
        0.0, model.x.build(), model.xd.build(), u, model.p.default()
    )
    # by="path" 让 read 返回以完整路径为键的字典；to_numpy 把后端数组
    # 统一成 NumPy，下面的断言与打印才能跨后端复用。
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
    model: RuntimeInstance[ArrayT],
    output: Path,
) -> None:
    # 取海平面与 5000 m 两个高度点；后者仍在对流层内，便于核对递减规律。
    output.mkdir(parents=True, exist_ok=True)
    sea_level = evaluate(model, 0.0)
    mid_troposphere = evaluate(model, 5_000.0)
    # 导出的八个字段应与 AtmResult 的字段名一一对应，且都是有限值。
    assert set(sea_level) == set(AtmResult._fields)
    assert set(mid_troposphere) == set(AtmResult._fields)
    assert all(np.isfinite(value).all() for value in sea_level.values())
    assert all(np.isfinite(value).all() for value in mid_troposphere.values())

    # 海平面温度、压强、密度与 1976 标准值一致，容差按各字段量级选取；
    # 密度容差 1e-7 对应 rho0 取整带来的偏差。
    np.testing.assert_allclose(sea_level["temperature"], [T0_K], atol=1e-10)
    np.testing.assert_allclose(sea_level["pressure"], [P0_PA], atol=1e-8)
    np.testing.assert_allclose(sea_level["density"], [RHO0_KG_M3], atol=1e-7)
    # 声速由 a = sqrt(gamma·R·T) 给出；这里用示例自己的常数独立算一遍做交叉验证。
    np.testing.assert_allclose(
        sea_level["speed_of_sound"],
        [np.sqrt(GAMMA_AIR * R_AIR_J_KG_K * T0_K)],
        atol=1e-9,
    )
    # 四个比值都以海平面为基准，海平面处应等于 1。
    for ratio_name in (
        "pressure_ratio",
        "density_ratio",
        "sqrt_density_ratio",
        "temp_ratio",
    ):
        np.testing.assert_allclose(sea_level[ratio_name], [1.0], atol=1e-7)

    # 5000 m 处温度随高度下降，压强比与密度比都落在 (0, 1)。
    assert mid_troposphere["temperature"][0] < sea_level["temperature"][0]
    assert 0.0 < mid_troposphere["pressure_ratio"][0] < 1.0
    assert 0.0 < mid_troposphere["density_ratio"][0] < 1.0
    # 比值字段应完全等于绝对量除以海平面基准，sqrt_density_ratio 是密度比的平方根。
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
    # 同一份系统声明分别编译到三个后端，各自使用独立的 artifact 目录；
    # OperationContext(cache="refresh") 让每次示例都从零编译，便于观察完整编译链路。
    output.mkdir(parents=True, exist_ok=True)
    source = AtmosphereSystem.build("Root")
    if backend in ("numpy", "all"):
        # numpy 后端无额外依赖，因此是默认后端。
        numpy_output = output / "numpy"
        compiler_settings = ModelSettings()
        compiler_context = OperationContext(
            store=numpy_output / "artifacts", cache="refresh"
        )
        numpy_model_program = compilation.prepare(
            source, settings=compiler_settings, context=compiler_context
        )
        numpy_model_target = compilation.compile(
            numpy_model_program, target=targets.numpy, context=compiler_context
        )
        numpy_model = runtime.bind(numpy_model_target)
        run_backend("numpy", numpy_model, numpy_output)
    if backend in ("casadi", "all"):
        # casadi 后端用于符号求导与外部求解器对接，需要可选依赖 CasADi。
        casadi_output = output / "casadi"
        compiler_settings = ModelSettings()
        compiler_context = OperationContext(
            store=casadi_output / "artifacts", cache="refresh"
        )
        casadi_model_program = compilation.prepare(
            source, settings=compiler_settings, context=compiler_context
        )
        casadi_model_target = compilation.compile(
            casadi_model_program, target=targets.casadi, context=compiler_context
        )
        casadi_model = runtime.bind(casadi_model_target)
        run_backend("casadi", casadi_model, casadi_output)
    if backend in ("jax", "all"):
        # jax 后端需要可选依赖 JAX，并要求在 main 中先配置运行策略。
        jax_output = output / "jax"
        compiler_settings = ModelSettings()
        compiler_context = OperationContext(
            store=jax_output / "artifacts", cache="refresh"
        )
        jax_model_program = compilation.prepare(
            source, settings=compiler_settings, context=compiler_context
        )
        jax_model_target = compilation.compile(
            jax_model_program, target=targets.jax, context=compiler_context
        )
        jax_model = runtime.bind(jax_model_target)
        run_backend("jax", jax_model, jax_output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--backend",
        choices=("numpy", "casadi", "jax", "all"),
        default="casadi",
        help="执行后端；all 按 NumPy、CasADi、CPU JAX 顺序运行。",
    )
    parser.add_argument(
        "--output", type=Path, help="保留编译 artifact 的目录；省略时清理临时目录。"
    )
    args = parser.parse_args()
    # JAX 默认关闭 64 位整数与浮点；开启 enable_x64 才能与 NumPy 的双精度结果一致。
    if args.backend == "jax" or args.backend == "all":
        configure_jax_runtime(
            JaxRuntimePolicy(platforms=("cpu",), enable_x64=True, preallocate=False)
        )
    # 未指定 --output 时用临时目录承接编译产物，进程退出后自动清理。
    if args.output is not None:
        run(args.backend, args.output)
        return
    with TemporaryDirectory(prefix="flyruler-atmosphere-") as directory:
        run(args.backend, Path(directory))


if __name__ == "__main__":
    main()
