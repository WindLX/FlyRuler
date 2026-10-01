use crate::compiler::diagnostics::DiagnosticCollector;
use crate::ir::ExprNode;
use crate::ir::SystemIr;
use crate::model::Dimension;

use super::expr_helpers::{for_each_expr_node, infer_expr_dim};

/// Validate argument dimensions for ops that have structural constraints.
pub(super) fn check_op_arg_dims(ir: &SystemIr, diags: &mut DiagnosticCollector) {
    for_each_expr_node(ir, |location, node| {
        if let ExprNode::Expr { op, args, .. } = node {
            match op.as_str() {
                "matmul" => check_matmul_dims(args, diags, location),
                "concatenate" => check_concatenate_dims(args, diags, location),
                "stack" => check_stack_dims(args, diags, location),
                "add" | "sub" | "mul" | "truediv" | "pow" | "max" | "min" | "clip"
                | "smooth_abs" | "smooth_positive" | "smooth_clip" | "regularized_divide"
                | "smooth_sqrt" => check_broadcast_dims(args, op, diags, location),
                _ => {}
            }
        }
    });
}

fn check_matmul_dims(args: &[ExprNode], diags: &mut DiagnosticCollector, location: &str) {
    let lhs = args.first().and_then(infer_expr_dim);
    let rhs = args.get(1).and_then(infer_expr_dim);

    match (lhs, rhs) {
        (Some(Dimension::Matrix(r1, c1)), Some(Dimension::Matrix(r2, c2))) if c1 != r2 => {
            diags.error_at(
                "flyruler::check::matmul_dim",
                format!(
                    "matmul: inner dimensions must match, got Matrix({}, {}) @ Matrix({}, {})",
                    r1, c1, r2, c2
                ),
                location.to_string(),
            );
        }
        (Some(Dimension::Matrix(_, inner)), Some(Dimension::Scalar())) if inner != 1 => {
            diags.error_at(
                "flyruler::check::matmul_dim",
                format!(
                    "matmul: a scalar can represent only a one-element right vector, got matrix inner dimension {inner}"
                ),
                location.to_string(),
            );
        }
        (Some(Dimension::Scalar()), Some(Dimension::Matrix(rows, _))) if rows != 1 => {
            diags.error_at(
                "flyruler::check::matmul_dim",
                format!(
                    "matmul: a scalar can represent only a one-element left vector, got matrix row dimension {rows}"
                ),
                location.to_string(),
            );
        }
        (Some(Dimension::Vector(size)), Some(Dimension::Scalar()))
        | (Some(Dimension::Scalar()), Some(Dimension::Vector(size)))
            if size != 1 =>
        {
            diags.error_at(
                "flyruler::check::matmul_dim",
                format!(
                    "matmul: scalar/vector dot product requires a one-element vector, got length {size}"
                ),
                location.to_string(),
            );
        }
        (None, _) | (_, None) => {
            // Cannot determine — infer_expr_dim already warns
        }
        _ => {
            // dimension-compatible: (Matrix*Matrix valid), (Matrix*Vector), etc.
        }
    }
}

fn check_concatenate_dims(args: &[ExprNode], diags: &mut DiagnosticCollector, location: &str) {
    let Some(list_node) = args.first() else {
        return;
    };
    if let ExprNode::List { items } = list_node {
        let dims: Vec<Option<Dimension>> = items.iter().map(infer_expr_dim).collect();

        // Check all items infer to the same element size
        if let Some(first_dim) = dims.first().and_then(|d| *d) {
            for (i, dim_opt) in dims.iter().enumerate().skip(1) {
                if let Some(dim) = dim_opt
                    && dim.num_elements() != first_dim.num_elements()
                {
                    diags.error_at(
                        "flyruler::check::broadcast_dim",
                        format!(
                            "concatenate: item {} has {} elements, \
                                 expected {} (same as item 0)",
                            i,
                            dim.num_elements(),
                            first_dim.num_elements()
                        ),
                        location.to_string(),
                    );
                }
            }
        }
    }
}

fn check_stack_dims(args: &[ExprNode], diags: &mut DiagnosticCollector, location: &str) {
    let Some(list_node) = args.first() else {
        return;
    };
    if let ExprNode::List { items } = list_node {
        let dims: Vec<Option<Dimension>> = items.iter().map(infer_expr_dim).collect();

        // All items must have matching dimensions
        if let Some(first_dim) = dims.first().and_then(|d| *d) {
            for (i, dim_opt) in dims.iter().enumerate().skip(1) {
                if let Some(dim) = dim_opt
                    && *dim != first_dim
                {
                    diags.error_at(
                        "flyruler::check::broadcast_dim",
                        format!(
                            "stack: item {} has {:?}, expected {:?} (same as item 0)",
                            i, dim, first_dim
                        ),
                        location.to_string(),
                    );
                }
            }
        }
    }
}

fn check_broadcast_dims(
    args: &[ExprNode],
    op: &str,
    diags: &mut DiagnosticCollector,
    location: &str,
) {
    let dims: Vec<Dimension> = args.iter().filter_map(infer_expr_dim).collect();

    // Find the "dominant" non-scalar dimension
    let dominant = dims
        .iter()
        .find(|d| **d != Dimension::Scalar())
        .or_else(|| dims.first());

    if let Some(&expected) = dominant {
        for (i, dim) in dims.iter().enumerate() {
            if *dim != expected
                && *dim != Dimension::Scalar()
                && dim.num_elements() != expected.num_elements()
            {
                diags.error_at(
                    "flyruler::check::broadcast_dim",
                    format!(
                        "{}: arg {} has {:?}, cannot broadcast with {:?} \
                         (different number of elements)",
                        op, i, dim, expected
                    ),
                    location.to_string(),
                );
            }
        }
    }
}
