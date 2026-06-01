# FlyRuler Core Architecture

本文档描述 `fly_ruler_core` 的设计目标、模块边界、核心数据流与扩展约束，用于支持内核开发与架构讨论。

## 1. 设计目标

`fly_ruler_core` 的职责不是直接提供完整的仿真工作流，而是提供一个稳定、可分析、可绑定的建模核心。设计目标包括：

- 使用显式拓扑表达系统结构
- 将分析、布局、调度从运行时逻辑中解耦
- 为 Python 标准库提供高性能内核
- 让 Rust 和 Python 两侧共享同一套结构语义

## 2. 分层结构

```text
User Code / fly_ruler_std
        │
        ▼
Python API Layer
        │
        ▼
PyO3 FFI Layer
        │
        ▼
Rust Core
  ├── model
  ├── analysis
  ├── error
  └── ffi
```

### `model`

负责表达静态结构：

- System
- Block
- Port
- Topology
- 类型信息与维度信息

### `analysis`

负责把拓扑变成可执行准备结果：

- 路由解析
- 向量布局
- 执行顺序
- 运行时上下文准备

### `ffi`

负责：

- Rust 类型到 Python 对象的映射
- 错误向 Python 的传播
- 高层 API 所需的桥接

### `error`

负责定义内核层错误语义，确保：

- 可诊断
- 可测试
- 可安全暴露给 Python

## 3. 核心实体模型

### System

System 是层级化容器，用于组织：

- 子系统
- Block
- 系统输入/输出端口

### Block

Block 是最小计算单元。核心内核只关心 Block 的结构信息，而不直接承担上层物理语义。

#### 匿名 Block

为减少样板代码，`System` 支持通过 `add_anonymous_block` 直接创建轻量级计算块，无需显式声明 `Block` 子类。匿名块适用于切片、拼接、算术运算、坐标变换等临时信号操作：

- **输入推断**：`inputs` 只接受已存在的 `Port` 对象（`OutputPort`、`SystemInputPort`、`SystemOutputPort`），维度、数据类型、单位、描述自动从源端口继承。
- **输出声明**：`outputs` 接受 `dict`（含 `dim`、`dtype`、`unit`、`description`）或 `OutputSpec` 对象。
- **计算函数**：`compute(t, u, backend)` 接收时间、输入命名空间和数学后端，返回 `dict[str, Symbol]` 映射输出名到计算结果。
- **自动命名**：若未提供 `name`，按 `_anon_0`、`_anon_1` … 顺序生成唯一名称。
- **自动连线**：调用时内部已自动将输入端口连接到匿名块，用户只需连接匿名块的输出即可。
- **返回值**：返回 `(tuple[OutputPort, ...], Block)`，前者用于下游连线，后者用于元数据检查。

匿名块在拓扑、路由、布局、调度上与普通 `Block` 完全等价，区别仅在于生命周期由 `System` 托管、定义以内联闭包形式提供。

Port 统一表示：

- 输入
- 输出
- 连续状态
- 离散状态
- 参数
- 系统输入
- 系统输出

Port 绑定以下属性：

- 名称
- 维度
- 数据类型
- 所属者
- 描述与单位
- 输出端口的 `source`（`"state"` / `"input"`，用于调度分析）

参数端口可以在 Python `BlockDefinition` 中声明 `default`。默认值不属于
Rust 拓扑语义，不参与路由或布局计算；它由 Python 编译产物保存，并在
`CompiledModel.build_p()` 缺失参数时使用。这样可以让标准 Block 提供
数值安全的默认参数，同时保持核心拓扑模型简单稳定。

### Topology

Topology 是核心协调器，维护：

- 所有实体的注册表
- 连接关系
- 层级关系
- 根系统引用

它是分析阶段的唯一权威输入。

## 4. 分析流水线

分析流水线从 `Topology` 开始，逐步生成更适合运行时消费的结构。

```text
Topology
  → Routing
  → Layout
  → Schedule
  → Runtime Context
```

### Routing

Routing 解决“一个输入端口最终连接到哪个源端口”的问题。这里会处理：

- 普通连接
- 系统输入/输出端口
- 跨子系统连接

输出结果应当是稳定、可查询的源端口映射。

### Layout

Layout 把逻辑端口映射到扁平向量空间。它负责回答：

- 某个端口对应哪个向量区间
- 连续状态与离散状态如何布局
- 输入、输出、参数如何组织

这是积分器、记录器、运行时函数的关键前提。
系统级输入和输出会按端口名称排序后分配 offset，避免 `HashMap` 迭代顺序
导致跨进程布局漂移；参数默认值只填充已有布局，不改变 offset。

### Schedule

Schedule 根据连接依赖生成执行顺序。调度边基于输出端口的 `source` 属性创建：只有 `source="input"` 的输出才会产生 Block 间的调度依赖。它负责：

- 保证依赖有序
- 识别不可执行拓扑（代数环）
- 为运行时提供稳定的 Block 遍历顺序

## 5. Python 绑定策略

`fly_ruler_core` 不直接暴露所有 Rust 内部结构，而是通过 Python 包装层提供更符合建模习惯的接口。

### Rust 侧职责

- 保证正确性
- 保证性能
- 提供低层能力

### Python 侧职责

- 提供用户友好 API
- 提供对象组合体验
- 对接 `fly_ruler_std`

## 6. 数据流视角

从建模到运行时准备，整体数据流如下：

1. 用户在 Python 侧构建系统
2. Python 对象调用核心 API 生成/更新拓扑
3. 核心分析拓扑并生成执行计划
4. Python 编译产物收集参数默认值并生成运行时闭包
5. 上层运行时根据执行计划调用实际计算逻辑
6. 记录器将结果输出为 Parquet 等外部格式

`fly_ruler_core` 主要覆盖第 2 到第 5 步之间的结构、分析与 Python 闭包生成。

## 7. 扩展原则

### 新增类型

如果新增维度类型、端口语义或分析元数据，需要同时考虑：

- Rust 数据结构定义
- 序列化兼容性
- Python 包装层接口
- 现有测试覆盖

### 新增分析步骤

新增分析步骤时建议满足：

- 输入和输出明确
- 不污染 `Topology` 的原始结构语义
- 可独立测试
- 能与现有编译流程清晰组合

### 新增 FFI 暴露

新增绑定时优先暴露稳定抽象，而不是直接映射内部实现细节。

## 8. 非目标

以下能力不属于 `fly_ruler_core` 的职责边界：

- 标准物理模型库
- 积分算法的业务包装
- Parquet 数据浏览
- Web 界面
- 面向最终用户的完整项目脚手架

这些能力分别由 `fly_ruler_std`、`fly_ruler_plot` 或上层工具承担。

## 9. 开发建议

- 结构变更优先补 Rust 单元测试
- Python 绑定变更同步补 Python 接口测试
- 参数默认值、向量构建等 Python 层行为优先补 Python 编译器测试
- 任何布局、调度、路由变更都应从行为角度补回归用例
- 更新架构时，先改 `ARCHITECTURE.md`，再改 README 和文档站摘要
