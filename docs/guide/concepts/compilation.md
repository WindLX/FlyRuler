# 编译与后端

编译把声明期的模型 IR 变成某个数值后端上的可执行函数，并决定产物写到哪里、要不要复用缓存。读完这页你会知道 `CompilerSpec` 每个字段的含义与默认值，三个后端各自的行为边界，以及编译失败时该先看什么。

## 编译的三个阶段

```mermaid
flowchart LR
  builder["PyIrBuilder<br/>声明期模型 IR"] --> plan["PyCompiledPlan<br/>Rust 编译与诊断"]
  plan --> module["GeneratedModule<br/>按后端 lowering"]
  module --> model["CompiledModel<br/>x / xd / u / p / y 视图 + 可执行函数"]
```

第一阶段由 Rust 完成结构检查并产出编译计划，第二阶段由所选后端的生成器把计划降为后端代码，第三阶段把生成结果包装成带变量视图与产物信息的 `CompiledModel`。三个阶段的职责划分与源码位置见[开发者手册](../../dev/components/core.md)。

## CompilerSpec 字段

```python
spec = fr.CompilerSpec(
    backend=fr.backends.numpy,
    integrator="euler",
    dt=0.1,
    artifact_dir=Path("build/flyruler"),
    cache_policy="rebuild",
)
```

| 字段 | 默认值 | 含义与合法取值 |
| --- | --- | --- |
| `backend` | `fr.backends.numpy` | 必须是 `Backend` 对象；其余取值抛 `TypeError` |
| `integrator` | `None` | `None` 等价于 `"euler"`；其他名字取决于 core 里的积分器表 |
| `dt` | `0.01` | 积分步长，单位由模型自行约定 |
| `artifact_dir` | `Path("build/flyruler")` | 产物根目录；各后端在其中占独立子目录 |
| `cache_policy` | `"reuse"` | `"reuse"`、`"rebuild"`、`"readonly"`、`"off"` 之一，其他值抛 `ValueError` |
| `so3_integrator` | `"rkmk"` | SO3 状态的积分方式，`"rkmk"` 或 `"projected"` |
| `verbosity` | `"quiet"` | `"quiet"`、`"summary"`、`"detailed"`、`"debug"` 之一 |
| `color` | `True` | 只影响终端输出着色 |

`Compiler(spec).compile(builder)` 返回 `CompiledModel`。编译期校验集中在 `CompilerSpec` 构造时：`backend` 不是后端对象、`color` 不是布尔值抛 `TypeError`，其余字段取值越界抛 `ValueError`，错误消息会列出合法取值。

## 三个后端

| 后端对象             | 生成的函数数组  | 需要安装                    |
| -------------------- | --------------- | --------------------------- |
| `fr.backends.numpy`  | `numpy.ndarray` | 无，随 `fly-ruler` 一起安装 |
| `fr.backends.casadi` | CasADi `DM`     | CasADi 已在必需依赖里       |
| `fr.backends.jax`    | JAX 设备数组    | `uv sync --extra jax`       |

未安装可选后端时，`fr.backends.jax` 仍然存在，但它的每个方法都会抛出 `ImportError` 并给出安装提示，而不是退回另一个后端。FlyRuler 不会静默替换数值语义。

同一份声明可以在三个后端上分别编译，NumPy、CasADi、JAX 的计算结果必须一致；数组的存储形状不同（CasADi 是列向量），用 `backend.runtime.to_numpy(...)` 转换后即可比较。

## JAX 的进程级配置

JAX 在导入时就确定设备并初始化显存分配器，所以这些选择不能放进 `CompilerSpec`，必须在导入 JAX 之前设置：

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
| `enable_x64` | `JAX_ENABLE_X64` | 双精度开关；示例依赖它做 `1e-12` 级比对 |

只设置你显式给出的字段，其余交给启动器。已经导入 `jax` 之后再调用会抛 `RuntimeError`——晚设置不会有任何效果，FlyRuler 不会假装成功。

## 缓存策略与产物

| 取值         | 行为                                         |
| ------------ | -------------------------------------------- |
| `"reuse"`    | 产物与当前声明匹配时直接复用，否则重新编译   |
| `"rebuild"`  | 忽略已有产物，重新编译；声明改动频繁时最省心 |
| `"readonly"` | 只读已有产物，缺失即失败                     |
| `"off"`      | 完全绕过产物存储，只在内存里编译             |

编译成功后 `model.artifact` 给出产物位置与文件清单，Graph 靠它还原系统拓扑。产物路径含内容哈希，请使用 `model.artifact.path`，不要手工拼接内部目录。产物只影响复用与检查，不参与数值计算；`dt`、`integrator` 这类数值设置变了，产物也必须重新生成才能反映变化。

## 变量视图

`CompiledModel` 为每个数组提供视图：`x`、`xdot`、`xd`、`u`、`p` 可以 `build()`，`x`、`xd`、`y`、`effects` 可以 `read()`。`u`、`p`、`y` 的完整语义见[记录与回读](../runtime/recording.md)。

```python
x = model.x.build({"Root.plant::x": [1.0]})   # 按完整路径合成后端向量
values = model.x.read(x, by="path")           # 反向取回"路径 → 数组"
p = model.p.default()                         # 使用声明里的参数默认值
```

`build()` 未给出的信号使用声明默认值或零；键与声明不符抛带路径的 `ValueError`，视图本身不可构建时抛 `TypeError`。内部下标来自编译布局，不要假设某个下标永远对应某个状态。

## 编译失败时先看什么

结构问题（端口重名、连接不存在、状态没有对应的动力学声明）会在 Rust 阶段汇总为诊断，`compile` 直接抛 `ValueError`，消息里逐条列出问题；`model.compilation_report` 保留事件与耗时，`verbosity` 调到 `"summary"` 或 `"detailed"` 可以在终端看到过程。数值上对不上时依次检查初值、输入、步长与状态时序，排查顺序见[混合状态与输出时序](state-timing.md)。

## 相关页面

- [声明式建模](modeling.md)：编译的输入是怎么声明出来的
- [混合状态与输出时序](state-timing.md)：`discrete_fn` 的返回顺序
- [记录与回读](../runtime/recording.md)：把编译结果落盘并读回
- [API 参考](../../api/core/)：`CompilerSpec`、`Compiler`、`CompiledModel` 的完整签名
