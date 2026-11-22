# 接入自定义算子

当模型需要调用外部专用求解器或提供自定义导数规则时，可以通过 `fr.math.call` 声明数学契约，并在编译前用 `operator_providers.register` 绑定特定后端的实现。对于只需组合已有数学运算的场景，直接编写普通 `@fr.block` 即可。

对应示例：`packages/fly_ruler/examples/core/operators.py`。

## 最小可运行：定义、实现与调用

运行完整示例（输入 $x=[1,2,3]$，计算 $y=2x^2+0.5$，并将模型保存至 `results/operators-numpy/saved`）：

```bash
python packages/fly_ruler/examples/core/operators.py --output results/operators-numpy
```

接入自定义算子分为三步：

### 1. 定义数学契约与端口

使用 `fly_ruler_core.model.operators`（简称 `ops`）为算子指定全局唯一 ID、语义版本、输入/输出张量规格与静态属性：

<<< @/../packages/fly_ruler/examples/core/operators.py#operator-definition

- `contract` 用于记录数学公式、有效输入域及导数约定；各后端实现须与该契约保持一致。
- `TensorSpec` 支持 0~2 维静态形状与 `Float`/`Bool` 逻辑类型（`(1,)` 自动归一化为标量 `()`）。

### 2. 实现后端求值并注册

编写接收静态属性并返回纯求值函数的工厂，通过 `operator_providers` 注册到目标后端：

<<< @/../packages/fly_ruler/examples/core/operators.py#operator-numpy

<<< @/../packages/fly_ruler/examples/core/operators.py#operator-registration

::: tip 何时需要注册？

模型声明与 `compiler.prepare` 阶段仅依赖 `OperatorDefinition`，无需注册后端实现；在调用 `compiler.compile` 降层到特定后端之前完成对应 `register_provider()` 即可。

:::

### 3. 在块与系统中调用

在 `@fr.block` 中通过 `fr.math.call` 调用该算子，系统组装与编译流程与普通模型完全一致：

<<< @/../packages/fly_ruler/examples/core/operators.py#operator-call

<<< @/../packages/fly_ruler/examples/core/operators.py#operator-system

## 区分输入张量与静态属性

- **Tensor 输入**：所有需要对其求导或随仿真步变化的量，都应声明为 `OperatorDefinition.inputs` 并通过位置参数传给 `fr.math.call`。
- **静态属性（`AttributeSpec`）**：用于传递不求导的配置项（支持 `float`、`int`、`bool`、`str` 及数值上下界 `minimum`/`maximum`；`default=None` 表示必填属性）。

## JAX 自定义导数与多方向线性化

JAX 后端工厂可直接返回可微函数、`jax.custom_jvp` 或 `jax.custom_vjp`（`fr.jacobian` 使用前向 `jvp` 规则）。以平方算子的自定义 JVP（$\dot{y} = 2\,\text{scale}\,x\,\dot{x}$）为例：

<<< @/../packages/fly_ruler/examples/core/operators.py#operator-jax

当需要在同一基准点沿多个方向计算推送时，先 `jax.linearize` 一次以复用中间分解结果，再批量推送：

<<< @/../packages/fly_ruler/examples/core/operators.py#operator-directions

```bash
python packages/fly_ruler/examples/core/operators.py --backend jax --output results/operators-jax
```

自定义算子同样无缝接入系统的 `fr.jacobian` 查询以及 `jit` / `vmap` 变换：

<<< @/../packages/fly_ruler/examples/core/operators.py#operator-jacobian

## 后端能力声明与 CasADi / Native 导出

`BackendImplementation` 默认仅声明 `value` 与 `max_derivative_order=1`，按实际实现的接口显式声明支持的能力：

| 能力标识 | 对应用途 |
| --- | --- |
| `value` | 原始求值（所有实现必填） |
| `jit` / `jvp` / `vjp` / `vmap` | JAX 编译、前向/反向微分与批处理支持 |
| `symbolic_ad` | CasADi 符号系统雅可比支持 |
| `codegen` | 允许 CasADi 符号实现生成 C 代码（供 native、C++ 与 PX4 导出） |

若需要编译到 CasADi 或 native/C++，需提供对应的 CasADi 符号工厂（向量使用列向量，标量使用 `1×1` 符号张量）：

<<< @/../packages/fly_ruler/examples/core/operators.py#operator-casadi

```bash
python packages/fly_ruler/examples/core/operators.py --backend casadi --native --output results/operators-native
```

## 保存、恢复与版本演进

```bash
python packages/fly_ruler/examples/core/operators.py --backend jax --load results/operators-jax/saved
```

::: details 恢复契约与版本/修订更新策略

- **恢复要求**：Artifact 只保存算子定义、连接与属性，不序列化 Python 闭包。以 Python 源码为运行体的目标（如 NumPy、JAX）在新进程加载前需先注册同版本、同修订的提供者；完全降层的 CasADi/native 二进制或图产物可直接恢复。
- **版本更新（`OperatorDefinition.version`）**：改变数学语义、定义域或端口契约时递增语义版本。
- **修订更新（`BackendImplementation.revision`）**：保持数学等价仅优化求值或导数算法时递增修订号并重新编译。

:::

## 常见报错定位

`OperatorError`（错误码 `flyruler.operator.contract`）会明确携带 `operator_id`、`path` 与 `backend`：

| `capability` 字段 | 处理方式 |
| --- | --- |
| `definition` | 确认编译或加载前已注册匹配的算子 ID 与语义版本 |
| `value` | 为当前编译目标注册求值实现 |
| `jit` / `jvp` / `vjp` / `symbolic_ad` / `codegen` | 补齐对应后端的实现与能力声明 |
| `derivative_order` | 降低求导阶数或更换支持高阶导数的提供者 |
| `revision` | 使用匹配的修订版本加载，或重新编译生成新产物 |

## 下一步

- [用户算子 API](/api/core/model/operators) 与 [fr.math.call](/api/core/api/#math-call)
- [保存与导出产物](/guide/delivery/artifacts)：了解 CasADi 图复用与 C++/PX4 导出
- [用户算子实现机制](/dev/components/core/14-operators)：深入 Rust IR、绑定快照与缓存键原理
