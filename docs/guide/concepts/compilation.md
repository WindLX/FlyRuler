# 编译与后端

编译把声明期的模型 IR 变成某个数值后端上的可执行函数，并决定产物写到哪里、要不要复用缓存。读完这页你会知道模型设置、生成选项与操作环境各自的含义，三个后端各自的行为边界，以及编译失败时该先看什么。

## 准备、生成与运行绑定

```mermaid
flowchart LR
  declaration["ModelDeclaration<br/>封口IR与独立源资产"] --> prepare["compiler.prepare<br/>ModelProgram"]
  prepare --> compile["compiler.compile<br/>TargetProgram"]
  compile --> runtime["runtime.bind<br/>RuntimeInstance"]
```

`prepare` 调用 Rust 完成结构检查并保留计划、模型设置、布局与资产；`compile` 为明确目标生成文件；`bind` 绑定目标的运行依赖，创建变量视图和可执行函数。保存产物后，接收方可以直接从路径恢复，不需要原声明脚本或编译器对象。职责与源码位置见[开发者手册](../../dev/components/core.md)。

## 三类设置各管一件事

```python
from fly_ruler_core import runtime

from pathlib import Path

from fly_ruler_core import (
    CompileOptions,
    ModelSettings,
    OperationContext,
    artifacts,
    compiler,
    targets,
)

context = OperationContext(store=Path("build/flyruler"), cache="reuse")
program = compiler.prepare(
    System.build("Root"),
    settings=ModelSettings(integrator="euler", dt=0.1),
    context=context,
)
target = compiler.compile(
    program,
    target=targets.numpy,
    options=CompileOptions(prune_unused=True),
    context=context,
)
model = runtime.bind(target)
```

| 类型 | 字段与默认值 | 职责 |
| --- | --- | --- |
| `ModelSettings` | `integrator="euler"`、`dt=0.01`、`so3_integrator="rkmk"` | 数值语义，随模型程序保存；后续生成和运行不能覆盖 |
| `CompileOptions` | `prune_unused=True`、`casadi=CasadiOptions()` | 目标生成决策；CasADi 的 Block 策略见[编译教程](../components/core/03-compile.md#casadi-的-block-表示) |
| `OperationContext` | `store=None`、`cache="reuse"`、`verbosity="quiet"`、`color=True` | 本次操作的存储与诊断，不作为模型设置恢复 |

SO(3) 积分方式可选 `"rkmk"` 与 `"projected"`；缓存可选 `"reuse"`、`"refresh"` 与 `"readonly"`；输出级别可选 `"quiet"`、`"summary"`、`"detailed"` 与 `"debug"`。没有持久 store 时，操作使用自己持有的临时产物；要交付模型，显式调用 `artifacts.save`。

目标由 `compiler.compile(program, target=...)` 选择；省略时使用 CasADi。模型准备一次后，可以为不同目标分别生成，而不重新声明系统。`TargetProgram` 保留目标的运行类型，传给 `bind` 时可推导对应模型；从路径恢复得到运行类型联合，在需要 CasADi 等专用能力时用 `isinstance` 明确收窄。

## 三个后端

| 编译目标 | 生成模型类型 | 运行数组类型 | 需要安装 |
| --- | --- | --- | --- |
| `targets.numpy` | `RuntimeInstance` | `numpy.ndarray` | 无，随 `fly-ruler` 一起安装 |
| `targets.casadi` | `CasadiModel` | CasADi `DM` | CasADi 随 `fly-ruler` 安装 |
| `targets.jax` | `RuntimeInstance` | JAX 设备数组 | 可选依赖：`uv add "fly-ruler[jax]"` |

`backends` 是 backend 实现及其运行时操作的命名空间；编译目标由 `targets` 提供。JAX 源码生成不要求加载 JAX，绑定或运行时缺少依赖才会报告安装错误，不会回退到其他后端。

同一份声明可以分别编译到不同目标。数值结果按后端原生数组返回；用 `model.to_numpy(value)` 显式转为宿主 NumPy 数组后可进行跨后端比较。这个转换不会恢复已丢失的精度：JAX 若先以 float32 计算，即使转成 NumPy float64 数组，低位信息也不会回来。

## JAX 的进程级配置

JAX 默认使用 float32，FlyRuler 不会自动启用 x64。JAX 在导入时就确定设备、精度策略并初始化显存分配器，所以这些选择不属于模型设置，必须在首次导入 JAX 之前设置。需要 float64 时由调用者显式打开；下面的 CPU+x64 配置用于需要高精度的比较示例，并非普通运行的前置条件：

```python
from fly_ruler_core.runtime.jax_config import JaxRuntimePolicy, configure_jax_runtime

configure_jax_runtime(
    JaxRuntimePolicy(platforms=("cpu",), preallocate=False, enable_x64=True)
)
```

| 字段 | 对应环境变量 | 说明 |
| --- | --- | --- |
| `platforms` | `JAX_PLATFORMS` | 例如 `("cpu",)`；空元组或重复值抛 `ValueError` |
| `preallocate` | `XLA_PYTHON_CLIENT_PREALLOCATE` | 是否预分配显存 |
| `memory_fraction` | `XLA_PYTHON_CLIENT_MEM_FRACTION` | 取值范围 `(0, 1]` |
| `allocator` | `XLA_PYTHON_CLIENT_ALLOCATOR` | 与 `preallocate`、`memory_fraction` 互斥 |
| `enable_x64` | `JAX_ENABLE_X64` | 显式启用 float64；默认关闭，JAX 使用 float32；严格到 `1e-12` 的示例会主动开启 |

只设置你显式给出的字段，其余交给启动器。已经导入 `jax` 之后再调用会抛 `RuntimeError`——晚设置不会有任何效果，FlyRuler 不会假装成功。

## 缓存策略与产物

| `OperationContext.cache` | 行为                         |
| ------------------------ | ---------------------------- |
| `"reuse"`                | 内容身份匹配时复用，否则生成 |
| `"refresh"`              | 强制重新生成目标产物         |
| `"readonly"`             | 只读已有产物，缺失即失败     |

`store=None` 表示不使用持久缓存；它不是第四种缓存策略。store 的物理位置、报告详细程度与颜色不进入模型数学身份。

`artifacts.save(program_or_target, output_dir=...)` 保存完整依赖闭包。`artifacts.open(path).describe()` 只读摘要，`.topology()` 只读拓扑，`artifacts.read_program(path)` 恢复可再次生成目标的模型程序；`runtime.bind(path)` 按产物记录的目标绑定运行环境，不接收覆盖目标或数值设置。旧公共格式明确拒绝，需从声明重新生成。

内容身份覆盖规范 IR、数值设置、资产和目标生成要求；同名同设置但不同方程的模型不能共用数值代码。产物路径由返回对象给出，不要手工拼接内部缓存目录。

## 依赖裁切

声明期写下的表达式并不都会进入一次仿真的结果：某个块里的中间量可能既不是状态导数、也不参与更新、约束、顶层导出或 effects，只是调试或早期建模留下的分支。`CompileOptions.prune_unused` 控制代码生成阶段是否按执行入口的依赖闭包把这类不可达的根裁掉，默认开启。

裁切的对象是**表达式根**，也就是每个执行入口（连续、动力学、转移、约束、观测）所依赖的表达式；它不做代数化简，也不替后端做优化。所有状态依旧存在，变量路径、shape、存储顺序、`u` / `p` 槽位和输出时序都不变，因此裁切前后同一次仿真的数值结果一致，区别只在生成代码里少了哪些计算。`model.optimization` 给出只读的裁切结果，`model.target_program.description.prune_unused` 记录本次编译采用的策略；细节与可运行示例见[编译与后端](../components/core/03-compile.md#依赖裁切与优化报告)。

## 变量视图

`RuntimeInstance` 为每个数组提供视图：`x`、`xdot`、`xd`、`u`、`p` 可以 `build()`，`x`、`xd`、`y`、`effects` 可以 `read()`。`u`、`p`、`y` 的完整语义见[记录与回读](../runtime/recording.md)。

```python
x = model.x.build({"Root.plant::x": [1.0]})  # 按完整路径合成后端向量
values = model.x.read(x, by="path")  # 反向取回"路径 → 数组"
p = model.p.default()  # 使用声明里的参数默认值
```

`build()` 未给出的信号使用参数默认值或零；未知路径、未知短名称抛 `KeyError`，值的形状不匹配抛 `ValueError`，只读空间调用 `build()` 抛 `TypeError`。内部下标来自编译布局，不要假设某个下标永远对应某个状态。

## 编译失败时先看什么

结构问题（端口重名、连接不存在、状态没有对应的动力学声明）会在 Rust 阶段汇总为诊断，`prepare` 直接抛 `ValueError`，消息里逐条列出问题；`model.compilation_report` 保留事件与耗时，`verbosity` 调到 `"summary"` 或 `"detailed"` 可以在终端看到过程。数值上对不上时依次检查初值、输入、步长与状态时序，排查顺序见[混合状态与输出时序](state-timing.md)。

## 相关页面

- [声明式建模](modeling.md)：编译的输入是怎么声明出来的
- [混合状态与输出时序](state-timing.md)：`discrete_fn` 的返回顺序
- [记录与回读](../runtime/recording.md)：把编译结果落盘并读回
- [API 参考](../../api/core/)：`ModelSettings`、`compiler`、`artifacts` 与 `RuntimeInstance` 的完整签名
