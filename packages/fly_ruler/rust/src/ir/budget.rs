//! 声明期预计展开规模：按引用次数组合成本，不枚举虚拟展开树。

use std::collections::HashMap;

use super::ExprNode;

/// 包含透明信号包装的预计节点数和依赖深度。
#[derive(Clone, Copy, Debug, Default)]
pub struct ExpressionSize {
    pub nodes: usize,
    pub depth: usize,
}

impl ExpressionSize {
    pub const LEAF: Self = Self { nodes: 1, depth: 1 };

    /// 合并子节点成本；饱和运算防止整数溢出绕过预算。
    pub fn parent(children: impl IntoIterator<Item = Self>, overhead: usize) -> Self {
        let mut result = Self {
            nodes: overhead,
            depth: overhead,
        };
        for child in children {
            result.nodes = result.nodes.saturating_add(child.nodes);
            result.depth = result.depth.max(child.depth.saturating_add(overhead));
        }
        result
    }

    /// 在 IR 与端口边界计算预计成本；普通算子直接复用信号缓存。
    ///
    /// 每个共享节点只求值一次，父节点再按引用次数累加缓存结果。
    pub fn from_node(node: &ExprNode) -> Self {
        let mut sizes = HashMap::<usize, Self>::new();
        let mut pending = vec![(node, false)];
        while let Some((node, ready)) = pending.pop() {
            let key = node as *const ExprNode as usize;
            if sizes.contains_key(&key) {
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
            if !ready {
                pending.push((node, true));
                pending.extend(children.into_iter().map(|child| (child, false)));
            } else {
                let size = Self::parent(
                    children
                        .into_iter()
                        .map(|child| sizes[&(child as *const ExprNode as usize)]),
                    1,
                );
                sizes.insert(key, size);
            }
        }
        sizes[&(node as *const ExprNode as usize)]
    }
}

#[cfg(test)]
mod tests {
    use super::ExpressionSize;

    #[test]
    fn shared_operands_count_each_expanded_occurrence() {
        let value = ExpressionSize {
            nodes: 100,
            depth: 5,
        };
        let result = ExpressionSize::parent([value, value], 2);
        assert_eq!(result.nodes, 202);
        assert_eq!(result.depth, 7);
    }

    #[test]
    fn huge_expansions_saturate_instead_of_wrapping() {
        let result = ExpressionSize::parent(
            [ExpressionSize {
                nodes: usize::MAX,
                depth: usize::MAX,
            }],
            2,
        );
        assert_eq!(result.nodes, usize::MAX);
        assert_eq!(result.depth, usize::MAX);
    }
}
