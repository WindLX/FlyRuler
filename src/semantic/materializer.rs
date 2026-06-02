//! Materializer — SystemIR → Topology.
//!
//! The 6-step process:
//! 1. Create system inputs in the topology
//! 2. Lower complex system outputs into synthetic Expr blocks
//! 3. Materialize blocks — register ports in the topology
//! 4. Create connections
//! 5. Create system outputs
//! 6. Collect parameter defaults

use std::collections::HashMap;

use crate::analysis::ProbeMapping;
use crate::error::FlyRulerResult;
use crate::model::{DType, Dimension, Manifold, PortId, Topology};
use crate::semantic::expr_blocks::block_local_name;
use crate::semantic::interface::{BlockInterface, OutputSource};
use crate::semantic::ir::{ExprNode, PortIr, SystemIr};
use crate::semantic::kind::SignalKind;
use crate::semantic::planned::BlockProgram;

fn sorted_names<T>(items: &HashMap<String, T>) -> Vec<String> {
    let mut names: Vec<String> = items.keys().cloned().collect();
    names.sort();
    names
}

pub struct MaterializationResult {
    pub topology: Topology,
    pub signal_to_port: HashMap<String, PortId>,
    pub port_metadata: HashMap<String, PortIr>,
    pub block_interfaces: HashMap<String, BlockInterface>,
    pub param_defaults: HashMap<String, serde_json::Value>,
}

fn make_port_ir(
    name: &str,
    path: &str,
    dim: Dimension,
    dtype: DType,
    desc: &str,
    unit: &str,
    kind: SignalKind,
    manifold: Manifold,
    default: Option<serde_json::Value>,
) -> PortIr {
    PortIr {
        name: name.to_string(),
        path: path.to_string(),
        dim,
        dtype,
        description: desc.to_string(),
        unit: unit.to_string(),
        expr: None,
        expr_id: None,
        signal_kind: Some(kind),
        default_value: default,
        manifold: Some(manifold),
    }
}

pub fn materialize(ir: &SystemIr) -> FlyRulerResult<MaterializationResult> {
    let mut topology = Topology::new();
    let root_id = topology.get_root_id();

    let mut signal_to_port: HashMap<String, PortId> = HashMap::new();
    let mut port_metadata: HashMap<String, PortIr> = HashMap::new();
    let mut block_interfaces: HashMap<String, BlockInterface> = HashMap::new();
    let mut param_defaults: HashMap<String, serde_json::Value> = HashMap::new();

    // Step 1: system inputs
    for port_ir in &ir.system_inputs {
        let pid = topology.add_input_to_system(
            root_id,
            &port_ir.name,
            port_ir.dim,
            port_ir.dtype,
            &port_ir.description,
            &port_ir.unit,
        )?;
        signal_to_port.insert(port_ir.path.clone(), pid);
        port_metadata.insert(port_ir.path.clone(), port_ir.clone());
    }

    // Step 2: materialize blocks (formerly Step 3)
    // Note: system output ports must be created BEFORE connections are processed,
    // because the builder now places system output paths in ir.connections.
    for path in sorted_names(&ir.blocks) {
        let block_ir = &ir.blocks[&path];
        let local_name = block_local_name(&path).to_string();
        let block_id = topology.add_block(root_id, &local_name)?;
        let interface = BlockInterface::from_block_ir(block_ir);
        block_interfaces.insert(path.clone(), interface.clone());

        for name in sorted_names(&interface.inputs) {
            let spec = &interface.inputs[&name];
            let pid = topology.add_input_to_block(
                block_id,
                &name,
                spec.dim,
                spec.dtype,
                &spec.description,
                &spec.unit,
            )?;
            let p = format!("{path}::{name}");
            signal_to_port.insert(p.clone(), pid);
            port_metadata.insert(
                p.clone(),
                make_port_ir(
                    &name,
                    &p,
                    spec.dim,
                    spec.dtype,
                    &spec.description,
                    &spec.unit,
                    SignalKind::Input,
                    Manifold::Euclidean,
                    None,
                ),
            );
        }
        for name in sorted_names(&interface.outputs) {
            let spec = &interface.outputs[&name];
            let is_input_dep =
                matches!(spec.source, crate::semantic::interface::OutputSource::Input);
            let pid = topology.add_output_to_block(
                block_id,
                &name,
                spec.dim,
                spec.dtype,
                &spec.description,
                &spec.unit,
                is_input_dep,
            )?;
            let p = format!("{path}::{name}");
            signal_to_port.insert(p.clone(), pid);
            port_metadata.insert(
                p.clone(),
                make_port_ir(
                    &name,
                    &p,
                    spec.dim,
                    spec.dtype,
                    &spec.description,
                    &spec.unit,
                    SignalKind::Output,
                    Manifold::Euclidean,
                    None,
                ),
            );
        }
        for name in sorted_names(&interface.states) {
            let spec = &interface.states[&name];
            let pid = topology.add_state_to_block(
                block_id,
                &name,
                spec.dim,
                spec.manifold,
                spec.dtype,
                &spec.description,
                &spec.unit,
            )?;
            let p = format!("{path}::{name}");
            signal_to_port.insert(p.clone(), pid);
            port_metadata.insert(
                p.clone(),
                make_port_ir(
                    &name,
                    &p,
                    spec.dim,
                    spec.dtype,
                    &spec.description,
                    &spec.unit,
                    SignalKind::State,
                    spec.manifold,
                    None,
                ),
            );
        }
        for name in sorted_names(&interface.discrete_states) {
            let spec = &interface.discrete_states[&name];
            let pid = topology.add_discrete_state_to_block(
                block_id,
                &name,
                spec.dim,
                spec.dtype,
                &spec.description,
                &spec.unit,
            )?;
            let p = format!("{path}::{name}");
            signal_to_port.insert(p.clone(), pid);
            port_metadata.insert(
                p.clone(),
                make_port_ir(
                    &name,
                    &p,
                    spec.dim,
                    spec.dtype,
                    &spec.description,
                    &spec.unit,
                    SignalKind::DiscreteState,
                    Manifold::Euclidean,
                    None,
                ),
            );
        }
        for name in sorted_names(&interface.params) {
            let spec = &interface.params[&name];
            let pid = topology.add_param_to_block(
                block_id,
                &name,
                spec.dim,
                spec.dtype,
                &spec.description,
                &spec.unit,
            )?;
            let p = format!("{path}::{name}");
            signal_to_port.insert(p.clone(), pid);
            port_metadata.insert(
                p.clone(),
                make_port_ir(
                    &name,
                    &p,
                    spec.dim,
                    spec.dtype,
                    &spec.description,
                    &spec.unit,
                    SignalKind::Param,
                    Manifold::Euclidean,
                    spec.default.clone(),
                ),
            );
        }
    }

    // Step 3: system outputs — create ports BEFORE connections
    // System output ports need PortIds in signal_to_port before Step 4
    // processes connections that reference them.
    for port_ir in &ir.system_outputs {
        let out_pid = topology.add_output_to_system(
            root_id,
            &port_ir.name,
            port_ir.dim,
            port_ir.dtype,
            &port_ir.description,
            &port_ir.unit,
        )?;
        signal_to_port.insert(port_ir.path.clone(), out_pid);
        port_metadata.insert(port_ir.path.clone(), port_ir.clone());
    }

    // Step 4: connections
    for conn in &ir.connections {
        if let (Some(&src), Some(&dst)) =
            (signal_to_port.get(&conn.src), signal_to_port.get(&conn.dst))
        {
            topology.connect(src, dst)?;
        }
    }

    // Step 5: REMOVED — system outputs are already created in Step 3 above.
    // Connections to system outputs are processed in Step 4 via ir.connections.

    // Step 6: param defaults
    for (block_path, block_ir) in &ir.blocks {
        let iface = BlockInterface::from_block_ir(block_ir);
        for (name, spec) in &iface.params {
            if let Some(ref val) = spec.default {
                param_defaults.insert(format!("{block_path}::{name}"), val.clone());
            }
        }
    }

    Ok(MaterializationResult {
        topology,
        signal_to_port,
        port_metadata,
        block_interfaces,
        param_defaults,
    })
}

// ---------------------------------------------------------------------------
/// Build probe layout from `BlockIR.effects` without dummy-data execution.
///
/// Each effect's shape is inferred from its expression tree by walking
/// to the outermost `ExprNode::Expr.shape` or `ExprNode::Literal.shape`.
pub fn build_probe_layout(ir: &SystemIr) -> ProbeMapping {
    let mut probes = ProbeMapping::new();
    for (block_path, block_ir) in &ir.blocks {
        for (probe_name, node) in &block_ir.effects {
            let shape = infer_dim(node);
            probes.add(format!("{block_path}::{probe_name}"), shape);
        }
    }
    probes
}

/// Build path-keyed runtime expression programs from typed SystemIR.
pub fn build_block_programs(ir: &SystemIr) -> HashMap<String, BlockProgram> {
    let mut programs = HashMap::new();
    for (block_path, block_ir) in &ir.blocks {
        let interface = BlockInterface::from_block_ir(block_ir);
        let mut program = BlockProgram {
            path: block_path.clone(),
            dynamics: block_ir.dynamics.clone(),
            next_step: block_ir.next_step.clone(),
            constraints: block_ir.constraints.clone(),
            effects: block_ir.effects.clone(),
            ..BlockProgram::default()
        };

        for (name, expr) in &block_ir.output_exprs {
            match interface.outputs.get(name).map(|spec| spec.source) {
                Some(OutputSource::Input) => {
                    program.input_outputs.insert(name.clone(), expr.clone());
                }
                _ => {
                    program.state_outputs.insert(name.clone(), expr.clone());
                }
            }
        }
        programs.insert(block_path.clone(), program);
    }
    programs
}

fn infer_dim(node: &ExprNode) -> Dimension {
    match node {
        ExprNode::Expr { shape, .. } => shape.unwrap_or(Dimension::Scalar()),
        ExprNode::Literal { shape, .. } => *shape,
        ExprNode::Signal { dim, .. } => *dim,
        ExprNode::List { .. } => Dimension::Scalar(),
        ExprNode::Resource { .. } => Dimension::Scalar(),
    }
}
