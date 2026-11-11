"""刚体与工程数学：矩阵姿态六自由度、旋转/坐标函数、大气和单位换算。

运行：``python packages/fly_ruler/examples/std/rotation_matrix_6dof.py``。
加 ``--output 目录`` 可保留编译产物。
姿态存储为 BODY→NED 行优先旋转矩阵，机体系采用 FRD，导航系采用 NED。
预期：自由推进 100 步后打印姿态正交误差与行列式，再打印地面法向力、1000 m
标准大气密度、角度与速度换算、BODY→NED 速度以及攻角/侧滑角。正交误差应在
1e-6 量级以下，行列式接近 1，法向力为正。
"""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from fly_ruler_core import ModelSettings, OperationContext, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
from fly_ruler_core.runtime.instance import CasadiModel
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


# #region 04-physics-1
@fr.system
def RigidBodySystem():
    # 输入分为力、力矩、高度、机体系速度、姿态四元数与地面 Down 坐标六组。
    force = fr.input("force", (3,))
    moment = fr.input("moment", (3,))
    altitude = fr.input("altitude", (1,))
    body_velocity = fr.input("body_velocity", (3,))
    quat = fr.input("quat", (4,))
    ground_down = fr.input("ground_down", (1,))
    # enable_geodetic_output=False 关闭大地坐标输出，只保留 NED 位置，减少状态量。
    body = RigidBody6DOFMatrix(
        "body", RigidBody6DOFConfig(enable_geodetic_output=False)
    )
    # 第一个参数 gear 是组件名；接触点在 FRD 机体系下位于 [1, 0, 1] m，
    # 法向刚度 1e5 N/m、阻尼 1e3、法向力上限 1e5 N。
    # 末尾的 0.1 是摩擦速度正则化尺度（m/s），True 表示启用该接触点。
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
    # #endregion 04-physics-1
    # #region 04-physics-2
    # 刚体把位置、速度、姿态矩阵和角速度接到接触点，接触点再算支撑力与力矩。
    force >> body.force_body
    moment >> body.moment_body
    body.pos_ned_out >> gear.position
    body.vel_body_out >> gear.velocity_body
    body.rotation_matrix_out >> gear.dcm
    body.omega_body_out >> gear.omega_body
    ground_down >> gear.ground_down
    # 真空速、攻角与侧滑角由 BODY 系速度换算得到。
    true_airspeed, alpha, beta = body_vel_to_aero(body_velocity)
    # atmos76 用高度给出标准大气密度，单位 kg/m^3。
    air = atmos76(altitude[0])
    # body_to_ned 用姿态四元数把机体系速度旋到 NED。
    velocity_ned = body_to_ned(quat, body_velocity)
    # 再从四元数重建旋转矩阵，用来和状态里积分的矩阵对照。
    rotation_from_quaternion = Quaternion.to_matrix(quat)
    # 导出姿态、气动、大气与起落架输出，便于一次性检查各库函数。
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


# #endregion 04-physics-2


def main() -> None:
    # 省略 --output 时用临时目录，退出即清理编译产物。
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="编译产物目录；省略时自动清理")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="flyruler-rigid-body-") as temporary:
        artifact_dir = args.output or Path(temporary)
        artifact_dir.mkdir(parents=True, exist_ok=True)
        model_program = compilation.prepare(
            RigidBodySystem.build("RigidBodySystem"),
            settings=ModelSettings(integrator="rk4", so3_integrator="rkmk", dt=0.01),
            context=OperationContext(store=artifact_dir, cache="refresh"),
        )
        model_target = compilation.compile(
            model_program,
            target=targets.casadi,
            context=OperationContext(store=artifact_dir, cache="refresh"),
        )
        model: CasadiModel = runtime.bind(model_target)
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
        # #region 04-physics-3
        # 零力零力矩下自由推进 100 步，只用角速度让姿态矩阵演化。
        for step in range(100):
            x, xd, _, _ = model.discrete_fn(step * model.dt, x, xd, u, p)
        # 按完整路径取回 BODY→NED 姿态矩阵。
        rotation_matrix = model.to_numpy(
            model.x.read(x, by="path")["Root.body::rotation_matrix"]
        )
        # 正交误差用 R^T R - I 的 Frobenius 范数衡量，数值积分不应破坏正交性。
        orthogonality_error = np.linalg.norm(
            rotation_matrix.T @ rotation_matrix - np.eye(3)
        )
        print(
            f"姿态正交误差：{orthogonality_error:.3e}；行列式：{np.linalg.det(rotation_matrix):.9f}"
        )
        # #endregion 04-physics-3

        # 在末态单独调一次连续函数，只为取输出而不继续推进状态。
        _, _, output, _ = model.continuous_fn(0.0, x, xd, u, p)
        # 输出按完整路径分类，下面逐项取标量。
        values = model.y.read(output, by="path")
        # 接触点在质心下方 1 m，而质心 NED 高度只有 0.9 m，故接触点已穿入地面
        # 约 0.1 m，应产生正向支撑力，法向力非正说明接触模型方向算错。
        normal_force = model.to_numpy(values["Root::gear_normal_force"]).item()
        if normal_force <= 0.0:
            raise RuntimeError("着陆轮穿透地面时应产生正向支撑力")
        print(f"地面接触法向力：{normal_force:.1f} N")
        # 1000 m 高度标准大气密度约 1.11 kg/m^3。
        density = model.to_numpy(values["Root::density"]).item()
        print(f"1000 m 标准大气密度：{density:.6f} kg/m^3")
        # Angle 与 Speed 提供常用单位换算的静态方法。
        radians = Angle.deg_to_rad(180.0)
        knots = Speed.kts_to_mps(100.0)
        print(f"单位换算：180 度={radians:.6f} rad，100 kt={knots:.3f} m/s")
        ned_velocity = model.to_numpy(values["Root::velocity_ned"]).tolist()
        # 打印 NED 速度与气动角，检查坐标变换的方向是否正确。
        print(f"BODY→NED 速度：{ned_velocity} m/s")
        airspeed = model.to_numpy(values["Root::true_airspeed"]).item()
        alpha = model.to_numpy(values["Root::alpha"]).item()
        beta = model.to_numpy(values["Root::beta"]).item()
        print(f"真空速={airspeed:.3f} m/s，攻角={alpha:.3f} rad，侧滑角={beta:.3f} rad")


if __name__ == "__main__":
    main()
