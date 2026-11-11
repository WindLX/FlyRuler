"""以完整信号路径构造配平、线性化规格并检查结果字段。

运行：在仓库根目录执行 ``python packages/fly_ruler/examples/std/solvers.py
[--output 目录]``，本例固定使用 CasADi 目标与 ipopt 求解器。
预期：先打印 TrimSpec 的全部字段与配平结果，再打印线性化规格和 A/B/C/D、
状态变换矩阵 T、采样周期 dt 与维度；一阶系统配平点应为 state=1、command=1，
线性化矩阵为 A=-1、B=1、C=1、D=0。
"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from fly_ruler_core import ModelSettings, OperationContext, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
from fly_ruler_std.runtime.linearize import (
    LinearizationResult,
    LinearizationSolver,
    LinearizationSpec,
)
from fly_ruler_std.runtime.trim import (
    BoundValue,
    ConstraintValue,
    OptionalConstraintValue,
    TrimResult,
    TrimSolver,
    TrimSpec,
)


@fr.block
def FirstOrderPlant() -> None:
    """声明能按目标输出求配平、也能进行局部线性化的一阶系统。"""
    # 状态方程为 state_dot = -gain*state + command，三项单位都是 m/s。
    command = fr.input("command", (1,), unit="m/s")
    state = fr.state("state", (1,), unit="m", description="一阶状态")
    gain = fr.param("gain", default=1.0, unit="1/s")
    fr.output("position", state, unit="m")
    fr.dynamics({state: -gain * state + command})


@fr.system
def FirstOrderSystem() -> None:
    """把植物输入和输出提升为完整系统路径。"""
    # 系统根路径为 Root，配平与线性化都用 Root::command、Root::position 这类全路径。
    command = fr.input("command", (1,), unit="m/s")
    plant = FirstOrderPlant("plant")
    command >> plant.command
    fr.export(position=plant.position)


def run(output: Path) -> None:
    """打印配平与线性化规格字段，并展示两者的求解结果。"""
    # #region 06-analysis-1
    # 配平与线性化都要求可微模型，故固定编译到 CasADi 目标。
    compiler_settings = ModelSettings(integrator="rk4", dt=0.01)
    compiler_context = OperationContext(store=output / "cache")
    model_program = compilation.prepare(
        FirstOrderSystem.build("Root"),
        settings=compiler_settings,
        context=compiler_context,
    )
    model_target = compilation.compile(
        model_program, target=targets.casadi, context=compiler_context
    )
    model = runtime.bind(model_target)

    # #endregion 06-analysis-1
    # None 表示该项自由，配平求解器自行选择输入值。
    free: OptionalConstraintValue = None
    # #region 06-analysis-2
    # 三个别名来自 fly_ruler_std.runtime.trim：必填约束值、边界值与可选约束值。
    command_target: ConstraintValue = 1.0
    command_lower_bound: BoundValue = 0.0
    command_upper_bound: BoundValue = 3.0
    # TrimSpec 用完整路径描述配平条件：state_dot=0 为稳态，输出 position 目标 1.0，
    # command 无固定值只受边界约束；initial_guess 给求解器起点，objective_weights
    # 让状态导数权重远大于输入权重。
    trim_spec = TrimSpec(
        state_derivative={"Root.plant::state": 0.0},
        input_value={"Root::command": free},
        output_value={"Root::position": command_target},
        state_bounds={"Root.plant::state": (0.0, 2.0)},
        input_bounds={"Root::command": (command_lower_bound, command_upper_bound)},
        initial_guess={"Root.plant::state": [0.8], "Root::command": [0.5]},
        objective_weights={"u": 0.01, "x_dot": 1.0},
        solver_name="ipopt",
        solver_opts={"ipopt.print_level": 0, "print_time": False},
    )
    trim_solver = TrimSolver(model, trim_spec)
    # #endregion 06-analysis-2
    # #region 06-analysis-3
    print(
        f"trim spec model_config={trim_spec.model_config}; "
        f"state_value={trim_spec.state_value}; input_value={trim_spec.input_value}; "
        f"output_value={trim_spec.output_value}; param_value={trim_spec.param_value}; "
        f"state_derivative={trim_spec.state_derivative}; "
        f"state_bounds={trim_spec.state_bounds}; "
        f"input_bounds={trim_spec.input_bounds}; "
        f"output_bounds={trim_spec.output_bounds}; "
        f"initial_guess={trim_spec.initial_guess}; "
        f"objective_weights={trim_spec.objective_weights}; "
        f"solver={trim_spec.solver_name}; options={trim_spec.solver_opts}; "
        f"type aliases={command_target!r}, {command_lower_bound!r}, "
        f"{command_upper_bound!r}, optional={free!r}"
    )
    # solve 返回 TrimResult：x_opt/u_opt/y_opt 是配平点，x_dot_opt 是稳态导数，
    # stats 是求解器统计。
    trim_result: TrimResult = trim_solver.solve(verbose=False)
    print(
        f"trim solver model={trim_solver.model.description.name}; "
        f"solver={trim_solver.spec.solver_name}; "
        f"success={trim_result.success}; x={trim_result.x_opt}; "
        f"u={trim_result.u_opt}; y={trim_result.y_opt}; "
        f"xdot={trim_result.x_dot_opt}; stats={trim_result.stats}; "
        f"x_keys={trim_result.x_keys}; u_keys={trim_result.u_keys}; "
        f"y_keys={trim_result.y_keys}"
    )

    # #endregion 06-analysis-3
    # 线性化在配平点附近求 A/B/C/D；工作点直接取上一步的配平结果。
    linear_spec = LinearizationSpec(
        # #region 06-analysis-4
        # x_op/u_op 是工作点，p_override 固定参数；state_mapping 把状态映射到输出。
        x_op={"Root.plant::state": [float(trim_result.x_opt[0])]},
        u_op={"Root::command": [float(trim_result.u_opt[0])]},
        p_override={"Root.plant::gain": [1.0]},
        x_keys=["Root.plant::state"],
        u_keys=["Root::command"],
        y_keys=["Root::position"],
        state_mapping={"Root.plant::state": "Root::position"},
    )
    linear_solver = LinearizationSolver(model, linear_spec)
    # T 是状态变换矩阵，本例提供了 state_mapping 故变换已启用（T=[[1.]]，
    # transformed=True）；dt 是采样周期，单位秒。
    linear_result: LinearizationResult = linear_solver.solve()
    print(
        f"linearize model={linear_solver.model.description.name}; "
        f"spec={linear_solver.spec}; success={linear_result.success}; "
        f"A={linear_result.A}; B={linear_result.B}; C={linear_result.C}; "
        f"D={linear_result.D}; T={linear_result.T}; dt={linear_result.dt}; "
        f"dimensions=({linear_result.num_states}, {linear_result.num_inputs}, "
        f"{linear_result.num_outputs}); x_op={linear_result.x_op}; "
        f"u_op={linear_result.u_op}; y_op={linear_result.y_op}; "
        f"x_dot_op={linear_result.x_dot_op}; x_keys={linear_result.x_keys}; "
        f"u_keys={linear_result.u_keys}; y_keys={linear_result.y_keys}; "
        f"transformed={linear_result.use_state_transform}; "
        f"state_mapping={linear_result.state_mapping}"
    )
    # 末次打印线性化规格字段，用来和上面的结果字段对照。
    print(
        # #endregion 06-analysis-4
        f"linearization spec x_op={linear_spec.x_op}; u_op={linear_spec.u_op}; "
        f"p_override={linear_spec.p_override}; x_keys={linear_spec.x_keys}; "
        f"u_keys={linear_spec.u_keys}; y_keys={linear_spec.y_keys}; "
        f"state_mapping={linear_spec.state_mapping}; result={linear_result!r}"
    )


def main() -> None:
    # 只保留一个可选的缓存目录参数；省略时在临时目录里编译并自动清理。
    parser = argparse.ArgumentParser(
        description="运行 CasADi 配平与线性化，输出 specs 和结果的完整结构字段。"
    )
    parser.add_argument(
        "--output", type=Path, help="编译缓存目录；省略时自动清理临时目录。"
    )
    args = parser.parse_args()
    if args.output is not None:
        args.output.mkdir(parents=True, exist_ok=True)
        run(args.output)
        return
    with TemporaryDirectory(prefix="flyruler-solvers-") as directory:
        run(Path(directory))


if __name__ == "__main__":
    main()
