# core：声明、编译与执行

`fly_ruler_core`（导入名 `fly_ruler_core`）是 FlyRuler 的建模内核：你用 `@fr.block` 与 `@fr.system` 把信号和方程声明成模型，再编译成能在 NumPy、CasADi、JAX 上直接调用的数值函数。它同时提供编译器、变量视图、后端选择和编译产物管理；具体机型的参数、气动数据与仿真流程由模型包和调用者提供。

这页是 core 教程的总入口：先看它覆盖什么，再跟着「最小闭环」走完一次完整的声明、编译与调用，之后按需要进入下面任意一章。整套教程按主题分篇，你可以只读涉及当前工作的那几篇。

## 用途

core 覆盖从声明到执行的各个环节，每个环节都有稳定的入口：

| 你想要的能力 | 入口 |
| --- | --- |
| 声明状态、参数、输入与输出 | `fr.state`、`fr.dstate`、`fr.param`、`fr.input`、`fr.output` |
| 接入专门求值或自定义导数 | `ops.register`、`fr.math.call` |
| 声明方程与离散更新 | `fr.dynamics`、`fr.next_step(sample_at="start"/"end")`、`fr.constrain`、`fr.effect` |
| 可变时长连续推进 | `model.flow_fn(t0, x, xd, u, p, duration_s)` |
| 大表和动态稀疏乘积 | `fr.resource.matrix_table`、`fr.math.matrix(sparse=True)`、`A @ x` |
| 控制声明规模 | `BuildOptions`、`build_options`、`source.build_stats` |
| 组装系统、连接与导出 | `@fr.system`、`fr.connect`（或 `>>`）、`fr.export`、`fr.jacobian` |
| 编译与选择后端 | `compiler.prepare`、`compiler.compile`、`ModelSettings`、`targets` |
| 读取初值、参数与变量信息 | `RuntimeInstance.x/xdot/xd/u/p/y/effects`、`VariableView` |
| 设置 native/C++ 的 subnormal 策略 | [代码生成与产物](/guide/delivery/artifacts#subnormal-浮点执行策略)：target 的 `denormal_mode` |
| 管理编译产物 | `RuntimeInstance.artifact`、`OperationContext.store`、`OperationContext.cache` |
| 查看依赖裁切结果 | `RuntimeInstance.optimization`、`CompileOptions.prune_unused` |

标准物理块、工程函数与记录回读在 [std](/guide/components/std)：`fly_ruler_std` 的每个块都建立在 core 的声明接口上，读它们的源码是学习声明接口最快的路径。机型相关的动力学在各自的模型包里，模型包用 core 组装系统、用 std 的块写方程。

## 安装

core 随统一发行包一起安装，用 `uv add fly-ruler`（或等价的 `pip install fly-ruler`）。NumPy 与 CasADi 是必需依赖；JAX 是可选后端，装 extras 后可用：

```bash
uv add "fly-ruler[jax]"
```

在源码仓库里工作用 `just setup`，需要 JAX 时用 `just setup jax`。目标后端没有安装时 core 直接抛出安装错误，不会悄悄换用另一种数值语义。完整安装路径见[安装](/start/installation)。

## 最小闭环

一次完整的 core 使用只有四步：声明、组装、编译、调用。

```python
from fly_ruler_core import runtime

from fly_ruler_core import ModelSettings, artifacts, compiler, targets
import fly_ruler_core as fr


@fr.block
def Damper() -> None:
    x = fr.state("x", (1,))
    u = fr.input("u", (1,))
    fr.dynamics({x: -x + 2.0 * u})
    fr.output("y", x)


@fr.system
def Root() -> None:
    u = fr.input("u", (1,))
    damper = Damper("damper")
    u >> damper.u
    fr.export(y=damper.y)


builder = Root.build("Root")
program = compiler.prepare(builder, settings=ModelSettings(dt=0.1))
target_program = compiler.compile(program, target=targets.numpy)
model = runtime.bind(target_program)

u = model.u.build({"Root::u": [1.0]})
result = model.continuous_fn(0.0, model.x.build(), model.xd.build(), u, model.p.build())
print(model.y.read(result.y, by="path"))
```

`@fr.block` 声明的方程进入模型，`@fr.system` 把块连成系统，`Root.build("Root")` 生成顶层 IR，`compiler.prepare` 固定模型设置并得到模型程序，`compiler.compile` 为后端生成目标程序，`runtime.bind` 绑定可执行实例；省略 `target` 时使用 CasADi。之后所有读写都通过 `model` 上的变量视图完成：`{"Root::u": [1.0]}` 是完整路径寻址，`continuous_fn` 计算导数，`discrete_fn(t, x, xd, u, p)` 推进一步并返回新的连续状态、离散状态、输出与 effects。把 `target` 换成 `targets.numpy`、`targets.jax`，同一份声明就是另一个后端上的模型。

跟着[混合系统实作](/examples/hybrid-system)走一遍，会覆盖连续与离散状态、三个后端的解析值比对、Parquet 记录与回读。

## 教程目录

| 章节 | 讲什么 |
| --- | --- |
| [声明模型](/guide/modeling/compose) | `@fr.block`、`@fr.system`、端口与连接、层次、约束、effects 与 Jacobian |
| [表达式、形状与资源](/guide/modeling/expressions) | 信号数学、向量维度与形状规则、resource 载荷 |
| [PySignal、运算符与数学算子](/guide/modeling/signal-math) | 全部运算符、内建 math 算子、形状示例与后端限制 |
| [编译与后端](/guide/delivery/compile-options) | `ModelSettings`、三个后端、缓存策略、编译进度、依赖裁切与优化报告 |
| [运行与变量视图](/guide/runtime/run) | 初值、参数与输入怎么喂进去，平坦向量与完整路径怎么互转 |
| [代码生成与产物](/guide/delivery/artifacts) | native 扩展、独立 C++ 工程、PX4 模块与产物的保存与恢复 |
| [扩展与类型契约](/guide/delivery/extend) | 自定义 backend 协议、公开类型契约与 strict mypy |
| [用户算子与自定义导数](/guide/modeling/operators) | 数学定义、显式注册、JAX JVP/VJP、符号展开与新进程加载 |
| [声明预算与编译诊断](/guide/delivery/compile-budget) | 声明 DAG 预算与阶段诊断 |
| [排障](/guide/diagnostics/modeling) | 声明期与编译期的失败面，数值对不上时按什么顺序查 |

## 相关页面

- [声明式建模](/guide/concepts/modeling)：声明函数各自负责什么，完整路径怎么拼
- [编译与后端](/guide/concepts/compilation)：`ModelSettings`、缓存策略与跨后端差异
- [混合状态与输出时序](/guide/concepts/state-timing)：连续与离散状态在一步里怎么推进
- [记录与回读](/guide/runtime/recording)：把执行结果落到 Parquet
- [core 实现](/dev/components/core)：分层、公开接口与扩展方式
