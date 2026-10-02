"""刚体与工程数学：矩阵姿态六自由度、旋转/坐标函数、大气和单位换算。

运行：``python packages/fly_ruler/examples/std/rotation_matrix_6dof.py``。
加 ``--output 目录`` 可保留编译产物。
姿态存储为 BODY→NED 行优先旋转矩阵，机体系采用 FRD，导航系采用 NED。
"""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.blocks.physics import (
    GroundContactPoint,
    GroundContactPointConfig,
    RigidBody6DOFConfig,
    RigidBody6DOFMatrix,
)
from fly_ruler_std.libs.atmosphere import atmos76
from fly_ruler_std.libs.coordinates import body_to_ned, body_vel_to_aero
from fly_ruler_std.libs.rotation import Quaternion
from fly_ruler_std.libs.units import Angle, Speed


@fr.system
def RigidBodySystem():
    force = fr.input("force", (3,))
    moment = fr.input("moment", (3,))
    altitude = fr.input("altitude", (1,))
    body_velocity = fr.input("body_velocity", (3,))
    quat = fr.input("quat", (4,))
    ground_down = fr.input("ground_down", (1,))
    body = RigidBody6DOFMatrix(
        "body", RigidBody6DOFConfig(enable_geodetic_output=False)
    )
    gear = GroundContactPoint(
        "gear",
        GroundContactPointConfig(
            name="nose_gear",
            point_body=[1.0, 0.0, 1.0],
            normal_stiffness=100_000.0,
            normal_damping=1_000.0,
            max_normal_force=100_000.0,
        ),
        0.1,
        True,
    )
    force >> body.force_body
    moment >> body.moment_body
    body.pos_ned_out >> gear.position
    body.vel_body_out >> gear.velocity_body
    body.rotation_matrix_out >> gear.dcm
    body.omega_body_out >> gear.omega_body
    ground_down >> gear.ground_down
    true_airspeed, alpha, beta = body_vel_to_aero(body_velocity)
    air = atmos76(altitude[0])
    velocity_ned = body_to_ned(quat, body_velocity)
    rotation_from_quaternion = Quaternion.to_matrix(quat)
    fr.export(
        rotation_matrix=body.rotation_matrix_out,
        euler=body.euler_angles,
        velocity_ned=velocity_ned,
        true_airspeed=true_airspeed,
        alpha=alpha,
        beta=beta,
        density=air.density,
        quaternion_matrix=rotation_from_quaternion,
        gear_normal_force=gear.normal_force,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="编译产物目录；省略时自动清理")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="flyruler-rigid-body-") as temporary:
        artifact_dir = args.output or Path(temporary)
        artifact_dir.mkdir(parents=True, exist_ok=True)
        model: fr.CompiledModel[fr.NumpyArray] = fr.Compiler(
            fr.CompilerSpec(
                integrator="rk4",
                so3_integrator="rkmk",
                dt=0.01,
                artifact_dir=artifact_dir,
                cache_policy="rebuild",
            )
        ).compile(RigidBodySystem.build("RigidBodySystem"), target=fr.targets.numpy)
        x = model.x.build(
            {
                "Root.body::rotation_matrix": np.eye(3),
                "Root.body::pos_ned": np.array([0.0, 0.0, -0.9]),
                "Root.body::omega_body": np.array([0.1, -0.2, 0.3]),
            }
        )
        xd = model.xd.build()
        u = model.u.build(
            {
                "Root::force": np.zeros(3),
                "Root::moment": np.zeros(3),
                "Root::altitude": [1000.0],
                "Root::body_velocity": [1.0, 0.2, 0.1],
                "Root::quat": [1.0, 0.0, 0.0, 0.0],
                "Root::ground_down": [0.0],
            }
        )
        p = model.p.build()
        for step in range(100):
            x, xd, _, _ = model.discrete_fn(step * model.dt, x, xd, u, p)
        rotation_matrix = model.x.read(x, by="path")["Root.body::rotation_matrix"]
        orthogonality_error = np.linalg.norm(
            rotation_matrix.T @ rotation_matrix - np.eye(3)
        )
        print(
            f"姿态正交误差：{orthogonality_error:.3e}；行列式：{np.linalg.det(rotation_matrix):.9f}"
        )

        _, _, output, _ = model.continuous_fn(0.0, x, xd, u, p)
        values = model.y.read(output, by="path")
        normal_force = model.to_numpy(values["Root::gear_normal_force"]).item()
        if normal_force <= 0.0:
            raise RuntimeError("着陆轮穿透地面时应产生正向支撑力")
        print(f"地面接触法向力：{normal_force:.1f} N")
        density = model.to_numpy(values["Root::density"]).item()
        print(f"1000 m 标准大气密度：{density:.6f} kg/m^3")
        radians = Angle.deg_to_rad(180.0)
        knots = Speed.kts_to_mps(100.0)
        print(f"单位换算：180 度={radians:.6f} rad，100 kt={knots:.3f} m/s")
        ned_velocity = model.to_numpy(values["Root::velocity_ned"]).tolist()
        print(f"BODY→NED 速度：{ned_velocity} m/s")
        airspeed = model.to_numpy(values["Root::true_airspeed"]).item()
        alpha = model.to_numpy(values["Root::alpha"]).item()
        beta = model.to_numpy(values["Root::beta"]).item()
        print(f"真空速={airspeed:.3f} m/s，攻角={alpha:.3f} rad，侧滑角={beta:.3f} rad")


if __name__ == "__main__":
    main()
