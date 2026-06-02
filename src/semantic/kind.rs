//! Semantic kind enums for the IR layer.
//!
//! These are the strongly-typed counterparts of the string-based
//! `signal_kind` and `resource_kind` fields in the JSON schema.

use serde::{Deserialize, Serialize};

/// The semantic kind of a signal / port.
///
/// Mirrors the Python `SignalKind` literal type in `core/ir/expr.py`.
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
    /// Return `true` if this kind is a physical port (not an expr/const node).
    pub fn is_physical(&self) -> bool {
        !matches!(
            self,
            SignalKind::Expr | SignalKind::Const | SignalKind::SystemOutput
        )
    }

    /// Return `true` if this is a block or system input kind.
    pub fn is_input(&self) -> bool {
        matches!(self, SignalKind::Input | SignalKind::SystemInput)
    }
}

/// The kind of a resource (interpolator, lookup table, etc.).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub enum ResourceKind {
    #[serde(rename = "interpolator")]
    Interpolator,
}
