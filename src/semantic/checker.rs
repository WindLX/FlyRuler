//! Static checker — validates SystemIR before materialization.

use std::collections::HashMap;

use crate::model::{DType, Dimension};
use crate::semantic::diagnostics::{Diagnostic, DiagnosticCollector};
use crate::semantic::interface::BlockInterface;
use crate::semantic::ir::{ExprNode, SystemIr};
use crate::semantic::kind::SignalKind;
use crate::semantic::ops::OpRegistry;

pub fn validate(ir: &SystemIr, ops: &OpRegistry) -> Vec<Diagnostic> {
    let mut diags = DiagnosticCollector::new();

    let known = known_signal_paths(ir);
    check_connection_paths(ir, &known, &mut diags);
    check_connection_compat(ir, &mut diags);
    check_ops_exist(ir, ops, &mut diags);
    check_dynamics_dims(ir, &mut diags);
    check_next_step_dims(ir, &mut diags);

    diags.into_sorted()
}

// ---------------------------------------------------------------------------
// Signal path collection
// ---------------------------------------------------------------------------

fn known_signal_paths(ir: &SystemIr) -> Vec<String> {
    let mut paths = Vec::new();
    for p in &ir.system_inputs {
        paths.push(p.path.clone());
    }
    for p in &ir.system_outputs {
        paths.push(p.path.clone());
    }
    for (block_path, block_ir) in &ir.blocks {
        let iface = BlockInterface::from_block_ir(block_ir);
        for name in iface.inputs.keys() {
            paths.push(format!("{block_path}::{name}"));
        }
        for name in iface.outputs.keys() {
            paths.push(format!("{block_path}::{name}"));
        }
        for name in iface.states.keys() {
            paths.push(format!("{block_path}::{name}"));
        }
        for name in iface.discrete_states.keys() {
            paths.push(format!("{block_path}::{name}"));
        }
        for name in iface.params.keys() {
            paths.push(format!("{block_path}::{name}"));
        }
    }
    paths
}

fn known_set(paths: &[String]) -> std::collections::HashSet<&str> {
    paths.iter().map(|s| s.as_str()).collect()
}

// ---------------------------------------------------------------------------
// Port-dim lookup from interface
// ---------------------------------------------------------------------------

struct PortInfo {
    dim: Dimension,
    dtype: DType,
}

fn port_info_map(ir: &SystemIr) -> HashMap<String, PortInfo> {
    let mut map = HashMap::new();
    for p in &ir.system_inputs {
        map.insert(
            p.path.clone(),
            PortInfo {
                dim: p.dim,
                dtype: p.dtype,
            },
        );
    }
    for p in &ir.system_outputs {
        map.insert(
            p.path.clone(),
            PortInfo {
                dim: p.dim,
                dtype: p.dtype,
            },
        );
    }
    for (block_path, block_ir) in &ir.blocks {
        let iface = BlockInterface::from_block_ir(block_ir);
        for (name, spec) in &iface.inputs {
            map.insert(
                format!("{block_path}::{name}"),
                PortInfo {
                    dim: spec.dim,
                    dtype: spec.dtype,
                },
            );
        }
        for (name, spec) in &iface.outputs {
            map.insert(
                format!("{block_path}::{name}"),
                PortInfo {
                    dim: spec.dim,
                    dtype: spec.dtype,
                },
            );
        }
        for (name, spec) in &iface.states {
            map.insert(
                format!("{block_path}::{name}"),
                PortInfo {
                    dim: spec.dim,
                    dtype: spec.dtype,
                },
            );
        }
        for (name, spec) in &iface.discrete_states {
            map.insert(
                format!("{block_path}::{name}"),
                PortInfo {
                    dim: spec.dim,
                    dtype: spec.dtype,
                },
            );
        }
        for (name, spec) in &iface.params {
            map.insert(
                format!("{block_path}::{name}"),
                PortInfo {
                    dim: spec.dim,
                    dtype: spec.dtype,
                },
            );
        }
    }
    map
}

// ---------------------------------------------------------------------------
// Pass 1: Connection paths
// ---------------------------------------------------------------------------

fn check_connection_paths(ir: &SystemIr, known: &[String], diags: &mut DiagnosticCollector) {
    let known_set = known_set(known);
    for conn in &ir.connections {
        if !known_set.contains(conn.src.as_str()) {
            diags.error_at(
                "flyruler::check::unknown_signal",
                format!("Connection src '{}' not a known signal", conn.src),
                conn.src.clone(),
            );
        }
        if !known_set.contains(conn.dst.as_str()) {
            diags.error_at(
                "flyruler::check::unknown_signal",
                format!("Connection dst '{}' not a known signal", conn.dst),
                conn.dst.clone(),
            );
        }
    }
}

// ---------------------------------------------------------------------------
// Pass 2: Connection dim/dtype
// ---------------------------------------------------------------------------

fn check_connection_compat(ir: &SystemIr, diags: &mut DiagnosticCollector) {
    let pinfo = port_info_map(ir);
    for conn in &ir.connections {
        let src = pinfo.get(&conn.src);
        let dst = pinfo.get(&conn.dst);
        if let (Some(s), Some(d)) = (src, dst) {
            if !s.dim.is_compatible(&d.dim) {
                diags.error_at(
                    "flyruler::check::dim_mismatch",
                    format!(
                        "Dim mismatch: '{}' {:?} → '{}' {:?}",
                        conn.src, s.dim, conn.dst, d.dim
                    ),
                    conn.src.clone(),
                );
            }
            if s.dtype != d.dtype {
                diags.error_at(
                    "flyruler::check::dtype_mismatch",
                    format!(
                        "DType mismatch: '{}' {:?} → '{}' {:?}",
                        conn.src, s.dtype, conn.dst, d.dtype
                    ),
                    conn.dst.clone(),
                );
            }
        }
    }
}

// ---------------------------------------------------------------------------
// Pass 3: Op name + arity
// ---------------------------------------------------------------------------

fn check_ops_exist(ir: &SystemIr, ops: &OpRegistry, diags: &mut DiagnosticCollector) {
    for block_ir in ir.blocks.values() {
        for node in block_ir
            .output_exprs
            .values()
            .chain(block_ir.dynamics.values())
            .chain(block_ir.next_step.values())
            .chain(block_ir.constraints.values())
            .chain(block_ir.effects.values())
        {
            check_expr_ops(node, ops, diags);
        }
    }
}

fn check_expr_ops(node: &ExprNode, ops: &OpRegistry, diags: &mut DiagnosticCollector) {
    match node {
        ExprNode::Expr {
            op, args, kwargs, ..
        } => {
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
            for arg in args {
                check_expr_ops(arg, ops, diags);
            }
            for arg in kwargs.values() {
                check_expr_ops(arg, ops, diags);
            }
        }
        ExprNode::List { items } => {
            for item in items {
                check_expr_ops(item, ops, diags);
            }
        }
        ExprNode::Signal {
            expr: Some(inner), ..
        } => check_expr_ops(inner, ops, diags),
        _ => {}
    }
}

// ---------------------------------------------------------------------------
// Pass 4: Dynamics dims
// ---------------------------------------------------------------------------

fn check_dynamics_dims(ir: &SystemIr, diags: &mut DiagnosticCollector) {
    for block_ir in ir.blocks.values() {
        let iface = BlockInterface::from_block_ir(block_ir);
        for (state_path, rhs) in &block_ir.dynamics {
            let state_name = state_path.rsplit("::").next().unwrap_or(state_path);
            if let Some(state_spec) = iface.states.get(state_name) {
                let tangent = state_spec
                    .manifold
                    .tangent_dim(state_spec.dim)
                    .unwrap_or(state_spec.dim);
                if let Some(rhs_dim) = infer_expr_dim(rhs, &iface)
                    && rhs_dim != tangent
                {
                    diags.error_at(
                        "flyruler::check::dynamics_dim",
                        format!(
                            "Dynamics for '{}': RHS {:?} != tangent {:?}",
                            state_path, rhs_dim, tangent
                        ),
                        state_path.clone(),
                    );
                }
            }
        }
    }
}

// ---------------------------------------------------------------------------
// Pass 5: next_step dims
// ---------------------------------------------------------------------------

fn check_next_step_dims(ir: &SystemIr, diags: &mut DiagnosticCollector) {
    for block_ir in ir.blocks.values() {
        let iface = BlockInterface::from_block_ir(block_ir);
        for (dstate_path, rhs) in &block_ir.next_step {
            let name = dstate_path.rsplit("::").next().unwrap_or(dstate_path);
            if let Some(spec) = iface.discrete_states.get(name)
                && let Some(rhs_dim) = infer_expr_dim(rhs, &iface)
                && rhs_dim != spec.dim
            {
                diags.error_at(
                    "flyruler::check::next_step_dim",
                    format!(
                        "next_step for '{}': RHS {:?} != dstate {:?}",
                        dstate_path, rhs_dim, spec.dim
                    ),
                    dstate_path.clone(),
                );
            }
        }
    }
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

fn infer_expr_dim(
    node: &ExprNode,
    iface: &crate::semantic::interface::BlockInterface,
) -> Option<Dimension> {
    match node {
        ExprNode::Signal {
            signal_kind,
            path,
            dim,
            ..
        } => match signal_kind {
            SignalKind::State
            | SignalKind::Input
            | SignalKind::DiscreteState
            | SignalKind::Param
            | SignalKind::Output => Some(*dim),
            _ => {
                let name = path.rsplit("::").next().unwrap_or(path);
                iface
                    .inputs
                    .get(name)
                    .map(|s| s.dim)
                    .or_else(|| iface.states.get(name).map(|s| s.dim))
                    .or_else(|| iface.outputs.get(name).map(|s| s.dim))
                    .or_else(|| iface.discrete_states.get(name).map(|s| s.dim))
                    .or_else(|| iface.params.get(name).map(|s| s.dim))
            }
        },
        ExprNode::Expr { shape, .. } => *shape,
        ExprNode::Literal { shape, .. } => Some(*shape),
        ExprNode::List { .. } => None,
        ExprNode::Resource { .. } => None,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::collections::HashMap;

    #[test]
    fn test_validate_empty_system() {
        let ir = SystemIr {
            schema_: "fly-ruler.system-ir".into(),
            name: "empty".into(),
            blocks: HashMap::new(),
            connections: vec![],
            system_inputs: vec![],
            system_outputs: vec![],
            resources: HashMap::new(),
        };
        let ops = OpRegistry::new();
        let diags = validate(&ir, &ops);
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
                    crate::semantic::ir::BlockIr {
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
            connections: vec![],
            system_inputs: vec![],
            system_outputs: vec![],
            resources: HashMap::new(),
        };
        let ops = OpRegistry::new();
        let diags = validate(&ir, &ops);
        let has = diags
            .iter()
            .any(|d| d.code == "flyruler::check::unknown_op");
        assert!(has, "should detect unknown op, got: {:?}", diags);
    }
}
