use crate::compiler::diagnostics::DiagnosticCollector;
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

/// Like `infer_expr_dim`, but emits a warning diagnostic when dimension
/// cannot be inferred (rather than silently returning `None`).
pub(super) fn infer_expr_dim_strict(
    node: &ExprNode,
    diags: &mut DiagnosticCollector,
) -> Option<Dimension> {
    let result = infer_expr_dim(node);
    if result.is_none() {
        if let ExprNode::Expr { op, .. } = node {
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
    }
    result
}

fn infer_op_dim(op: &str, args: &[ExprNode]) -> Option<Dimension> {
    match op {
        // ---- shape assertions ----
        "scalar" => Some(Dimension::Scalar()),
        "vector" | "matrix" => args.first().and_then(infer_expr_dim),

        // ---- element-wise (binary + unary) — first non-scalar arg wins ----
        "add" | "sub" | "mul" | "truediv" | "pow" | "max" | "min" | "clip"
        | "where" | "if_else" | "logic_and" | "logic_or" | "logic_not"
        | "greater_than" | "less_than" | "greater_equal" | "less_equal" => {
            first_non_scalar_dim(args)
        }
        "neg" | "abs" | "sign" | "ceil" | "floor" | "round" | "sin" | "cos"
        | "tan" | "asin" | "acos" | "atan" | "sinh" | "cosh" | "tanh"
        | "asinh" | "acosh" | "atanh" | "exp" | "log" | "log10" | "sqrt"
        | "radians" | "degrees" | "stop_gradient" | "ste" => {
            args.first().and_then(infer_expr_dim)
        }

        // ---- linear algebra ----
        "matmul" => infer_matmul_dim(args),
        "dot" | "norm" | "det" | "sum" | "mean" | "prod" | "max_reduce"
        | "min_reduce" | "argmax" | "argmin" => Some(Dimension::Scalar()),

        // ---- creation ops ----
        "zeros" | "ones" | "zeros_like" | "ones_like" | "eye" => {
            args.first().and_then(infer_expr_dim)
        }

        // ---- shape ops ----
        "flatten" => args.first().and_then(infer_expr_dim).map(|d| {
            Dimension::Vector(d.num_elements())
        }),
        "reshape" => args.first().and_then(infer_expr_dim),
        "transpose" => args.first().and_then(infer_expr_dim).map(|d| match d {
            Dimension::Matrix(r, c) => Dimension::Matrix(c, r),
            other => other,
        }),
        "concatenate" => {
            // args[0] is a List node — sum the element counts
            let list_node = args.first()?;
            if let ExprNode::List { items } = list_node {
                let total: usize = items
                    .iter()
                    .filter_map(infer_expr_dim)
                    .map(|d| d.num_elements())
                    .sum();
                Some(Dimension::Vector(total))
            } else {
                None
            }
        }
        "stack" => {
            // args[0] is a List node — N items of dim(each) → Matrix(N, dim)
            let list_node = args.first()?;
            if let ExprNode::List { items } = list_node {
                let count = items.len();
                let elem_dim = items.first().and_then(infer_expr_dim)?;
                Some(Dimension::Matrix(count, elem_dim.num_elements()))
            } else {
                None
            }
        }
        // shape ops: propagate first arg's dimension
        "split" | "squeeze" | "unsqueeze" | "expand_dims" => {
            args.first().and_then(infer_expr_dim)
        }
        // indexing ops
        "get_at" => {
            // shape = shape of indices (2nd arg), like gather
            args.get(1).and_then(infer_expr_dim)
        }
        "update_at" | "add_at" => {
            // shape = shape of x (1st arg), unchanged
            args.first().and_then(infer_expr_dim)
        }

        _ => None,
    }
}

/// Return the dimension of the first non-scalar argument.
/// Falls back to the first available dimension if all are scalar.
fn first_non_scalar_dim(args: &[ExprNode]) -> Option<Dimension> {
    for arg in args {
        if let Some(dim) = infer_expr_dim(arg) {
            if dim != Dimension::Scalar() {
                return Some(dim);
            }
        }
    }
    args.first().and_then(infer_expr_dim)
}

/// Infer the output dimension of a matrix multiplication.
fn infer_matmul_dim(args: &[ExprNode]) -> Option<Dimension> {
    let lhs = args.first().and_then(infer_expr_dim);
    let rhs = args.get(1).and_then(infer_expr_dim);
    match (lhs, rhs) {
        (Some(Dimension::Matrix(rows, _)), Some(Dimension::Matrix(_, cols))) => {
            Some(Dimension::Matrix(rows, cols))
        }
        (Some(Dimension::Matrix(rows, _)), Some(Dimension::Vector(_))) => {
            Some(Dimension::Vector(rows))
        }
        (Some(Dimension::Vector(_)), Some(Dimension::Matrix(_, cols))) => {
            Some(Dimension::Vector(cols))
        }
        (Some(Dimension::Vector(_)), Some(Dimension::Vector(_))) => {
            Some(Dimension::Scalar())
        }
        (Some(shape), None) | (None, Some(shape)) => Some(shape),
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
