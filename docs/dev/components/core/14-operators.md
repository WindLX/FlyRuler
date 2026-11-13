# 用户算子：IR、后端绑定与持久化

用户算子在建模语言中是通用 `call`，在生成目标时绑定应用显式注册的后端实现。Rust 持有数学契约、连接和类型；Python 负责提供者绑定及产物要求。本文解释这条边界如何贯通声明、编译、用户导数和恢复，使用方法见[用户章节](../../../guide/components/core/08-operators.md)。

## 源码阅读表

Python 路径相对 `packages/fly_ruler/python/fly_ruler_core/`：

| 入口 | 职责 |
| --- | --- |
| `model/operators.py` | 数学定义、shape/dtype、属性约束与契约编解码；不访问提供者 |
| `operators/__init__.py` | 后端实现、显式注册表及能力/导数阶数查询 |
| `operators/_requirements.py` | 生成需求解析、保存需求解码与提供者修订核对 |
| `operators/_binding.py` | 每次生成构图或执行绑定独立创建工厂快照和 Tensor adapter |
| `api/_math.py` | `fr.math.call` 的声明门面 |
| `codegen/python/analysis.py` 与 `expression_program.py` | 后端需求解析、SSA/CSE 语义身份 |
| `codegen/python/` 中的 `numpy_lowering.py`、`casadi_lowering.py`、`generator.py` | 调用表达式、生成源码与符号构建 |
| `artifacts/store.py`、`_publication.py` 与 `codec.py` | 分层内容键、闭包发布与保存、纯读解码 |
| `runtime/python.py` 与 `runtime/loading.py` | 数值绑定入口、执行生成模块与绑定运行提供者 |
| `compiler/_generation.py` 与 `projects.py` | 分别负责目标文件生成与工程导出；编译身份由 compiler 组装，artifacts 只负责通用内容键与发布机制 |

Rust 路径相对 `packages/fly_ruler/rust/src/`：

| 入口 | 职责 |
| --- | --- |
| `ir/call.rs` 与 `metadata.rs` | 持久化契约、调用收集与元数据检查 |
| `ir/expr.rs` | 表达式的可选调用描述 |
| `ffi/` 中的 `authoring.rs`、`builder.rs`、`compiled.rs` | 类型化构造与调用需求 JSON 边界 |
| `compiler/lower.rs` 与 `jacobian.rs` | 引用替换与 Jacobian 展开时保留描述 |
| `compiler/artifact.rs` | 按执行切片收集算子能力需求 |

跨 FFI 的 Python 契约同步在 `_core.pyi`。外部提供者教学源与回归分别为 `packages/fly_ruler/examples/core/operators.py` 和 `packages/fly_ruler/tests/core/test_operator_call.py`。

## 一条调用的数据流

```mermaid
flowchart TB
  provider["应用提供者<br/>定义、后端工厂和修订"]
  declaration["fr.math.call<br/>输入信号与静态属性"]
  ir["Rust ExprNode<br/>数学契约与元数据"]
  plan["CompiledPlan<br/>执行切片与导数需求"]
  generation["目标生成<br/>源码或闭合符号图"]
  artifact["TargetProgram<br/>文件、模型与算子要求"]
  binding["runtime.bind<br/>加载文件并绑定数值实例"]
  runtime["模型函数<br/>调用已绑定实现"]
  contract["数学契约<br/>OperatorDefinition"] --> declaration
  declaration --> ir
  ir --> plan
  plan --> generation
  provider --> generation
  generation --> artifact --> binding --> runtime
  provider --> binding
```

应用用 `model.operators` 描述数学契约，构建和准备不要求任何执行注册。`operators.register` 独立登记同契约的后端实现，供真正需要实现的阶段查询。`fr.math.call` 将规范化属性和数学定义编码为 JSON，通过 `operator_call` 连接已有 Signal；FFI 不传函数对象。后端分析从编译计划收集实际需要的调用，解析能力与实现修订。NumPy/JAX 生成源码，在 `runtime.bind` 时执行模块并绑定工厂；CasADi 在生成阶段绑定符号工厂，保存闭合函数图，数值绑定不再要求原提供者。执行函数只访问已绑定的 `_CALLS`，不逐步查询全局注册表。

Python 生成模块恢复按保存的运行需求核对当前注册并绑定实现；完全降低的目标直接恢复已有函数或二进制。模型再生成另按计划调用核对生成需求；仅导出已有 CasADi 目标且无需重新 lowering 时可以复用保存图。artifact 不负责提供者发现和导入。

## 数学定义与实现身份分开

`OperatorDefinition` 包含稳定 `id`、语义 `version`、有序输入 TensorSpec、单输出 TensorSpec、静态属性 schema 和 `contract`。Python 将定义的输入规格和属性映射冻结，Rust 对应结构位于 `ir/call.rs`。定义中的 `Float` / `Bool` 是逻辑类型，物理精度沿用目标设置；这使同一 IR 可选择 NumPy、JAX 或 CasADi。

`BackendImplementation` 将一个后端工厂、`revision`、能力集合和最高导数阶数绑定到同一定义。工厂取得只读规范化属性，返回该调用配置的纯函数。相同 ID/版本下定义或实现不一致时注册失败；已编译模型持有函数和需求快照，不能被后来注册活动重新解释。

数学公式、端口、定义域或分支约定变化属于语义版本；同一契约下的求值/导数实现变化属于后端修订。实现代码由应用发布，不依赖 artifact 中的模块名、自动扫描或可执行对象序列化。

## IR 节点和元数据不变量

调用继续使用 `ExprNode::Expr`，其 `op="call"`，可选 `call` 字段包含 `OperatorCall { definition, attributes }`。输出 shape/dtype 同时保留在表达式元数据中，由定义决定；Rust 校验它们与定义一致。普通操作不携带这个字段，序列化时省略 `None`。

Rust `infer_call_meta` 校验定义非空、合法静态形状、输入数量、每个输入的 shape/dtype、属性类型与数值范围。Python 的 `AttributeSpec` 先校验默认值、属性名、类型及边界并补齐默认属性，Rust 再校验实际持久化调用。调用的 kwargs 不承载动态属性，非 `call` 节点也不能附着用户定义。

信号引用替换和 Jacobian 展开复制调用描述，不能只保留 `op`。SSA/CSE 的语义指纹包含描述、输入和输出元数据：同定义、同属性且输入相同的公共表达式可以合并；改变属性或输入后不能误合并。`collect_calls` 在表达式作用域按 ID 消重，Signal 包装和内部 Expr 可共享 ID，不能在访问包装时提前吞掉内部调用。

活调用收集必须与执行切片使用同一名称口径：`dynamics`、`next_step`、`constraints` 在计划中以完整状态路径为键，切片按块内名称选择，因此查找时先取状态路径的末段；输出和 effects 保持原键。不能因为方程没有对应的显式输出，就丢掉其中的算子需求；真正裁掉的输出仍不要求其提供者。

运行中间量不进入 IR。用户求解器可在一次 AD 中持有活跃集、分解或其他残差，但它们不是模型状态、输出端口或可持久化对象。

## 活根、能力与后端 adapter

`CompiledPlan::operator_calls` 使用连续与约束执行切片，在 `prune_unused=True` 时只收集保留根；关闭裁切则覆盖完整计划。Jacobian 查询的展开表达式单独带导数阶数 `1`，因此原始输出和导数查询可以对同一算子提出不同能力要求。资源与表达式程序仍沿用已有分析路径。

Python `_requirements` 解析目标实现，形成不可变 `_CallRequirement`：定义、规范属性、模型路径、导数阶数、backend、revision 和所需能力共同组成绑定快照。绑定、缓存和恢复消费类型化快照；仅在生成源码、manifest 和内容键处编码，读取由 `_restore_requirements` 统一解码，不在每次校验和工厂调用中重复拼装嵌套字典。求值要求 `value`；JAX 模型要求 `jit`；系统 Jacobian 在 JAX、CasADi 分别要求 `jvp`、`symbolic_ad`，并检查最高阶数。NumPy 不支持系统 Jacobian。Native 与工程导出在 C 生成前另外要求 CasADi 的 `codegen`。

NumPy、JAX lowering 与 CasADi lowering 都将节点变成对 `_CALLS[key]` 的函数调用。key 是调用描述的规范 JSON，不引入另一个哈希门禁。`_bind_calls` 按不同描述绑定一次工厂，生成的函数保留后端原生微分规则：

- NumPy/JAX adapter 将输入恢复成定义的 shape，检查输出 shape 与逻辑 dtype。JAX 检查使用追踪时已知的元数据，不把 tracer 转成宿主数组。
- CasADi 标量/向量分别采用 `1×1` / `n×1`，矩阵采用定义的二维形状；检查输出符号形状，逻辑 Bool 的数值语义由提供者保持。
- CasADi 原始值和普通符号 AD 来自用户符号实现；native、native batch、C++、PX4 继续使用已有 C 生成和包装链路，不在生成 C 中保留 Python 回调。

能力集合是提供者的支持契约。框架检查自身发起的查询；外部 `jax.grad`、`jax.linearize` autograd 等变换直接由后端执行。单独声明 `vmap` 不证明样本/方向组合正确，单独声明 `jvp` 也不能补写规则。

## 方向批处理与中间量复用

用户规则决定可复用的中间量，调用方决定复用是否发生。对一个基准点先 `jax.linearize`，再 `vmap` 推送函数，可以保留一次线性化的残差；四次独立 `jvp` 是四次独立工作。示例的平方规则见：

<<< @/../packages/fly_ruler/examples/core/operators.py#operator-jax

对于更昂贵的线性求解 $Az=b$，在对称正定的稳定定义域上微分得到

$$
(dA)z+A\,dz=db,\qquad A\,dz=db-(dA)z.
$$

令 $A=LL^T$。用户规则可以先计算一次 Cholesky 分解，使用它求原始值 $z$，再把 $db-(dA)z$ 作为方向右端求解。四个方向组成多个右端时，推送函数复用基准的 $L$，而不是显式求逆或重复分解。需要对 $A$ 和 $b$ 求导时，两者都是输入；只停止求导分支选择，不等于冻结整个解或这些输入。

JVP 对方向必须线性。切换点没有唯一经典 Jacobian 时，提供者在 `contract` 中定义分支/单侧规则，并相应验证；框架不选择用户优化问题的活跃集。高阶能力也由规则及其定义域决定，不能由一阶正确性推出。

## 分层缓存与恢复

System 内容键包含数学定义、调用属性和输入表达式；plan 身份叠加 Rust 编译器指纹。模型程序身份只描述数学事实；目标身份按裁切策略实际保留的调用加入后端修订、能力、最高阶数和 `operators` 提供者指纹，继续传播到 native 与工程项目；无关提供者与已裁切调用不参与当前目标身份。

生成模块保留 `_OPERATOR_REQUIREMENTS`。描述将两类需求分开：`requirements.generation.operators` 保存计划算子调用，用于模型再次生成目标；`requirements.runtime.operators` 只保存 Python 源码恢复需要绑定的提供者要求。每项包含调用路径、definition、attributes、derivative_order、backend、revision 与能力。`TargetProgram.artifact` 的保存声明保留生成时快照；保存旧目标只复制验证后的闭包，不从当前注册表重解释其修订。

Python 模块恢复核对保存需求并绑定匹配工厂；缺定义、能力、版本或修订时，`OperatorError` 给出算子 ID、路径与缺失项。完全降低的 CasADi/native 目标恢复已有函数图或二进制，不要求历史提供者注册；C++/PX4 工程的运行算子要求同样为空。模型再次编译和导出中重建表达式的分支按独立生成需求检查。已有 CasADi TargetProgram 的活资源为空且所有 literal 载荷元素数为零时，导出直接复用保存图与需求快照，不要求原提供者；资源绑定需要重新 lowering 时，仍核对匹配提供者与 codegen 能力。native TargetProgram 不属于这条图复用路径。目标环境另存于 `requirements.runtime.environment`，实际目标配置保留在描述的 `target`。

外层 manifest schema 为 `7`，Python plan metadata 为 `9`，Rust plan envelope 为 `11`。旧公共格式拒绝读取，需从声明重新生成。资源数组仍走既有 payload 管理，不增加 pickle 或自动提供者代码装载。

## 修改机制时一起验证什么

- 定义/schema 或 FFI：同步 `model/operators.py`、`ir/call.rs`、`ir/metadata.rs`、`_core.pyi`，验证输入、属性、序列化及错误路径。
- 信号替换、Jacobian、SSA/CSE 或执行切片：验证描述不丢失、静态属性区分、公共表达式消重和死分支裁切。
- 后端绑定：验证值、输出 shape/dtype、用户导数、JIT、样本/方向 vmap、scan 与系统查询。
- 缓存/加载：验证仅后端修订变化时 system/plan 可复用而 program/native 改变；Python 新进程匹配注册后加载，完全降低目标无提供者恢复；真实缺失定义/能力/修订明确失败；旧模型保持快照。
- 符号/C 生成：跨后端值对拍、native/native batch 执行及 C++/PX4 工程导出。

在 `packages/fly_ruler/` 运行 `just test-python-one tests/core/test_operator_call.py` 和 `just _test-rust`，再使用 `just check`、`just test-examples` 及相关分组门禁。SPD 回归同时检查收敛有限差分、四个方向的独立解析预期及变换后 JAX 图的分解数量；数值正确、导数正确和工作复用是三个不同问题。

当前实现针对通用静态单 Tensor 调用，不包含特定飞机或求解器路径。机制修改不应把下游配置、活跃集对象、所有后端统一导数算法或通用插件平台引入 IR。

## 相关参考

- [用户算子教程](../../../guide/components/core/08-operators.md)：定义、注册、调用、导数和加载。
- [数学契约 API](/api/core/model/operators)与[提供者 API](/api/core/operators/)：定义、工厂与能力分别归属模型和提供者。
- [后端 lowering](09-backend-lowering.md)：结构生成与方言 lowering 的分工。
- [Artifact 生命周期](11-artifact-lifecycle.md)：内容寻址、恢复和搬迁。
