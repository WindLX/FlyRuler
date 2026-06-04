//! `CompiledPlan` — Rust-side result of compiling a SystemIR.
//!
//! Contains all analysis results: routing, layout, schedule, execution plan,
//! plus materialization artifacts (signal-to-port map, block interfaces, etc.).
//!
//! The Python-facing [`PyCompiledPlan`](crate::ffi::compiled::PyCompiledPlan) wraps this struct.

use std::collections::HashMap;

use serde::Serialize;

use crate::compiler::diagnostics::Diagnostic;
use crate::compiler::layout::{ProbeMapping, VectorLayout};
use crate::compiler::plan::ExecutionPlan;
use crate::compiler::route::RoutingTable;
use crate::compiler::schedule::ExecutionSchedule;
use crate::ids::{BlockId, PortId};
use crate::ir::interface::BlockInterface;
use crate::ir::{ExprNode, PortIr};

/// Runtime expression program for one semantic block.
#[derive(Debug, Clone, Default, Serialize)]
pub struct BlockProgram {
    pub path: String,
    pub state_outputs: HashMap<String, ExprNode>,
    pub input_outputs: HashMap<String, ExprNode>,
    pub dynamics: HashMap<String, ExprNode>,
    pub next_step: HashMap<String, ExprNode>,
    pub constraints: HashMap<String, ExprNode>,
    pub effects: HashMap<String, ExprNode>,
}

/// All analysis and materialization results for a compiled system.
#[derive(Debug, Default)]
pub struct CompiledPlan {
    // --- Analysis ---
    pub routing: Option<RoutingTable>,
    pub schedule: Option<ExecutionSchedule>,
    pub layout: Option<VectorLayout>,
    pub execution_plan: Option<ExecutionPlan>,
    pub execution_order: Vec<BlockId>,

    // --- Materialization ---
    pub signal_to_port: HashMap<String, PortId>,
    pub port_metadata: HashMap<String, PortIr>,
    pub param_defaults: HashMap<String, serde_json::Value>,
    pub block_interfaces: HashMap<String, BlockInterface>,
    pub block_programs: HashMap<String, BlockProgram>,

    // --- Static probe layout ---
    pub probe_layout: ProbeMapping,

    // --- Diagnostics ---
    pub diagnostics: Vec<Diagnostic>,
}

impl CompiledPlan {
    /// Return `true` if there are any error-level diagnostics.
    pub(crate) fn has_errors(&self) -> bool {
        self.diagnostics
            .iter()
            .any(|d| d.level == crate::compiler::diagnostics::DiagnosticLevel::Error)
    }

    /// Return a reference to the layout, panicking if not yet computed.
    pub(crate) fn layout(&self) -> &VectorLayout {
        self.layout
            .as_ref()
            .expect("CompiledPlan: layout not computed")
    }

    /// Return a reference to the execution plan, panicking if not yet computed.
    pub(crate) fn execution_plan(&self) -> &ExecutionPlan {
        self.execution_plan
            .as_ref()
            .expect("CompiledPlan: execution_plan not computed")
    }

    /// Return a reference to the routing table, panicking if not yet computed.
    pub(crate) fn routing(&self) -> &RoutingTable {
        self.routing
            .as_ref()
            .expect("CompiledPlan: routing not computed")
    }

    /// Return a reference to the schedule, panicking if not yet computed.
    pub(crate) fn schedule(&self) -> &ExecutionSchedule {
        self.schedule
            .as_ref()
            .expect("CompiledPlan: schedule not computed")
    }
}

/// A serializable summary of `CompiledPlan`, used to pass
/// structured data to Python via JSON strings.
#[derive(Debug, Serialize)]
pub struct PlanSummary {
    pub blocks: usize,
    pub states: usize,
    pub discrete: usize,
    pub params: usize,
    pub inputs: usize,
    pub outputs: usize,
    pub diagnostics: usize,
    pub signal_to_port: HashMap<String, String>,
    pub param_defaults: HashMap<String, serde_json::Value>,
    pub block_interfaces: HashMap<String, BlockInterface>,
}

impl CompiledPlan {
    /// Build a JSON-friendly summary for Python consumption.
    pub(crate) fn summary(&self) -> PlanSummary {
        let (nx, nz, np, nu, ny) = if let Some(ref layout) = self.layout {
            let dims = layout.dimensions();
            (
                dims.n_continuous_states,
                dims.n_discrete_states,
                dims.n_parameters,
                dims.n_inputs,
                dims.n_outputs,
            )
        } else {
            (0, 0, 0, 0, 0)
        };
        PlanSummary {
            blocks: self.execution_order.len(),
            states: nx,
            discrete: nz,
            params: np,
            inputs: nu,
            outputs: ny,
            diagnostics: self.diagnostics.len(),
            signal_to_port: self
                .signal_to_port
                .iter()
                .map(|(k, v)| (k.clone(), format!("{:?}", v)))
                .collect(),
            param_defaults: self.param_defaults.clone(),
            block_interfaces: self.block_interfaces.clone(),
        }
    }
}
