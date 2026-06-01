"""配平求解示例 (Signal-first API)."""

import fly_ruler_core as fr

from fly_ruler_std.backends import CasADiBackend
from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.integrator import EulerIntegrator
from fly_ruler_std.runtime.trim import TrimSolver, TrimSpec

if __name__ == "__main__":

    @fr.system
    def Sys():
        u = fr.input("u_in", (1,))
        ss = StateSpace(StateSpace.Config(xdim=2, udim=1, ydim=1), key="ss")
        fr.connect(u, ss.u)
        return fr.outputs(y_out=ss.y)

    sys_ir = Sys(backend=CasADiBackend, name="demo")
    model = fr.Compiler(
        fr.CompilerSpec(integrator_cls=EulerIntegrator, dt=0.1)
    ).compile(sys_ir)

    spec = TrimSpec(
        state_derivative={k: 0.0 for k in model.x_keys},
        input_value={"u_in": 0.5},
        input_bounds={"u_in": (-10, 10)},
    )

    solver = TrimSolver(model, spec)
    result = solver.solve(verbose=True)

    print(f"x_opt: {result.x_opt}, u_opt: {result.u_opt}, success: {result.success}")
