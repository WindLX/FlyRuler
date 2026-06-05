use crate::ir::{ExprNode, SystemIr};
use crate::model::Dimension;
use crate::model::path::make_port_path;

pub(super) fn infer_expr_dim(node: &ExprNode) -> Option<Dimension> {
    match node {
        ExprNode::Signal {
            signal_kind,
            dim,
            expr,
            ..
        } => {
            if !signal_kind.is_physical() {
                expr.as_deref().and_then(infer_expr_dim).or(Some(*dim))
            } else {
                Some(*dim)
            }
        }
        ExprNode::Expr {
            op, args, shape, ..
        } => shape.or_else(|| infer_op_dim(op, args)),
        ExprNode::Literal { shape, .. } => Some(*shape),
        ExprNode::List { .. } => None,
        ExprNode::Resource { .. } => None,
    }
}

fn infer_op_dim(op: &str, args: &[ExprNode]) -> Option<Dimension> {
    match op {
        "scalar" => Some(Dimension::Scalar()),
        "vector" => args.first().and_then(infer_expr_dim),
        "matrix" => args.first().and_then(infer_expr_dim),
        _ => None,
    }
}

pub(super) fn for_each_expr_node<F>(ir: &SystemIr, mut f: F)
where
    F: FnMut(&str, &ExprNode),
{
    for (block_path, block_ir) in &ir.blocks {
        for (name, node) in &block_ir.output_exprs {
            let location = make_port_path(block_path, name);
            f(&location, node);
        }
        for (path, node) in &block_ir.dynamics {
            f(path, node);
        }
        for (path, node) in &block_ir.next_step {
            f(path, node);
        }
        for (path, node) in &block_ir.constraints {
            f(path, node);
        }
        for (name, node) in &block_ir.effects {
            let location = make_port_path(block_path, name);
            f(&location, node);
        }
    }
    for port_ir in &ir.system_outputs {
        if let Some(node) = &port_ir.expr {
            f(&port_ir.path, node);
        }
    }
}
