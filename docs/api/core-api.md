# Core API

FlyRuler Core 的公开 Python API 是 Signal-first：用户通过 `@fr.block`
声明可复用 block，通过 `@fr.system` 组合 block 并返回 `PyIrBuilder`，再交给
`Compiler.compile(builder, backend)` 编译。

Python 公开层不存在需要继承的 `Block` / `System` 类。Rust FFI 内部仍有
topology block/system/port 术语，但它们只是执行图实体。

## Component: `@fr.block`

```python
import fly_ruler_core as fr


@fr.block
def Gain(cfg: dict | None = None):
    cfg = cfg or {"gain": [2.0]}
    u = fr.input("u", (1,), unit="N")
    k = fr.param("gain", default=cfg["gain"])
    y = k * u
    fr.output("y", y)
    fr.effects(y_norm=fr.math.norm(y))
```

block 调用必须显式传 `name`：

```python
gain = Gain(name="gain")
```

### Declarations

| API | 作用域 | 说明 |
| --- | --- | --- |
| `fr.input(name, dim, **meta)` | system / block | 系统根输入或 block 输入 |
| `fr.state(name, dim, **meta)` | block | 连续状态，支持 `manifold="Euclidean"` 或 `"SO3"` |
| `fr.dstate(name, dim, **meta)` | block | 离散状态 |
| `fr.param(name, default=..., **meta)` | block | 编译参数；维度从 `default` 推断 |
| `fr.output(name, value, **meta)` | block | block 输出 |
| `fr.dynamics({state: expr})` | block | 连续动力学 |
| `fr.next_step({dstate: expr})` | block | 离散状态更新 |
| `fr.constrain({state: expr})` | block | 积分后状态约束 |
| `fr.effects(name=expr)` | block | effect / probe 输出 |
| `fr.export(name=signal)` | system | 声明系统输出 |
| `fr.connect(src, dst)` | system | 连接端口 |
| `src >> dst` | system | 连接操作符（推荐） |

注意：block 函数**无返回值**。所有声明直接写入当前 `PyIrBuilder`。

## System: `@fr.system`

```python
@fr.system
def Demo():
    u = fr.input("u", (1,))
    gain = Gain(name="gain")
    u >> gain.u
    fr.export(y=gain.y)


builder = Demo(name="demo")
```

`builder` 是 `PyIrBuilder` 实例，作为 `Compiler.compile` 的唯一输入。
系统调用不再接收 `backend=` 参数；后端由 `CompilerSpec.backend` 和
`Compiler.compile(builder, backend)` 的 `backend` 参数共同决定。若不传 `backend`，自动从 `CompilerSpec.backend` 解析。

## Signal Expressions

`Signal` 支持 `+ - * / @ ** [] .T` 等基础表达式运算。系统级表达式会在
编译前 lower 成内部 synthetic expression component：

```python
fr.export(total=aero.force + gravity.g_ned)
```

`Signal` 不能用于 Python boolean：

```python
# invalid
if signal:
    ...

# valid
y = fr.math.where(cond, x1, x2)
```

连接操作符：

```python
src >> dst        # 等效于 fr.connect(src, dst)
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

主要类别：

- **创建**：`vector`, `matrix`, `scalar`, `zeros`, `ones`, `eye`, `zeros_like`, `ones_like`
- **Shape**：`reshape`, `concatenate`, `stack`, `flatten`, `split`, `squeeze`, `unsqueeze`, `expand_dims`
- **三角函数**：`sin`, `cos`, `tan`, `asin`, `acos`, `atan`, `atan2`
- **双曲函数**：`sinh`, `cosh`, `tanh`, `asinh`, `acosh`, `atanh`
- **指数/对数**：`exp`, `log`, `log10`, `sqrt`, `power`
- **取整/绝对值**：`abs`, `sign`, `ceil`, `floor`, `round`
- **比较/裁剪**：`max`, `min`, `clip`, `greater_than`, `less_than`, `greater_equal`, `less_equal`
- **线性代数**：`matmul`, `transpose`, `dot`, `cross`, `hadamard`, `norm`
- **矩阵分解**：`det`, `inv`, `solve`
- **逻辑选择**：`where`, `if_else`, `logic_and`, `logic_or`, `logic_not`
- **归约**：`sum`, `mean`, `prod`, `max_reduce`, `min_reduce`, `argmax`, `argmin`
- **索引**：`get_at`, `update_at`, `add_at`
- **高级**：`polyval`, `stop_gradient`, `ste`, `custom_call`
- **角度转换**：`radians`, `degrees`

## Resources

资源是可序列化的外部对象声明。数据完全留在 Python 侧，Rust IR 只保存资源
元数据（名称、种类、形状、数据类型）。大数组默认外置为 payload，避免系统 JSON 和生成源码包含完整查表数据。目前支持插值器：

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
from fly_ruler_core import NumpyBackend

model = fr.Compiler(
    fr.CompilerSpec(integrator="rk4", dt=0.01, backend="numpy")
).compile(builder, NumpyBackend)
```

`CompiledModel` 提供：

| API | 说明 |
| --- | --- |
| `continuous_fn(t, x, xd, u, p, **kw)` | 返回 `(xdot, xd_next, y, effects)` |
| `discrete_fn(t, x, xd, u, p, **kw)` | 返回 `(x_next, xd_next, y, effects)`，执行单步积分 |
| `constrain_fn(t, x, xd, u, p, **kw)` | 返回约束后的 `x` |
| `x / xdot / xd / u / p / y / effects` | `VariableView` |
| `model.p.build({})` | 用 `fr.param(default=...)` 自动补缺失参数 |
| `model.effects.read(flat)` | 读取 effects（替代旧版 `get_monitor`） |
| `param_defaults` | 路径到默认值的 dict |
| `export_layout_markdown(path=None, *, include_defaults=False)` | 导出 `x/xdot/xd/u/p/y` 向量布局说明 |
| `plan` | `PyCompiledPlan` |
| `dt` | 步长 |

`dump_system()` / `dump_system_to_file()` 默认输出轻量 payload。需要调试完整表达式或内联数组时，使用显式参数切换 payload 输出模式。

## Public Types

`Signal`、`BlockHandle`、`SubsystemHandle`、`BlockDefinition`、
`SystemDefinition`、`VariableView`、`Compiler`、`CompilerSpec`、
`CompiledModel`、`MathNamespace`、`ResourceNamespace`、`ButcherTableau`、
`get_tableau`、`Backend`、`NumPyBackend`、`CasADiBackend`、`JAXBackend`、
`ManifoldType`、`ManifoldIndicesPlan`、
`dump_system`、`dump_system_to_file`。
