# FlyRuler

面向飞行器建模与仿真的工程化框架。

## 快速开始

```python
import numpy as np
import fly_ruler_core as fr
from fly_ruler_std.backends import NumpyBackend
from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.integrator import RK4Integrator

@fr.system
def Demo():
    u = fr.input("control_input", (1,))
    ss = StateSpace(StateSpace.Config(xdim=2, udim=1, ydim=1), key="plant")
    fr.connect(u, ss.u)
    return fr.outputs(position=ss.y)

sys_ir = Demo(backend=NumpyBackend, name="demo")
model = fr.Compiler(fr.CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)).compile(sys_ir)

A = np.array([[0.0, 1.0], [-4.0, -1.2]])
B = np.array([[0.0], [1.0]])
C = np.array([[1.0, 0.0]])
D = np.array([[0.0]])

p_paths = {k: v for k, v in zip(model.p_keys, [A, B, C, D])}
p = model.build_p(p_paths)
x = model.build_x({"x": np.array([1.0, 0.0])})
xd = model.build_xd()
u = model.build_u({"control_input": 0.0})
x_next, xd_next, y, mon = model.discrete_fn(np.array([0.0]), x, xd, u, p)
print(model.y.read(y))
```
