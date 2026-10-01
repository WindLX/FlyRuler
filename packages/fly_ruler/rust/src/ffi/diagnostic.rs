//! 编译诊断的 Python FFI 包装。
//!
//! 把 Rust 编译器的 `Diagnostic` 转成 Python 可见的 `PyDiagnostic`，
//! 供 Python 侧读取级别、错误码、消息与源码位置。诊断的判定逻辑在
//! `crate::compiler::diagnostics`，这里只做字段展平。

use pyo3::prelude::*;

use crate::compiler::diagnostics::{Diagnostic, DiagnosticLevel};

/// Python 可见的编译诊断条目。
#[pyclass]
#[derive(Clone)]
pub struct PyDiagnostic {
    /// 诊断级别，取值为 `"error"`、`"warning"` 或 `"info"`。
    #[pyo3(get)]
    pub level: String,
    /// 稳定的诊断错误码。
    #[pyo3(get)]
    pub code: String,
    /// 面向用户的诊断消息正文。
    #[pyo3(get)]
    pub message: String,
    /// 出错的源码位置描述，缺失时为 `None`。
    #[pyo3(get)]
    pub location: Option<String>,
    /// 可选的修复建议，缺失时为 `None`。
    #[pyo3(get)]
    pub help: Option<String>,
}

#[pymethods]
impl PyDiagnostic {
    /// 返回诊断的调试表示，包含级别、错误码与消息。
    fn __repr__(&self) -> String {
        format!(
            "PyDiagnostic(level='{}', code='{}', message='{}')",
            self.level, self.code, self.message
        )
    }
}

impl From<&Diagnostic> for PyDiagnostic {
    fn from(d: &Diagnostic) -> Self {
        Self {
            level: match d.level {
                DiagnosticLevel::Error => "error",
                DiagnosticLevel::Warning => "warning",
                DiagnosticLevel::Info => "info",
            }
            .to_string(),
            code: d.code.clone(),
            message: d.message.clone(),
            location: d.location.clone(),
            help: d.help.clone(),
        }
    }
}
