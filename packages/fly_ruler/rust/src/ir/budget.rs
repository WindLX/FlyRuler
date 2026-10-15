//! 共享 DAG 的实际节点数与最长依赖路径统计。

use std::collections::HashMap;

use super::ExprNode;

/// 单个表达式根可达的实际存储节点数与依赖深度。
#[derive(Clone, Copy, Debug, Default)]
pub struct ExpressionSize {
    pub nodes: usize,
    pub depth: usize,
}

impl ExpressionSize {
    /// 后序遍历共享图；每个节点只计算一次，重复引用不累加子图大小。
    pub fn from_node(root: &ExprNode) -> Self {
        let mut depths = HashMap::<usize, usize>::new();
        let mut pending = vec![(root, false)];
        while let Some((node, ready)) = pending.pop() {
            let key = node as *const ExprNode as usize;
            if depths.contains_key(&key) {
                continue;
            }
            let children: Vec<&ExprNode> = match node {
                ExprNode::Expr { args, kwargs, .. } => args.iter().chain(kwargs.values()).collect(),
                ExprNode::List { items } => items.iter().collect(),
                ExprNode::Signal {
                    expr: Some(expr), ..
                } => vec![expr],
                _ => vec![],
            };
            if ready {
                let depth = children
                    .into_iter()
                    .map(|child| depths[&(child as *const ExprNode as usize)])
                    .max()
                    .unwrap_or(0)
                    .saturating_add(1);
                depths.insert(key, depth);
            } else {
                pending.push((node, true));
                pending.extend(children.into_iter().map(|child| (child, false)));
            }
        }
        Self {
            nodes: depths.len(),
            depth: depths[&(root as *const ExprNode as usize)],
        }
    }
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;

    use serde_json::json;

    use super::*;
    use crate::ir::SignalKind;
    use crate::model::{DType, Dimension};

    fn leaf() -> ExprNode {
        ExprNode::Literal {
            dtype: DType::Float,
            shape: Dimension::Scalar(),
            value: json!(1.0),
        }
    }

    fn reference(expr: Arc<ExprNode>) -> ExprNode {
        ExprNode::Signal {
            name: "value".into(),
            path: String::new(),
            signal_kind: SignalKind::Expr,
            dim: Dimension::Scalar(),
            dtype: DType::Float,
            unit: String::new(),
            description: String::new(),
            expr: Some(expr),
            expr_id: None,
        }
    }

    #[test]
    fn repeated_subgraph_counts_stored_nodes_not_expanded_tree() {
        let mut root = leaf();
        for _ in 0..64 {
            let shared = Arc::new(root);
            root = ExprNode::List {
                items: vec![reference(shared.clone()), reference(shared)],
            };
        }
        let size = ExpressionSize::from_node(&root);
        assert_eq!(size.nodes, 193);
        assert_eq!(size.depth, 129);
    }

    #[test]
    fn shared_node_at_different_depths_uses_longest_dependency_path() {
        let shared = Arc::new(leaf());
        let deep = ExprNode::List {
            items: vec![reference(shared.clone())],
        };
        // 浅引用先遍历，不能因此截断另一路径的深度。
        let root = ExprNode::List {
            items: vec![deep, reference(shared)],
        };
        let size = ExpressionSize::from_node(&root);
        assert_eq!(size.nodes, 5);
        assert_eq!(size.depth, 4);
    }
}
