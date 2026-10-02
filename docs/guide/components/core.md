# core：声明、编译与执行

`fly_ruler_core`（导入名 `fly_ruler_core`）是 FlyRuler 的建模内核：你用 `@fr.block` 与 `@fr.system` 把信号和方程声明成模型，再编译成能在 NumPy、CasADi 或 JAX 上直接调用的数值函数。它同时提供编译器、变量视图、后端选择和编译产物管理；具体机型的参数、气动数据与仿真流程由模型包和调用者提供。读完这页你能写出一个可编译的最小系统，知道编译产物落在哪里，并能在数值对不上时判断问题出在声明、编译还是执行。

## 用途

core 覆盖从声明到执行的各个环节，每个环节都有稳定的入口：

| 你想要的能力 | 入口 |
| --- | --- |
| 声明状态、参数、输入与输出 | `fr.state`、`fr.dstate`、`fr.param`、`fr.input`、`fr.output` |
| 声明方程与离散更新 | `fr.dynamics`、`fr.next_step`、`fr.constrain`、`fr.effects` |
| 组装系统、连接与导出 | `@fr.system`、`fr.connect`（或 `>>`）、`fr.export`、`fr.jacobian` |
| 编译与选择后端 | `fr.Compiler`、`fr.CompilerSpec`、`fr.targets` |
| 读取初值、参数与变量信息 | `CompiledModel.x/xdot/xd/u/p/y/effects`、`fr.VariableView` |
| 管理编译产物 | `CompiledModel.artifact`、`CompilerSpec.artifact_dir`、`CompilerSpec.cache_policy` |

标准物理块、工程函数与记录回读在 [std](std.md)：`fly_ruler_std` 的每个块都建立在 core 的声明接口上，读它们的源码是学习声明接口最快的路径。机型相关的动力学在各自的模型包里，模型包用 core 组装系统、用 std 的块写方程。

## 安装

core 随统一发行包一起安装：

```bash
pip install fly-ruler
```

```python
import fly_ruler_core as fr
```

NumPy 与 CasADi 是必需依赖。JAX 是可选后端，用 `pip install "fly-ruler[jax]"` 安装；需要 64 位浮点与固定平台时，在导入后设置进程级策略：

```python
fr.configure_jax_runtime(
    fr.JaxRuntimePolicy(platforms=("cpu",), preallocate=False, enable_x64=True)
)
```

在源码仓库里工作用 `just setup`，需要 JAX 时用 `just setup-jax`。目标后端没有安装时 core 直接抛出安装错误，不会悄悄换用另一种数值语义。

## 使用范式

### 声明模型

声明阶段只描述信号和关系，块函数与系统函数都不做数值计算：

<<< @/../packages/fly_ruler/examples/mainline/hybrid_system.py#plant

<<< @/../packages/fly_ruler/examples/mainline/hybrid_system.py#system

`fr.state` 声明连续状态，由积分器推进；`fr.dstate` 声明离散状态，每一步直接更新；`fr.param` 声明带默认值的参数；`fr.input` 声明外部输入。块里的 `fr.dynamics({x: ...})` 给出连续状态的导数，`fr.next_step({xd: ...})` 给出离散状态的下一步取值，`fr.output` 暴露对外可读的量。系统里 `u >> plant.u` 把根输入连到块的输入端口，`fr.export(position=plant.position)` 把块输出提升成根输出。名字会进入完整路径，例如 `Root.plant::x` 与 `Root::position`。

声明层面的细节——每个声明函数的职责、作用域限制与完整路径的拼法——见[声明式建模](../concepts/modeling.md)。

### 编译

<<< @/../packages/fly_ruler/examples/mainline/hybrid_system.py#compile

`CompilerSpec` 保存数值积分、artifact 缓存与报告设置；目标后端由 `compile(..., target=...)` 选择：

| 字段 | 默认值 | 含义 |
| --- | --- | --- |
| `integrator` | `"euler"` | 连续状态的积分方法名 |
| `so3_integrator` | `"rkmk"` | SO(3) 状态的积分方式，可选 `"rkmk"` 或 `"projected"` |
| `dt` | `0.01` | 离散化步长，单位为秒 |
| `artifact_dir` | `build/flyruler` | 编译产物的根目录 |
| `cache_policy` | `"reuse"` | 产物复用策略：`"reuse"`、`"rebuild"`、`"readonly"`、`"off"` |
| `verbosity` | `"quiet"` | 编译进度输出级别 |
| `color` | `True` | 终端输出是否着色 |

`System.build("Root")` 从声明定义构造顶层 IR，再交给 `Compiler.compile(builder, target=...)`；省略 `target` 时使用 NumPy。同一份 IR 可以分别指定 `fr.targets.numpy`、`fr.targets.casadi` 或 `fr.targets.jax`。`cache_policy="rebuild"` 重新生成产物，`"readonly"` 在产物缺失时失败而不会重新编译。

### 准备初值、参数与输入

<<< @/../packages/fly_ruler/examples/mainline/hybrid_system.py#state

`CompiledModel` 为每一类变量提供一个视图，视图按完整路径或变量名读写平坦向量。`build({...})` 用给定值构造向量，没有给出的路径用默认值或零填充；`model.p.default()` 取参数默认值向量。系统级输入与导出的输出位于根路径下（`Root::u`、`Root::position`），块内部的变量带实例前缀（`Root.plant::x`）。

### 推进仿真

<<< @/../packages/fly_ruler/examples/mainline/hybrid_system.py#step

`model.discrete_fn(t, x, xd, u, p)` 返回 `(x, xd, y, effects)`：连续状态与离散状态在同一次调用里推进，`y` 是这一时刻的输出，`effects` 是声明过的派生量。`model.continuous_fn` 只计算导数，`model.constrain_fn` 单独施加状态约束。用 `model.x.read(flat, by="path")` 把平坦向量拆回带完整路径的字典，便于断言、画图与记录。执行顺序与输出时刻的约定见[混合状态与输出时序](../concepts/state-timing.md)。

### 切换后端

后端对象决定 lowering、代码生成与运行期算子，声明代码与执行代码都不需要改：

```python
builder = System.build("Root")
compiler = fr.Compiler(fr.CompilerSpec(dt=0.1))
for target in (fr.targets.numpy, fr.targets.casadi, fr.targets.jax):
    model = compiler.compile(builder, target=target)
```

各后端的数组类型不同，`model.to_numpy(...)` 把它们统一转成宿主 NumPy 数组，用于断言、记录与画图。

## 示例

- [首个完整任务](../quickstart.md)：十步递推、三个后端、记录与回读；主线源码为 `packages/fly_ruler/examples/mainline/hybrid_system.py`
- [声明式建模](../concepts/modeling.md)：声明函数的职责与完整路径的组成
- [编译与后端](../concepts/compilation.md)：缓存策略、产物目录与跨后端差异
- `packages/fly_ruler/examples/core/codegen_demo.py`：查看编译产物与生成的代码

## 排障

| 现象 | 先查什么 |
| --- | --- |
| 声明期抛异常 | 名字、维度与作用域：`fr.input` 在块里是组件端口、在系统里是根输入；`fr.state`、`fr.param` 只能在块里使用 |
| 编译期抛 `ValueError` 并带诊断清单 | 未连接的输入端口、重复的实例名、缺少 `fr.dynamics` 或 `fr.next_step` |
| 数值与预期不符 | 初值、输入、`dt`、`integrator` 与[混合状态与输出时序](../concepts/state-timing.md)；跨后端差异用一个最小模型逐项对比 |
| 改了声明但结果没变 | 确认改动进入 `System.build()` 生成的 IR，并检查完整路径与初值；默认 `"reuse"` 按声明、编译器与 backend 内容键复用匹配产物，强制重建可用 `cache_policy="rebuild"` |
| 找不到路径 | 用 `model.x.keys` 或 `model.x.infos` 打印实际路径；系统级输入与导出的输出没有实例前缀 |
| 找不到符号或类型 | 绑定类型的声明在 `packages/fly_ruler/python/fly_ruler_core/_core.pyi`，导入名见 [API 参考](../../api/core/index.md) |

## 相关页面

- [声明式建模](../concepts/modeling.md)：声明函数各自负责什么
- [编译与后端](../concepts/compilation.md)：`CompilerSpec` 与三个后端
- [记录与回读](../runtime/recording.md)：把执行结果落到 Parquet
- [core 实现](../../dev/components/core.md)：分层、公开接口与扩展方式
