# FlyRuler

面向飞行器建模与仿真的工程化框架。

## 快速开始

```python
import numpy as np
import fly_ruler_core as fr
from fly_ruler_core import NumpyBackend
from fly_ruler_std.blocks.continous import StateSpace

@fr.system
def Demo():
    u = fr.input("control_input", (1,))
    ss = StateSpace(StateSpace.Config(xdim=2, udim=1, ydim=1), key="plant")
    u >> ss.u
    fr.export(position=ss.y)

builder = Demo(name="demo")
model = fr.Compiler(
    fr.CompilerSpec(integrator="rk4", dt=0.01, codegen_backend="numpy")
).compile(builder, NumpyBackend)

A = np.array([[0.0, 1.0], [-4.0, -1.2]])
B = np.array([[0.0], [1.0]])
C = np.array([[1.0, 0.0]])
D = np.array([[0.0]])

p_paths = {k: v for k, v in zip(model.p_keys, [A, B, C, D])}
p = model.p.build(p_paths)
x = model.x.build({"x": np.array([1.0, 0.0])})
xd = model.xd.build()
u = model.u.build({"control_input": 0.0})
xs, ys, effects_list = model.discrete_fn(np.array([0.0]), x, xd, u, p)
print(model.y.read(ys[-1]))
```
