# 声明式建模

FlyRuler 的模型是**声明**出来的：`@fr.block` 与 `@fr.system` 修饰的函数只在构建期执行一次，把信号和它们之间的关系写进 Rust 构建器，不参与逐步数值计算。读完这页你会知道每个声明函数的职责、完整路径是怎么拼出来的，以及哪些写法在符号表达式里并不成立。

## 声明期与运行期

```mermaid
flowchart TB
  subgraph declare["声明期：构建器执行一次"]
    block["@fr.block Plant<br/>state / dstate / input / param / output"]
    system["@fr.system Root<br/>实例化块、连接、export"]
  end
  block --> builder["Rust builder<br/>模型 IR"]
  system --> builder
  builder --> compile["compiler.prepare / compile<br/>按后端 lowering"]
  compile --> bind["runtime.bind<br/>RuntimeInstance"]
  bind --> model["discrete_fn<br/>逐步执行"]
```

声明函数没有返回值可用：`fr.state(...)` 返回的信号只在声明期有意义，`fr.dynamics(...)`、`fr.next_step(...)`、`fr.export(...)` 都是直接写入构建器的动作，所以块函数体不需要 `return`。[混合系统实作](../tutorials/hybrid-system.md)里的两个函数就是完整的声明期代码。

## 块、系统与连接

**块**描述一件事物的输入、状态、参数、方程和输出。连续状态用 `fr.state`，离散状态用 `fr.dstate`；`fr.dynamics` 声明导数，`fr.next_step` 声明离散状态的下一步取值，`fr.output` 声明块对外开放的量。

**系统**把块实例化、命名、连接，并决定哪些量成为根输出。块和嵌套系统以位置参数接收实例名，例如 `Plant("plant")`；顶层系统用 `System.build("Root")` 创建 builder。`u >> plant.u` 把源端口连到目标端口，`fr.export(position=...)` 把块输出提升为 `Root::position`。

`fr.input` 的含义由作用域决定：写在 `@fr.system` 函数体里声明根系统自己的输入端口，写在 `@fr.block` 函数体里声明组件输入端口。`fr.state`、`fr.dstate`、`fr.param` 只能在块里使用，`fr.export`、`fr.jacobian` 只能在系统里使用。

## 块与系统的描述

`@fr.block` 和 `@fr.system` 自动把声明函数的完整 docstring 转成 `description`，去除代码缩进并保留段落、换行与相对缩进。普通定义与带 `config=` 的定义采用相同规则；同一定义的各个实例共享声明说明，根系统和嵌套子系统都保留各自的描述。没有 docstring 时描述为空串。

```python
@fr.block
def Motor() -> None:
    """电机动力学。

    根据控制输入计算推力，并考虑一阶响应延迟。
    """
    ...
```

`Motor.description` 可在 Python 中查看规范化后的文本；原始 `Motor.__doc__` 仍然保留。描述随 `system_ir.json` 写入编译产物，[Graph](../components/graph.md) 可直接显示，无需导入声明代码。端口说明仍由各端口的 `description=` 参数显式声明。描述属于 artifact 内容键，修改 docstring 后重新编译会生成新的相关缓存键；已保存产物中的说明不会自动更新。

## 声明函数一览

| 函数 | 可用位置 | 作用 |
| --- | --- | --- |
| `fr.input(name, dim, *, dtype="Float", unit="", description="")` | 块或系统 | 声明输入端口；在系统里是根输入 |
| `fr.state(name, dim, *, dtype="Float", unit="", description="", manifold="Euclidean")` | 仅块 | 声明连续状态，`manifold` 选择欧氏或 SO3 语义 |
| `fr.dstate(name, dim, *, …)` | 仅块 | 声明离散状态 |
| `fr.param(name, dim=None, *, default=None, …)` | 仅块 | 声明参数；`dim` 与 `default` 至少要给一个 |
| `fr.dynamics({state: 表达式})` | 仅块 | 声明连续导数 |
| `fr.next_step({dstate: 表达式}, sample_at="end")` | 仅块 | 声明离散候选的采样阶段：`start` 或默认 `end`，均在积分后提交 |
| `fr.constrain({state: 表达式})` | 仅块 | 积分之后把状态替换为约束表达式的结果，例如四元数归一化 |
| `fr.output(name, value, *, dim=None, dtype=None, unit="", description="")` | 仅块 | 声明块输出，`dim` 与 `dtype` 省略时从表达式推断 |
| `fr.effect(name, value, *, unit="", description="", dim=None, dtype=None)` | 块或系统 | 声明每步求值的派生量，路径为 `<拥有者>::<名字>`，便于观察而不进入状态 |
| `fr.export(**{名字: 表达式})` | 仅系统 | 声明根输出，表达式可以是块输出，也可以是新组合（如 `error=ref - y`） |
| `fr.connect(src, dst)` 或 `src >> dst` | 仅系统 | 把源端口连到目标端口，目标是组件输入 |
| `fr.jacobian(*, output, wrt, name=None)` | 仅系统 | 声明两个物理信号之间的雅可比，编译期求值 |

`fr.effect` 的表达式每个仿真步都会求值并随 `discrete_fn` 返回，适合记录能量、迎角这类派生量；它不会进入状态向量，也不会影响积分。每个诊断量单独声明；同一作用域重名会报错。unit/description 是显式注释，dim/dtype 省略时从表达式推断，提供时只校验一致性，不做转换。

## 完整路径与命名

完整路径由三段构成：从根系统开始的块层级、`::` 分隔符、端口名。

```text
Root.plant::x        # 根系统下 plant 块的连续状态 x
Root::u              # 根系统自己的输入端口 u
Root::sample_sum     # 块输出经 export 之后提升为根输出
```

同一个块被实例化多次时，实例名使路径保持唯一；根系统的输入与导出输出直接挂在 `Root` 下，所以 `::` 前没有块名。变量视图、Recorder 列名和 Loader 查询都以完整路径为准，短名只在当前模型里解析唯一时可用。

## 符号表达式的边界

块函数体在构建期执行，`fr.dynamics({x: -x + gain * u})` 里的 `x`、`gain`、`u` 是符号信号而不是数值，因此不能拿它们做 Python 真值判断——`if x > 0:` 不会按你的预期分支。要做分段关系时，用 core 提供的符号操作表达，或者把条件写成光滑或有明确边界的表达式。

单位、坐标系与 shape 是模型设计的一部分，必须显式声明或约定，不能从名字推断。标准物理能力优先复用 `fly_ruler_std` 里已有的块与函数，避免每个模型各写一份同样的公式。

## 相关页面

- [编译与后端](compilation.md)：声明之后如何变成可执行函数
- [混合状态与输出时序](state-timing.md)：连续状态与离散状态在同一步里的先后关系
- [混合系统实作](../tutorials/hybrid-system.md)：完整可运行的声明、编译与记录
- [API 参考](../../api/core/)：`fr.block`、`fr.state` 等函数的完整签名
