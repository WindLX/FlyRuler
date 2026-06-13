//! Expression block lowering — creates synthetic "Expr" blocks for complex expressions.
//!
//! When a system output or connection source is a complex expression (not a simple
//! identity/passthrough), we create synthetic "Expr" blocks in the topology.
//!
//! The synthetic block:
//! - Has input ports for each physical signal referenced by the expression
//! - Input metadata (dim/dtype/unit/manifold) is inherited from the source signal
//! - The expression tree has its signal refs replaced with block-local refs
//! - Has a single output with the transformed expression

use std::collections::HashMap;

use crate::ir::analysis::signal_ref_paths;
use crate::ir::kind::SignalKind;
use crate::ir::{BlockIr, ConnectionIr, ExprNode, PortDecl, PortIr, SystemIr};
use crate::model::path::{block_local_name, make_block_path, make_port_path, port_name};
use crate::model::{DType, Dimension, Manifold};

pub struct SyntheticExprBlock {
    pub path: String,
    pub type_id: String,
    pub input_ports: Vec<PortIr>,
    pub output_expr_node: ExprNode,
    pub output_dim: Dimension,
    pub output_dtype: DType,
}

// ---------------------------------------------------------------------------
// Signal metadata lookup
// ---------------------------------------------------------------------------

/// Look up signal metadata by path in a SystemIr.
///
/// Checks system_inputs first, then system_outputs, then all blocks' ports.
fn lookup_signal_meta(ir: &SystemIr, path: &str) -> Option<PortIr> {
    for port in &ir.system_inputs {
        if port.path == path {
            return Some(port.clone());
        }
    }
    for port in &ir.system_outputs {
        if port.path == path {
            return Some(port.clone());
        }
    }
    for block in ir.blocks.values() {
        for port in block.inputs.values() {
            if port.path == path {
                return Some(PortIr::from(port));
            }
        }
        for port in block.outputs.values() {
            if port.path == path {
                return Some(PortIr::from(port));
            }
        }
        for port in block.states.values() {
            if port.path == path {
                return Some(PortIr::from(port));
            }
        }
        for port in block.discrete_states.values() {
            if port.path == path {
                return Some(PortIr::from(port));
            }
        }
        for port in block.params.values() {
            if port.path == path {
                return Some(PortIr::from(port));
            }
        }
    }
    None
}

// ---------------------------------------------------------------------------
// Expression tree transformation
// ---------------------------------------------------------------------------

/// Substitute signal references in an expression tree.
///
/// Replaces `ExprNode::Signal` nodes whose path matches a key in `ref_map`
/// with a new Signal node using the mapped path and `Input` kind.
pub(crate) fn substitute_signal_refs(
    node: &ExprNode,
    ref_map: &HashMap<String, String>,
) -> ExprNode {
    match node {
        ExprNode::Signal {
            path,
            dim,
            dtype,
            unit,
            description,
            expr,
            expr_id,
            name,
            signal_kind,
            ..
        } => {
            if let Some(new_path) = ref_map.get(path) {
                let new_name = port_name(new_path).to_string();
                ExprNode::Signal {
                    name: new_name,
                    path: new_path.clone(),
                    signal_kind: SignalKind::Input,
                    dim: *dim,
                    dtype: *dtype,
                    unit: unit.clone(),
                    description: description.clone(),
                    expr: expr
                        .as_ref()
                        .map(|e| Box::new(substitute_signal_refs(e, ref_map))),
                    expr_id: expr_id.clone(),
                }
            } else {
                // Recurse into inner expression even when the wrapper's
                // path doesn't match — necessary for Expr/Const-kind Signal
                // nodes that wrap the real expression tree.
                ExprNode::Signal {
                    name: name.clone(),
                    path: path.clone(),
                    signal_kind: *signal_kind,
                    dim: *dim,
                    dtype: *dtype,
                    unit: unit.clone(),
                    description: description.clone(),
                    expr: expr
                        .as_ref()
                        .map(|e| Box::new(substitute_signal_refs(e, ref_map))),
                    expr_id: expr_id.clone(),
                }
            }
        }
        ExprNode::Expr {
            op,
            args,
            kwargs,
            shape,
            dtype,
            expr_id,
        } => ExprNode::Expr {
            op: op.clone(),
            args: args
                .iter()
                .map(|a| substitute_signal_refs(a, ref_map))
                .collect(),
            kwargs: kwargs
                .iter()
                .map(|(k, v)| (k.clone(), substitute_signal_refs(v, ref_map)))
                .collect(),
            shape: *shape,
            dtype: *dtype,
            expr_id: expr_id.clone(),
        },
        ExprNode::List { items } => ExprNode::List {
            items: items
                .iter()
                .map(|i| substitute_signal_refs(i, ref_map))
                .collect(),
        },
        other => other.clone(),
    }
}

// ---------------------------------------------------------------------------
// Output metadata inference
// ---------------------------------------------------------------------------

/// Infer output dimension and dtype from an expression node.
fn infer_output_meta(node: &ExprNode) -> (Dimension, DType) {
    match node {
        ExprNode::Expr { shape, dtype, .. } => {
            let dim = shape.unwrap_or(Dimension::Scalar());
            let dt = dtype.unwrap_or(DType::Float);
            (dim, dt)
        }
        ExprNode::Signal { dim, dtype, .. } => (*dim, *dtype),
        ExprNode::Literal { shape, dtype, .. } => (*shape, *dtype),
        ExprNode::List { .. } => (Dimension::Scalar(), DType::Float),
        ExprNode::Resource { .. } => (Dimension::Scalar(), DType::Float),
    }
}

// ---------------------------------------------------------------------------
// Auto expr block
// ---------------------------------------------------------------------------

pub(crate) fn auto_expr_block(
    name: &str,
    expr_node: &ExprNode,
    ir: &SystemIr,
) -> SyntheticExprBlock {
    let path = make_block_path(crate::model::path::ROOT_NAME, name);
    let mut ref_paths: Vec<String> = signal_ref_paths(expr_node, false).into_iter().collect();
    ref_paths.sort();

    let mut input_ports = Vec::new();
    let mut ref_map: HashMap<String, String> = HashMap::new();
    for (idx, ref_path) in ref_paths.iter().enumerate() {
        let input_name = format!("in{idx}");
        let block_local_path = make_port_path(&path, &input_name);

        let meta = lookup_signal_meta(ir, ref_path);
        let (dim, dtype, unit, manifold) = match meta {
            Some(ref port) => (port.dim, port.dtype, port.unit.clone(), port.manifold),
            None => (
                Dimension::Scalar(),
                DType::Float,
                String::new(),
                Some(Manifold::Euclidean),
            ),
        };

        input_ports.push(PortIr {
            name: input_name.clone(),
            path: block_local_path.clone(),
            dim,
            dtype,
            description: format!("Auto-generated input for {}", ref_path),
            unit,
            expr: None,
            expr_id: None,
            signal_kind: Some(SignalKind::Input),
            default_value: None,
            manifold,
        });

        ref_map.insert(ref_path.clone(), block_local_path);
    }

    let output_expr_node = substitute_signal_refs(expr_node, &ref_map);
    let (output_dim, output_dtype) = infer_output_meta(&output_expr_node);

    SyntheticExprBlock {
        path,
        type_id: "Expr".to_string(),
        input_ports,
        output_expr_node,
        output_dim,
        output_dtype,
    }
}

// ---------------------------------------------------------------------------
// Register synthetic block into a BlockIr
// ---------------------------------------------------------------------------

/// Convert a SyntheticExprBlock into a BlockIr and generate the connection
/// specs needed to wire its inputs to the original source signals.
pub(crate) fn synth_to_block_ir(synth: &SyntheticExprBlock) -> (BlockIr, Vec<ConnectionIr>) {
    let mut blk = BlockIr {
        name: block_local_name(&synth.path).to_string(),
        type_id: synth.type_id.clone(),
        config: serde_json::Value::Object(serde_json::Map::new()),
        inputs: HashMap::new(),
        states: HashMap::new(),
        discrete_states: HashMap::new(),
        params: HashMap::new(),
        outputs: HashMap::new(),
        output_exprs: HashMap::new(),
        dynamics: HashMap::new(),
        next_step: HashMap::new(),
        constraints: HashMap::new(),
        effects: HashMap::new(),
    };

    let mut connections = Vec::new();

    for port in &synth.input_ports {
        // Create PortDecl for the input
        let decl = PortDecl {
            name: port.name.clone(),
            path: port.path.clone(),
            dim: port.dim,
            dtype: port.dtype,
            description: port.description.clone(),
            unit: port.unit.clone(),
            kind: SignalKind::Input,
            manifold: port.manifold,
            default_value: None,
        };
        blk.inputs.insert(port.name.clone(), decl);

        // Generate connection: source_path (stored in description as "Auto-generated input for {source_path}")
        // Extract original source path from description
        let source_path = port
            .description
            .strip_prefix("Auto-generated input for ")
            .unwrap_or("")
            .to_string();
        if !source_path.is_empty() {
            connections.push(ConnectionIr {
                src: source_path,
                dst: port.path.clone(),
            });
        }
    }

    let out_path = make_port_path(&synth.path, "out");
    let out_decl = PortDecl {
        name: "out".to_string(),
        path: out_path.clone(),
        dim: synth.output_dim,
        dtype: synth.output_dtype,
        description: String::new(),
        unit: String::new(),
        kind: SignalKind::Output,
        manifold: Some(Manifold::Euclidean),
        default_value: None,
    };
    blk.outputs.insert("out".to_string(), out_decl);
    blk.output_exprs
        .insert("out".to_string(), synth.output_expr_node.clone());

    (blk, connections)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::ir::kind::SignalKind;
    use crate::model::{DType, Dimension};

    fn make_signal(path: &str, kind: SignalKind) -> ExprNode {
        let name = port_name(path).to_string();
        ExprNode::Signal {
            name,
            path: path.to_string(),
            signal_kind: kind,
            dim: Dimension::Scalar(),
            dtype: DType::Float,
            unit: String::new(),
            description: String::new(),
            expr: None,
            expr_id: None,
        }
    }

    fn make_expr(op: &str, args: Vec<ExprNode>) -> ExprNode {
        ExprNode::Expr {
            op: op.to_string(),
            args,
            kwargs: Default::default(),
            shape: None,
            dtype: None,
            expr_id: None,
        }
    }

    #[test]
    fn test_substitute_signal_refs_replaces_paths() {
        let node = make_expr(
            "add",
            vec![
                make_signal("Root.gain::y", SignalKind::Output),
                make_signal("Root.plant::x", SignalKind::State),
            ],
        );
        let mut ref_map = HashMap::new();
        ref_map.insert("Root.gain::y".to_string(), "Root._expr_1::in0".to_string());
        ref_map.insert("Root.plant::x".to_string(), "Root._expr_1::in1".to_string());

        let result = substitute_signal_refs(&node, &ref_map);
        match &result {
            ExprNode::Expr { args, .. } => {
                match &args[0] {
                    ExprNode::Signal {
                        path, signal_kind, ..
                    } => {
                        assert_eq!(path, "Root._expr_1::in0");
                        assert_eq!(*signal_kind, SignalKind::Input);
                    }
                    _ => panic!("Expected Signal"),
                }
                match &args[1] {
                    ExprNode::Signal {
                        path, signal_kind, ..
                    } => {
                        assert_eq!(path, "Root._expr_1::in1");
                        assert_eq!(*signal_kind, SignalKind::Input);
                    }
                    _ => panic!("Expected Signal"),
                }
            }
            _ => panic!("Expected Expr"),
        }
    }

    #[test]
    fn test_infer_output_meta_from_expr_shape() {
        let node = ExprNode::Expr {
            op: "add".to_string(),
            args: vec![],
            kwargs: Default::default(),
            shape: Some(Dimension::Vector(3)),
            dtype: Some(DType::Bool),
            expr_id: None,
        };
        let (dim, dtype) = infer_output_meta(&node);
        assert_eq!(dim, Dimension::Vector(3));
        assert_eq!(dtype, DType::Bool);
    }

    #[test]
    fn test_infer_output_meta_fallback() {
        let node = ExprNode::Expr {
            op: "add".to_string(),
            args: vec![],
            kwargs: Default::default(),
            shape: None,
            dtype: None,
            expr_id: None,
        };
        let (dim, dtype) = infer_output_meta(&node);
        assert_eq!(dim, Dimension::Scalar());
        assert_eq!(dtype, DType::Float);
    }
}
