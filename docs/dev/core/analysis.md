# 分析管线

`compiler` 模块将 `SystemIr` 转换为运行时可直接使用的执行结构和向量布局。管
线分七步走。

## 管线流程

```text
SystemIr
  -> validate
  -> materialize   (SystemIr -> Topology)
  -> route         (Routing)
  -> layout        (VectorLayout / SignalMapping / EffectLayout)
  -> schedule      (ExecutionSchedule)
  -> plan          (CompiledPlan contexts / slice plans / variable-space plans)
  -> artifact      (PyCompiledPlan)
```

## 1. validate（验证）

**输入**：`SystemIr`

**输出**：`Vec<Diagnostic>`

**职责**：
- 检查端口连接完整性
- 检查维度、数据类型兼容性
- 检查 Block 接口契约（必需输入/状态是否声明）
- 报告结构错误，不进入后续步骤

## 2. materialize（物化）

**输入**：`SystemIr`

**输出**：`Topology`

**职责**：
- 将路径化的 IR 实例化为 Rust `Topology`
- 创建 system / block / port 实体
- 建立连接边

## 3. route（路由解析）

**输入**：`Topology`

**输出**：`Routing`

**职责**：
- 解析每个输入端口的最终源端口
- 处理系统输入/输出端口（add_input / add_output + connect）
- 处理跨子系统连接和代理链穿透

`Routing` 提供可查询的 sink port → source port 映射。旧版本中该类型名为 `RoutingTable`。

## 4. layout（向量布局）

**输入**：`Topology` + `Routing`

**输出**：`VectorLayout`、`ModelDimensions`、`SignalMapping`、`ManifoldMapping`、`EffectLayout`

**职责**：
- 将所有逻辑端口映射到扁平向量空间
- 确定连续状态、连续切空间速度、离散状态、输入、输出、参数在向量中的位置和尺寸
- `SignalMapping`：变量路径 → (offset, size) 映射
- `ManifoldMapping`：标注连续状态的流形语义（`Euclidean` 或 `SO3`）
- `EffectLayout`：effect / probe 名称 → 扁平向量偏移

**布局稳定化**：系统级输入和输出按暴露名称字典序排序后分配 offset，避免 `HashMap` 迭代顺序导致跨进程布局漂移。这让 codegen 缓存和 batch 记录在不同运行间保持兼容。

### `VectorLayout`

```text
layout.continuous_states:  SubLayout  // x 向量的区间分配
layout.continuous_tangents: SubLayout // continuous_fn 返回的切空间速度区间分配
layout.discrete_states:    SubLayout  // xd
layout.inputs:             SubLayout  // u
layout.outputs:            SubLayout  // y
layout.parameters:         SubLayout  // p
```

`continuous_states` 和 `continuous_tangents` 在欧氏状态上通常一一对应，但在流形状态上会分离。例如 `SO3` 状态以 4 维 unit quaternion 存储在 `x` 中，但连续速度是 3 维 body/right-trivialized angular velocity：

$$
q \in SO(3)\ \text{stored as}\ [w,x,y,z],\qquad
v_q=\omega_{\text{body}}\in\mathfrak{so}(3)\simeq\mathbb{R}^3
$$

因此编译器必须同时生成状态存储 layout 和切空间速度 layout。积分器读取 `continuous_tangents`，用 Lie group update 把切空间增量推进回 `continuous_states`。完整数学解释见 [积分器与流形状态](/dev/std/integrator)。

## 5. schedule（执行调度）

**输入**：`Topology` + `Routing`

**输出**：`ExecutionSchedule`

**职责**：
- 按连接依赖生成 Block 执行顺序（拓扑排序，必要时使用 Tarjan SCC）
- 检测不可执行的循环依赖
- 为运行时提供稳定的遍历顺序

## 6. plan（执行计划）

**输入**：以上所有分析结果

**输出**：`CompiledPlan` 内部的 `BlockContext` 列表、`SlicePlan` 列表、变量空间计划

**职责**：
- 为每个 Block 生成 `SlicePlan`：描述该 Block 的输入/输出/状态/参数在全局向量中的切片位置
- 生成 `VariableSpacePlan` 和 `VariableRefPlan`，供 Python `VariableView` 进行 pack/unpack
- `BlockContext` 聚合分析结果，供 CodeGen 模板生成 block 函数

## 7. artifact（产物）

**输入**：以上所有

**输出**：`PyCompiledPlan`

**职责**：
- 将 Rust 分析结果打包为 path-keyed 只读元数据
- 暴露 `contexts`、`slice_plans`、`variable_space_plans`、`effect_layout`、`routing`、`param_defaults` 等字段
- Python 侧 `Compiler` 拿到 `PyCompiledPlan` 后驱动 CodeGen 后端生成最终源码

## 模块结构

```rust
src/compiler/
├── check.rs        // 验证与 Diagnostic
├── materialize.rs  // IR -> Topology
├── route.rs        // Routing
├── layout.rs       // VectorLayout / SignalMapping / EffectLayout / ModelDimensions
├── schedule.rs     // ExecutionSchedule
├── plan.rs         // BlockContext / SlicePlan / variable-space plans
└── artifact.rs     // PyCompiledPlan 打包
```

旧版本中的 `analysis/` 目录已被合并进 `src/compiler/`。

## 关键类型重命名

| 旧类型                | 新类型                  | 说明                    |
| --------------------- | ----------------------- | ----------------------- |
| `RoutingTable`        | `Routing`               | 路由映射                |
| `ProbeMapping`        | `EffectLayout`          | effect / probe 布局     |
| `ExecutionPlan`（顶层） | 吸收进 `CompiledPlan`   | 由 `PyCompiledPlan` 暴露 |
| —                     | `BlockProgram`          | 每个 Block 的编译元数据 |
| —                     | `VariableSpacePlan`     | `VariableView` 的布局计划 |
| —                     | `VariableRefPlan`       | 单个变量的引用计划      |

## 可测试性

每个分析步骤接受明确的输入、产生明确的输出，不依赖全局状态。测试策略：

```rust
// route_test.rs
let routing = compute_routing(&topology)?;
assert_eq!(routing.source_port(input), Some(output));

// layout_test.rs
let layout = compute_layout(&topology, &routing)?;
assert_eq!(layout.continuous_states.total_size, expected);
```

## 相关页面

- [拓扑模型](/dev/core/model)
- [编译器](/dev/core/compiler)
- [Python 绑定](/dev/core/ffi)
