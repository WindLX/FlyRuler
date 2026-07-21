use std::collections::HashMap;

use serde::{Deserialize, Serialize};

use super::kind::{ResourceKind, SignalKind};
use super::serde_helpers::{
    deserialize_dim, deserialize_dim_opt, deserialize_dtype, deserialize_dtype_opt, serialize_dim,
    serialize_dim_opt, serialize_dtype, serialize_dtype_opt,
};
use crate::model::{DType, Dimension};

/// One statically known component of normal Python indexing.
///
/// This is deliberately separate from ``Literal``. A tuple such as ``M[1, 2]``
/// is a pair of axis selectors, not a one-dimensional integer array used for
/// advanced indexing. Keeping that distinction in the IR lets every backend
/// preserve NumPy indexing semantics without guessing from JSON values.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind")]
pub enum IndexItem {
    #[serde(rename = "integer")]
    Integer { value: isize },
    #[serde(rename = "slice")]
    Slice {
        start: Option<isize>,
        stop: Option<isize>,
        step: Option<isize>,
    },
}

// ---------------------------------------------------------------------------
// ExprNode — recursive expression tree with strong types
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(tag = "kind")]
pub enum ExprNode {
    #[serde(rename = "list")]
    List {
        #[serde(default)]
        items: Vec<ExprNode>,
    },
    #[serde(rename = "index")]
    Index {
        #[serde(default)]
        items: Vec<IndexItem>,
    },
    #[serde(rename = "expr")]
    Expr {
        op: String,
        #[serde(default)]
        args: Vec<ExprNode>,
        #[serde(default)]
        kwargs: HashMap<String, ExprNode>,
        #[serde(default)]
        #[serde(
            serialize_with = "serialize_dim_opt",
            deserialize_with = "deserialize_dim_opt"
        )]
        shape: Option<Dimension>,
        #[serde(default)]
        #[serde(
            serialize_with = "serialize_dtype_opt",
            deserialize_with = "deserialize_dtype_opt"
        )]
        dtype: Option<DType>,
        #[serde(default)]
        expr_id: Option<String>,
    },
    #[serde(rename = "signal")]
    Signal {
        name: String,
        path: String,
        signal_kind: SignalKind,
        #[serde(serialize_with = "serialize_dim", deserialize_with = "deserialize_dim")]
        dim: Dimension,
        #[serde(
            serialize_with = "serialize_dtype",
            deserialize_with = "deserialize_dtype"
        )]
        dtype: DType,
        #[serde(default)]
        unit: String,
        #[serde(default)]
        description: String,
        #[serde(default)]
        expr: Option<Box<ExprNode>>,
        #[serde(default)]
        expr_id: Option<String>,
    },
    #[serde(rename = "literal")]
    Literal {
        #[serde(
            serialize_with = "serialize_dtype",
            deserialize_with = "deserialize_dtype"
        )]
        dtype: DType,
        #[serde(serialize_with = "serialize_dim", deserialize_with = "deserialize_dim")]
        shape: Dimension,
        value: serde_json::Value,
    },
    #[serde(rename = "resource")]
    Resource {
        path: String,
        name: String,
        resource_kind: ResourceKind,
        #[serde(default)]
        #[serde(
            serialize_with = "serialize_dim_opt",
            deserialize_with = "deserialize_dim_opt"
        )]
        output_dim: Option<Dimension>,
    },
}

impl ExprNode {
    pub(crate) fn signal_path(&self) -> Option<&str> {
        match self {
            ExprNode::Signal { path, .. } => Some(path.as_str()),
            _ => None,
        }
    }
}

#[cfg(test)]
impl ExprNode {
    pub(crate) fn is_expr(&self) -> bool {
        matches!(self, ExprNode::Expr { .. })
    }

    pub(crate) fn is_signal(&self) -> bool {
        matches!(self, ExprNode::Signal { .. })
    }

    pub(crate) fn op(&self) -> Option<&str> {
        match self {
            ExprNode::Expr { op, .. } => Some(op.as_str()),
            _ => None,
        }
    }

    pub(crate) fn args(&self) -> Option<&[ExprNode]> {
        match self {
            ExprNode::Expr { args, .. } => Some(args.as_slice()),
            _ => None,
        }
    }

    pub(crate) fn signal_kind(&self) -> Option<SignalKind> {
        match self {
            ExprNode::Signal { signal_kind, .. } => Some(*signal_kind),
            _ => None,
        }
    }
}
