"""装配重力、四元数刚体和三点地面接触，验证静力支撑结果。"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.blocks.physics import (
    ConstantGravity,
    ConstantGravityConfig,
    GroundContact,
    GroundContactConfig,
    GroundContactPointConfig,
    RigidBody6DOFConfig,
    RigidBody6DOFQuaternion,
    WGS84Gravity,
    WGS84GravityConfig,
    solve_static_ground_pose,
)

MASS_KG = 300.0
G0 = 9.80665


def ground_config() -> GroundContactConfig:
    """创建关于机体中心对称的三点支撑配置。"""

    return GroundContactConfig(
        enabled=True,
        ground_down=0.0,
        friction_velocity_scale=0.1,
        contacts=[
            GroundContactPointConfig(
                name="nose",
                point_body=[2.0, 0.0, 1.0],
                normal_stiffness=4_000.0,
                normal_damping=100.0,
                max_normal_force=10_000.0,
            ),
            GroundContactPointConfig(
                name="main_left",
                point_body=[-1.0, -1.0, 1.0],
                normal_stiffness=4_000.0,
                normal_damping=100.0,
                max_normal_force=10_000.0,
            ),
            GroundContactPointConfig(
                name="main_right",
                point_body=[-1.0, 1.0, 1.0],
                normal_stiffness=4_000.0,
                normal_damping=100.0,
                max_normal_force=10_000.0,
            ),
        ],
    )


@fr.system
def SupportedAircraft() -> None:
    """连结标准物理 Block；刚体输入是合力，接触 Block 独立给出支撑力。"""

    force_body = fr.input("force_body", (3,), unit="N")
    moment_body = fr.input("moment_body", (3,), unit="N*m")
    lla = fr.input("lla", (3,), unit="deg,deg,m")

    constant_gravity = ConstantGravity(
        "constant_gravity",
        ConstantGravityConfig(g0=G0, mass=[MASS_KG]),
    )
    wgs84_gravity = WGS84Gravity("wgs84_gravity", WGS84GravityConfig(mass=[MASS_KG]))
    body = RigidBody6DOFQuaternion(
        "body",
        RigidBody6DOFConfig(
            enable_geodetic_output=False,
            mass=MASS_KG,
            inertia=[
                [250.0, 0.0, 0.0],
                [0.0, 500.0, 0.0],
                [0.0, 0.0, 700.0],
            ],
            inertia_inv=[
                [1.0 / 250.0, 0.0, 0.0],
                [0.0, 1.0 / 500.0, 0.0],
                [0.0, 0.0, 1.0 / 700.0],
            ],
        ),
    )
    gear = GroundContact("gear", ground_config())

    force_body >> body.force_body
    moment_body >> body.moment_body
    lla >> wgs84_gravity.lla
    body.pos_ned_out >> gear.position
    body.vel_body_out >> gear.velocity_body
    body.DCM >> gear.dcm
    body.omega_body_out >> gear.omega_body
    fr.export(
        position_ned=body.pos_ned_out,
        velocity_body=body.vel_body_out,
        quaternion=body.quat_out,
        dcm=body.DCM,
        acceleration_body=body.acceleration_body,
        constant_g_ned=constant_gravity.g_ned,
        wgs84_g_ned=wgs84_gravity.g_ned,
        gear_force_body=gear.force_body,
        gear_moment_body=gear.moment_body,
        normal_forces=gear.normal_forces,
        contact_count=gear.contact_count,
    )


def run_backend[ArrayT](
    backend: str,
    model: fr.CompiledModel[ArrayT],
    output: Path,
) -> None:
    """用静力解初始化完整路径状态，再核对重力、接触与刚体导数。"""

    output.mkdir(parents=True, exist_ok=True)
    config = ground_config()
    weight = MASS_KG * G0
    down, roll, pitch = solve_static_ground_pose(config, weight)
    np.testing.assert_allclose(
        [down, roll, pitch], [-1.0 + weight / 12_000.0, 0.0, 0.0], atol=1e-12
    )
    x = model.x.build(
        {
            "Root.body::pos_ned": [0.0, 0.0, down],
            "Root.body::vel_body": [0.0, 0.0, 0.0],
            "Root.body::quat": [1.0, 0.0, 0.0, 0.0],
            "Root.body::omega_body": [0.0, 0.0, 0.0],
        }
    )
    xd = model.xd.build()
    u = model.u.build(
        {
            "Root::force_body": [0.0, 0.0, 0.0],
            "Root::moment_body": [0.0, 0.0, 0.0],
            "Root::lla": [0.0, 0.0, 0.0],
        }
    )
    p = model.p.default()
    xdot, _, y, _ = model.continuous_fn(0.0, x, xd, u, p)
    derivatives = model.xdot.read(xdot, by="path")
    outputs = model.y.read(y, by="path")

    constant_g = model.to_numpy(outputs["Root::constant_g_ned"]).reshape(-1)
    wgs84_g = model.to_numpy(outputs["Root::wgs84_g_ned"]).reshape(-1)
    gear_force = model.to_numpy(outputs["Root::gear_force_body"]).reshape(-1)
    normal_forces = model.to_numpy(outputs["Root::normal_forces"]).reshape(-1)
    np.testing.assert_allclose(constant_g, [0.0, 0.0, weight], atol=1e-10)
    np.testing.assert_allclose(wgs84_g, [0.0, 0.0, MASS_KG * 9.7803253359], atol=1e-8)
    np.testing.assert_allclose(gear_force, [0.0, 0.0, -weight], atol=1e-8)
    np.testing.assert_allclose(normal_forces.sum(), weight, atol=1e-8)
    np.testing.assert_allclose(
        model.to_numpy(outputs["Root::gear_moment_body"]).reshape(-1),
        np.zeros(3),
        atol=1e-8,
    )
    np.testing.assert_allclose(
        model.to_numpy(outputs["Root::contact_count"]).reshape(-1), [3.0]
    )
    np.testing.assert_allclose(constant_g + gear_force, np.zeros(3), atol=1e-8)
    np.testing.assert_allclose(
        model.to_numpy(derivatives["Root.body::vel_body"]).reshape(-1),
        np.zeros(3),
        atol=1e-12,
    )
    np.testing.assert_allclose(
        model.to_numpy(outputs["Root::dcm"]), np.eye(3), atol=1e-12
    )
    np.testing.assert_allclose(
        model.to_numpy(outputs["Root::position_ned"]).reshape(-1),
        [0.0, 0.0, down],
        atol=1e-12,
    )

    for step in range(3):
        result = model.discrete_fn(step * model.dt, x, xd, u, p)
        x, xd = result.x_next, result.xd_next
    stable_state = model.x.read(x, by="path")
    np.testing.assert_allclose(
        model.to_numpy(stable_state["Root.body::pos_ned"]).reshape(-1),
        [0.0, 0.0, down],
        atol=1e-12,
    )
    np.testing.assert_allclose(
        model.to_numpy(stable_state["Root.body::vel_body"]).reshape(-1),
        np.zeros(3),
        atol=1e-12,
    )
    print(
        f"{backend}：常值/WGS84 重力、四元数刚体、三点接触与静力平衡通过；"
        f"姿态 down={down:.9f} m, roll={roll:.9f} rad, pitch={pitch:.9f} rad"
    )
    print(f"  静态支撑法向力：{normal_forces}; 合重力：{constant_g}")
    print(
        f"  artifact：{model.artifact.path if model.artifact is not None else 'memory'}"
    )
    print(f"  输出目录：{output}")


def run(backend: str, output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    source = SupportedAircraft.build("Root")
    if backend in ("numpy", "all"):
        numpy_output = output / "numpy"
        compiler = fr.Compiler(
            fr.CompilerSpec(
                integrator="rk4",
                dt=0.01,
                artifact_dir=numpy_output / "artifacts",
                cache_policy="rebuild",
            )
        )
        numpy_model = compiler.compile(source, target=fr.targets.numpy)
        run_backend("numpy", numpy_model, numpy_output)
    if backend in ("casadi", "all"):
        casadi_output = output / "casadi"
        compiler = fr.Compiler(
            fr.CompilerSpec(
                integrator="rk4",
                dt=0.01,
                artifact_dir=casadi_output / "artifacts",
                cache_policy="rebuild",
            )
        )
        casadi_model = compiler.compile(source, target=fr.targets.casadi)
        run_backend("casadi", casadi_model, casadi_output)
    if backend in ("jax", "all"):
        jax_output = output / "jax"
        compiler = fr.Compiler(
            fr.CompilerSpec(
                integrator="rk4",
                dt=0.01,
                artifact_dir=jax_output / "artifacts",
                cache_policy="rebuild",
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
    with TemporaryDirectory(prefix="flyruler-physics-blocks-") as directory:
        run(args.backend, Path(directory))


if __name__ == "__main__":
    main()
