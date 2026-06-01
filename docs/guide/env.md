# RL 环境

`fly_ruler_env` 将 `fly_ruler_std` 编译好的模型包装为无状态的强化学习环境，提供 `reset` / `step` 接口，兼容 NumPy、CasADi（原生代码生成）和 JAX 三种后端。

## 安装

```bash
cd packages/fly_ruler_env
just setup
```

## 快速开始

### 1. 构建模型

```python
import numpy as np
from fly_ruler_core import Compiler, CompilerSpec, System
from fly_ruler_std.backends import JAXBackend
from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.integrator import RK4Integrator

system = System(JAXBackend, name="plant")
ss = system.add_block(
    StateSpace,
    name="ss",
    config=StateSpace.Config(xdim=2, udim=1, ydim=1),
)
system.add_input("control_input", dim=ss.u.dim)
system.connect(system.control_input, ss.u)
system.add_output("position", dim=ss.y.dim)
system.connect(ss.y, system.position)

model = Compiler(CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)).compile(system)
```

### 2. 创建单环境

```python
from fly_ruler_env import JaxEnv

env = JaxEnv(model)

p = model.p.build({
    "A": np.array([[0.0, 1.0], [-4.0, -1.2]]),
    "B": np.array([[0.0], [1.0]]),
    "C": np.array([[1.0, 0.0]]),
    "D": np.array([[0.0]]),
})

state = env.reset(p=p)
new_state, info = env.step(state, jnp.array([0.5]))
```

### 3. 向量化环境

```python
from fly_ruler_env import JaxVectorizedEnv

env = JaxVectorizedEnv(model, num_envs=16)
p_batch = jnp.tile(p, (16, 1))
state = env.reset(p=p_batch)
new_state, info = env.step(state, jnp.ones((16, 1)) * 0.5)
```

### 4. CasADi + 原生加速

```python
from fly_ruler_std.backends import CasADiBackend
from fly_ruler_env import CasADiEnv, CasADiVectorizedEnv

system = System(CasADiBackend, name="plant")
model = Compiler(CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)).compile(system)

# 单环境 —— 自动编译为 native C++
env = CasADiEnv(model)

# 向量化 —— OpenMP batch
venv = CasADiVectorizedEnv(model, num_envs=16)
```

## 后端选择

| 后端        | 单环境    | 向量化                | 适用场景                |
| ----------- | --------- | --------------------- | ----------------------- |
| `NumpyEnv`  | 纯 Python | —                     | 快速验证、无需加速      |
| `JaxEnv`    | JAX       | `JaxVectorizedEnv`    | 需要 `jit`、`vmap`、GPU |
| `CasADiEnv` | 原生 C++  | `CasADiVectorizedEnv` | 极致 CPU 性能、OpenMP   |

详见 [Env Python API](/api/env-api)。
