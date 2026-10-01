//! FlyRuler 错误类型的 Python FFI 包装。
//!
//! 提供若干 `#[pyfunction]`，让 Python 代码在缺少输出、导数或次态时抛出
//! 与 Rust 侧一致的 `FlyRulerError` 变体，错误本体定义在 `crate::error`。

use pyo3::prelude::*;

use crate::error::FlyRulerError;

/// 从 Python 抛出 `MissingOutputError`。
///
/// 当块的 `compute_outputs()` 未返回必需的输出端口时调用。
#[pyfunction]
pub fn raise_missing_output_error(block_path: String, port_name: String) -> PyResult<()> {
    Err(FlyRulerError::MissingOutputError {
        block_path,
        port_name,
    }
    .into())
}

/// 从 Python 抛出 `MissingDerivativeError`。
///
/// 当块的 `compute_derivatives()` 未返回必需的导数时调用。
#[pyfunction]
pub fn raise_missing_derivative_error(block_path: String, state_name: String) -> PyResult<()> {
    Err(FlyRulerError::MissingDerivativeError {
        block_path,
        state_name,
    }
    .into())
}

/// 从 Python 抛出 `MissingNextStateError`。
///
/// 当块的 `compute_next_state()` 未返回必需的次态时调用。
#[pyfunction]
pub fn raise_missing_next_state_error(block_path: String, state_name: String) -> PyResult<()> {
    Err(FlyRulerError::MissingNextStateError {
        block_path,
        state_name,
    }
    .into())
}
