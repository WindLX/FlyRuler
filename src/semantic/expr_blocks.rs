//! Expression block lowering — port of Python `expr_blocks.py`.
//!
//! When a system output is a complex expression (not a simple identity/passthrough),
//! we create synthetic "Expr" blocks in the topology to evaluate it.

use crate::model::{DType, Dimension, Manifold};
use crate::semantic::analysis::signal_ref_paths;
use crate::semantic::ir::{ExprNode, PortIr};
use crate::semantic::kind::SignalKind;

pub fn block_local_name(path: &str) -> &str {
    path.rsplit('.').next().unwrap_or(path)
}

pub fn needs_expr_block(port: &PortIr) -> bool {
    port.expr
        .as_ref()
        .is_some_and(|node| !is_simple_identity(node))
}

fn is_simple_identity(node: &ExprNode) -> bool {
    matches!(node, ExprNode::Signal { .. })
}

pub struct SyntheticExprBlock {
    pub path: String,
    pub type_id: String,
    pub input_ports: Vec<PortIr>,
    pub output_expr_node: ExprNode,
}

pub fn auto_expr_block(name: &str, expr_node: &ExprNode) -> SyntheticExprBlock {
    let path = format!("Root.{name}");
    let mut ref_paths: Vec<String> = signal_ref_paths(expr_node, false).into_iter().collect();
    ref_paths.sort();

    let mut input_ports = Vec::new();
    for (idx, ref_path) in ref_paths.iter().enumerate() {
        let input_name = format!("in{idx}");
        input_ports.push(PortIr {
            name: input_name.clone(),
            // path stores the SOURCE signal path — used to generate connections
            path: ref_path.clone(),
            dim: Dimension::Scalar(),
            dtype: DType::Float,
            description: format!("Auto-generated input for {}", ref_path),
            unit: String::new(),
            expr: None,
            expr_id: None,
            signal_kind: Some(SignalKind::Input),
            default_value: None,
            manifold: Some(Manifold::Euclidean),
        });
    }

    let output_expr_node = expr_node.clone();

    SyntheticExprBlock {
        path,
        type_id: "Expr".to_string(),
        input_ports,
        output_expr_node,
    }
}
