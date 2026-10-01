from __future__ import annotations

import numpy as np

import fly_ruler_core as fr


@fr.system
def GainSystem():
    command = fr.input("command", (1,))
    fr.export(response=2.0 * command)


model = fr.Compiler(
    fr.CompilerSpec(backend=fr.backends.numpy, integrator="rk4", dt=0.01)
).compile(GainSystem(name="Root"))

x = model.x.build()
xd = model.xd.build()
u = model.u.build({"Root::command": np.array([3.0])})
p = model.p.default()
_, _, y, _ = model.discrete_fn(0.0, x, xd, u, p)
assert np.allclose(model.y.read(y)["response"], [6.0])
