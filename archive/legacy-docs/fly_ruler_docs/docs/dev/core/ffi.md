# Python 绑定 (FFI)

`ffi` 模块通过 PyO3 将 Rust 核心能力暴露给 Python。普通用户只与 `fly_ruler_core` Python 包交互；`_core` 扩展模块是内部实现。

## 架构

```text
Python 代码
    │
    ▼
fly_ruler_core Python 包装层
    │  (core/api, compiler.py, codegen/, integrator/)
    ▼
PyO3 _core 扩展模块
    │  (ffi/builder.rs, ffi/compiled.rs, ffi/runtime.rs, ffi/compiler.rs, ...)
    ▼
Rust Core (model / ir / compiler)
```

- Python 侧负责建模 DSL、Compiler 入口、代码生成和运行时产物封装。
- Rust 侧负责 IR 构建、拓扑分析、执行计划生成。
- `_core` 不追求暴露完整 Rust API，只暴露 Python 包装层需要的稳定抽象。

## FFI 暴露的 Python 类型

### Authoring / Builder

| Python 类型         | Rust 对应         | 用途                             |
| ------------------- | ----------------- | -------------------------------- |
| `PyIrBuilder`       | `IrBuilder`       | 声明层写入的 authoring-time 对象 |
| `PySignal`          | `Signal`          | 路径化信号对象                   |
| `PyResource`        | `Resource`        | 资源（如 interpolator）元数据    |
| `PyBlockHandle`     | `BlockHandle`     | Block 实例句柄                   |
| `PySubsystemHandle` | `SubsystemHandle` | 子系统实例句柄                   |
| `PySystemIr`        | `SystemIr`        | 系统中间表示                     |

### Declarations（TLS）

`PyIrBuilder` 通过线程本地存储维护当前作用域。Python 声明函数内部调用 `_core` 中的以下入口：

- `_fr_input`
- `_fr_state`
- `_fr_dstate`
- `_fr_param`
- `_fr_output`
- `_fr_dynamics`
- `_fr_next_step`
- `_fr_constrain`
- `_fr_effects`
- `_fr_connect`
- `_fr_system_output`
- `_fr_resource`
- `get_current_builder`

### Expression / Op

| Python 类型           | 用途                |
| --------------------- | ------------------- |
| `PyExprNode`          | 表达式节点          |
| `PyOpSpec`            | 操作符/函数规格     |
| `expr`                | 创建表达式节点      |
| `get_op_spec`         | 查询 op 元数据      |
| `registered_ops_json` | 导出 op 注册表 JSON |

### Compiled Plan

| Python 类型 | Rust 对应 | 用途 |
| --- | --- | --- |
| `PyCompiler` | `Compiler` | 编译器入口，提供 `compile_from_builder(builder)` |
| `PyCompiledPlan` | `CompiledPlan` | 最终分析产物，含 contexts、slice plans、variable-space plans |
| `PyBlockProgram` | `BlockProgram` | 单个 Block 的编译元数据 |
| `PyBlockProgramEntry` | `BlockProgramEntry` | Block program 内部条目 |
| `PyBlockInterface` | `BlockInterface` | Block 接口签名 |
| `PyPortSpec` | `PortSpec` | 端口规格 |
| `PyPortMetadata` | `PortMetadata` | 端口元数据 |
| `PyDiagnostic` | `Diagnostic` | 验证诊断信息 |

### Runtime Layout

| Python 类型 | Rust 对应 | 用途 |
| --- | --- | --- |
| `PyRouting` | `Routing` | 路由映射（旧名 `PyRoutingTable`） |
| `PyVectorLayout` | `VectorLayout` | 向量空间布局 |
| `PyModelDimensions` | `ModelDimensions` | 各子空间维度 |
| `PySignalMapping` | `SignalMapping` | 变量路径 → 偏移映射 |
| `PyManifoldMapping` | `ManifoldMapping` | 流形语义标记 |
| `PyEffectLayout` | `EffectLayout` | effect / probe 布局（旧名 `PyProbeMapping`） |
| `PySlicePlan` | `SlicePlan` | 单 Block 切片方案 |
| `PyVariableSpacePlan` | `VariableSpacePlan` | 变量空间 pack/unpack |
| `PyVariableRefPlan` | `VariableRefPlan` | 单个变量引用 |
| `PyExecutionSchedule` | `ExecutionSchedule` | Block 执行顺序 |
| `PyBlockContext` | `BlockContext` | Block 执行上下文 |

## 关键重命名对照

| 旧名称 | 新名称 | 说明 |
| --- | --- | --- |
| `PyTopology` | `PyIrBuilder` | 用户 authoring 入口 |
| `PyRoutingTable` | `PyRouting` | 路由映射 |
| `PyProbeMapping` | `PyEffectLayout` | effect 布局 |
| `PyExecutionPlan`（顶层） | 吸收进 `PyCompiledPlan` | 顶层计划由 `PyCompiledPlan` 统一暴露 |

## 错误映射

```rust
#[pymodule_export]
use crate::ffi::errors::{
    raise_missing_derivative_error,
    raise_missing_next_state_error,
    raise_missing_output_error,
};
```

将 Rust `FlyRulerError` 映射为 Python 异常。结构变更时需要同步实现 `From<FlyRulerError> for PyErr`。

`PyDiagnostic` 提供了结构化的验证报告，可用于在编译前展示友好的错误列表。

## 模块初始化

```rust
#[pymodule]
mod _core {
    #[pymodule_export]
    use crate::model::{BlockId, PortId, SystemId};
    // PyIrBuilder、PyCompiler、PyCompiledPlan、PyRouting、PyEffectLayout ...

    #[pymodule_init]
    fn init(_m: &Bound<'_, PyModule>) -> PyResult<()> {
        pyo3_log::init();
        Ok(())
    }
}
```

## 绑定策略

- **Rust 侧**：保证正确性和性能，提供低层能力；不直接暴露内部 ID。
- **Python 侧**：提供用户友好 API（`Compiler`、`CompiledModel`），对接 `fly_ruler_std`。
- 所有运行时类型使用路径字符串作为稳定标识。

## 开发注意事项

- 新增 FFI 暴露时优先暴露稳定抽象，不直接映射 Rust 内部结构。
- 结构变更同步补 Python 接口测试。
- 错误类型必须实现 `From<FlyRulerError> for PyErr`。

## 相关页面

- [拓扑模型](/dev/core/model)
- [分析管线](/dev/core/analysis)
- [编译器](/dev/core/compiler)
