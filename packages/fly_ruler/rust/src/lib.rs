//! FlyRuler Core 的 Rust 扩展 crate。
//!
//! 内部分层为 `model`（建模原语）、`ir`（语义中间表示）、`compiler`（分析与代码生成）
//! 与 `ffi`（Python 绑定）。本 crate 通过 PyO3 编译为 Python 扩展模块 `_core`，
//! 对外只暴露 `ffi` 中各 `Py*` 包装类与函数；FFI 只负责边界转换。

/// 编译与规划：把 IR 编译成可执行计划，并产出布局与诊断。
pub mod compiler;
/// 结构化错误类型，供 IR、编译与 FFI 阶段复用。
pub mod error;
/// PyO3 绑定层：把 `Py*` 类型与模块级函数暴露给 Python。
pub mod ffi;
/// 端口、信号等实体使用的标识类型。
pub mod ids;
/// 语义中间表示：表达式、块接口与系统结构。
pub mod ir;
/// 建模原语：信号、端口与方程的类型定义。
pub mod model;

use pyo3::prelude::*;

/// Python 扩展模块 `_core` 的入口，名称必须与 `Cargo.toml` 的 `lib.name` 一致。
#[pymodule]
mod _core {
    use pyo3::prelude::*;

    #[pymodule_export]
    use crate::ffi::authoring::{
        PyBlockHandle, PyOpSpec, PyResource, PySignal, PySubsystemHandle, PySystemIr, expr_py,
        get_op_spec, operator_call, registered_ops_json,
    };

    #[pymodule_export]
    use crate::ffi::budget::BuildBudgetError;

    #[pymodule_export]
    use crate::ffi::block_interface::{PyBlockInterface, PyPortSpec};

    #[pymodule_export]
    use crate::ffi::builder::{
        PyIrBuilder, fr_connect, fr_constrain, fr_dstate, fr_dynamics, fr_effects, fr_input,
        fr_jacobian, fr_next_step, fr_output, fr_param, fr_resource, fr_state, fr_system_output,
        get_current_builder,
    };

    #[pymodule_export]
    use crate::ffi::compiled::PyCompiler;

    #[pymodule_export]
    use crate::ffi::diagnostic::PyDiagnostic;

    #[pymodule_export]
    use crate::ffi::compiled::{
        PyBlockExecutionSlice, PyBlockProgram, PyBlockProgramEntry, PyCompiledPlan,
        PyExecutionSlice, PyExprNode, PyIndexItem, PyJacobianPlan, PyPortMetadata,
    };

    #[pymodule_export]
    use crate::ffi::runtime::{
        PyBlockContext, PyEffectLayout, PyExecutionSchedule, PyManifoldSegment, PyModelDimensions,
        PyRouting, PySignalMapping, PySlicePlan, PyVariableRefPlan, PyVariableSpacePlan,
        PyVectorLayout,
    };

    #[pymodule_export]
    use crate::ffi::errors::{
        raise_missing_derivative_error, raise_missing_next_state_error, raise_missing_output_error,
    };

    #[pymodule_init]
    fn init(_m: &Bound<'_, PyModule>) -> PyResult<()> {
        pyo3_log::init();
        Ok(())
    }
}
