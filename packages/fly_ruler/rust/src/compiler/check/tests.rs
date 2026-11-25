use std::collections::HashMap;

// import infer_expr_dim for the mul dimension test
use crate::compiler::check::expr_helpers::infer_expr_dim;
use crate::ir::kind::{ResourceKind, SignalKind};
use crate::ir::ops::OP_REGISTRY;
use crate::ir::{BlockIr, ExprNode, PortDecl, ResourceIr, SystemIr};
use crate::model::{DType, Dimension};

use super::facts::local_signal_name;
use super::validate;

fn scalar_signal(path: &str, kind: SignalKind) -> ExprNode {
    ExprNode::Signal {
        name: local_signal_name(path).to_string(),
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

fn scalar_port_decl(name: &str, path: &str, kind: SignalKind) -> PortDecl {
    PortDecl {
        name: name.to_string(),
        path: path.to_string(),
        dim: Dimension::Scalar(),
        dtype: DType::Float,
        description: String::new(),
        unit: String::new(),
        kind,
        manifold: None,
        default_value: None,
    }
}

fn test_block() -> BlockIr {
    let mut inputs = HashMap::new();
    inputs.insert(
        "u".to_string(),
        scalar_port_decl("u", "Root.b::u", SignalKind::Input),
    );

    let mut states = HashMap::new();
    states.insert(
        "x".to_string(),
        scalar_port_decl("x", "Root.b::x", SignalKind::State),
    );

    let mut outputs = HashMap::new();
    outputs.insert(
        "y".to_string(),
        scalar_port_decl("y", "Root.b::y", SignalKind::Output),
    );

    BlockIr {
        name: "b".into(),
        description: String::new(),
        type_id: "T".into(),
        config: serde_json::Value::Null,
        inputs,
        states,
        discrete_states: HashMap::new(),
        params: HashMap::new(),
        outputs,
        output_exprs: HashMap::new(),
        dynamics: HashMap::new(),
        next_step: HashMap::new(),
        next_step_sample_at: HashMap::new(),
        constraints: HashMap::new(),
        effects: HashMap::new(),
        effect_output_paths: HashMap::new(),
        effect_metadata: HashMap::new(),
        jacobian: None,
    }
}

#[test]
fn test_validate_empty_system() {
    let ir = SystemIr {
        schema_: "fly-ruler.system-ir".into(),
        name: "empty".into(),
        description: String::new(),
        blocks: HashMap::new(),
        subsystems: HashMap::new(),
        connections: vec![],
        system_inputs: vec![],
        system_outputs: vec![],
        resources: HashMap::new(),
        effect_catalog: None,
    };
    let ops = &*OP_REGISTRY;
    let diags = validate(&ir, ops);
    assert!(diags.is_empty());
}

#[test]
fn test_duplicate_signal_path_detected() {
    let duplicate = crate::ir::PortIr {
        name: "shared".into(),
        path: "Root::shared".into(),
        dim: Dimension::Scalar(),
        dtype: DType::Float,
        description: String::new(),
        unit: String::new(),
        expr: None,
        expr_id: None,
        signal_kind: Some(SignalKind::SystemInput),
        default_value: None,
        manifold: None,
    };
    let ir = SystemIr {
        schema_: "fly-ruler.system-ir".into(),
        name: "duplicate".into(),
        description: String::new(),
        blocks: HashMap::new(),
        subsystems: HashMap::new(),
        connections: vec![],
        system_inputs: vec![duplicate.clone()],
        system_outputs: vec![duplicate],
        resources: HashMap::new(),
        effect_catalog: None,
    };

    let diags = validate(&ir, &*OP_REGISTRY);
    assert!(
        diags
            .iter()
            .any(|diag| diag.code == "flyruler::check::duplicate_signal_path")
    );
}

#[test]
fn test_unknown_op_detected() {
    let ir = SystemIr {
        schema_: "fly-ruler.system-ir".into(),
        name: "test".into(),
        description: String::new(),
        blocks: {
            let mut m = HashMap::new();
            m.insert(
                "Root.b".into(),
                BlockIr {
                    name: "b".into(),
                    description: String::new(),
                    type_id: "T".into(),
                    config: serde_json::Value::Null,
                    inputs: HashMap::new(),
                    states: HashMap::new(),
                    discrete_states: HashMap::new(),
                    params: HashMap::new(),
                    outputs: HashMap::new(),
                    output_exprs: {
                        let mut o = HashMap::new();
                        o.insert(
                            "y".into(),
                            ExprNode::Expr {
                                call: None,
                                op: "nonexistent_op".into(),
                                args: vec![ExprNode::Literal {
                                    dtype: DType::Float,
                                    shape: Dimension::Scalar(),
                                    value: serde_json::json!(1.0),
                                }],
                                kwargs: HashMap::new(),
                                shape: None,
                                dtype: None,
                                expr_id: None,
                            },
                        );
                        o
                    },
                    dynamics: HashMap::new(),
                    next_step: HashMap::new(),
                    next_step_sample_at: HashMap::new(),
                    constraints: HashMap::new(),
                    effects: HashMap::new(),
                    effect_output_paths: HashMap::new(),
                    effect_metadata: HashMap::new(),
                    jacobian: None,
                },
            );
            m
        },
        subsystems: HashMap::new(),
        connections: vec![],
        system_inputs: vec![],
        system_outputs: vec![],
        resources: HashMap::new(),
        effect_catalog: None,
    };
    let ops = &*OP_REGISTRY;
    let diags = validate(&ir, ops);
    let has = diags
        .iter()
        .any(|d| d.code == "flyruler::check::unknown_op");
    assert!(has, "should detect unknown op, got: {:?}", diags);
}

#[test]
fn test_unknown_signal_ref_detected() {
    let mut block = test_block();
    block.output_exprs.insert(
        "y".into(),
        scalar_signal("Root.other::x", SignalKind::State),
    );
    let ir = SystemIr {
        schema_: "fly-ruler.system-ir".into(),
        name: "test".into(),
        description: String::new(),
        blocks: [("Root.b".into(), block)].into(),
        subsystems: HashMap::new(),
        connections: vec![],
        system_inputs: vec![],
        system_outputs: vec![],
        resources: HashMap::new(),
        effect_catalog: None,
    };

    let diags = validate(&ir, &OP_REGISTRY);
    assert!(
        diags
            .iter()
            .any(|d| d.code == "flyruler::check::unknown_signal_ref"),
        "expected unknown signal ref diagnostic, got: {:?}",
        diags
    );
}

#[test]
fn test_foreign_state_target_detected() {
    let mut block = test_block();
    block.dynamics.insert(
        "Root.other::x".into(),
        scalar_signal("Root.b::u", SignalKind::Input),
    );
    let ir = SystemIr {
        schema_: "fly-ruler.system-ir".into(),
        name: "test".into(),
        description: String::new(),
        blocks: [("Root.b".into(), block)].into(),
        subsystems: HashMap::new(),
        connections: vec![],
        system_inputs: vec![],
        system_outputs: vec![],
        resources: HashMap::new(),
        effect_catalog: None,
    };

    let diags = validate(&ir, &OP_REGISTRY);
    assert!(
        diags
            .iter()
            .any(|d| d.code == "flyruler::check::foreign_state_target"),
        "expected foreign state target diagnostic, got: {:?}",
        diags
    );
}

#[test]
fn test_output_dim_mismatch_detected() {
    let mut block = test_block();
    block.output_exprs.insert(
        "y".into(),
        ExprNode::Literal {
            dtype: DType::Float,
            shape: Dimension::Vector(2),
            value: serde_json::json!([1.0, 2.0]),
        },
    );
    let ir = SystemIr {
        schema_: "fly-ruler.system-ir".into(),
        name: "test".into(),
        description: String::new(),
        blocks: [("Root.b".into(), block)].into(),
        subsystems: HashMap::new(),
        connections: vec![],
        system_inputs: vec![],
        system_outputs: vec![],
        resources: HashMap::new(),
        effect_catalog: None,
    };

    let diags = validate(&ir, &OP_REGISTRY);
    assert!(
        diags
            .iter()
            .any(|d| d.code == "flyruler::check::output_dim"),
        "expected output dim diagnostic, got: {:?}",
        diags
    );
}

#[test]
fn test_unknown_resource_detected() {
    let mut block = test_block();
    block.output_exprs.insert(
        "y".into(),
        ExprNode::Expr {
            call: None,
            op: "resource_call".into(),
            args: vec![scalar_signal("Root.b::u", SignalKind::Input)],
            kwargs: [(
                "resource".into(),
                ExprNode::Resource {
                    path: "Root::lookup".into(),
                    name: "lookup".into(),
                    resource_kind: ResourceKind::Interpolator,
                    output_dim: Some(Dimension::Scalar()),
                },
            )]
            .into(),
            shape: None,
            dtype: None,
            expr_id: None,
        },
    );
    let ir = SystemIr {
        schema_: "fly-ruler.system-ir".into(),
        name: "test".into(),
        description: String::new(),
        blocks: [("Root.b".into(), block)].into(),
        subsystems: HashMap::new(),
        connections: vec![],
        system_inputs: vec![],
        system_outputs: vec![],
        resources: HashMap::new(),
        effect_catalog: None,
    };

    let diags = validate(&ir, &OP_REGISTRY);
    assert!(
        diags
            .iter()
            .any(|d| d.code == "flyruler::check::unknown_resource"),
        "expected unknown resource diagnostic, got: {:?}",
        diags
    );
}

#[test]
fn test_known_resource_call_passes() {
    let mut block = test_block();
    block.output_exprs.insert(
        "y".into(),
        ExprNode::Expr {
            call: None,
            op: "resource_call".into(),
            args: vec![scalar_signal("Root.b::u", SignalKind::Input)],
            kwargs: [(
                "resource".into(),
                ExprNode::Resource {
                    path: "Root::lookup".into(),
                    name: "lookup".into(),
                    resource_kind: ResourceKind::Interpolator,
                    output_dim: Some(Dimension::Scalar()),
                },
            )]
            .into(),
            shape: None,
            dtype: None,
            expr_id: None,
        },
    );
    let ir = SystemIr {
        schema_: "fly-ruler.system-ir".into(),
        name: "test".into(),
        description: String::new(),
        blocks: [("Root.b".into(), block)].into(),
        subsystems: HashMap::new(),
        connections: vec![],
        system_inputs: vec![],
        system_outputs: vec![],
        effect_catalog: None,
        resources: [(
            "Root::lookup".into(),
            ResourceIr {
                path: "Root::lookup".into(),
                name: "lookup".into(),
                kind: ResourceKind::Interpolator,
                data: serde_json::Value::Null,
                input_dims: vec![],
                output_dim: None,
                value_shape: None,
                grid_shape: None,
                method: Some("linear".into()),
                n_out: None,
                output_shape: None,
            },
        )]
        .into(),
    };

    let diags = validate(&ir, &OP_REGISTRY);
    assert!(
        diags.is_empty(),
        "known resource call should validate cleanly, got: {:?}",
        diags
    );
}

// ============================================================
// Dimension inference / op-arg-dim validation tests
// ============================================================

#[test]
fn test_scalar_times_vector_dim_passes_validation() {
    // Ensure `param(1,) * vector(3,)` does NOT produce output_dim error
    // when the shape is pre-filled by infer_op_meta during authoring.
    // The mul op infers Vector(3) via first_non_scalar_dim.
    let mut block = test_block();
    // Change the output declaration to Vector(3) to match
    block.outputs.clear();
    block.outputs.insert(
        "y".into(),
        PortDecl {
            name: "y".into(),
            path: "Root.b::y".into(),
            dim: Dimension::Vector(3),
            dtype: DType::Float,
            description: String::new(),
            unit: String::new(),
            kind: SignalKind::Output,
            manifold: None,
            default_value: None,
        },
    );

    // Build "expr(mul, [Scalar(), Vector(3)])" WITHOUT pre-set shape —
    // infer_op_dim should correctly compute Vector(3).
    let expr = ExprNode::Expr {
        call: None,
        op: "mul".into(),
        args: vec![
            ExprNode::Literal {
                dtype: DType::Float,
                shape: Dimension::Scalar(),
                value: serde_json::json!(1.0),
            },
            ExprNode::Literal {
                dtype: DType::Float,
                shape: Dimension::Vector(3),
                value: serde_json::json!([1.0, 2.0, 3.0]),
            },
        ],
        kwargs: HashMap::new(),
        shape: None, // rely on infer_op_dim
        dtype: None,
        expr_id: None,
    };

    // Verify infer_op_dim returns Vector(3) before validate
    let inferred = infer_expr_dim(&expr);
    assert_eq!(
        inferred,
        Some(Dimension::Vector(3)),
        "infer_op_dim for mul(Scalar, Vector(3)) should return Vector(3)"
    );

    block.output_exprs.insert("y".into(), expr);

    let ir = SystemIr {
        schema_: "fly-ruler.system-ir".into(),
        name: "test".into(),
        description: String::new(),
        blocks: [("Root.b".into(), block)].into(),
        subsystems: HashMap::new(),
        connections: vec![],
        system_inputs: vec![],
        system_outputs: vec![],
        resources: HashMap::new(),
        effect_catalog: None,
    };

    let diags = validate(&ir, &OP_REGISTRY);
    // No errors — shape matches declared dim
    assert!(
        diags
            .iter()
            .all(|d| d.level != crate::compiler::diagnostics::DiagnosticLevel::Error),
        "Scalar * Vector(3) with Vector(3) output should validate cleanly, got: {:?}",
        diags
    );
}

#[test]
fn test_matmul_dim_mismatch_detected() {
    let mut block = test_block();
    block.output_exprs.insert(
        "y".into(),
        ExprNode::Expr {
            call: None,
            op: "matmul".into(),
            args: vec![
                ExprNode::Literal {
                    dtype: DType::Float,
                    shape: Dimension::Matrix(2, 3),
                    value: serde_json::json!([]),
                },
                ExprNode::Literal {
                    dtype: DType::Float,
                    shape: Dimension::Matrix(4, 5),
                    value: serde_json::json!([]),
                },
            ],
            kwargs: HashMap::new(),
            shape: None,
            dtype: None,
            expr_id: None,
        },
    );

    let ir = SystemIr {
        schema_: "fly-ruler.system-ir".into(),
        name: "test".into(),
        description: String::new(),
        blocks: [("Root.b".into(), block)].into(),
        subsystems: HashMap::new(),
        connections: vec![],
        system_inputs: vec![],
        system_outputs: vec![],
        resources: HashMap::new(),
        effect_catalog: None,
    };

    let diags = validate(&ir, &OP_REGISTRY);
    assert!(
        diags
            .iter()
            .any(|d| d.code == "flyruler::check::matmul_dim"),
        "matmul Matrix(2,3) @ Matrix(4,5) should produce matmul_dim error, got: {:?}",
        diags
    );
}

#[test]
fn test_broadcast_dim_mismatch_detected() {
    let mut block = test_block();
    // Declare output as Vector(5) to avoid output_dim diagnostic
    // (we're testing broadcast_dim, not output_dim)
    block.outputs.clear();
    block.outputs.insert(
        "y".into(),
        PortDecl {
            name: "y".into(),
            path: "Root.b::y".into(),
            dim: Dimension::Scalar(),
            dtype: DType::Float,
            description: String::new(),
            unit: String::new(),
            kind: SignalKind::Output,
            manifold: None,
            default_value: None,
        },
    );

    block.output_exprs.insert(
        "y".into(),
        ExprNode::Expr {
            call: None,
            op: "add".into(),
            args: vec![
                ExprNode::Literal {
                    dtype: DType::Float,
                    shape: Dimension::Vector(3),
                    value: serde_json::json!([]),
                },
                ExprNode::Literal {
                    dtype: DType::Float,
                    shape: Dimension::Vector(5),
                    value: serde_json::json!([]),
                },
            ],
            kwargs: HashMap::new(),
            shape: None,
            dtype: None,
            expr_id: None,
        },
    );

    let ir = SystemIr {
        schema_: "fly-ruler.system-ir".into(),
        name: "test".into(),
        description: String::new(),
        blocks: [("Root.b".into(), block)].into(),
        subsystems: HashMap::new(),
        connections: vec![],
        system_inputs: vec![],
        system_outputs: vec![],
        resources: HashMap::new(),
        effect_catalog: None,
    };

    let diags = validate(&ir, &OP_REGISTRY);
    assert!(
        diags
            .iter()
            .any(|d| d.code == "flyruler::check::broadcast_dim"),
        "add(Vector(3), Vector(5)) should produce broadcast_dim error, got: {:?}",
        diags
    );
}
