# 声明式建模

在常规的 Python 仿真脚本里，你可能习惯在 `for` 循环中直接写出 `x = x + dt * (-x + g * u)`。FlyRuler 采用**声明式建模**：你先用 `@fr.block` 与 `@fr.system` 描述“系统有哪些信号、它们之间满足什么数学关系”，再由编译器把同一份声明翻译成 NumPy、CasADi 或 JAX 的高性能数值代码。

## 声明期与运行期

理解 FlyRuler 的关键，在于分清模型生命周期的两个阶段：

```mermaid
flowchart TB
  subgraph declare["声明期：仅在构建时执行一次"]
    block["@fr.block<br/>声明状态、参数、方程与输出"]
    system["@fr.system<br/>实例化块、连接端口、导出结果"]
  end
  block --> builder["模型 IR（Rust 构建器）"]
  system --> builder
  builder --> compile["编译期：prepare / compile<br/>固定步长、积分器与目标后端"]
  compile --> bind["运行期：runtime.bind<br/>得到可执行函数 discrete_fn"]
```

- **声明期**：`@fr.block` 与 `@fr.system` 装饰的函数只在构建模型时执行一次。函数内部的 `fr.state(...)`、`fr.dynamics(...)` 等调用把符号关系写入 Rust 构建器，因此**块函数和系统函数不需要 `return`**。
- **运行期**：编译并绑定后，你通过 `discrete_fn` 或 `flow_fn` 传入数值向量并逐步推进。此时原来的 Python 声明函数不再参与计算。

## 块与系统：两个核心原语

FlyRuler 用**块（Block）**封装局部动力学，用**系统（System）**把多个块组装成整体：

```python
import fly_ruler_core as fr


@fr.block
def Plant() -> None:
    x = fr.state("x", (1,))
    u = fr.input("u", (1,))
    gain = fr.param("gain", default=1.0)
    fr.dynamics({x: -x + gain * u})
    fr.output("y", x)


@fr.system
def Root() -> None:
    u = fr.input("u", (1,))
    plant = Plant("plant")
    u >> plant.u
    fr.export(response=plant.y)
```

在这个最小结构里：

- **块（`@fr.block`）**描述一个独立单元的内部方程：`fr.state` 声明连续状态，`fr.dynamics` 声明状态导数，`fr.param` 声明可调参数，`fr.output` 声明对外暴露的输出端口。
- **系统（`@fr.system`）**负责实例化块并连接信号：`Plant("plant")` 创建一个名为 `plant` 的实例，`u >> plant.u` 将系统输入连到块的输入端口，`fr.export(response=plant.y)` 将块输出提升为顶层系统的导出量。

::: tip `fr.input` 的作用域规则

`fr.input` 写在 `@fr.block` 中时，声明的是该块的输入端口；写在 `@fr.system` 中时，声明的是整个系统的外部输入（根输入）。`fr.state`、`fr.dstate`、`fr.param` 只用于块内部，而 `fr.export` 与 `fr.jacobian` 只用于系统组装层。

:::

## 声明函数速查

按“状态与端口 → 方程与约束 → 组装与导出”的顺序，所有声明原语如下：

| 函数 | 可用位置 | 核心作用 |
| --- | --- | --- |
| `fr.input(name, dim, *, dtype="Float", unit="", description="")` | 块 / 系统 | 声明输入端口（在系统内为根输入） |
| `fr.state(name, dim, *, dtype="Float", unit="", description="", manifold="Euclidean")` | 仅块 | 声明连续状态；`manifold` 可选欧氏空间或 `SO3` |
| `fr.dstate(name, dim, *, ...)` | 仅块 | 声明离散状态 |
| `fr.param(name, dim=None, *, default=None, ...)` | 仅块 | 声明可覆盖参数；`dim` 与 `default` 至少指定其一 |
| `fr.dynamics({state: 表达式})` | 仅块 | 声明连续状态的导数方程 |
| `fr.next_step({dstate: 表达式}, sample_at="end")` | 仅块 | 声明离散状态的更新规则（可选步初 `start` 或默认步末 `end` 采样） |
| `fr.constrain({state: 表达式})` | 仅块 | 每次积分后对状态执行的投影替换（如四元数归一化） |
| `fr.output(name, value, *, dim=None, dtype=None, unit="", description="")` | 仅块 | 声明块的输出端口；`dim` 与 `dtype` 省略时自动推断 |
| `fr.effect(name, value, *, unit="", description="", dim=None, dtype=None)` | 块 / 系统 | 声明每步求值的派生观测量（只用于记录和诊断，不进入状态） |
| `fr.connect(src, dst)` 或 `src >> dst` | 仅系统 | 将源信号连接到目标块的输入端口 |
| `fr.export(**{名字: 表达式})` | 仅系统 | 将块输出或组合表达式（如 `error=ref - y`）提升为根输出 |
| `fr.jacobian(*, output, wrt, name=None)` | 仅系统 | 声明两个物理信号之间的编译期符号雅可比矩阵 |

::: details 关于 `fr.effect` 的补充说明

`fr.effect` 声明的派生量（如总能量、迎角）会在每个仿真步随 `discrete_fn` 一并求值返回，路径格式为 `<拥有者>::<名字>`。它独立于积分器与状态向量之外，适合用于监控与数据记录。部署时可在顶层构建时[关闭整棵树的诊断出口](/guide/delivery/compile-options#关闭诊断出口)。`unit` 与 `description` 为显式元信息；当省略 `dim` 或 `dtype` 时由表达式自动推断，若显式提供则会校验一致性。

:::

## 完整路径与寻址规则

当系统包含多层嵌套块时，FlyRuler 用**完整路径（Path）**唯一标识每一个信号。路径由“根系统开始的实例层级 + `::` + 信号名”组成：

```text
Root.plant::x        # 根系统下 plant 实例的连续状态 x
Root::u              # 根系统的输入端口 u
Root::response       # 经 fr.export 提升后的根导出输出
```

同一个块定义可以被多次实例化（如 `Motor("left")` 与 `Motor("right")`），实例名会进入路径前缀，确保变量视图读写、Recorder 存储列与 Loader 查询时绝无歧义。

::: tip 短名与完整路径

当某个信号名在整个模型中唯一时，部分接口允许使用短名；但在团队协作、多子系统组装与数据回读中，建议统一使用完整路径，或通过 `model.x.keys` 查看模型生成的规范路径列表。

:::

## 符号表达式的边界

在 `@fr.block` 内部，`x`、`u`、`gain` 都是**符号信号（Signal）**，仅表示计算图中的节点，没有运行时数值。因此不能对信号直接使用依赖真值的 Python 控制流：

::: warning 避免对符号信号使用 Python `if` 分支

```python
# 错误：声明期 x 没有具体数值，无法进行 Python 真值判断
if x > 0:
    y = x
else:
    y = 0

# 正确：使用 fr.math 提供的符号算子表达分段或条件逻辑
y = fr.math.maximum(x, 0.0)
```

:::

同样，单位、坐标系与矩阵形状属于模型设计契约，需要通过参数显式声明，编译器不会从变量名推断物理含义。标准飞行力学与控制常用块可优先复用 `fly_ruler_std`，以保证推导口径一致。

## 块与系统的描述

`@fr.block` 与 `@fr.system` 会自动提取声明函数的 docstring 并规范化为 `description` 元数据（去除公共代码缩进，保留段落与相对缩进；无 docstring 时为空字符串）：

```python
@fr.block
def Motor() -> None:
    """电机动力学。

    根据控制输入计算推力，并考虑一阶响应延迟。
    """
    ...
```

提取后的文本可通过 `Motor.description` 读取，并随模型 IR 写入编译产物，供 [Graph](/guide/observe/graph) 直接展示，无需重新导入声明源码。修改 docstring 后重新编译会生成新的内容缓存键，从而更新产物中的说明信息。

## 下一步

- [组装和连接模型](/guide/modeling/compose)：学习嵌套系统、向量拼接、约束与符号雅可比的完整写法。
- [混合状态的采样时刻](/guide/concepts/state-timing)：理解连续状态与离散状态在单步内的先后执行顺序。
- [混合系统实作](/examples/hybrid-system)：通过一个可运行脚本完整体验声明、编译、推进与记录。
- [API 参考](../../api/core/)：查阅 `@fr.block`、`fr.state` 等接口的完整参数签名。
