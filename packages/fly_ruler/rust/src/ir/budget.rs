//! Declaration expansion accounting; counts tree occurrences, not logical IDs.
use super::ExprNode;

/// Cached size of a signal including its transparent expression wrapper.
#[derive(Clone, Copy, Debug, Default)]
pub struct ExpressionSize {
    pub nodes: usize,
    pub depth: usize,
}

impl ExpressionSize {
    pub const LEAF: Self = Self { nodes: 1, depth: 1 };

    /// Saturation prevents overflowing the estimate from bypassing a limit.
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

    /// Used at existing IR/port boundaries, never to recount an operand in an operation.
    pub fn from_node(node: &ExprNode) -> Self {
        let mut result = Self::default();
        let mut pending = vec![(node, 1)];
        while let Some((node, depth)) = pending.pop() {
            result.nodes = result.nodes.saturating_add(1);
            result.depth = result.depth.max(depth);
            match node {
                ExprNode::Expr { args, kwargs, .. } => {
                    pending.extend(args.iter().chain(kwargs.values()).map(|n| (n, depth + 1)));
                }
                ExprNode::Signal {
                    expr: Some(expr), ..
                } => pending.push((expr, depth + 1)),
                ExprNode::List { items } => pending.extend(items.iter().map(|n| (n, depth + 1))),
                _ => {}
            }
        }
        result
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
