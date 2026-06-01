"""Native Codegen 示例 (Signal-first API)."""

from __future__ import annotations

import fly_ruler_core as fr
import numpy as np

from fly_ruler_std.backends import CasADiBackend
from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.codegen import CodegenConfig, codegen
from fly_ruler_std.integrator import RK4Integrator


def _to_numpy(val):
    if isinstance(val, np.ndarray):
        return val
    return CasADiBackend.to_numpy(val)


def main():
    omega = 2.0
    zeta = 0.3
    A_np = np.array([[0.0, 1.0], [-(omega**2), -2 * zeta * omega]])
    B_np = np.array([[0.0], [1.0]])
    C_np = np.array([[1.0, 0.0]])
    D_np = np.array([[0.0]])

    print("Building system with CasADiBackend...")

    @fr.system
    def Sys():
        u = fr.input("control_input", (1,))
        ss = StateSpace(StateSpace.Config(xdim=2, udim=1, ydim=1), key="plant")
        fr.connect(u, ss.u)
        return fr.outputs(position=ss.y)

    sys_ir = Sys(backend=CasADiBackend, name="codegen_demo")
    model = fr.Compiler(fr.CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)).compile(
        sys_ir
    )

    p_paths = {
        k: v for k, v in zip(model.p_keys, [A_np, B_np, C_np, D_np], strict=True)
    }
    p = model.build_p(p_paths)
    x = model.build_x({"x": np.array([1.0, 0.0])})
    xd = model.build_xd()
    u = model.build_u({"control_input": 0.5})

    print("Original CasADi model discrete_fn output:")
    x_next, xd_next, y, mon = model.discrete_fn(0.0, x, xd, u, p)
    print(f"  x_next = {x_next}")
    print(f"  y      = {y}")

    x_np = _to_numpy(x)
    xd_np = _to_numpy(xd)
    u_np = _to_numpy(u)
    p_np = _to_numpy(p)

    print("\nGenerating native code (batch_size=1)...")
    native = codegen(model, CodegenConfig(batch_size=1))
    x_next_n, xd_next_n, y_n, mon_n = native.discrete_fn(0.0, x_np, xd_np, u_np, p_np)
    print(f"  x_next = {x_next_n}")
    print(f"  y      = {y_n}")

    print("\nGenerating native code with OpenMP batch (batch_size=8)...")
    native_batch = codegen(
        model, CodegenConfig(vectorize=True, batch_size=8, num_threads=4)
    )
    x_batch = np.tile(x_np, (8, 1))
    xd_batch = np.tile(xd_np, (8, 1)) if xd_np.size else np.zeros((8, 0))
    u_batch = np.tile(u_np, (8, 1))
    p_batch = np.tile(p_np, (8, 1))
    x_next_b, xd_next_b, y_b, mon_b = native_batch.discrete_fn(
        0.0, x_batch, xd_batch, u_batch, p_batch
    )
    print(f"  x_next shape: {x_next_b.shape}, y shape: {y_b.shape}")
    np.testing.assert_allclose(x_next_b[0], x_next_n, rtol=1e-12, atol=1e-12)
    print("\nBatch results match single-sample output (OK).")


if __name__ == "__main__":
    main()
