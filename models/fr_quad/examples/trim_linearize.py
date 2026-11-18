"""用完整路径求部分悬停配平并线性化 fr_quad。

主题：先从单旋翼承重推算悬停指令作为初值，用 TrimSolver 只要求四个旋翼转速的导数
为零（部分配平），再以配平点为工作点做一次线性化，得到 A、B、C、D 矩阵。

运行：

    cd models/fr_quad && just example-trim

预期结果：打印 `motor_cmds`、`motor_rpms` 与 `max |motor_rpms_dot|`（应接近 0），随后
打印四个矩阵的形状；配平失败时脚本抛出带 `trim.stats` 的 RuntimeError。

依赖：配平与线性化走 CasADi 后端，缺失时编译阶段会报错。
约定：位置取世界系 NED，姿态四元数为 scalar-first，速度与角速度在机体系 FRD。
"""

from pathlib import Path

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.runtime.linearize import LinearizationSolver, LinearizationSpec
from fly_ruler_std.runtime.trim import TrimSolver, TrimSpec

from fr_quad import QuadSystem, load_config


def main() -> None:
    """求部分悬停配平，并在配平点线性化得到状态空间矩阵。"""
    # 配平与线性化需要求解器，因此显式选择 CasADi 后端。
    cfg = load_config(Path(__file__).resolve().parent.parent / "config.toml")
    model = fr.runtime.bind(
        fr.compiler.compile(
            fr.compiler.prepare(
                QuadSystem.build("Root", cfg),
                settings=fr.ModelSettings(integrator="rk4", dt=0.01),
            ),
            target=fr.targets.casadi,
        )
    )
    # 把参数默认值读成完整路径到一维数组的映射，便于后续按名字覆盖与回读。
    params: dict[str, float | np.ndarray] = {
        path: np.asarray(value, dtype=float).reshape(-1)
        for path, value in model.p.read(model.p.default(), by="path").items()
    }
    # 悬停高度由地面 NED 下向位置、最低接地点在机体系的 z 偏移与 1 m 余量共同决定。
    # 接地点用机体 FRD，因此 point_body[2] 为正表示机腹下方的起落架。
    flight_position = np.array(
        [
            0.0,
            0.0,
            cfg.ground.ground_down
            - max(contact.point_body[2] for contact in cfg.ground.contacts)
            - 1.0,
        ]
    )
    # #region 05-analysis-1
    # 悬停时四个旋翼均分重量，先从参数取重力加速度再算单旋翼所需推力。
    g0 = float(np.asarray(params["Root.gravity::g0"]).reshape(-1)[0])
    hover_thrust = cfg.mass.mass * g0 / 4.0
    # 用推力到转速的表格反查所需转速；断点按升序存储，np.interp 按单调插值处理。
    hover_rpm = float(
        np.interp(
            hover_thrust,
            cfg.aero.rpm_to_thrust_table,
            cfg.aero.rpm_to_thrust_breakpoints,
        )
    )
    # 再用转速到 PWM 的表格反查 PWM，并仿射归一化到 [-1, 1] 的指令区间。
    hover_pwm = float(
        np.interp(
            hover_rpm, cfg.motor.pwm_to_rpm_table, cfg.motor.pwm_to_rpm_breakpoints
        )
    )
    hover_command = (hover_pwm - cfg.motor.pwm_min) / (
        cfg.motor.pwm_max - cfg.motor.pwm_min
    ) * 2.0 - 1.0
    # #endregion 05-analysis-1
    # 配平固定刚体的位置、速度、姿态与角速度；四元数用 scalar-first 单位元。
    state: dict[str, float | np.ndarray | None] = {
        "Root.rb::pos_ned": flight_position,
        "Root.rb::vel_body": np.zeros(3),
        "Root.rb::quat": np.array([1.0, 0.0, 0.0, 0.0]),
        "Root.rb::omega_body": np.zeros(3),
    }
    inputs: dict[str, float | np.ndarray | None] = {
        "Root::motor_cmds": np.full(4, hover_command),
        "Root::wind_ned": np.zeros(3),
        "Root::sensor_noise": np.zeros(19),
    }
    # #region 05-analysis-2
    # param_value、state_value、input_value 把这三类量钉在给定值；state_derivative
    # 只要求旋翼转速导数为零，因此这是部分配平，刚体状态仍由给定值固定。
    # initial_guess 给出完整初值，objective_weights 抑制输入与导数项的附加代价。
    trim = TrimSolver(
        model,
        TrimSpec(
            param_value=params,
            state_value=state,
            input_value=inputs,
            state_derivative={"Root.rotor::motor_rpms": np.zeros(4)},
            initial_guess={
                "Root.rb::pos_ned": flight_position,
                "Root.rb::vel_body": np.zeros(3),
                "Root.rb::quat": np.array([1.0, 0.0, 0.0, 0.0]),
                "Root.rb::omega_body": np.zeros(3),
                "Root.rotor::motor_rpms": np.full(4, hover_rpm),
                "Root::motor_cmds": np.full(4, hover_command),
                "Root::wind_ned": np.zeros(3),
                "Root::sensor_noise": np.zeros(19),
            },
            objective_weights={"u": 1e-8, "x_dot": 1e-4},
            solver_opts={
                "ipopt.max_iter": 1000,
                "ipopt.tol": 1e-7,
                "ipopt.constr_viol_tol": 1e-7,
            },
        ),
    ).solve(verbose=False)
    # #endregion 05-analysis-2
    # 配平失败时 stats 给出残差与求解器状态，便于定位约束冲突。
    if not trim.success:
        raise RuntimeError(f"partial hover trim failed: {trim.stats}")

    # 按完整路径回读配平结果：指令、转速与状态导数，后一项用于确认配平残差。
    x_by_path = model.x.read(trim.x_opt, by="path")
    u_by_path = model.u.read(trim.u_opt, by="path")
    motor_xdot = model.xdot.read(trim.x_dot_opt, by="path")["Root.rotor::motor_rpms"]
    print("motor_cmds:", np.asarray(u_by_path["Root::motor_cmds"]).reshape(-1))
    print("motor_rpms:", np.asarray(x_by_path["Root.rotor::motor_rpms"]).reshape(-1))
    print("max |motor_rpms_dot|:", float(np.max(np.abs(motor_xdot))))

    # #region 05-analysis-3
    # 工作点直接取自配平结果；x_keys、u_keys、y_keys 选取关注的子集，
    # 这里选取 10 维状态和完整 19 维无噪声反馈，状态子集不含四元数。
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
            x_keys=[
                "Root.rb::vel_body",
                "Root.rb::omega_body",
                "Root.rotor::motor_rpms",
            ],
            u_keys=["Root::motor_cmds"],
            y_keys=["Root::clean_y"],
        ),
    ).solve()
    print(f"A={linear.A.shape}, B={linear.B.shape}")
    print(f"C={linear.C.shape}, D={linear.D.shape}")


# #endregion 05-analysis-3


if __name__ == "__main__":
    main()
