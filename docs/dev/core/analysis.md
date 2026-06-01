# 分析管线

`analysis` 模块将 Topology 转换为运行时可直接使用的执行结构和向量布局。管线分四步走。

## 管线流程

```
Topology → Routing → Layout → Schedule → ExecutionPlan
```

## 1. Routing（路由解析）

**输入**：`Topology`

**输出**：`RoutingTable`（源端口映射）

**职责**：
- 解析每个输入端口的最终源端口
- 处理系统输入/输出端口（add_input / add_output + connect）
- 处理跨子系统连接

`RoutingTable` 提供可查询的 `source_port(input_port) → output_port` 映射。

## 2. Layout（向量布局）

**输入**：`Topology` + `RoutingTable`

**输出**：`VectorLayout`、`ModelDimensions`、`SignalMapping`、`ManifoldMapping`、`ProbeMapping`

**职责**：
- 将所有逻辑端口映射到扁平向量空间
- 确定连续状态、离散状态、输入、输出、参数在向量中的位置和尺寸
- `SignalMapping`：变量名 → (offset, size) 映射
- `ManifoldMapping`：标注连续状态的流形语义（`Euclidean` 或 `SO3`）
- `ProbeMapping`：监测探针的位置信息

**布局稳定化**：系统级输入和输出按暴露名称字典序排序后分配 offset，避免 `HashMap` 迭代顺序导致跨进程布局漂移。这让 codegen 缓存和 batch 记录在不同运行间保持兼容。

### `VectorLayout`

```
layout.continuous_states: SubLayout  // x 向量的区间分配
layout.continuous_tangents: SubLayout // continuous_fn 返回的切空间速度区间分配
layout.discrete_states:   SubLayout  // xd
layout.inputs:            SubLayout  // u
layout.outputs:           SubLayout  // y
layout.parameters:         SubLayout  // p
```

`continuous_states` 和 `continuous_tangents` 在欧氏状态上通常一一对应，但在流形状态上会分离。例如 `SO3` 状态以 4 维 unit quaternion 存储在 `x` 中，但连续速度是 3 维 body/right-trivialized angular velocity：

$$
q \in SO(3)\ \text{stored as}\ [w,x,y,z],\qquad
v_q=\omega_{\text{body}}\in\mathfrak{so}(3)\simeq\mathbb{R}^3
$$

因此编译器必须同时生成状态存储 layout 和切空间速度 layout。积分器读取 `continuous_tangents`，用 Lie group update 把切空间增量推进回 `continuous_states`。完整数学解释见 [积分器与流形状态](/dev/std/integrator)。

## 3. Schedule（执行调度）

**输入**：`Topology` + `RoutingTable`

**输出**：`ExecutionSchedule`

**职责**：
- 按连接依赖生成 Block 执行顺序（拓扑排序）
- 检测不可执行的循环依赖
- 为运行时提供稳定的遍历顺序

## 4. Context（执行上下文）

**输入**：以上所有

**输出**：`ExecutionPlan`、`BlockContext`、`SlicePlan`

**职责**：
- 为每个 Block 生成 `SlicePlan`：描述该 Block 的输入/输出/状态在全局向量中的切片位置
- `BlockContext` 聚合分析结果，供编译器和运行时使用

## 模块结构

```rust
analysis/
├── routing.rs    // RoutingTable + 路由算法
├── layout.rs     // VectorLayout / SignalMapping / ManifoldMapping / ModelDimensions
├── schedule.rs   // ExecutionSchedule
├── context.rs    // ExecutionPlan / BlockContext / SlicePlan
└── test_utils.rs // 测试辅助
```

## 可测试性

每个分析步骤接受明确的输入、产生明确的输出，不依赖全局状态。测试策略：

```rust
// routing_test.rs
let routing = compute_routing(&topology)?;
assert_eq!(routing.source_port(input), Some(output));

// layout_test.rs
let layout = compute_layout(&topology, &routing)?;
assert_eq!(layout.continuous_states.total_size, expected);
```

## 相关页面

- [拓扑模型](/dev/core/model)
- [编译器](/dev/core/compiler)
