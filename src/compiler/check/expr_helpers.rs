use crate::compiler::diagnostics::DiagnosticCollector;
use crate::ir::metadata::infer_expr_meta;
use crate::ir::{ExprNode, SystemIr};
use crate::model::Dimension;
use crate::model::path::make_port_path;

pub(super) fn infer_expr_dim(node: &ExprNode) -> Option<Dimension> {
    infer_expr_meta(node).ok().flatten().map(|meta| meta.dim)
}

/// Like `infer_expr_dim`, but emits a warning diagnostic when dimension
/// cannot be inferred (rather than silently returning `None`).
pub(super) fn infer_expr_dim_strict(
    node: &ExprNode,
    diags: &mut DiagnosticCollector,
) -> Option<Dimension> {
    let inferred = infer_expr_meta(node);
    if let Err(error) = &inferred {
        diags.error_at(
            "flyruler::check::invalid_expression_metadata",
            format!("{}: {}", error.operation, error.reason),
            error.operation.clone(),
        );
    }
    let result = inferred.ok().flatten().map(|meta| meta.dim);
    if result.is_none()
        && let ExprNode::Expr { op, .. } = node
    {
        // resource_call delegates to a resource (lookup table etc.);
        // its dimension is resource-defined and not inferrable from args.
        // Other ops that lack inference rules get a warning.
        if op != "resource_call" {
            diags.warning(
                "flyruler::check::uninferrable_dim",
                format!(
                    "Cannot infer dimension for op '{}'; dimension check skipped. \
                         This may hide type errors.",
                    op
                ),
            );
        }
    }
    result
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
            let location = block_ir
                .effect_output_paths
                .get(name)
                .cloned()
                .unwrap_or_else(|| make_port_path(block_path, name));
            f(&location, node);
        }
    }
    for port_ir in &ir.system_outputs {
        if let Some(node) = &port_ir.expr {
            f(&port_ir.path, node);
        }
    }
}
