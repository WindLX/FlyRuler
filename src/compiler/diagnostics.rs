//! Structured diagnostics for the semantic compiler.
//!
//! Provides [`Diagnostic`] for errors/warnings/info messages with
//! stable error codes, and [`DiagnosticCollector`] for accumulating
//! them during validation.

use serde::Serialize;

/// Severity level of a diagnostic.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
pub enum DiagnosticLevel {
    Error,
    Warning,
    Info,
}

/// A structured diagnostic message with code, location, and optional help.
#[derive(Debug, Clone, Serialize)]
pub struct Diagnostic {
    pub level: DiagnosticLevel,
    /// Stable error code, e.g. `"flyruler::semantic::dim_mismatch"`.
    pub code: String,
    /// Human-readable message.
    pub message: String,
    /// Context location (signal path, block path, etc.).
    pub location: Option<String>,
    /// Optional help text for fixing the issue.
    pub help: Option<String>,
}

/// Accumulates diagnostics during validation.
///
/// Collects errors and warnings and can convert to a `Result` —
/// if any errors are present, they are returned as the `Err` variant.
#[derive(Debug, Default)]
pub struct DiagnosticCollector {
    diagnostics: Vec<Diagnostic>,
    error_count: usize,
}

impl DiagnosticCollector {
    /// Create a new empty collector.
    pub(crate) fn new() -> Self {
        Self::default()
    }

    /// Record an error-level diagnostic.
    #[cfg(test)]
    pub(crate) fn error(&mut self, code: impl Into<String>, message: impl Into<String>) {
        self.diagnostics.push(Diagnostic {
            level: DiagnosticLevel::Error,
            code: code.into(),
            message: message.into(),
            location: None,
            help: None,
        });
        self.error_count += 1;
    }

    /// Record an error with location.
    pub(crate) fn error_at(
        &mut self,
        code: impl Into<String>,
        message: impl Into<String>,
        location: impl Into<String>,
    ) {
        self.diagnostics.push(Diagnostic {
            level: DiagnosticLevel::Error,
            code: code.into(),
            message: message.into(),
            location: Some(location.into()),
            help: None,
        });
        self.error_count += 1;
    }

    /// Record an error with location and help.
    #[cfg(test)]
    pub(crate) fn error_with_help(
        &mut self,
        code: impl Into<String>,
        message: impl Into<String>,
        location: impl Into<String>,
        help: impl Into<String>,
    ) {
        self.diagnostics.push(Diagnostic {
            level: DiagnosticLevel::Error,
            code: code.into(),
            message: message.into(),
            location: Some(location.into()),
            help: Some(help.into()),
        });
        self.error_count += 1;
    }

    /// Record a warning.
    pub(crate) fn warning(&mut self, code: impl Into<String>, message: impl Into<String>) {
        self.diagnostics.push(Diagnostic {
            level: DiagnosticLevel::Warning,
            code: code.into(),
            message: message.into(),
            location: None,
            help: None,
        });
    }

    /// Record a warning with location.
    #[cfg(test)]
    pub(crate) fn warning_at(
        &mut self,
        code: impl Into<String>,
        message: impl Into<String>,
        location: impl Into<String>,
    ) {
        self.diagnostics.push(Diagnostic {
            level: DiagnosticLevel::Warning,
            code: code.into(),
            message: message.into(),
            location: Some(location.into()),
            help: None,
        });
    }

    /// Record an info message.
    #[cfg(test)]
    pub(crate) fn info(&mut self, code: impl Into<String>, message: impl Into<String>) {
        self.diagnostics.push(Diagnostic {
            level: DiagnosticLevel::Info,
            code: code.into(),
            message: message.into(),
            location: None,
            help: None,
        });
    }

    /// Return `true` if any errors have been recorded.
    #[cfg(test)]
    pub(crate) fn has_errors(&self) -> bool {
        self.error_count > 0
    }

    /// Number of diagnostics collected.
    #[cfg(test)]
    pub(crate) fn len(&self) -> usize {
        self.diagnostics.len()
    }

    /// Check if the collector is empty.
    #[cfg(test)]
    pub(crate) fn is_empty(&self) -> bool {
        self.diagnostics.is_empty()
    }

    /// Iterate over all diagnostics.
    #[cfg(test)]
    pub(crate) fn iter(&self) -> impl Iterator<Item = &Diagnostic> {
        self.diagnostics.iter()
    }

    /// Consume the collector and return diagnostics sorted by severity
    /// (errors first, then warnings, then info).
    pub(crate) fn into_sorted(mut self) -> Vec<Diagnostic> {
        self.diagnostics.sort_by_key(|d| match d.level {
            DiagnosticLevel::Error => 0,
            DiagnosticLevel::Warning => 1,
            DiagnosticLevel::Info => 2,
        });
        self.diagnostics
    }

    /// Convert into a `Result<(), Vec<Diagnostic>>`.
    ///
    /// If any errors were recorded, returns `Err(diagnostics)`.
    /// Otherwise returns `Ok(())`. Warnings and info messages alone
    /// do not cause a failure; they are available via [`into_sorted`].
    #[cfg(test)]
    pub(crate) fn into_result(self) -> Result<(), Vec<Diagnostic>> {
        if self.has_errors() {
            Err(self.into_sorted())
        } else {
            Ok(())
        }
    }

    /// Merge another collector's diagnostics into this one.
    #[cfg(test)]
    pub(crate) fn merge(&mut self, other: DiagnosticCollector) {
        self.error_count += other.error_count;
        self.diagnostics.extend(other.diagnostics);
    }
}
