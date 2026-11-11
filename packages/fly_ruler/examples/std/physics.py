"""装配重力、四元数刚体和三点地面接触，验证静力支撑结果。

运行：``python packages/fly_ruler/examples/std/physics.py
[--backend numpy|casadi|jax|all]``，默认跑 casadi。
预期：先打印「…三点接触与静力平衡通过；姿态 down=-0.754833750 m,
roll=0.000000000 rad, pitch=0.000000000 rad」，再打印三点法向力、合重力、
artifact 路径与输出目录。

单位：质量 kg、力 N、力矩 N·m、长度 m、角度 rad、重力加速度 m/s²。
机体系是 FRD（x 前、y 右、z 下），NED 是 north-east-down，向下为正；
因此 NED 下的重力向量第三个分量为正。
"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from fly_ruler_core import ModelSettings, OperationContext, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
from fly_ruler_core.runtime.instance import RuntimeInstance
from fly_ruler_core.runtime.jax_config import JaxRuntimePolicy, configure_jax_runtime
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

# 300 kg 的机体配标准重力 9.80665 m/s²，重量为 2941.995 N，作为静力平衡的载荷。
MASS_KG = 300.0
G0 = 9.80665


def ground_config() -> GroundContactConfig:
    """创建关于机体中心对称的三点支撑配置。"""

    # enabled 打开接触求解；ground_down = 0 表示地面在 NED 原点所在的水平面；
    # friction_velocity_scale 用 0.1 m/s 的正则化尺度避免零速处摩擦力不连续。
    return GroundContactConfig(
        enabled=True,
        ground_down=0.0,
        friction_velocity_scale=0.1,
        # 三个接触点都在机体系 z = 1 m，即质心下方 1 m；鼻轮在前 2 m，
        # 两个主轮在后 1 m 并左右各 1 m，因此静态姿态是水平的。
        # 每点法向刚度 4000 N/m、阻尼 100 N·s/m，法向力上限 10000 N 用于
        # 限制穿地瞬间的数值冲击；滚动阻力与侧向摩擦系数沿用默认 0.02 与 0.5。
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

    # 三个根输入：机体系合外力与合外力矩，以及 WGS-84 重力所需的地理位置。
    force_body = fr.input("force_body", (3,), unit="N")
    moment_body = fr.input("moment_body", (3,), unit="N*m")
    lla = fr.input("lla", (3,), unit="deg,deg,m")

    # 常值重力按 g0 = 9.80665 m/s² 生成 NED 重力向量 [0, 0, m·g0]。
    constant_gravity = ConstantGravity(
        "constant_gravity",
        ConstantGravityConfig(g0=G0, mass=[MASS_KG]),
    )
    # WGS-84 重力按纬度算当地重力加速度，赤道处约为 9.7803253359 m/s²。
    wgs84_gravity = WGS84Gravity("wgs84_gravity", WGS84GravityConfig(mass=[MASS_KG]))
    # 四元数刚体积分外力与力矩；这里关闭地理输出，位姿只在 NED 中演化。
    # 惯量取对角阵 [250, 500, 700] kg·m²，inertia_inv 必须显式给出其逆。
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
    # 接触 Block 由刚体位姿与速度算出支撑力；本例不把支撑力接回刚体输入，
    # 而是在断言里检查它与重力之和是否为零，即是否处于静力平衡。
    gear = GroundContact("gear", ground_config())

    # 外力、外力矩与地理位置来自根输入；刚体的位姿、速度、姿态与角速度
    # 送给接触 Block。
    force_body >> body.force_body
    moment_body >> body.moment_body
    lla >> wgs84_gravity.lla
    body.pos_ned_out >> gear.position
    body.vel_body_out >> gear.velocity_body
    body.DCM >> gear.dcm
    body.omega_body_out >> gear.omega_body
    # 导出刚体与接触块的关键输出，断言阶段逐项读取。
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
    model: RuntimeInstance[ArrayT],
    output: Path,
) -> None:
    """用静力解初始化完整路径状态，再核对重力、接触与刚体导数。"""

    output.mkdir(parents=True, exist_ok=True)
    # 静力解给出三点支撑在总重量 W 下的下沉量与姿态角。
    config = ground_config()
    weight = MASS_KG * G0
    down, roll, pitch = solve_static_ground_pose(config, weight)
    # 解析解为 down = -1.0 + W/(3k)，其中 3k = 12000 N/m 是三点法向刚度之和；
    # 对称布置使横滚与俯仰为 0。
    np.testing.assert_allclose(
        [down, roll, pitch], [-1.0 + weight / 12_000.0, 0.0, 0.0], atol=1e-12
    )
    # 用静力解初始化状态：位置下沉到 down，速度与角速度为零，姿态为单位四元数。
    x = model.x.build(
        {
            "Root.body::pos_ned": [0.0, 0.0, down],
            "Root.body::vel_body": [0.0, 0.0, 0.0],
            "Root.body::quat": [1.0, 0.0, 0.0, 0.0],
            "Root.body::omega_body": [0.0, 0.0, 0.0],
        }
    )
    # 导数缓冲与根输入都置零，参数取默认值。
    xd = model.xd.build()
    u = model.u.build(
        {
            "Root::force_body": [0.0, 0.0, 0.0],
            "Root::moment_body": [0.0, 0.0, 0.0],
            "Root::lla": [0.0, 0.0, 0.0],
        }
    )
    p = model.p.default()
    # 做一次连续求值，检查 t = 0 时的状态导数与代数输出。
    xdot, _, y, _ = model.continuous_fn(0.0, x, xd, u, p)
    derivatives = model.xdot.read(xdot, by="path")
    outputs = model.y.read(y, by="path")

    # 常值重力在 NED 下是 [0, 0, W]，NED 的 z 向下为正，所以第三个分量为正；
    # WGS-84 重力在纬度 0° 处为 m·9.7803253359 N，方向相同。
    constant_g = model.to_numpy(outputs["Root::constant_g_ned"]).reshape(-1)
    wgs84_g = model.to_numpy(outputs["Root::wgs84_g_ned"]).reshape(-1)
    gear_force = model.to_numpy(outputs["Root::gear_force_body"]).reshape(-1)
    normal_forces = model.to_numpy(outputs["Root::normal_forces"]).reshape(-1)
    np.testing.assert_allclose(constant_g, [0.0, 0.0, weight], atol=1e-10)
    np.testing.assert_allclose(wgs84_g, [0.0, 0.0, MASS_KG * 9.7803253359], atol=1e-8)
    # 接触合反力应正好抵消重力，符号相反；三点法向力之和等于重量。
    np.testing.assert_allclose(gear_force, [0.0, 0.0, -weight], atol=1e-8)
    np.testing.assert_allclose(normal_forces.sum(), weight, atol=1e-8)
    # 对称三点的合力矩为零；三个接触点全部处于接触状态。
    np.testing.assert_allclose(
        model.to_numpy(outputs["Root::gear_moment_body"]).reshape(-1),
        np.zeros(3),
        atol=1e-8,
    )
    np.testing.assert_allclose(
        model.to_numpy(outputs["Root::contact_count"]).reshape(-1), [3.0]
    )
    # 重力与支撑力之和为零，即静力平衡；速度导数为零即加速度为零。
    np.testing.assert_allclose(constant_g + gear_force, np.zeros(3), atol=1e-8)
    np.testing.assert_allclose(
        model.to_numpy(derivatives["Root.body::vel_body"]).reshape(-1),
        np.zeros(3),
        atol=1e-12,
    )
    # 初始姿态为单位四元数，方向余弦矩阵为单位阵，位置停在静力解的 down 处。
    np.testing.assert_allclose(
        model.to_numpy(outputs["Root::dcm"]), np.eye(3), atol=1e-12
    )
    np.testing.assert_allclose(
        model.to_numpy(outputs["Root::position_ned"]).reshape(-1),
        [0.0, 0.0, down],
        atol=1e-12,
    )

    # 用 rk4、dt = 0.01 s 推进三步；平衡点上推进后状态应保持不变。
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
    # 刚体含接触刚度，需要小步长；三个后端都用 rk4 定步长积分，步长 0.01 s，
    # 并且各自使用独立的 artifact 目录与强制重编译策略。
    output.mkdir(parents=True, exist_ok=True)
    source = SupportedAircraft.build("Root")
    if backend in ("numpy", "all"):
        # numpy 后端无额外依赖，因此是默认后端。
        numpy_output = output / "numpy"
        compiler_settings = ModelSettings(integrator="rk4", dt=0.01)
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
        # casadi 后端需要可选依赖 CasADi。
        casadi_output = output / "casadi"
        compiler_settings = ModelSettings(integrator="rk4", dt=0.01)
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
        compiler_settings = ModelSettings(integrator="rk4", dt=0.01)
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
    # JAX 默认关闭 64 位；开启 enable_x64 才能与 NumPy 的双精度结果一致。
    if args.backend == "jax" or args.backend == "all":
        configure_jax_runtime(
            JaxRuntimePolicy(platforms=("cpu",), enable_x64=True, preallocate=False)
        )
    # 未指定 --output 时用临时目录承接编译产物，进程退出后自动清理。
    if args.output is not None:
        run(args.backend, args.output)
        return
    with TemporaryDirectory(prefix="flyruler-physics-blocks-") as directory:
        run(args.backend, Path(directory))


if __name__ == "__main__":
    main()
