use serde::{Deserialize, Serialize};

use super::expr::ExprNode;
use super::kind::SignalKind;
use super::serde_helpers::{
    deserialize_dim, deserialize_dtype, deserialize_manifold_opt, deserialize_signal_kind_opt,
};
use crate::model::{DType, Dimension, Manifold};

// ---------------------------------------------------------------------------
// PortDecl — semantic declaration of a physical signal.
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PortDecl {
    pub name: String,
    pub path: String,
    #[serde(deserialize_with = "deserialize_dim")]
    pub dim: Dimension,
    #[serde(deserialize_with = "deserialize_dtype")]
    pub dtype: DType,
    #[serde(default)]
    pub description: String,
    #[serde(default)]
    pub unit: String,
    pub kind: SignalKind,
    #[serde(default)]
    #[serde(deserialize_with = "deserialize_manifold_opt")]
    pub manifold: Option<Manifold>,
    #[serde(default)]
    pub default_value: Option<serde_json::Value>,
}

// ---------------------------------------------------------------------------
// PortIr — strong-typed with custom deserializers
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PortIr {
    pub name: String,
    pub path: String,
    #[serde(deserialize_with = "deserialize_dim")]
    pub dim: Dimension,
    #[serde(deserialize_with = "deserialize_dtype")]
    pub dtype: DType,
    #[serde(default)]
    pub description: String,
    #[serde(default)]
    pub unit: String,
    #[serde(default)]
    pub expr: Option<ExprNode>,
    #[serde(default)]
    pub expr_id: Option<String>,
    #[serde(default)]
    #[serde(deserialize_with = "deserialize_signal_kind_opt")]
    pub signal_kind: Option<SignalKind>,
    #[serde(default)]
    pub default_value: Option<serde_json::Value>,
    #[serde(default)]
    #[serde(deserialize_with = "deserialize_manifold_opt")]
    pub manifold: Option<Manifold>,
}

impl From<&PortDecl> for PortIr {
    fn from(port: &PortDecl) -> Self {
        Self {
            name: port.name.clone(),
            path: port.path.clone(),
            dim: port.dim,
            dtype: port.dtype,
            description: port.description.clone(),
            unit: port.unit.clone(),
            expr: None,
            expr_id: None,
            signal_kind: Some(port.kind),
            default_value: port.default_value.clone(),
            manifold: port.manifold,
        }
    }
}

impl PortIr {
    /// Return `true` if this port is a block input (kind = `Input`).
    pub(crate) fn is_input(&self) -> bool {
        self.signal_kind == Some(SignalKind::Input)
    }

    /// Return `true` if this port is a system input (kind = `SystemInput`).
    pub(crate) fn is_system_input(&self) -> bool {
        self.signal_kind == Some(SignalKind::SystemInput)
    }
}
