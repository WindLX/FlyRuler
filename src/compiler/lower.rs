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

use std::collections::{BTreeMap, HashMap};

use crate::error::{FlyRulerError, FlyRulerResult};
use crate::ir::kind::SignalKind;
use crate::ir::{BlockIr, ConnectionIr, ExprNode, IrSignalIndex, PortDecl, PortIr};
use crate::model::path::{block_local_name, make_block_path, make_port_path, port_name};
use crate::model::{DType, Dimension, Manifold};

pub struct SyntheticExprInput {
    pub source_path: String,
    pub port: PortIr,
}

pub struct SyntheticExprBlock {
    pub path: String,
    pub type_id: String,
    pub inputs: Vec<SyntheticExprInput>,
    pub output_expr_node: ExprNode,
    pub output_dim: Dimension,
    pub output_dtype: DType,
}

// ---------------------------------------------------------------------------
// Expression signal references
// ---------------------------------------------------------------------------

fn collect_signal_refs(node: &ExprNode, refs: &mut BTreeMap<String, Vec<(Dimension, DType)>>) {
    match node {
        ExprNode::Signal {
            path,
            signal_kind,
            dim,
            dtype,
            expr,
            ..
        } => {
            if signal_kind.is_physical() && !path.is_empty() {
                refs.entry(path.clone()).or_default().push((*dim, *dtype));
            } else if let Some(inner) = expr {
                collect_signal_refs(inner, refs);
            }
        }
        ExprNode::Expr { args, kwargs, .. } => {
            for arg in args {
                collect_signal_refs(arg, refs);
            }
            for arg in kwargs.values() {
                collect_signal_refs(arg, refs);
            }
        }
        ExprNode::List { items } => {
            for item in items {
                collect_signal_refs(item, refs);
            }
        }
        ExprNode::Index { .. } | ExprNode::Literal { .. } | ExprNode::Resource { .. } => {}
    }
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
fn infer_output_meta(node: &ExprNode, block_path: &str) -> FlyRulerResult<(Dimension, DType)> {
    match node {
        ExprNode::Expr {
            shape: Some(dim),
            dtype: Some(dtype),
            ..
        } => Ok((*dim, *dtype)),
        ExprNode::Signal { dim, dtype, .. } => Ok((*dim, *dtype)),
        ExprNode::Literal { shape, dtype, .. } => Ok((*shape, *dtype)),
        ExprNode::Expr { .. }
        | ExprNode::List { .. }
        | ExprNode::Index { .. }
        | ExprNode::Resource { .. } => Err(FlyRulerError::MissingExpressionMetadata {
            block_path: block_path.to_string(),
        }),
    }
}

// ---------------------------------------------------------------------------
// Auto expr block
// ---------------------------------------------------------------------------

pub(crate) fn auto_expr_block(
    name: &str,
    scope_path: &str,
    expr_node: &ExprNode,
    signals: &IrSignalIndex,
) -> FlyRulerResult<SyntheticExprBlock> {
    let path = make_block_path(scope_path, name);
    let mut refs = BTreeMap::new();
    collect_signal_refs(expr_node, &mut refs);

    let mut inputs = Vec::new();
    let mut ref_map: HashMap<String, String> = HashMap::new();
    for (idx, (ref_path, expr_metadata)) in refs.iter().enumerate() {
        let input_name = format!("in{idx}");
        let block_local_path = make_port_path(&path, &input_name);
        if signals.is_duplicate(ref_path) {
            return Err(FlyRulerError::AmbiguousExpressionSignal {
                signal_path: ref_path.clone(),
                block_path: path,
            });
        }
        let meta = signals
            .get(ref_path)
            .ok_or_else(|| FlyRulerError::UnknownExpressionSignal {
                signal_path: ref_path.clone(),
                block_path: path.clone(),
            })?;
        if let Some((expr_dim, expr_dtype)) = expr_metadata
            .iter()
            .find(|(dim, dtype)| *dim != meta.dim || *dtype != meta.dtype)
        {
            return Err(FlyRulerError::ExpressionSignalMetadataMismatch {
                signal_path: ref_path.clone(),
                expr_dim: *expr_dim,
                expr_dtype: *expr_dtype,
                declared_dim: meta.dim,
                declared_dtype: meta.dtype,
            });
        }

        let port = PortIr {
            name: input_name.clone(),
            path: block_local_path.clone(),
            dim: meta.dim,
            dtype: meta.dtype,
            description: meta.description.clone(),
            unit: meta.unit.clone(),
            expr: None,
            expr_id: None,
            signal_kind: Some(SignalKind::Input),
            default_value: None,
            manifold: meta.manifold,
        };
        inputs.push(SyntheticExprInput {
            source_path: ref_path.clone(),
            port,
        });

        ref_map.insert(ref_path.clone(), block_local_path);
    }

    let output_expr_node = substitute_signal_refs(expr_node, &ref_map);
    let (output_dim, output_dtype) = infer_output_meta(&output_expr_node, &path)?;

    Ok(SyntheticExprBlock {
        path,
        type_id: "Expr".to_string(),
        inputs,
        output_expr_node,
        output_dim,
        output_dtype,
    })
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
        effect_output_paths: HashMap::new(),
        jacobian: None,
    };

    let mut connections = Vec::new();

    for input in &synth.inputs {
        let port = &input.port;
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

        connections.push(ConnectionIr {
            src: input.source_path.clone(),
            dst: port.path.clone(),
        });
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
    use crate::ir::SystemIr;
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

    fn system_input_index(dim: Dimension) -> IrSignalIndex {
        SystemIr {
            schema_: "fly-ruler.system-ir".to_string(),
            name: "Root".to_string(),
            blocks: HashMap::new(),
            subsystems: HashMap::new(),
            connections: Vec::new(),
            system_inputs: vec![PortIr {
                name: "u".to_string(),
                path: "Root::u".to_string(),
                dim,
                dtype: DType::Float,
                description: "command".to_string(),
                unit: "m/s".to_string(),
                expr: None,
                expr_id: None,
                signal_kind: Some(SignalKind::SystemInput),
                default_value: None,
                manifold: Some(Manifold::Euclidean),
            }],
            system_outputs: Vec::new(),
            resources: HashMap::new(),
        }
        .signal_index()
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
        let (dim, dtype) = infer_output_meta(&node, "Root._expr_test").unwrap();
        assert_eq!(dim, Dimension::Vector(3));
        assert_eq!(dtype, DType::Bool);
    }

    #[test]
    fn test_infer_output_meta_requires_shape_and_dtype() {
        let node = ExprNode::Expr {
            op: "add".to_string(),
            args: vec![],
            kwargs: Default::default(),
            shape: None,
            dtype: None,
            expr_id: None,
        };
        let err = infer_output_meta(&node, "Root._expr_test").unwrap_err();
        assert!(matches!(
            err,
            FlyRulerError::MissingExpressionMetadata { block_path }
                if block_path == "Root._expr_test"
        ));
    }

    #[test]
    fn auto_expr_block_uses_scope_metadata_and_explicit_connection() {
        let node = ExprNode::Signal {
            name: "u".to_string(),
            path: "Root::u".to_string(),
            signal_kind: SignalKind::SystemInput,
            dim: Dimension::Vector(3),
            dtype: DType::Float,
            unit: "m/s".to_string(),
            description: "command".to_string(),
            expr: None,
            expr_id: None,
        };
        let signals = system_input_index(Dimension::Vector(3));
        let synth = auto_expr_block("_expr_y_1", "Root.wind", &node, &signals).unwrap();
        assert_eq!(synth.path, "Root.wind._expr_y_1");
        assert_eq!(synth.inputs[0].source_path, "Root::u");
        assert_eq!(synth.inputs[0].port.path, "Root.wind._expr_y_1::in0");
        assert_eq!(synth.inputs[0].port.description, "command");
        assert_eq!(synth.inputs[0].port.unit, "m/s");

        let (_, connections) = synth_to_block_ir(&synth);
        assert_eq!(connections[0].src, "Root::u");
        assert_eq!(connections[0].dst, "Root.wind._expr_y_1::in0");
    }

    #[test]
    fn auto_expr_block_rejects_unknown_and_stale_signal_metadata() {
        let node = make_signal("Root::u", SignalKind::SystemInput);
        let empty_signals = SystemIr {
            schema_: "fly-ruler.system-ir".to_string(),
            name: "Root".to_string(),
            blocks: HashMap::new(),
            subsystems: HashMap::new(),
            connections: Vec::new(),
            system_inputs: Vec::new(),
            system_outputs: Vec::new(),
            resources: HashMap::new(),
        }
        .signal_index();
        assert!(matches!(
            auto_expr_block("_expr_y_1", "Root", &node, &empty_signals),
            Err(FlyRulerError::UnknownExpressionSignal { .. })
        ));

        let vector_signals = system_input_index(Dimension::Vector(3));
        assert!(matches!(
            auto_expr_block("_expr_y_1", "Root", &node, &vector_signals),
            Err(FlyRulerError::ExpressionSignalMetadataMismatch { .. })
        ));
    }
}
