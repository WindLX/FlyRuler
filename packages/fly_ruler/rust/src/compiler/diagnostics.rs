//! 语义编译器的结构化诊断。
//!
//! 提供 [`Diagnostic`]，以稳定错误码表示错误/警告/信息消息，
//! 并提供 [`DiagnosticCollector`] 在校验期间累积它们。

use serde::{Deserialize, Serialize};

/// 诊断的严重级别。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum DiagnosticLevel {
    Error,
    Warning,
    Info,
}

/// 带错误码、位置与可选帮助信息的结构化诊断消息。
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Diagnostic {
    pub level: DiagnosticLevel,
    /// 稳定错误码，例如 `"flyruler::semantic::dim_mismatch"`。
    pub code: String,
    /// 人类可读的消息。
    pub message: String,
    /// 上下文位置（信号路径、块路径等）。
    pub location: Option<String>,
    /// 用于修复问题的可选帮助文本。
    pub help: Option<String>,
}

/// 在校验期间累积诊断。
///
/// 收集错误与警告，并可通过 `Result` 转换——
/// 若存在任何错误，则作为 `Err` 变体返回。
#[derive(Debug, Default)]
pub struct DiagnosticCollector {
    diagnostics: Vec<Diagnostic>,
    error_count: usize,
}

impl DiagnosticCollector {
    /// 创建一个新的空收集器。
    pub(crate) fn new() -> Self {
        Self::default()
    }

    /// 记录一条带位置的错误。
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

    /// 记录一条警告。
    pub(crate) fn warning(&mut self, code: impl Into<String>, message: impl Into<String>) {
        self.diagnostics.push(Diagnostic {
            level: DiagnosticLevel::Warning,
            code: code.into(),
            message: message.into(),
            location: None,
            help: None,
        });
    }

    /// 消费收集器并按严重级别返回排序后的诊断
    /// （错误在前，其次警告，最后信息）。
    pub(crate) fn into_sorted(mut self) -> Vec<Diagnostic> {
        self.diagnostics.sort_by_key(|d| match d.level {
            DiagnosticLevel::Error => 0,
            DiagnosticLevel::Warning => 1,
            DiagnosticLevel::Info => 2,
        });
        self.diagnostics
    }
}

#[cfg(test)]
impl DiagnosticCollector {
    /// 记录一条错误级别的诊断。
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

    /// 记录一条带位置与帮助信息的错误。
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

    /// 转换为 `Result<(), Vec<Diagnostic>>`。
    ///
    /// 若记录过任何错误，返回 `Err(diagnostics)`；
    /// 否则返回 `Ok(())`。仅警告与信息消息不会导致失败，
    /// 它们可通过 [`into_sorted`] 获取。
    pub(crate) fn into_result(self) -> Result<(), Vec<Diagnostic>> {
        if self.has_errors() {
            Err(self.into_sorted())
        } else {
            Ok(())
        }
    }

    /// 将另一个收集器的诊断合并进当前收集器。
    pub(crate) fn merge(&mut self, other: DiagnosticCollector) {
        self.error_count += other.error_count;
        self.diagnostics.extend(other.diagnostics);
    }

    /// 记录一条带位置的警告。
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

    /// 记录一条信息消息。
    pub(crate) fn info(&mut self, code: impl Into<String>, message: impl Into<String>) {
        self.diagnostics.push(Diagnostic {
            level: DiagnosticLevel::Info,
            code: code.into(),
            message: message.into(),
            location: None,
            help: None,
        });
    }

    /// 是否已记录任何错误。
    pub(crate) fn has_errors(&self) -> bool {
        self.error_count > 0
    }

    /// 已收集的诊断数量。
    pub(crate) fn len(&self) -> usize {
        self.diagnostics.len()
    }

    /// 检查收集器是否为空。
    pub(crate) fn is_empty(&self) -> bool {
        self.diagnostics.is_empty()
    }

    /// 遍历全部诊断。
    pub(crate) fn iter(&self) -> impl Iterator<Item = &Diagnostic> {
        self.diagnostics.iter()
    }
}
