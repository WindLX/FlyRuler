//! Python FFI for compilation diagnostics.

use pyo3::prelude::*;

use crate::compiler::diagnostics::{Diagnostic, DiagnosticLevel};

/// Python-facing compilation diagnostic.
#[pyclass]
#[derive(Clone)]
pub struct PyDiagnostic {
    #[pyo3(get)]
    pub level: String,
    #[pyo3(get)]
    pub code: String,
    #[pyo3(get)]
    pub message: String,
    #[pyo3(get)]
    pub location: Option<String>,
    #[pyo3(get)]
    pub help: Option<String>,
}

#[pymethods]
impl PyDiagnostic {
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
