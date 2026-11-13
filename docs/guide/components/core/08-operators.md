# 用户算子与自定义导数

需要把专门的求解器或自定义导数接入模型时，用 `fr.math.call` 连接数学契约与输入，在生成目标前用 `operator_providers.register` 注册实现。数学定义独立于后端：FlyRuler 管理类型、编译、缓存与加载，提供者负责原始值和导数。本章从一个平方算子开始，走完定义、三后端实现、JAX 四方向微分和新进程恢复。

如果计算只是已有数学操作的组合，直接写普通 Block 更简单。需要封装算法边界、专用导数或不同后端实现时，再使用用户算子；无需修改 Rust 内建操作表。

## 最小可运行：定义、实现与调用

完整教学源是 `packages/fly_ruler/examples/core/operators.py`。在仓库根执行：

```sh
uv run \
  --no-sync python packages/fly_ruler/examples/core/operators.py --output results/operators-numpy
```

输入 $x=[1,2,3]$，算子 $y=2x^2+0.5$ 逐元素返回 `[2.5, 8.5, 18.5]`，模型保存到 `results/operators-numpy/saved`。默认只使用 NumPy；JAX 按所选后端安装，见[安装](../../installation.md)。

### 1. 定义数学与端口

数学类型从 `fly_ruler_core.model.operators` 导入，示例将其命名为 `ops`；提供者接口从 `fly_ruler_core.operators` 导入，命名为 `operator_providers`。先给纯函数一个稳定 ID、语义版本、输入/输出规格及静态属性：

<<< @/../packages/fly_ruler/examples/core/operators.py#operator-definition

`contract` 写数学公式、有效输入域及分支/导数约定。跨后端实现应给出相同数学结果，ID 使用应用自己的命名空间，避免与其他提供者冲突。

`TensorSpec` 支持静态标量、向量与矩阵，输出为一个 Tensor；每个轴的大小是正整数。`(1,)` 按 core 约定归一化为标量 `()`。`Float` 和 `Bool` 是逻辑类型；浮点精度遵循 backend/target。需要 JAX float64 时，在首次初始化 JAX 前调用 `configure_jax_runtime`，而不是把 `float64` 写进 TensorSpec。

### 2. 实现求值，再显式注册

工厂接收已校验的只读属性映射，返回一个按端口顺序接收 Tensor 的纯函数：

<<< @/../packages/fly_ruler/examples/core/operators.py#operator-numpy

提供者将这个工厂绑定到目标后端：

<<< @/../packages/fly_ruler/examples/core/operators.py#operator-registration

声明和 `compiler.prepare` 不要求注册提供者，可以单独保存、恢复与检查模型。首次或再次 lowering 目标前调用 `register_provider()`；从 Python 生成模块恢复执行时，按产物的运行需求注册对应提供者。注册不会扫描插件，也不会导入尚未使用的可选后端。相同定义和相同实现对象的重复注册可复用；相同 ID/版本下更换定义、工厂或修订会报冲突。升级实现时在新的应用进程注册新修订，不通过全局覆盖修改正在执行的模型。

### 3. 在模型中连接输入

模型只引用定义和输入，不选择后端，也不保存 Python 函数：

<<< @/../packages/fly_ruler/examples/core/operators.py#operator-call

系统层照常连接和导出：

<<< @/../packages/fly_ruler/examples/core/operators.py#operator-system

先 `compiler.prepare(SquareSystem.build("Root"))` 准备模型，再 `compiler.compile(program, target=targets.numpy)` 生成目标，最后用 `runtime.bind` 创建执行实例。变量布局、状态更新与执行入口仍由原来的计划和 runtime 管理。

## 哪些量是输入，哪些是静态属性

需要对某个量求导时，将它作为 Tensor 输入，即使它在当前实验中数值固定。例如 $y=a x^2+b$ 若需要 $a$ 的导数，定义应增加 `a` 输入端口，而不是将它藏在 `scale` 属性里。多输入按 `OperatorDefinition.inputs` 的顺序传给 `fr.math.call`，工厂返回的函数使用相同参数顺序。

`AttributeSpec` 用于绑定不会求导的配置：

| 类型或设置 | 行为 |
| --- | --- |
| `float` | 接受 Python `float` 或 `int`，规范化为浮点值；拒绝非有限值 |
| `int` | 接受 Python 整数，不接受 `bool`；持久化使用有符号 64 位整数 |
| `bool` / `str` | 接受对应的 Python 内建标量 |
| `default=None` | 必填；不是允许空值 |
| `minimum` / `maximum` | 数值属性的可选闭区间，不能用于 `bool` / `str` |

属性名必须是标识符，未知属性、缺少必填值或越界值会在声明阶段报错。NumPy 标量先显式转成 Python 标量；数组、大型表及数值常量沿用已有 literal/resource 路径，不建立新的对象序列化通道。工厂可闭包绑定静态属性，但决定数学结果的可变运行数据应通过输入显式连接。

## JAX：由提供者选择导数规则

JAX 工厂可以返回普通可微函数、`jax.custom_jvp` 或 `jax.custom_vjp`。平方算子的自定义 JVP 是

$$
\dot y=2\,\mathrm{scale}\,x\,\dot x.
$$

<<< @/../packages/fly_ruler/examples/core/operators.py#operator-jax

示例在原始值路径中使用 `stop_gradient`，让测试能够区分普通 AD 与自定义规则；自定义 JVP 仍是平方函数的准确数学导数。真实求解器应在 `contract` 中说明有效域、分支选择以及切换点的导数含义。

JVP 返回原始值和方向导数，方向导数必须对所有输入方向线性。需要求导的矩阵、右端或移动边界都应作为输入，不能在规则里冻结它们。只提供 `custom_vjp` 的实现支持反向微分，不应声明 `jvp` 能力；FlyRuler 的 JAX 系统 Jacobian 查询使用前向规则。

### 一个基准点，四个方向

先线性化一次，再批量调用其推送函数：

<<< @/../packages/fly_ruler/examples/core/operators.py#operator-directions

四个方向按行排列为 `(4, 3)`，输出也是 `(4, 3)`；最后一行的方向 `[1, -2, 3]` 给出 `[4, -16, 36]`。运行：

```sh
uv run \
  --no-sync python packages/fly_ruler/examples/core/operators.py --backend jax --output results/operators-jax
```

`linearize` 保留导数所需的基准中间量。若规则在这部分计算矩阵分解，后续四方向可以复用它；分别调用四次 `jvp` 则分别进入原始求值/规则。如何将分解与多个右端安排在用户规则中，见[开发者章节](../../../dev/components/core/14-operators.md#方向批处理与中间量复用)。[JAX 自定义导数规则](https://docs.jax.dev/en/latest/notebooks/Custom_derivative_rules_for_Python_code.html)、[linearize](https://docs.jax.dev/en/latest/_autosummary/jax.linearize.html)

### 系统 Jacobian 和组合变换

普通 `fr.jacobian` 查询也经过同一个用户算子：

<<< @/../packages/fly_ruler/examples/core/operators.py#operator-jacobian

在 JAX 或 CasADi 后端编译 `SquareJacobianSystem`，其 `gain` 在 $x=[1,2,3]$ 处为 `diag([4, 8, 12])`。JAX 调用还可放进 `jit`、样本 `vmap` 和 `lax.scan`；这些组合的数值正确性由提供者验证。`vmap(push)` 批处理方向，`vmap(evaluate)` 批处理基准样本，两者需要的工作不同。

## 后端能力如何声明

`BackendImplementation` 默认只声明 `value`，并将最高导数阶数设为 `1`。能力集合声明的是已有实现能做什么，不会生成缺少的求值或导数规则。

| 能力 | 使用位置 |
| --- | --- |
| `value` | 所有实现必须提供原始求值 |
| `jit` | JAX 生成模型的函数要求可 JIT |
| `jvp` | JAX 系统 Jacobian 的前向微分 |
| `vjp` | JAX 提供者声明反向微分支持 |
| `vmap` | 提供者支持后端批处理，需分别核对样本与方向组合 |
| `symbolic_ad` | CasADi 系统 Jacobian 的符号求导 |
| `codegen` | CasADi 符号实现可生成 C，供 native、native batch、C++ 与 PX4 使用 |

`max_derivative_order=0` 表示仅求值，`None` 表示提供者不限制阶数。FlyRuler 在自己的导数查询中校验能力和阶数；你直接对模型函数调用 JAX 变换时，由后端执行及诊断。

CasADi 工厂返回等价符号展开，向量采用列向量，标量采用 `1×1` 符号 Tensor：

<<< @/../packages/fly_ruler/examples/core/operators.py#operator-casadi

同一个模型可转换成 native，不需要运行期 Python 回调：

```sh
uv run \
  --no-sync python packages/fly_ruler/examples/core/operators.py --backend casadi --native --output results/operators-native
```

这个命令实际调用 C/C++ 工具链。Native 执行生成的数值代码；JAX 的自定义 JVP 不会自动成为 CasADi 的导数规则，符号实现需要独立保持数学一致。独立 C++/PX4 出口沿用[代码生成](05-codegen.md)的目标与构建命令。

## 保存与新进程加载

JAX 目标恢复仍需绑定 Python 提供者。再次启动进程时，示例显式注册同一个提供者后加载：

```sh
uv run \
  --no-sync python packages/fly_ruler/examples/core/operators.py --backend jax --load results/operators-jax/saved
```

调用节点保存数学定义、输入表达式、规范化静态属性及输出元数据，不保存函数、闭包、pickle、活跃集或矩阵分解。Python 源码恢复按 `requirements.runtime.operators` 核对所需定义、语义版本、后端能力与修订，不从 artifact 自动导入提供者。完全降低的 CasADi/native 目标直接恢复保存函数图或二进制，其运行算子要求为空；模型再次生成目标，以及导出中确需重建表达式的分支，使用 `requirements.generation.operators`。已有 CasADi 目标既没有活资源、也没有非空 literal 载荷时，可以直接复用保存图导出，无需历史提供者；native 目标不适用这条复用入口，详见[图复用条件](05-codegen.md#从保存的-casadi-目标继续导出)。

### 什么时候改版本，什么时候改修订

- 改变数学语义、定义域、分支约定或端口契约：更新 `OperatorDefinition.version`，修改模型引用。
- 同一数学语义下改变求值算法或导数实现：更新对应后端的 `BackendImplementation.revision`，重新编译。
- 改变某次调用的静态属性或输入连接：模型内容身份随 IR 改变。

算子只要参与状态导数、离散更新或约束，就属于需要保留的计算，即使它没有单独导出为输出也会被发现并绑定。真正没有被任何执行入口依赖的输出可以裁去，生成时不要求该死分支的后端实现。

实现修订、能力与阶数声明进入 program 身份，并传播到 native 和工程导出；无关提供者的注册不影响当前模型的缓存。已编译模型绑定旧实现快照，新注册活动不会改变它的运行结果。仍需 Python 提供者绑定的旧产物不能以新修订替代保存要求，应重新 `compile` 并保存；旧 plan 格式也按已有 schema 规则要求重新编译。

## 错误定位与当前边界

`OperatorError` 继承 `ValueError`，错误码为 `flyruler.operator.contract`：

| `capability` | 下一步 |
| --- | --- |
| `definition` | 在声明/生成前或需要 Python 提供者的恢复前注册所需 ID 和语义版本，核对完整定义是否一致 |
| `value` | 为所选后端注册求值实现 |
| `jit` / `jvp` / `vjp` / `symbolic_ad` / `codegen` | 补齐真实支持的实现和能力，不将声明当作实现 |
| `derivative_order` | 选择支持所请求阶数的规则，或降低查询阶数 |
| `revision` | 用匹配修订加载，或者重新编译新产物 |

错误同时带有 `operator_id`、`path` 与 `backend`，据此定位调用节点。输入数量、shape/dtype 或静态属性非法会在声明校验时报 `ValueError` / `TypeError`；实际输出 shape/dtype 不符会在后端构图、追踪或求值时失败。NumPy/JAX 检查逻辑 dtype，CasADi 检查符号形状，布尔语义由符号实现遵守。

当前接口支持静态零至二维、单 Tensor 输出和 NumPy、JAX、CasADi 三种后端实现；native 与工程导出消费 CasADi 实现。多输出/pytree、动态 shape、自动插件发现及自定义 backend 的通用 call adapter 不在此接口中。`fr.math.call` 的首参必须是已注册的定义，旧 `custom_call` 已删除。

## API 与实现阅读入口

- [用户算子 API](/api/core/model/operators)：定义、属性、工厂、能力、错误与注册签名。
- [math 调用入口](/api/core/api/index#math-call)：`fr.math.call` 的位置参数和静态属性。
- [用户算子的实现机制](../../../dev/components/core/14-operators.md)：Rust IR、lowering、绑定快照、缓存身份与恢复。
