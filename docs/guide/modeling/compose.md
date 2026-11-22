# 组装和连接模型

在理解了[声明式建模](/guide/concepts/modeling)的基本概念后，可以进一步学习如何编写带向量状态与约束的块、组装多层嵌套子系统，以及声明编译期符号雅可比（`fr.jacobian`）。

对应示例：`packages/fly_ruler/examples/core/dsl.py`（建模期接口全覆盖）。

## 声明多维块与派生通道

下面这段块声明同时用到了状态约束、派生观测量（`effect`）与输出端口：

<<< @/../packages/fly_ruler/examples/core/dsl.py#01-declare-1

- `fr.input("command", (2,))` 与 `fr.state("position", (2,))` 用元组声明二维向量形状；一维标量可简写为 `1` 或 `(1,)`。
- `fr.constrain({position: fr.math.clip(position, -1.0, 1.0)})` 声明状态投影：每步积分完成后按该表达式将状态裁剪回 `[-1, 1]`。
- `fr.effect("command_norm", fr.math.norm(command))` 声明派生量，随每次调用一并算出来，用于观察或记录，不进入状态向量。

::: tip `fr.effect` 的单位与布尔标记

派生量支持附带 `unit`、`description` 与 `dtype="Bool"` 标记，例如：

```python
fr.effect("energy", 0.5 * mass * speed**2, unit="J", description="动能")
fr.effect("over_limit", speed > limit, dtype="Bool", description="超速标志")
```

`dim` 与 `dtype` 省略时由表达式自动推断，显式提供时仅用于校验一致性；编译后可通过 `model.effects.info(path)` 读取这些元数据。

:::

块函数体只在声明期构建计算图，因此不能使用依赖信号当前数值的 Python 分支（如 `if x > 0`）。需要按条件分支时，请使用 [`fr.math` 条件算子](/guide/modeling/signal-math)。网格、表值与常量参数可以用 NumPy 在 Python 中预先算好再传入声明函数。

## 组装嵌套系统

系统函数负责实例化块或子系统、连接端口，并决定哪些信号对外暴露为根输出：

<<< @/../packages/fly_ruler/examples/core/dsl.py#01-declare-2

<<< @/../packages/fly_ruler/examples/core/dsl.py#01-declare-3

- **实例名决定路径前缀**：`GainBlock("gain")` 与 `InnerSystem("inner")` 中的字符串是实例名，多次实例化同一个块时通过不同实例名区分。根输入与 `fr.export` 导出的根输出不带实例前缀（`Root::command`、`Root::response`），子系统内部状态则带完整层级前缀（`Root.inner.gain::position`）。
- **连接语法**：`command >> gain.command` 与 `fr.connect(command, gain.command)` 等价。
- **在 `fr-graph` 中查看拓扑**：编译后可用 `fr-graph` 查看子系统边界、端口连接与 Jacobian 虚线依赖：

![dsl.py 模型在 fr-graph 中的拓扑视图：展示 inner 子系统与 effectiveness 雅可比依赖](/images/graph/graph-dsl-overview.png)

## 通道分工与符号雅可比

块内的不同声明分别进入不同的运行时通道：

| 声明 | 作用通道 | 如何读取结果 |
| --- | --- | --- |
| `fr.dynamics` / `fr.next_step` | 状态推进 | `discrete_fn` 返回的 `x_next` / `xd_next` |
| `fr.constrain` | 每步投影 | 体现在推进后的状态中 |
| `fr.effect` | 派生观测量 | `model.effects.read(result.effects, by="path")` |
| `fr.output` | 输出端口 | `model.y.read(result.y, by="path")` |

系统层还可以用 `fr.jacobian` 声明编译期符号雅可比，并通过 `fr.export` 暴露为系统输出（适用于支持自动微分的 CasADi 与 JAX 后端）：

```python
effectiveness = fr.jacobian(output=inner.response, wrt=command, name="effectiveness")
fr.export(response=inner.response, effectiveness=effectiveness)
```

### 正确选择求导变量 `wrt`

`wrt` 必须指向 `output` 计算链上真实存在依赖关系的**物理信号节点**（如块输入、子系统输入、状态、参数或块输出）。

::: warning 避免对临时表达式或旁路观测量求导

切片（如 `plant.actuator_position[:3]`）与算术组合属于临时表达式，没有独立的物理路径。如果两条支路数值相同但气动力矩只读取了其中一条，请直接对被读取的那条物理信号求导，否则编译器会报 `jacobian_no_dependency`。需要对其中的中间表达式求导时，先在块内用 `fr.output` 将其声明为正式端口再连接下游。

:::

::: details 进阶：在 CasADi 中对控制效能继续求高阶导数

若 `effectiveness` 本身是载荷对舵偏的 Jacobian，在 CasADi 视图 `model.mx` 中还可以继续对其求关于反馈输入的混合二阶导数（包括多线性查表的胞内混合导数）：

```python
feedback = ca.MX.sym("feedback", model.n_u)
result = model.mx.continuous_fn(
    0.0, model.mx.x.build(), model.mx.xd.build(), feedback, model.mx.p.build()
)
effectiveness = model.mx.y.read(result.y, by="path")["Root::effectiveness"]
effectiveness_jacobian = ca.jacobian(ca.vec(effectiveness), feedback)
```

`model.mx` 与 `model.sx` 共用同一份模型函数定义，查表节点的导数分支选择见[查表与自动微分](/guide/modeling/expressions#查表与自动微分)。

:::

## 维度、常量与打包

- **维度写法**：`dim` 以及 `fr.math.zeros` / `ones` / `reshape` 接受非负整数或其 list/tuple（最多两维）；小数、字符串或布尔值会抛出 `TypeError`。
- **常量快照**：状态与参数的 `default` 仅接受纯数值常量（详见 [NumericValue 与 ArrayValue](/api/core/api/types#numericvalue)）。调用 `System.build()` 后，模型即封口为独立的 `ModelDeclaration`（IR 与源资产），后续在 Python 中修改原 NumPy 数组不会影响已构建的模型。

## 常见报错排查

| 现象 | 排查方向 |
| --- | --- |
| `Signal path '…' is declared more than once` | 同一个块内信号重名（如输出名与状态名相同），修改其中一个名称 |
| 报错提示状态不能声明在当前作用域 | `fr.state`、`fr.param` 只能写在 `@fr.block` 内；`@fr.system` 中用 `fr.input` 接根输入 |
| 编译期诊断列出未连接输入或缺少方程 | 检查是否遗漏 `>>` 接线、存在重复实例名，或状态缺少 `fr.dynamics` / `fr.next_step` |
| 根上读不到块内输出 | 块内的 `fr.output` 需在系统层通过 `fr.export(...)` 提升后才出现在 `Root::` 下 |
| 约束看起来有轻微越界 | `fr.constrain` 在每步积分后投影一次，减小步长 `dt` 或换用高阶积分器可减小步内越界 |
| 路径字符串查找失败 | 打印 `model.x.keys` 或 `model.x.infos` 核对完整路径与前缀 |

## 下一步

- [声明接口 API](/api/core/api/)：`fr.block`、`fr.system`、`fr.jacobian` 等完整签名
- [表达式与查表](/guide/modeling/expressions)：插值表、稀疏矩阵与形状规则
- [运行与变量视图](/guide/runtime/run)：编译后的向量构造与推进调用
