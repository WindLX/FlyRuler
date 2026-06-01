# 拓扑模型

`model` 模块定义 FlyRuler 的核心数据结构：System、Block、Port 和 Topology。这些结构是分析、编译和执行的唯一权威来源。

## 核心实体

### `SystemId`, `BlockId`, `PortId`

基于 `slotmap` 的无序稳定 ID，支持 `Copy` 和序列化。

### `SystemData`

层级化系统容器，管理子系统、Block 和系统输入/输出端口。默认包含一个根系统。

### `BlockData`

最小计算单元的结构描述：

- 名称、类型标签
- 所属系统
- 输出端口的 `source` 属性（`"state"` 或 `"input"`）
- 关联的所有端口

### `PortData`

端口统一表示七种接口：

| `PortKind`      | 含义         | 伴随物       |
| --------------- | ------------ | ------------ |
| `Input`         | 输入端口     | —            |
| `Output`        | 输出端口     | —            |
| `State`         | 连续状态     | 伴随导数端口 |
| `DiscreteState` | 离散状态     | 伴随更新端口 |
| `Parameter`     | 参数         | 默认值       |
| `SystemInput`   | 系统输入端口 | —            |
| `SystemOutput`  | 系统输出端口 | —            |

每个 Port 携带：名称、维度（`Dimension`）、数据类型（`DType`）、所有者、描述和单位。

### `Topology`

核心协调器，维护：

```
systems: SlotMap<SystemId, SystemData>
blocks:  SlotMap<BlockId, BlockData>
ports:   SlotMap<PortId, PortData>
connections: SecondaryMap<PortId, PortId>  // src → tgt
```

## 连接规则

1. 一个输入端口只能连接一个输出端口（多对一）
2. 两端数据类型相同
3. 两端维度兼容
4. 输出不能连输出，输入不能连输入

## API 示意

```rust
let mut topology = Topology::new();

// 添加子系统
let subsys = topology.add_subsystem(Some(root), "Subsystem")?;

// 添加 Block
let block = topology.add_block(subsys, "BlockName", "TypeName", false)?;

// 添加端口
let in_port = topology.add_input_port_to_block(
    block, "input", Dimension::scalar(), false, DType::F64, "...", "unit"
)?;
let out_port = topology.add_output_port_to_block(
    block, "output", Dimension::scalar(), DType::F64, "...", "unit"
)?;

// 连接
topology.connect(out_port, in_port)?;
```

Topology 序列化由 `serde` 支持，使用自定义序列化器处理 `SecondaryMap`。

## 相关页面

- [分析管线](/dev/core/analysis) — Topology 的下游消费者
- [Python 绑定](/dev/core/ffi) — PyTopology 暴露
