# Core API

FlyRuler Core 的公开 Python API 是 Signal-first：用户通过 `@fr.block`
声明可复用block，通过 `@fr.system` 组合block并返回 `SystemIR`，再交给
`Compiler.compile(system_ir)` 编译。

Python 公开层不存在需要继承的 `Block` / `System` 类。Rust FFI 内部仍有
topology block/system/port 术语，但它们只是执行图实体。

## Component: `@fr.block`

```python
import fly_ruler_core as fr


class GainConfig(fr.BaseConfig):
    gain: list[float] = [2.0]


@fr.block
def Gain(cfg: GainConfig = GainConfig()):
    u = fr.input("u", (1,), unit="N")
    k = fr.param("gain", (1,), default=cfg.gain)
    y = k * u
    return fr.io(
        y=fr.output(y, dim=(1,)),
        effects=fr.effects(y_norm=y),
    )
```

block调用必须显式传 `key`：

```python
gain = Gain(key="gain")
```

### Declarations

| API | 作用域 | 说明 |
| --- | --- | --- |
| `fr.input(name, dim, **meta)` | system/block | 系统根输入或block输入 |
| `fr.state(name, dim, **meta)` | block | 连续状态，支持 Euclidean / SO3 |
| `fr.dstate(name, dim, **meta)` | block | 离散状态 |
| `fr.param(name, dim, default=..., **meta)` | block | 编译参数 |
| `fr.output(value, dim, **meta)` | block | block输出 |
| `fr.dynamics({state: expr})` | block | 连续动力学 |
| `fr.next_step({dstate: expr})` | block | 离散状态更新 |
| `fr.constrain({state: expr})` | block | 积分后状态约束 |
| `fr.effects(name=expr)` | block | monitor/probe 输出 |
| `fr.io(...)` | block | block返回值 |
| `fr.outputs(name=signal)` | system | 系统返回值 |
| `fr.connect(src, dst)` | system | 连接端口 |

## System: `@fr.system`

```python
@fr.system
def Demo():
    u = fr.input("u", (1,))
    gain = Gain(key="gain")
    fr.connect(u, gain.u)
    return fr.outputs(y=gain.y)


system_ir = Demo(backend=NumpyBackend, name="demo")
```

`SystemIR` 是 compiler 的唯一输入类型。

## Signal Expressions

`Signal` 支持 `+ - * / @ ** [] .T` 等基础表达式运算。系统级表达式会在
编译前 lower 成内部 synthetic expression component：

```python
return fr.outputs(total=aero.force + gravity.g_ned)
```

`Signal` 不能用于 Python boolean：

```python
# invalid
if signal:
    ...

# valid
y = fr.math.where(cond, x1, x2)
```

## `fr.math`

`fr.math` 是可追踪的建模数学命名空间，不是完整 NumPy/JAX 前端。它只记录
可 lower 到 `MathBackend` 的纯代数表达式，例如：

```python
m = fr.math
vec = m.concatenate([m.vector([0.0, 0.0]), m.reshape(g, (1,))], axis=0)
clipped = m.clip(cmd, lower, upper)
norm = m.norm(vec)
```

常用类别包括创建、shape 操作、三角函数、线性代数、逻辑选择、归约、索引
更新和 `polyval`。

## Resources

资源是可序列化的外部对象声明。目前支持插值器：

```python
table = fr.resource.interpolator(
    "aero_table",
    grid_points=[alpha_grid, beta_grid],
    values=coeff_table,
    method="linear",
)
coeff = table(alpha, beta)
```

## Compiler

```python
model = fr.Compiler(
    fr.CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)
).compile(system_ir)
```

`CompiledModel` 提供：

| API | 说明 |
| --- | --- |
| `continuous_fn(t, x, xd, u, p)` | 计算 `x_dot, xd_next, y, monitor` |
| `discrete_fn(t, x, xd, u, p)` | 推进一步 |
| `x / xdot / xd / u / p / y` | `VariableSpace` |
| `model.p.build({})` | 用 `fr.param(default=...)` 自动补缺失参数 |
| `get_monitor(flat)` | 读取 effects monitor |

## Public Types

`Signal`、`Expr`、`SystemIR`、`BlockIR`、`BlockHandle`、`BlockDefinition`、
`SystemDefinition`、`ResourceIR`、`ConnectionIR`、`BaseConfig`、
`BlockInterface`、`MathBackend`、`Integrator`、`VariableSpace`。
