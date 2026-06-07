# 系统搭建

FlyRuler 的唯一建模入口是 `@fr.block` + `@fr.system`：用纯 Python 函数描述组件行为，用表达式构建连接。

## 定义 Component

```python
import fly_ruler_core as fr

class GainConfig(fr.BaseConfig):
    gain: float = 2.0

@fr.block
def Gain(cfg: GainConfig = GainConfig()):
    u = fr.input("u", (1,))
    y = fr.param("gain", (1,), default=[cfg.gain]) * u
    return fr.io(y=fr.output(y, dim=(1,)))
```

配置类继承 `fr.BaseConfig`（Pydantic BaseModel），组件函数以 `key="..."` 实例化。

## 搭建 System

```python
import fly_ruler_core as fr

@fr.system
def MySystem():
    u = fr.input("u", (1,))
    g = Gain(GainConfig(gain=3.0), key="gain")
    fr.connect(u, g.u)
    return fr.outputs(y=g.y)

system_ir = MySystem(backend=NumpyBackend, name="my_system")
```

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
    return fr.io(
        y=fr.output(x, dim=(1,)),
        dynamics=fr.dynamics({x: u}),
    )
```

状态通过 `fr.state(name, dim)` 声明。动力学由 `fr.dynamics(...)` 指定，右侧可以是任意表达式。

## 离散状态

```python
@fr.block
def Delay(cfg):
    z = fr.dstate("z", (1,))
    u = fr.input("u", (1,))
    return fr.io(
        y=fr.output(z, dim=(1,)),
        next_step=fr.next_step({z: u}),
    )
```

## 参数

```python
k = fr.param("gain", (1,), default=[2.5])
```

参数的默认值在 `build_p()` 时自动填充。

## 约束

```python
return fr.io(
    constraints=fr.constrain({q: q / fr.math.norm(q)}),  # 四元数归一化
)
```

## 效果 (Probes/Monitor)

```python
return fr.io(
    effects=fr.effects(energy=0.5 * mass * v**2),
)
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
from fly_ruler_core import Compiler, CompilerSpec
from fly_ruler_std.integrator import RK4Integrator

model = Compiler(
    CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)
).compile(system_ir)
```

编译后的 `CompiledModel` 提供：

- `model.continuous_fn(t, x, xd, u, p)`
- `model.discrete_fn(t, x, xd, u, p)`
- `model.x/u/xd/p/y` 变量空间

```python
u0 = model.u.build({"u": np.array([0.5])})
p0 = model.p.build({})  # 使用 param(...) 声明的默认值
p0 = model.p.build({"gain": np.array([3.0])})  # 覆盖默认值
outputs = model.y.read(y_flat)
```

## 下一步

- 全部 Component 列表：[Block 总览](/guide/blocks/)
- 查看拓扑结构：[Graph 工具](/guide/graph)
- 编译内部机制：[编译器](/dev/core/compiler)
