use std::collections::HashMap;

use serde::{Deserialize, Serialize};

use super::kind::{ResourceKind, SignalKind};
use crate::model::{DType, Dimension};

/// Python 常规索引中一个静态已知的分量。
///
/// 它刻意与 ``Literal`` 区分开。诸如 ``M[1, 2]`` 的元组是一对轴选择器，
/// 而不是用于高级索引的一维整数数组。在 IR 中保留这种区别，
/// 使每个后端都能保留 NumPy 索引语义，而无需从 JSON 值猜测。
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
// ExprNode — 强类型表达式节点，共享不可变表达式体
// ---------------------------------------------------------------------------

#[derive(Debug, Clone)]
pub enum ExprNode {
    List {
        items: Vec<ExprNode>,
    },
    Index {
        items: Vec<IndexItem>,
    },
    Expr {
        /// 通用用户调用的数学定义和静态属性，普通算子不携带此字段。
        call: Option<Box<super::call::OperatorCall>>,
        op: String,
        args: Vec<ExprNode>,
        kwargs: HashMap<String, ExprNode>,
        shape: Option<Dimension>,
        dtype: Option<DType>,
        expr_id: Option<String>,
    },
    Signal {
        name: String,
        path: String,
        signal_kind: SignalKind,
        dim: Dimension,
        dtype: DType,
        unit: String,
        description: String,
        /// 表达式体不可变；克隆信号时保留共享关系，不复制子图。
        expr: Option<std::sync::Arc<ExprNode>>,
        expr_id: Option<String>,
    },
    Literal {
        dtype: DType,
        shape: Dimension,
        value: serde_json::Value,
    },
    Resource {
        path: String,
        name: String,
        resource_kind: ResourceKind,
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
