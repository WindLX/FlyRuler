# 编译与后端

编译把声明期的模型 IR 变成某个数值后端上的可执行函数，并决定产物写到哪里、要不要复用缓存。读完这页你会知道 `CompilerSpec` 每个字段的含义与默认值，四个后端各自的行为边界，以及编译失败时该先看什么。

## 编译的三个阶段

```mermaid
flowchart LR
  builder["PyIrBuilder<br/>声明期模型 IR"] --> plan["PyCompiledPlan<br/>Rust 编译与诊断"]
  plan --> module["BackendProgram<br/>按后端 lowering"]
  module --> model["CompiledModel<br/>x / xd / u / p / y 视图 + 可执行函数"]
```

第一阶段由 Rust 完成结构检查并产出编译计划，第二阶段由所选后端的生成器把计划降为后端代码，第三阶段把生成结果包装成带变量视图与产物信息的 `CompiledModel`。三个阶段的职责划分与源码位置见[开发者手册](../../dev/components/core.md)。

## CompilerSpec 字段

```python
spec = fr.CompilerSpec(
    integrator="euler",
    dt=0.1,
    artifact_dir=Path("build/flyruler"),
    cache_policy="rebuild",
)
builder = System.build("Root")
model = fr.Compiler(spec).compile(builder, target=fr.targets.numpy)
```

| 字段 | 默认值 | 含义与合法取值 |
| --- | --- | --- |
| `integrator` | `"euler"` | 连续状态积分方法名；目标选择在 `compile(..., target=...)` 中单独给出 |
| `dt` | `0.01` | 离散化步长，单位为秒 |
| `artifact_dir` | `Path("build/flyruler")` | 产物根目录；各后端在其中占独立子目录 |
| `cache_policy` | `"reuse"` | `"reuse"`、`"rebuild"`、`"readonly"`、`"off"` 之一，其他值抛 `ValueError` |
| `so3_integrator` | `"rkmk"` | SO3 状态的积分方式，`"rkmk"` 或 `"projected"` |
| `verbosity` | `"quiet"` | `"quiet"`、`"summary"`、`"detailed"`、`"debug"` 之一 |
| `color` | `True` | 只影响终端输出着色 |
| `casadi` | `CasadiOptions()` | CasADi Block 的 `auto`/`mx`/`sx` 表示与精确路径覆盖，见[编译教程](../components/core/03-compile.md#casadi-的-block-表示) |
| `prune_unused` | `True` | 是否按执行入口裁掉不可达的表达式根；见下面的[依赖裁切](#依赖裁切) |

`CompilerSpec` 不选择 backend。`Compiler.compile(builder)` 默认使用 CasADi；显式指定时用 `target=fr.targets.numpy`、`fr.targets.casadi`、`fr.targets.jax` 或 `fr.targets.torch`。配置构造时会检查 `so3_integrator`、`cache_policy`、`verbosity` 的枚举值、`color` 类型以及 `prune_unused` 是否为 `bool`（不是则抛 `TypeError`）；积分方法与步长的可用性由后续编译阶段判定。

## 四个后端

| 编译目标 | 生成模型类型 | 运行数组类型 | 需要安装 |
| --- | --- | --- | --- |
| `fr.targets.numpy` | `CompiledModel` | `numpy.ndarray` | 无，随 `fly-ruler` 一起安装 |
| `fr.targets.casadi` | `CasadiModel` | CasADi `DM` | CasADi 随 `fly-ruler` 安装 |
| `fr.targets.jax` | `CompiledModel` | JAX 设备数组 | 可选依赖：`uv sync --extra jax` |
| `fr.targets.torch` | `TorchModel` | `torch.Tensor` | 可选依赖：`uv sync --extra torch` |

`fr.backends` 是 backend 实现及其运行时操作的命名空间；编译目标由 `fr.targets` 提供。未安装可选 JAX 或 PyTorch 时，使用对应目标会报告安装错误，不会回退到其他后端。

同一份声明可以分别编译到不同目标。数值结果按后端原生数组返回；用 `model.to_numpy(value)` 显式转为宿主 NumPy 数组后可进行跨后端比较。这个转换不会恢复已丢失的精度：JAX 若先以 float32 计算，即使转成 NumPy float64 数组，低位信息也不会回来。

## PyTorch 后端：设备、精度与可微执行

与 JAX 的进程级配置不同，PyTorch 的设备与精度写在编译目标上，只作用于这一个模型：

```python
model = fr.Compiler(spec).compile(builder, target=fr.targets.TorchTarget(device="cuda", dtype="float64"))
```

`fr.targets.torch` 是 `TorchTarget()` 的简写，等价于 CPU、float32。`TorchTarget` 的 `dtype` 只接受 `"float32"` 与 `"float64"`，`device` 接受 PyTorch 设备字符串（`"cpu"`、`"cuda"`、`"cuda:1"`）。同一进程可以同时持有 CPU/float32 与 CUDA/float64 的模型，互不影响；设备与精度进入产物缓存键，加载产物时请求的目标必须与保存时一致。

生成的模型走 eager 执行：`discrete_fn` 等函数的返回值是普通 `torch.Tensor`，保留自动微分依赖，可以直接接 `torch.autograd.grad`、`torch.func.jacrev` 做外层求导，不需要 `torch.compile`。`model.to_numpy(...)` 是所有权边界：先 `detach()` 断开计算图再同步到主机，所以记录与断言不会意外持有梯度；需要梯度时继续使用后端原生张量。

批量执行用统一视图：`model.batched(batch_size=B)` 返回固定批大小的 `BatchModel`，复用同一份编译函数，每个模型实例占一行。`x`、`xd` 逐行给出 `(B, D)`；`u`、`p` 可以给共享的一行或逐行 `(B, D)`；`t0` 接受共享标量或逐行 `(B, 1)`。批大小只是视图参数，换 `B` 不需要重新编译，也不触发 PyTorch 侧重编译。native 批量扩展（`NativeBatchTarget`）走的是另一条路：批大小固定在编译产物里，执行在 C++ 扩展上，二者按需要选择。

想在自己的机器上对比各后端的构图、冷编译、缓存命中与热运行成本，可以运行仓库自带的 `packages/fly_ruler/scripts/benchmark_backends.py`：它在同一份 RK4 模型上测量，PyTorch 热运行关闭梯度并同步 CUDA，输出 JSON 里带上平台与库版本。这些是普通 Linux 计时，只用于同机比较，不是实时系统的 WCET 保证。

## JAX 的进程级配置

JAX 默认使用 float32，FlyRuler 不会自动启用 x64。JAX 在导入时就确定设备、精度策略并初始化显存分配器，所以这些选择不能放进 `CompilerSpec`，必须在首次导入 JAX 之前设置。需要 float64 时由调用者显式打开；下面的 CPU+x64 配置用于需要高精度的比较示例，并非普通运行的前置条件：

```python
fr.configure_jax_runtime(
    fr.JaxRuntimePolicy(platforms=("cpu",), preallocate=False, enable_x64=True)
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

| 取值         | 行为                                         |
| ------------ | -------------------------------------------- |
| `"reuse"`    | 产物与当前声明匹配时直接复用，否则重新编译   |
| `"rebuild"`  | 忽略已有产物，重新编译；声明改动频繁时最省心 |
| `"readonly"` | 只读已有产物，缺失即失败                     |
| `"off"`      | 完全绕过产物存储，只在内存里编译             |

编译成功后，若使用缓存策略，`model.artifact` 给出产物位置与文件清单；`cache_policy="off"` 时它为 `None`。当前 artifact manifest 使用 schema 5，Python 计划产物与 `plan_summary.json` 使用 schema 9，压缩后的 Rust `CompiledPlan` envelope 使用 schema 11；后端布局写在 program artifact 的 `layout.json`。产物路径含内容哈希，请使用 `model.artifact.path`，不要手工拼接内部目录。缓存用于复用与检查，不改变数值语义；修改数值设置会改变后端产物内容键。产物里记着编译时的数值设置，其中包含 `prune_unused`；加载不认识的旧 schema 时不做兼容推断，直接报错要求重新编译。

## 依赖裁切

声明期写下的表达式并不都会进入一次仿真的结果：某个块里的中间量可能既不是状态导数、也不参与更新、约束、顶层导出或 effects，只是调试或早期建模留下的分支。`CompilerSpec.prune_unused` 控制代码生成阶段是否按执行入口的依赖闭包把这类不可达的根裁掉，默认开启。

裁切的对象是**表达式根**，也就是每个执行入口（连续、动力学、转移、约束、观测）所依赖的表达式；它不做代数化简，也不替后端做优化。所有状态依旧存在，变量路径、shape、存储顺序、`u` / `p` 槽位和输出时序都不变，因此裁切前后同一次仿真的数值结果一致，区别只在生成代码里少了哪些计算。`model.optimization` 给出只读的裁切结果，`model.settings.prune_unused` 记录本次编译采用的策略；细节与可运行示例见[编译与后端](../components/core/03-compile.md#依赖裁切与优化报告)。

## 变量视图

`CompiledModel` 为每个数组提供视图：`x`、`xdot`、`xd`、`u`、`p` 可以 `build()`，`x`、`xd`、`y`、`effects` 可以 `read()`。`u`、`p`、`y` 的完整语义见[记录与回读](../runtime/recording.md)。

```python
x = model.x.build({"Root.plant::x": [1.0]})  # 按完整路径合成后端向量
values = model.x.read(x, by="path")  # 反向取回"路径 → 数组"
p = model.p.default()  # 使用声明里的参数默认值
```

`build()` 未给出的信号使用参数默认值或零；未知路径、未知短名称抛 `KeyError`，值的形状不匹配抛 `ValueError`，只读空间调用 `build()` 抛 `TypeError`。内部下标来自编译布局，不要假设某个下标永远对应某个状态。

## 编译失败时先看什么

结构问题（端口重名、连接不存在、状态没有对应的动力学声明）会在 Rust 阶段汇总为诊断，`compile` 直接抛 `ValueError`，消息里逐条列出问题；`model.compilation_report` 保留事件与耗时，`verbosity` 调到 `"summary"` 或 `"detailed"` 可以在终端看到过程。数值上对不上时依次检查初值、输入、步长与状态时序，排查顺序见[混合状态与输出时序](state-timing.md)。

## 相关页面

- [声明式建模](modeling.md)：编译的输入是怎么声明出来的
- [混合状态与输出时序](state-timing.md)：`discrete_fn` 的返回顺序
- [记录与回读](../runtime/recording.md)：把编译结果落盘并读回
- [API 参考](../../api/core/)：`CompilerSpec`、`Compiler`、`CompiledModel` 的完整签名
