use std::collections::HashMap;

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
        key: "b".into(),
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
        constraints: HashMap::new(),
        effects: HashMap::new(),
    }
}

#[test]
fn test_validate_empty_system() {
    let ir = SystemIr {
        schema_: "fly-ruler.system-ir".into(),
        name: "empty".into(),
        blocks: HashMap::new(),
        subsystems: HashMap::new(),
        connections: vec![],
        system_inputs: vec![],
        system_outputs: vec![],
        resources: HashMap::new(),
    };
    let ops = &*OP_REGISTRY;
    let diags = validate(&ir, ops);
    assert!(diags.is_empty());
}

#[test]
fn test_unknown_op_detected() {
    let ir = SystemIr {
        schema_: "fly-ruler.system-ir".into(),
        name: "test".into(),
        blocks: {
            let mut m = HashMap::new();
            m.insert(
                "Root.b".into(),
                BlockIr {
                    key: "b".into(),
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
                    constraints: HashMap::new(),
                    effects: HashMap::new(),
                },
            );
            m
        },
        subsystems: HashMap::new(),
        connections: vec![],
        system_inputs: vec![],
        system_outputs: vec![],
        resources: HashMap::new(),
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
        blocks: [("Root.b".into(), block)].into(),
        subsystems: HashMap::new(),
        connections: vec![],
        system_inputs: vec![],
        system_outputs: vec![],
        resources: HashMap::new(),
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
        blocks: [("Root.b".into(), block)].into(),
        subsystems: HashMap::new(),
        connections: vec![],
        system_inputs: vec![],
        system_outputs: vec![],
        resources: HashMap::new(),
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
        blocks: [("Root.b".into(), block)].into(),
        subsystems: HashMap::new(),
        connections: vec![],
        system_inputs: vec![],
        system_outputs: vec![],
        resources: HashMap::new(),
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
            op: "resource_call".into(),
            args: vec![scalar_signal("Root.b::u", SignalKind::Input)],
            kwargs: [(
                "resource".into(),
                ExprNode::Resource {
                    path: "Root::lookup".into(),
                    name: "lookup".into(),
                    resource_kind: ResourceKind::Interpolator,
                    data: serde_json::json!({}),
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
        blocks: [("Root.b".into(), block)].into(),
        subsystems: HashMap::new(),
        connections: vec![],
        system_inputs: vec![],
        system_outputs: vec![],
        resources: HashMap::new(),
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
            op: "resource_call".into(),
            args: vec![scalar_signal("Root.b::u", SignalKind::Input)],
            kwargs: [(
                "resource".into(),
                ExprNode::Resource {
                    path: "Root::lookup".into(),
                    name: "lookup".into(),
                    resource_kind: ResourceKind::Interpolator,
                    data: serde_json::json!({}),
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
        blocks: [("Root.b".into(), block)].into(),
        subsystems: HashMap::new(),
        connections: vec![],
        system_inputs: vec![],
        system_outputs: vec![],
        resources: [(
            "Root::lookup".into(),
            ResourceIr {
                path: "Root::lookup".into(),
                name: "lookup".into(),
                kind: ResourceKind::Interpolator,
                data: serde_json::json!({}),
                input_dims: vec![],
                output_dim: None,
                value_shape: None,
                grid_shape: None,
                method: Some("linear".into()),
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
