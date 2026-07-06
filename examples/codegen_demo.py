"""Native Codegen 示例 (Signal-first API)."""

from __future__ import annotations

import fly_ruler_core as fr
import numpy as np

from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.codegen import CodegenConfig, codegen


def main():
    omega = 2.0
    zeta = 0.3
    A_np = np.array([[0.0, 1.0], [-(omega**2), -2 * zeta * omega]])
    B_np = np.array([[0.0], [1.0]])
    C_np = np.array([[1.0, 0.0]])
    D_np = np.array([[0.0]])

    print("Building system with CasADi codegen backend...")

    @fr.system
    def Sys():
        u = fr.input("control_input", (1,))
        ss = StateSpace(StateSpace.Config(xdim=2, udim=1, ydim=1), name="plant")
        u >> ss.u
        fr.export(position=ss.y)

    compiler = fr.Compiler(
        fr.CompilerSpec(integrator="rk4", dt=0.01, backend=fr.backends.casadi)
    )
    model = compiler.compile(Sys())

    p = model.p.build({"A": A_np, "B": B_np, "C": C_np, "D": D_np})
    x = model.x.build({"x": np.array([1.0, 0.0])})
    xd = model.xd.build()
    u = model.u.build({"control_input": 0.5})

    print("Original CasADi model discrete_fn output:")
    xs, ys, _ = model.discrete_fn(0.0, x, xd, u, p, n_steps=1)
    print(f"  x_next = {xs[0]}")
    print(f"  y      = {ys[0]}")

    print("\nGenerating native code (batch_size=1)...")
    native = codegen(model, CodegenConfig(batch_size=1))
    x_next_n, xd_next_n, y_n, mon_n = native.discrete_fn(0.0, x, xd, u, p)
    print(f"  x_next = {x_next_n}")
    print(f"  y      = {y_n}")

    print("\nGenerating native code with OpenMP batch (batch_size=8)...")
    native_batch = codegen(
        model, CodegenConfig(vectorize=True, batch_size=8, num_threads=4)
    )
    x_batch = np.tile(x, (8, 1))
    xd_batch = np.tile(xd, (8, 1)) if xd.size else np.zeros((8, 0))
    u_batch = np.tile(u, (8, 1))
    p_batch = np.tile(p, (8, 1))
    x_next_b, xd_next_b, y_b, mon_b = native_batch.discrete_fn(
        0.0, x_batch, xd_batch, u_batch, p_batch
    )
    print(f"  x_next shape: {x_next_b.shape}, y shape: {y_b.shape}")
    np.testing.assert_allclose(x_next_b[0], x_next_n, rtol=1e-12, atol=1e-12)
    print("\nBatch results match single-sample output (OK).")


if __name__ == "__main__":
    main()
