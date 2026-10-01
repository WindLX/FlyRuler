"""配平求解示例 (Signal-first API)."""

import fly_ruler_core as fr

from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.runtime.trim import TrimSolver, TrimSpec


def main():
    @fr.system
    def Sys():
        u = fr.input("u_in", (1,))
        ss = StateSpace(StateSpace.Config(xdim=2, udim=1, ydim=1), name="ss")
        u >> ss.u
        fr.export(y_out=ss.y)

    compiler = fr.Compiler(
        fr.CompilerSpec(integrator="euler", dt=0.1, backend=fr.backends.casadi)
    )
    model = compiler.compile(Sys())

    spec = TrimSpec(
        state_derivative={k: 0.0 for k in model.x.keys},
        input_value={"Root::u_in": 0.5},
        input_bounds={"Root::u_in": (-10, 10)},
    )

    solver = TrimSolver(model, spec)
    result = solver.solve(verbose=True)

    print(f"x_opt: {result.x_opt}, u_opt: {result.u_opt}, success: {result.success}")


if __name__ == "__main__":
    main()
