"""坐标与导航转换：机体/气动/NED/地理坐标之间的公开函数。

运行：``python packages/fly_ruler/examples/std/coordinates.py
[--backend numpy|casadi|jax]``，默认跑 casadi；jax 需要可选依赖。
预期：打印「坐标函数验证通过（casadi）：气动角、航迹、BODY/NED、WGS-84 局部坐标；
参考点=[45.0, -75.0, 120.0]°/m，NED 位移=[300.0, -120.0, 50.0] m」。

本示例把 ``fly_ruler_std.libs.coordinates`` 的纯函数包成一个 Block，
逐个核对符号约定与数值一致性；未标注单位的字段按 SI，
即速度 m/s、角度 rad、长度 m，经纬度是度。
"""

from __future__ import annotations

import argparse
import os
from collections.abc import Mapping
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

import numpy as np
from fly_ruler_core import ModelSettings, OperationContext, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
from fly_ruler_core.model.description import VariableInfo
from fly_ruler_core.runtime import BuildValue, RuntimeInstance
from fly_ruler_core.runtime.jax_config import JaxRuntimePolicy, configure_jax_runtime
from fly_ruler_std.libs.coordinates import (
    aero_to_body_vel,
    body_to_ned,
    body_vel_to_aero,
    body_vel_to_aero_regularized,
    geodetic_to_ned_position,
    horizontal_velocity_direction,
    ned_position_to_geodetic,
    ned_to_body,
    ned_vel_to_flight_path,
)

# 三个后端共用同一份系统声明，编译目标由命令行选择。
type BackendName = Literal["numpy", "casadi", "jax"]


@fr.system
def CoordinateFunctions() -> None:
    """NED 采用 north-east-down；姿态四元数 scalar-first 且表示 BODY→NED。

    机体系速度是 [u,v,w] m/s，气动角输出弧度。经纬度以度输入，海拔与
    NED 位移以米输入；WGS-84 的 NED/地理互换是局部切平面近似，参考点避开极区。
    平滑气动角只适用于前飞（本例 u>0），速度接近零时输出连续趋近零角度。
    """
    # 所有输入都声明在根作用域，完整路径形如 Root::uvw。
    # q_bn 是 BODY→NED 的单位四元数，分量顺序为 [w, x, y, z]；
    # vel_ned 在 NED 系，vel_body 与 uvw 在机体系（FRD，x 前、y 右、z 下）。
    q_bn = fr.input("q_bn", (4,), description="BODY-FRD 到 NED 的单位四元数")
    vel_ned = fr.input("vel_ned", (3,), unit="m/s")
    vel_ned_zero = fr.input("vel_ned_zero", (3,), unit="m/s")
    vel_body = fr.input("vel_body", (3,), unit="m/s")
    uvw = fr.input("uvw", (3,), unit="m/s", description="机体系 [u, v, w]")
    uvw_zero = fr.input("uvw_zero", (3,), unit="m/s")
    # ref_lla 是 WGS-84 参考点 [纬度°, 经度°, 高度 m]；pos_ned 是相对该点的
    # NED 位移，lla 是同一参考系下的绝对地理坐标，两者共用 ref_lla。
    ref_lla = fr.input("ref_lla", (3,), description="参考 [纬度°, 经度°, 高度 m]")
    pos_ned = fr.input("pos_ned", (3,), unit="m")
    lla = fr.input("lla", (3,), description="[纬度°, 经度°, 高度 m]")

    # 气动角：tas 为真空速 sqrt(u²+v²+w²)，alpha = atan2(w, u)，
    # beta = atan2(v, sqrt(u²+w²))。
    tas, alpha, beta = body_vel_to_aero(uvw)
    # 平滑版本用 smooth_norm 与 smooth_positive 回避零速奇点，代价是引入了
    # 速度尺度参数；它只在前飞 u>0 时可用，本例用 uvw 与 uvw_zero 各测一次。
    reg_tas, reg_alpha, reg_beta = body_vel_to_aero_regularized(uvw)
    zero_reg_tas, zero_reg_alpha, zero_reg_beta = body_vel_to_aero_regularized(uvw_zero)
    # 由 (tas, alpha, beta) 反算机体系速度，用来验证气动角变换可逆。
    recovered_body = aero_to_body_vel(tas, alpha, beta)
    # 航迹必须由 NED 地速计算：向上爬升 gamma 为正，chi 从北向东为正。
    gamma, chi = ned_vel_to_flight_path(vel_ned)
    # 水平速度单位向量；水平分量为零时返回 (0, 0) 并保持连续。
    track = horizontal_velocity_direction(vel_ned)
    # WGS-84 局部切平面近似：NED 位移转经纬高，再反向转回。
    geodetic = ned_position_to_geodetic(pos_ned, ref_lla)
    recovered_ned = geodetic_to_ned_position(geodetic, ref_lla)
    # 把绝对地理坐标 lla 转成相对参考点的 [北, 东, 下] 米数。
    geodetic_ned = geodetic_to_ned_position(lla, ref_lla)
    # ned_to_body 内部取四元数共轭得到 NED→BODY，body_to_ned 直接做 BODY→NED；
    # 两者共用同一个 q_bn，下一行再串联一次以验证往返一致。
    body_velocity = ned_to_body(q_bn, vel_ned)
    ned_velocity = body_to_ned(q_bn, vel_body)
    recovered_velocity = body_to_ned(q_bn, body_velocity)
    # 全部中间量都导出成 Root:: 路径，断言阶段按名字读取。
    # zero_horizontal_direction 内联计算，用于检查零水平速度的返回值。
    fr.export(
        tas=tas,
        alpha=alpha,
        beta=beta,
        recovered_body=recovered_body,
        regularized_tas=reg_tas,
        regularized_alpha=reg_alpha,
        regularized_beta=reg_beta,
        zero_regularized_tas=zero_reg_tas,
        zero_regularized_alpha=zero_reg_alpha,
        zero_regularized_beta=zero_reg_beta,
        flight_path_angle=gamma,
        track_angle=chi,
        horizontal_direction=track,
        zero_horizontal_direction=horizontal_velocity_direction(vel_ned_zero),
        geodetic=geodetic,
        recovered_ned=recovered_ned,
        geodetic_ned=geodetic_ned,
        body_velocity=body_velocity,
        ned_velocity=ned_velocity,
        recovered_velocity=recovered_velocity,
    )


def evaluate[ArrayT](
    model: RuntimeInstance[ArrayT],
    inputs: Mapping[str, np.ndarray],
    names: tuple[str, ...],
) -> dict[str, np.ndarray]:
    # 把 {路径: 数值} 映射整理成 build 需要的字典。
    build_values: dict[str | VariableInfo, BuildValue[ArrayT]] = {}
    for path, value in inputs.items():
        build_values[path] = value
    # 与大气示例相同：纯代数环节没有状态，x 与 xd 取空默认值，
    # p.build() 不带参数即使用声明中的默认参数。
    u = model.u.build(build_values)
    result = model.continuous_fn(
        0.0, model.x.build(), model.xd.build(), u, model.p.build()
    )
    # by="path" 取出以 Root:: 为前缀的结果，再统一转成 NumPy。
    values = model.y.read(result.y, by="path")
    return {name: model.to_numpy(values[f"Root::{name}"]).reshape(-1) for name in names}


def run(backend: BackendName, output: Path) -> None:
    # JAX 需要显式选 CPU 平台并打开 64 位；关闭预分配避免示例占满设备内存。
    if backend == "jax":
        os.environ.setdefault("JAX_PLATFORMS", "cpu")
        os.environ.setdefault("JAX_ENABLE_X64", "true")
        os.environ.setdefault("XLA_PYTHON_CLIENT_PREALLOCATE", "false")
        configure_jax_runtime(
            JaxRuntimePolicy(platforms=("cpu",), enable_x64=True, preallocate=False)
        )

    # OperationContext(cache="refresh") 强制每次重新编译，便于观察完整编译链路。
    compiler_settings = ModelSettings()
    compiler_context = OperationContext(store=output / "cache", cache="refresh")
    declaration = CoordinateFunctions.build("Root")
    # 绕 NED 天向轴偏航 30°：四元数为 [cos(psi/2), 0, 0, sin(psi/2)]，
    # scalar-first 顺序下只改动 w 与 z 两个分量。
    yaw = np.deg2rad(30.0)
    q_bn = np.array([np.cos(yaw / 2.0), 0.0, 0.0, np.sin(yaw / 2.0)])
    # 机体系速度 [前 100, 右 5, 下 8] m/s；正 w 给出正攻角，正 v 给出正侧滑角。
    uvw = np.array([100.0, 5.0, 8.0])
    # 参考点取北纬 45°、西经 75°、海拔 120 m，避开极区以保证切平面近似有效。
    ref_lla = np.array([45.0, -75.0, 120.0])
    # NED 位移 [北 300, 东 -120, 下 50] m。
    pos_ned = np.array([300.0, -120.0, 50.0])
    # NED 速度 [3, 4, -2] m/s：水平分量模长为 5，便于手算水平单位向量。
    vel_ned = np.array([3.0, 4.0, -2.0])
    # 机体系速度 [10, -3, 1] m/s，用于验证 BODY→NED 与反向旋转。
    vel_body = np.array([10.0, -3.0, 1.0])
    # 绝对地理坐标：相对参考点向北 0.001°、向东 0.001°、高度 180 m（比参考点低 60 m）。
    lla = np.array([45.001, -74.999, 180.0])
    # 通过完整路径绑定输入；zero 系列显式给零向量，用于测奇点分支。
    inputs = {
        "Root::q_bn": q_bn,
        "Root::vel_ned": vel_ned,
        "Root::vel_ned_zero": np.zeros(3),
        "Root::vel_body": vel_body,
        "Root::uvw": uvw,
        "Root::uvw_zero": np.zeros(3),
        "Root::ref_lla": ref_lla,
        "Root::pos_ned": pos_ned,
        "Root::lla": lla,
    }
    # 需要读出的导出名。
    names = (
        "tas",
        "alpha",
        "beta",
        "recovered_body",
        "regularized_tas",
        "regularized_alpha",
        "regularized_beta",
        "zero_regularized_tas",
        "zero_regularized_alpha",
        "zero_regularized_beta",
        "flight_path_angle",
        "track_angle",
        "horizontal_direction",
        "zero_horizontal_direction",
        "geodetic",
        "recovered_ned",
        "geodetic_ned",
        "body_velocity",
        "ned_velocity",
        "recovered_velocity",
    )
    # 按后端选择编译目标；三个分支共用同一份 builder 与输入。
    if backend == "numpy":
        numeric = evaluate(
            runtime.bind(
                compilation.compile(
                    compilation.prepare(
                        declaration,
                        settings=compiler_settings,
                        context=compiler_context,
                    ),
                    target=targets.numpy,
                    context=compiler_context,
                )
            ),
            inputs,
            names,
        )
    elif backend == "casadi":
        numeric = evaluate(
            runtime.bind(
                compilation.compile(
                    compilation.prepare(
                        declaration,
                        settings=compiler_settings,
                        context=compiler_context,
                    ),
                    target=targets.casadi,
                    context=compiler_context,
                )
            ),
            inputs,
            names,
        )
    else:
        numeric = evaluate(
            runtime.bind(
                compilation.compile(
                    compilation.prepare(
                        declaration,
                        settings=compiler_settings,
                        context=compiler_context,
                    ),
                    target=targets.jax,
                    context=compiler_context,
                )
            ),
            inputs,
            names,
        )

    # 用 NumPy 独立算一遍期望值，与库函数结果交叉验证。
    expected_tas = np.linalg.norm(uvw)
    expected_alpha = np.arctan2(uvw[2], uvw[0])
    expected_beta = np.arctan2(uvw[1], np.hypot(uvw[0], uvw[2]))
    np.testing.assert_allclose(numeric["tas"], [expected_tas], rtol=1e-12)
    np.testing.assert_allclose(numeric["alpha"], [expected_alpha], rtol=1e-12)
    np.testing.assert_allclose(numeric["beta"], [expected_beta], rtol=1e-12)
    # 气动角反算应还原原始机体系速度。
    np.testing.assert_allclose(numeric["recovered_body"], uvw, atol=1e-10)
    # 前飞输入下平滑函数必须给出有限值，且攻角与常规函数一致到 1e-4 rad。
    regularized = np.concatenate(
        (
            numeric["regularized_tas"],
            numeric["regularized_alpha"],
            numeric["regularized_beta"],
        )
    )
    if not np.isfinite(regularized).all():
        raise AssertionError("平滑气动角函数必须给出有限值")
    if abs(numeric["regularized_alpha"][0] - expected_alpha) > 1e-4:
        raise AssertionError("前飞输入下平滑攻角应接近常规攻角")
    # 零速度处三个平滑输出都保持有限，攻角与侧滑角连续趋近 0。
    zero_regularized = np.concatenate(
        (
            numeric["zero_regularized_tas"],
            numeric["zero_regularized_alpha"],
            numeric["zero_regularized_beta"],
        )
    )
    if not np.isfinite(zero_regularized).all():
        raise AssertionError("零速处平滑气动角函数必须保持有限")
    np.testing.assert_allclose(
        [numeric["zero_regularized_alpha"][0], numeric["zero_regularized_beta"][0]],
        [0.0, 0.0],
        atol=1e-12,
    )
    # NED 中 down=-2 表示爬升；水平速度用 epsilon=1e-3 正则化。
    np.testing.assert_allclose(
        numeric["flight_path_angle"],
        [np.arctan2(-vel_ned[2], np.sqrt(vel_ned[0] ** 2 + vel_ned[1] ** 2 + 1e-6))],
        rtol=1e-12,
    )
    np.testing.assert_allclose(
        numeric["track_angle"], [np.arctan2(vel_ned[1], vel_ned[0])], rtol=1e-12
    )
    # 水平单位向量等于 vel_ned 前两分量除以模长，零水平速度时返回 (0, 0)。
    np.testing.assert_allclose(
        numeric["horizontal_direction"],
        vel_ned[:2] / np.linalg.norm(vel_ned[:2]),
        atol=1e-6,
    )
    np.testing.assert_allclose(numeric["zero_horizontal_direction"], [0.0, 0.0])
    # NED→地理→NED 往返应回到原位移。
    np.testing.assert_allclose(numeric["recovered_ned"], pos_ned, atol=1e-8)
    # lla 相对参考点向北约 111.13 m、向东约 78.85 m、向下 60 m；
    # 容差 0.2 m 来自局部切平面近似。
    np.testing.assert_allclose(
        numeric["geodetic_ned"],
        [111.1319, 78.8468, -60.0],
        atol=0.2,
    )
    # 绕天向轴偏航 psi 的 BODY→NED 旋转矩阵；body_velocity 是 NED→BODY 的结果，
    # 用矩阵转置表示；ned_velocity 是 BODY→NED 的结果，用矩阵本身表示。
    c, s = np.cos(yaw), np.sin(yaw)
    body_to_ned_matrix = np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])
    np.testing.assert_allclose(numeric["body_velocity"], body_to_ned_matrix.T @ vel_ned)
    np.testing.assert_allclose(numeric["ned_velocity"], body_to_ned_matrix @ vel_body)
    # 先转机体系再转回 NED，应还原原速度。
    np.testing.assert_allclose(numeric["recovered_velocity"], vel_ned, atol=1e-12)

    print(
        f"坐标函数验证通过（{backend}）：气动角、航迹、BODY/NED、WGS-84 局部坐标；"
        f"参考点={ref_lla.tolist()}°/m，NED 位移={pos_ned.tolist()} m"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--backend", choices=("numpy", "casadi", "jax"), default="casadi"
    )
    parser.add_argument("--output", type=Path, help="编译缓存目录；省略时自动清理")
    args = parser.parse_args()
    # --output 存在时保留编译缓存，否则用临时目录承接并在退出时清理。
    if args.output is not None:
        args.output.mkdir(parents=True, exist_ok=True)
        run(args.backend, args.output)
        return
    with TemporaryDirectory(prefix="flyruler-coordinates-") as temporary:
        run(args.backend, Path(temporary))


if __name__ == "__main__":
    main()
