# Python 绑定 (FFI)

`ffi` 模块通过 PyO3 将 Rust 核心能力暴露给 Python。

## 架构

```text
Python 代码
    │
    ▼
fly_ruler_core Python 包装层
    │  (basic.py, compiler.py, integrator.py, core/)
    ▼
PyO3 _core 扩展模块
    │  (ffi/topology.rs, ffi/analysis.rs, ffi/compiler.rs, ...)
    ▼
Rust Core (model, analysis)
```

## FFI 暴露的 Python 类型

### `PyTopology`

对应 Rust `Topology`，Python 侧通过 `fly_ruler_core.core.System` 使用。

### 分析结果

| Python 类型           | Rust 对应           | 用途            |
| --------------------- | ------------------- | --------------- |
| `PyRoutingTable`      | `RoutingTable`      | 端口路由映射    |
| `PyVectorLayout`      | `VectorLayout`      | 向量空间布局    |
| `PyModelDimensions`   | `ModelDimensions`   | 各子空间维度    |
| `PySignalMapping`     | `SignalMapping`     | 变量名→偏移映射 |
| `PyManifoldMapping`   | `ManifoldMapping`   | 流形语义标记    |
| `PyProbeMapping`      | `ProbeMapping`      | 监测探针信息    |
| `PyExecutionSchedule` | `ExecutionSchedule` | Block 执行顺序  |

### 执行上下文

| Python 类型       | Rust 对应       | 用途              |
| ----------------- | --------------- | ----------------- |
| `PyBlockContext`  | `BlockContext`  | 聚合分析结果      |
| `PyExecutionPlan` | `ExecutionPlan` | 最终执行计划      |
| `PySlicePlan`     | `SlicePlan`     | 单 Block 切片方案 |

### `PyCompiler`

对应 Rust 编译器，Python 代码通过 `Compiler(CompilerSpec).compile(system)` 调用。

### 错误映射

```rust
#[pymodule_export]
use crate::ffi::errors::{
    raise_missing_derivative_error,
    raise_missing_next_state_error,
    raise_missing_output_error,
};
```

将 Rust `FlyRulerError` 映射为 Python 异常。

## 模块初始化

```rust
#[pymodule]
mod _core {
    #[pymodule_export]
    use crate::model::{BlockId, PortId, SystemId};
    // ...更多导出

    #[pymodule_init]
    fn init(_m: &Bound<'_, PyModule>) -> PyResult<()> {
        pyo3_log::init();
        Ok(())
    }
}
```

## 绑定策略

- **Rust 侧**：保证正确性和性能，提供低层能力
- **Python 侧**：提供用户友好 API（`System`、`Compiler`），对接 `fly_ruler_std`
- 不直接暴露 Rust 内部实现细节；通过包装层提供符合 Python 习惯的接口

## 开发注意事项

- 新增 FFI 暴露时优先暴露稳定抽象
- 结构变更同步补 Python 接口测试
- 错误类型必须实现 `From<FlyRulerError> for PyErr`

## 相关页面

- [拓扑模型](/dev/core/model)
- [分析管线](/dev/core/analysis)
- [编译器](/dev/core/compiler)
