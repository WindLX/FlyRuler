# 系统搭建

FlyRuler 的唯一建模入口是 `@fr.block` + `@fr.system`：用纯 Python 函数描述组件行为，用表达式构建连接。

## 定义 Block

```python
import fly_ruler_core as fr
from pydantic import BaseModel

class GainConfig(BaseModel):
    gain: float = 2.0

@fr.block
def Gain(cfg: GainConfig | None = None):
    cfg = cfg or GainConfig()
    u = fr.input("u", (1,))
    k = fr.param("gain", default=[cfg.gain])
    y = k * u
    fr.output("y", y)
```

配置类使用 Pydantic `BaseModel`，block 通过 `Block(key="...")` 实例化。Block 函数无
返回值，所有声明直接写入当前 `PyIrBuilder`。

## 搭建 System

```python
import fly_ruler_core as fr

@fr.system
def MySystem():
    u = fr.input("u", (1,))
    g = Gain(GainConfig(gain=3.0), key="gain")
    u >> g.u
    fr.export(y=g.y)

builder = MySystem(name="my_system")
```

系统函数返回 `PyIrBuilder`，不再接收 `backend=` 参数。后端由 `CompilerSpec.codegen_backend`
和 `Compiler.compile(builder, backend)` 的 `backend` 参数共同决定。

| Backend | 适合场景 |
| --- | --- |
| `NumpyBackend` | 常规数值仿真 |
| `CasADiBackend` | 配平优化、符号求导 |
| `JAXBackend` | 大批量仿真、自动微分 |

## 连续状态与动力学

```python
@fr.block
def Integrator(cfg):
    x = fr.state("x", (1,))
    u = fr.input("u", (1,))
    fr.output("y", x)
    fr.dynamics({x: u})
```

状态通过 `fr.state(name, dim)` 声明。动力学由 `fr.dynamics({state: expr})` 指定，右侧可以是任意表达式。

## 离散状态

```python
@fr.block
def Delay(cfg):
    z = fr.dstate("z", (1,))
    u = fr.input("u", (1,))
    fr.output("y", z)
    fr.next_step({z: u})
```

## 参数

```python
k = fr.param("gain", default=[2.5])
```

参数维度从 `default` 推断；没有默认值的参数补零。默认值在 `build_p({})` 时自动使用。

## 约束

```python
fr.constrain({q: q / fr.math.norm(q)})  # 四元数归一化
```

## 效果 (Probes/Monitor)

```python
fr.effects(energy=0.5 * mass * v**2)
```

## 数学表达式

`fr.math` 提供向量化操作：

```python
fr.math.sin(x), fr.math.cos(x), fr.math.exp(x)
fr.math.concatenate([a, b], axis=0)
fr.math.stack([a, b], axis=0)
fr.math.reshape(x, (3, 3))
fr.math.clip(x, lower, upper)
fr.math.where(cond, x, y)
fr.math.cross(a, b)
fr.math.norm(v)
```

## 编译

```python
from fly_ruler_core import Compiler, CompilerSpec, NumpyBackend

model = Compiler(
    CompilerSpec(integrator="rk4", dt=0.01, codegen_backend="numpy")
).compile(builder, NumpyBackend)
```

编译后的 `CompiledModel` 提供：

- `model.continuous_fn(t, x, xd, u, p)`
- `model.discrete_fn(t, x, xd, u, p)`
- `model.constrain_fn(t, x, xd, u, p)`
- `model.x / u / xd / p / y` 变量空间

```python
u0 = model.u.build({"u": np.array([0.5])})
p0 = model.p.build({})  # 使用 param(...) 声明的默认值
p0 = model.p.build({"gain": np.array([3.0])})  # 覆盖默认值
outputs = model.y.read(y_flat)
```

## 下一步

- 全部 Block 列表：[Block 总览](/guide/blocks/)
- 查看拓扑结构：[Graph 工具](/guide/graph)
- 编译内部机制：[编译器](/dev/core/compiler)
