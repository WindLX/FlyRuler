# 内核概览

`fly_ruler_core` 是 Rust 编写的仿真内核，通过 PyO3 绑定为 Python 扩展模块。

## 模块结构

```rust
src/
├── lib.rs          // PyO3 模块入口，声明 _core Python 模块
├── model.rs        // 模型层聚合导出
├── model/
│   ├── topology.rs // 核心 Topology 结构
│   ├── ids.rs      // BlockId / PortId / SystemId
│   ├── entity.rs   // BlockData / PortData / SystemData
│   └── types.rs    // DType / Dimension / Manifold
├── analysis.rs     // 分析管线聚合导出
├── analysis/
│   ├── routing.rs  // 路由解析
│   ├── layout.rs   // 向量布局
│   ├── schedule.rs // 执行调度
│   └── context.rs  // 执行上下文
├── ffi.rs          // FFI 层聚合
├── ffi/
│   ├── topology.rs // PyTopology
│   ├── analysis.rs // PyRoutingTable / PyVectorLayout ...
│   ├── compiler.rs // PyCompiler
│   └── errors.rs   // Python 异常映射
└── error.rs        // FlyRulerError 类型定义
```

## Python 暴露

`_core` 模块暴露的关键类型：

```python
from fly_ruler_core._core import (
    # Model
    BlockId, PortId, SystemId,
    PyTopology,

    # Analysis
    PyRoutingTable, PyVectorLayout, PyModelDimensions,
    PySignalMapping, PyManifoldMapping, PyProbeMapping,
    PyExecutionSchedule,

    # Execution
    PyBlockContext, PyExecutionPlan, PySlicePlan,

    # Compiler
    PyCompiler,
)
```

## 与 std 的关系

- `fly_ruler_core` 提供 Python 包装层：`Compiler`、`CompiledModel`、`System` 等
- `fly_ruler_std` 使用 `fly_ruler_core` 作为底层，在此之上构建 Block 和运行时

## 开发命令

```bash
cd packages/fly_ruler_core
just setup       # 创建 venv + 安装 maturin
just develop     # 开发模式构建（maturin develop）
just test        # cargo test + pytest
just check       # cargo clippy + cargo fmt --check
```

## 相关页面

- [拓扑模型](/dev/core/model)
- [分析管线](/dev/core/analysis)
- [Python 绑定](/dev/core/ffi)
- [编译器](/dev/core/compiler)
