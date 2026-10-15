use crate::compiler::diagnostics::DiagnosticCollector;
use crate::ir::ops::OpRegistry;
use crate::ir::{ExprNode, SystemIr};

use super::expr_helpers::for_each_expr_node;

pub(super) fn check_ops_exist(ir: &SystemIr, ops: &OpRegistry, diags: &mut DiagnosticCollector) {
    for_each_expr_node(ir, |_, root| {
        for node in root.walk() {
            check_expr_ops(node, ops, diags);
        }
    });
}

fn check_expr_ops(node: &ExprNode, ops: &OpRegistry, diags: &mut DiagnosticCollector) {
    if let ExprNode::Expr { op, args, .. } = node {
        if !ops.contains(op) {
            diags.error_at(
                "flyruler::check::unknown_op",
                format!("Unknown op '{}'", op),
                op.clone(),
            );
        } else if let Some(spec) = ops.get(op) {
            let (min, max) = spec.arity;
            let n = args.len();
            if n < min || max.is_some_and(|mx| n > mx) {
                diags.error_at(
                    "flyruler::check::wrong_arity",
                    format!(
                        "Op '{}' expects {}-{} args, got {}",
                        op,
                        min,
                        max.map_or("*".into(), |m| m.to_string()),
                        n
                    ),
                    op.clone(),
                );
            }
        }
    }
}
