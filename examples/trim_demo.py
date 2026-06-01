from fly_ruler_core import Compiler, CompilerSpec, System

from fly_ruler_std.backends import CasADiBackend
from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.integrator import EulerIntegrator
from fly_ruler_std.runtime.trim import TrimSolver, TrimSpec

if __name__ == "__main__":
    # 1. 构建 & 编译 CasADi 模型
    system = System(CasADiBackend, name="demo")
    ss = system.add_block(
        StateSpace, name="ss", config=StateSpace.Config(xdim=2, udim=1, ydim=1)
    )
    system.add_input("u_in", dim=ss.inputs["u"].dim)
    system.connect(system.u_in, ss.inputs["u"])  # type: ignore[attr-defined]
    system.add_output("y_out", dim=ss.outputs["y"].dim)
    system.connect(ss.outputs["y"], system.y_out)  # type: ignore[attr-defined]
    model = Compiler(CompilerSpec(integrator_cls=EulerIntegrator, dt=0.1)).compile(
        system=system
    )

    # 2. 定义配平目标
    spec = TrimSpec(
        state_derivative={k: 0.0 for k in model.x_keys},  # 稳态
        input_value={"u_in": 0.5},  # 固定输入
        input_bounds={"u_in": (-10, 10)},  # 输入范围
    )

    # 3. 求解
    solver = TrimSolver(model, spec)
    result = solver.solve(verbose=True)

    print(f"x_opt: {result.x_opt}, u_opt: {result.u_opt}, success: {result.success}")
