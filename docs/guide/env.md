# RL 环境

`fly_ruler_rl` 将 FlyRuler 编译模型包装为无状态 RL 环境，提供
`reset` / `step` 接口，兼容 NumPy、JAX 和 CasADi native codegen。

## 安装

```bash
cd packages/fly_ruler_rl
just setup
```

## 快速开始

```python
import fly_ruler_core as fr
import jax.numpy as jnp
import numpy as np
from fly_ruler_rl import JaxEnv
from fly_ruler_std.blocks.continous import StateSpace


@fr.system
def Sys():
    u = fr.input("control_input", (1,))
    plant = StateSpace(StateSpace.Config(xdim=2, udim=1, ydim=1), name="plant")
    u >> plant.u
    fr.export(position=plant.y)


model = fr.Compiler(
    fr.CompilerSpec(backend=fr.backends.jax, integrator="rk4", dt=0.01)
).compile(Sys())

p = model.p.build({
    "Root.plant::A": np.array([[0.0, 1.0], [-4.0, -1.2]]),
    "Root.plant::B": np.array([[0.0], [1.0]]),
    "Root.plant::C": np.array([[1.0, 0.0]]),
    "Root.plant::D": np.array([[0.0]]),
})

env = JaxEnv(model)
state = env.reset(p=p)
next_state, info = env.step(state, jnp.array([0.5]))
```

## 向量化环境

```python
from fly_ruler_rl import JaxVectorizedEnv

env = JaxVectorizedEnv(model, num_envs=16)
p_batch = jnp.tile(p, (16, 1))
state = env.reset(p=p_batch)
next_state, info = env.step(state, jnp.ones((16, 1)) * 0.5)
```

## CasADi native 加速

```python
from fly_ruler_rl import CasADiEnv, CasADiVectorizedEnv

casadi_model = fr.Compiler(
    fr.CompilerSpec(backend=fr.backends.casadi, integrator="rk4", dt=0.01)
).compile(Sys())

env = CasADiEnv(casadi_model)
venv = CasADiVectorizedEnv(casadi_model, num_envs=16)
```

详见 [RL Python API](/api/env-api)。
