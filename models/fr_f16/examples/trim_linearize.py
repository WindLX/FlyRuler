"""用标准 FlyRuler 运行时 API 对 F-16 配平并线性化。

std 的 TrimSolver 和 LinearizationSolver 需要 CasADi 编译的模型。这个
SI/四元数 F-16 示例固定飞行条件，用配平求解让执行机构和 LEF 内部状态一致，
复现了在已知工作点附近线性化而不对完整 6DOF 动力学过度约束的实用流程。

在 models/fr_f16 下运行：

    just example-trim

运行需要 CasADi。预期结果：先打印 trim constrained max |xdot|，量级在 1e-6
以下，再打印 A/B/C/D 四个矩阵的形状，其行列与 x_keys、u_keys、y_keys 的
总维数一致。
"""

from __future__ import annotations

import numpy as np
from fly_ruler_core import ModelSettings, compiler, runtime, targets
from fly_ruler_core.api.types import ModelDeclaration
from fly_ruler_std.runtime.linearize import LinearizationSolver, LinearizationSpec
from fly_ruler_std.runtime.trim import TrimSolver, TrimSpec

from fr_f16 import F16Config, F16System, build_initial_state, build_input


def main() -> None:
    # 固定工作点来自默认配置：初值给出位置、速度与姿态，控制给出配平初猜。
    cfg = F16Config.default()
    builder = F16System.build("Root", cfg)
    # 顶层必须是 ModelDeclaration，下面的求解器才能按完整路径取符号变量。
    if not isinstance(builder, ModelDeclaration):
        raise TypeError("expected top-level F-16 builder")

    # 目标必须选 CasADi；TrimSolver 与 LinearizationSolver 都在符号图上工作。
    model = runtime.bind(
        compiler.compile(
            compiler.prepare(
                builder, settings=ModelSettings(integrator="rk4", dt=0.01)
            ),
            target=targets.casadi,
        )
    )

    # 把扁平初值读成按路径的字典，既作初猜也作参数基准。
    x0 = build_initial_state(model, cfg)
    u0 = build_input(model, cfg.initial.control)
    p0 = model.p.default()
    x_guess = model.x.read(x0, by="path")
    u_guess = model.u.read(u0, by="path")
    p_guess = model.p.read(p0, by="path")

    # TrimSpec 的所有键都是完整路径；未列出的量保持默认或初值。
    trim = TrimSolver(
        model,
        TrimSpec(
            # param_value 用配置里的参数覆盖默认参数，保证配平与仿真同参。
            param_value={
                path: np.asarray(value, dtype=float).reshape(-1)
                for path, value in p_guess.items()
            },
            # state_value 固定位置、速度、姿态与角速度，并把风状态置零。
            state_value={
                "Root.eom::pos_ned": np.asarray(cfg.initial.pos_ned),
                "Root.eom::vel_body": np.asarray(cfg.initial.vel_body),
                "Root.eom::quat": np.asarray(cfg.initial.quat),
                "Root.eom::omega_body": np.zeros(3),
                "Root.wind.dryden::u_gw": np.zeros(1),
                "Root.wind.dryden::v_gw": np.zeros(2),
                "Root.wind.dryden::w_gw": np.zeros(2),
                "Root.wind.dryden::p_gw": np.zeros(1),
                "Root.wind.dryden::q_gw": np.zeros(1),
                "Root.wind.dryden::r_gw": np.zeros(1),
            },
            # input_value 固定控制、扰动与噪声为零，让配平只求解执行机构与 LEF。
            input_value={
                "Root::u": np.asarray(cfg.initial.control),
                "Root::d": np.zeros(4),
                "Root::n": np.zeros(23),
            },
            # 只约束这三条导数，避免对完整 6DOF 动力学过度约束。
            state_derivative={
                "Root.actuator::position": np.zeros(4),
                "Root.lef::lef": np.zeros(1),
                "Root.lef::feedback_state": np.zeros(1),
            },
            # 初猜取自配置初值，减少求解器跳到远端平衡点的可能。
            initial_guess={
                **{
                    path: np.asarray(value, dtype=float).reshape(-1).tolist()
                    for path, value in x_guess.items()
                },
                **{
                    path: np.asarray(value, dtype=float).reshape(-1).tolist()
                    for path, value in u_guess.items()
                },
            },
            # 很小的权重让输入变化与状态导数对目标函数的贡献可以忽略。
            objective_weights={"u": 1e-8, "x_dot": 1e-2},
        ),
    ).solve(verbose=False)
    # 求解失败时直接报错，避免下游线性化建立在无效工作点上。
    if not trim.success:
        raise RuntimeError(f"trim failed: {trim.stats}")
    # 复算被约束的导数，确认残差落在数值零附近。
    xdot_by_path = model.xdot.read(trim.x_dot_opt, by="path")
    constrained_error = max(
        float(np.max(np.abs(np.asarray(xdot_by_path[key], dtype=float))))
        for key in [
            "Root.actuator::position",
            "Root.lef::lef",
            "Root.lef::feedback_state",
        ]
    )
    print(f"trim constrained max |xdot|: {constrained_error:.3e}")

    # 用最优状态与输入构造线性化工作点。
    x_by_path = model.x.read(trim.x_opt, by="path")
    u_by_path = model.u.read(trim.u_opt, by="path")
    # 只保留速度、角速度、作动器与前缘襟翼四组状态，覆盖短周期与舵面动态。
    linear = LinearizationSolver(
        model,
        LinearizationSpec(
            x_op={
                path: np.asarray(value, dtype=float).reshape(-1).tolist()
                for path, value in x_by_path.items()
            },
            u_op={
                path: np.asarray(value, dtype=float).reshape(-1).tolist()
                for path, value in u_by_path.items()
            },
            # x_keys 与 u_keys 决定 A、B 的列数，y_keys 决定 C、D 的行数。
            x_keys=[
                "Root.eom::vel_body",
                "Root.eom::omega_body",
                "Root.actuator::position",
                "Root.lef::lef",
            ],
            u_keys=["Root::u"],
            y_keys=[
                "Root::force_aero",
                "Root::moment_aero",
                "Root::alpha",
                "Root::beta",
            ],
        ),
    ).solve()
    # 打印四个矩阵的形状，便于与 x_keys、u_keys、y_keys 的维数对照。
    print(f"A shape: {linear.A.shape}, B shape: {linear.B.shape}")
    print(f"C shape: {linear.C.shape}, D shape: {linear.D.shape}")


if __name__ == "__main__":
    main()
