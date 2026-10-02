"""坐标与导航转换：机体/气动/NED/地理坐标之间的公开函数。"""

from __future__ import annotations

import argparse
import os
from collections.abc import Mapping
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.libs.coordinates import (
    aero_to_body_vel,
    body_to_ned,
    body_vel_to_aero,
    body_vel_to_aero_regularized,
    body_vel_to_flight_path,
    geodetic_to_ned_position,
    horizontal_velocity_direction,
    ned_position_to_geodetic,
    ned_to_body,
)

type BackendName = Literal["numpy", "casadi", "jax"]


@fr.system
def CoordinateFunctions() -> None:
    """NED 采用 north-east-down；姿态四元数 scalar-first 且表示 BODY→NED。

    机体系速度是 [u,v,w] m/s，气动角输出弧度。经纬度以度输入，海拔与
    NED 位移以米输入；WGS-84 的 NED/地理互换是局部切平面近似，参考点避开极区。
    平滑气动角只适用于前飞（本例 u>0），速度接近零时输出连续趋近零角度。
    """
    q_bn = fr.input("q_bn", (4,), description="BODY-FRD 到 NED 的单位四元数")
    vel_ned = fr.input("vel_ned", (3,), unit="m/s")
    vel_ned_zero = fr.input("vel_ned_zero", (3,), unit="m/s")
    vel_body = fr.input("vel_body", (3,), unit="m/s")
    uvw = fr.input("uvw", (3,), unit="m/s", description="机体系 [u, v, w]")
    uvw_zero = fr.input("uvw_zero", (3,), unit="m/s")
    ref_lla = fr.input("ref_lla", (3,), description="参考 [纬度°, 经度°, 高度 m]")
    pos_ned = fr.input("pos_ned", (3,), unit="m")
    lla = fr.input("lla", (3,), description="[纬度°, 经度°, 高度 m]")

    tas, alpha, beta = body_vel_to_aero(uvw)
    reg_tas, reg_alpha, reg_beta = body_vel_to_aero_regularized(uvw)
    zero_reg_tas, zero_reg_alpha, zero_reg_beta = body_vel_to_aero_regularized(uvw_zero)
    recovered_body = aero_to_body_vel(tas, alpha, beta)
    gamma, chi = body_vel_to_flight_path(uvw)
    track = horizontal_velocity_direction(vel_ned)
    geodetic = ned_position_to_geodetic(pos_ned, ref_lla)
    recovered_ned = geodetic_to_ned_position(geodetic, ref_lla)
    geodetic_ned = geodetic_to_ned_position(lla, ref_lla)
    body_velocity = ned_to_body(q_bn, vel_ned)
    ned_velocity = body_to_ned(q_bn, vel_body)
    recovered_velocity = body_to_ned(q_bn, body_velocity)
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
    model: fr.CompiledModel[ArrayT],
    inputs: Mapping[str, np.ndarray],
    names: tuple[str, ...],
) -> dict[str, np.ndarray]:
    build_values: dict[str | fr.VariableInfo, fr.BuildValue[ArrayT]] = {}
    for path, value in inputs.items():
        build_values[path] = value
    u = model.u.build(build_values)
    result = model.continuous_fn(
        0.0, model.x.build(), model.xd.build(), u, model.p.build()
    )
    values = model.y.read(result.y, by="path")
    return {name: model.to_numpy(values[f"Root::{name}"]).reshape(-1) for name in names}


def run(backend: BackendName, output: Path) -> None:
    if backend == "jax":
        os.environ.setdefault("JAX_PLATFORMS", "cpu")
        os.environ.setdefault("JAX_ENABLE_X64", "true")
        os.environ.setdefault("XLA_PYTHON_CLIENT_PREALLOCATE", "false")
        fr.configure_jax_runtime(
            fr.JaxRuntimePolicy(platforms=("cpu",), enable_x64=True, preallocate=False)
        )

    compiler = fr.Compiler(
        fr.CompilerSpec(artifact_dir=output / "cache", cache_policy="rebuild")
    )
    builder = CoordinateFunctions.build("Root")
    yaw = np.deg2rad(30.0)
    q_bn = np.array([np.cos(yaw / 2.0), 0.0, 0.0, np.sin(yaw / 2.0)])
    uvw = np.array([100.0, 5.0, 8.0])
    ref_lla = np.array([45.0, -75.0, 120.0])
    pos_ned = np.array([300.0, -120.0, 50.0])
    vel_ned = np.array([3.0, 4.0, -2.0])
    vel_body = np.array([10.0, -3.0, 1.0])
    lla = np.array([45.001, -74.999, 180.0])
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
    if backend == "numpy":
        numeric = evaluate(
            compiler.compile(builder, target=fr.targets.numpy), inputs, names
        )
    elif backend == "casadi":
        numeric = evaluate(
            compiler.compile(builder, target=fr.targets.casadi), inputs, names
        )
    else:
        numeric = evaluate(
            compiler.compile(builder, target=fr.targets.jax), inputs, names
        )

    expected_tas = np.linalg.norm(uvw)
    expected_alpha = np.arctan2(uvw[2], uvw[0])
    expected_beta = np.arctan2(uvw[1], np.hypot(uvw[0], uvw[2]))
    np.testing.assert_allclose(numeric["tas"], [expected_tas], rtol=1e-12)
    np.testing.assert_allclose(numeric["alpha"], [expected_alpha], rtol=1e-12)
    np.testing.assert_allclose(numeric["beta"], [expected_beta], rtol=1e-12)
    np.testing.assert_allclose(numeric["recovered_body"], uvw, atol=1e-10)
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
    np.testing.assert_allclose(
        numeric["flight_path_angle"],
        [np.arctan2(-uvw[2], np.hypot(uvw[0], uvw[1]))],
        rtol=1e-12,
    )
    np.testing.assert_allclose(
        numeric["track_angle"], [np.arctan2(uvw[1], uvw[0])], rtol=1e-12
    )
    np.testing.assert_allclose(
        numeric["horizontal_direction"],
        vel_ned[:2] / np.linalg.norm(vel_ned[:2]),
        atol=1e-6,
    )
    np.testing.assert_allclose(numeric["zero_horizontal_direction"], [0.0, 0.0])
    np.testing.assert_allclose(numeric["recovered_ned"], pos_ned, atol=1e-8)
    np.testing.assert_allclose(
        numeric["geodetic_ned"],
        [111.1319, 78.8468, -60.0],
        atol=0.2,
    )
    c, s = np.cos(yaw), np.sin(yaw)
    body_to_ned_matrix = np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])
    np.testing.assert_allclose(numeric["body_velocity"], body_to_ned_matrix.T @ vel_ned)
    np.testing.assert_allclose(numeric["ned_velocity"], body_to_ned_matrix @ vel_body)
    np.testing.assert_allclose(numeric["recovered_velocity"], vel_ned, atol=1e-12)

    print(
        f"坐标函数验证通过（{backend}）：气动角、航迹、BODY/NED、WGS-84 局部坐标；"
        f"参考点={ref_lla.tolist()}°/m，NED 位移={pos_ned.tolist()} m"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--backend", choices=("numpy", "casadi", "jax"), default="numpy"
    )
    parser.add_argument("--output", type=Path, help="编译缓存目录；省略时自动清理")
    args = parser.parse_args()
    if args.output is not None:
        args.output.mkdir(parents=True, exist_ok=True)
        run(args.backend, args.output)
        return
    with TemporaryDirectory(prefix="flyruler-coordinates-") as temporary:
        run(args.backend, Path(temporary))


if __name__ == "__main__":
    main()
