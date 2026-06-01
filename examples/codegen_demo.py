"""
Native Codegen Demo

Demonstrates converting a CasADi-based CompiledModel into a native C++
module with optional OpenMP batch execution.
"""

from __future__ import annotations

import numpy as np
from fly_ruler_core import Compiler, CompilerSpec, System

from fly_ruler_std.backends import CasADiBackend
from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.codegen import CodegenConfig, codegen
from fly_ruler_std.integrator import RK4Integrator


def _to_numpy(val):
    """Convert CasADi DM/SX to flat numpy array."""
    if isinstance(val, np.ndarray):
        return val
    return CasADiBackend.to_numpy(val)


def main():
    print("Building system with CasADiBackend...")
    system = System(CasADiBackend, name="codegen_demo")

    ss = system.add_block(
        StateSpace,
        name="plant",
        config=StateSpace.Config(xdim=2, udim=1, ydim=1),
    )

    system.add_input("control_input", dim=ss.u.dim)
    system.connect(system.control_input, ss.u)
    system.add_output("position", dim=ss.y.dim)
    system.connect(ss.y, system.position)

    model = Compiler(CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)).compile(
        system
    )

    omega = 2.0
    zeta = 0.3
    A = np.array([[0.0, 1.0], [-(omega**2), -2 * zeta * omega]])
    B = np.array([[0.0], [1.0]])
    C = np.array([[1.0, 0.0]])
    D = np.array([[0.0]])

    p = model.build_p(
        {
            ss.A.path: A,
            ss.B.path: B,
            ss.C.path: C,
            ss.D.path: D,
        }
    )

    x = model.build_x({ss.x.path: np.array([1.0, 0.0])})
    xd = model.build_xd()
    u = model.build_u({system.control_input.path: 0.5})

    print("Original CasADi model discrete_fn output:")
    x_next, xd_next, y, mon = model.discrete_fn(0.0, x, xd, u, p)
    print(f"  x_next = {x_next}")
    print(f"  y      = {y}")

    # Convert to numpy for native codegen
    x_np = _to_numpy(x)
    xd_np = _to_numpy(xd)
    u_np = _to_numpy(u)
    p_np = _to_numpy(p)

    # -----------------------------------------------------------------------
    # Single-sample native codegen
    # -----------------------------------------------------------------------
    print("\nGenerating native code (batch_size=1)...")
    native = codegen(model, CodegenConfig(batch_size=1))
    print(f"Backend after codegen: {native.backend.__name__}")

    x_next_n, xd_next_n, y_n, mon_n = native.discrete_fn(0.0, x_np, xd_np, u_np, p_np)
    print("Native discrete_fn output:")
    print(f"  x_next = {x_next_n}")
    print(f"  y      = {y_n}")

    # -----------------------------------------------------------------------
    # Batch native codegen with OpenMP
    # -----------------------------------------------------------------------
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
    print("Batch discrete_fn output shapes:")
    print(f"  x_next : {x_next_b.shape}")
    print(f"  y      : {y_b.shape}")
    print(f"First sample x_next = {x_next_b[0]}")
    print(f"Last  sample x_next = {x_next_b[-1]}")

    # Verify batch consistency
    np.testing.assert_allclose(x_next_b[0], x_next_n, rtol=1e-12, atol=1e-12)
    print("\nBatch results match single-sample output (OK).")


if __name__ == "__main__":
    main()
