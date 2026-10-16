//! IR 层的语义 kind 枚举。
//!
//! 它们是 JSON schema 中基于字符串的
//! `signal_kind` 与 `resource_kind` 字段的强类型对应物。

use std::fmt;

use serde::{Deserialize, Serialize};

/// 信号 / 端口的语义 kind。
///
/// 镜像 `core/ir/expr.py` 中 Python 的 `SignalKind` 字面量类型。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub enum SignalKind {
    #[serde(rename = "input")]
    Input,
    #[serde(rename = "state")]
    State,
    #[serde(rename = "dstate")]
    DiscreteState,
    #[serde(rename = "param")]
    Param,
    #[serde(rename = "output")]
    Output,
    #[serde(rename = "system_input")]
    SystemInput,
    #[serde(rename = "system_output")]
    SystemOutput,
    #[serde(rename = "expr")]
    Expr,
    #[serde(rename = "const")]
    Const,
}

impl SignalKind {
    /// 该 kind 是否为物理端口（而非 expr/const 节点）。
    pub(crate) fn is_physical(&self) -> bool {
        !matches!(self, SignalKind::Expr | SignalKind::Const)
    }
}

impl fmt::Display for SignalKind {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        let s = match self {
            SignalKind::Input => "input",
            SignalKind::State => "state",
            SignalKind::DiscreteState => "dstate",
            SignalKind::Param => "param",
            SignalKind::Output => "output",
            SignalKind::SystemInput => "system_input",
            SignalKind::SystemOutput => "system_output",
            SignalKind::Expr => "expr",
            SignalKind::Const => "const",
        };
        write!(f, "{}", s)
    }
}

/// 资源（interpolator、查找表等）的 kind。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub enum ResourceKind {
    #[serde(rename = "interpolator")]
    Interpolator,
    #[serde(rename = "sparse_pattern")]
    SparsePattern,
}

impl fmt::Display for ResourceKind {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        let s = match self {
            ResourceKind::Interpolator => "interpolator",
            ResourceKind::SparsePattern => "sparse_pattern",
        };
        write!(f, "{}", s)
    }
}
