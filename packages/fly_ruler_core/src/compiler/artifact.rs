//! `CompiledPlan` — Rust-side result of compiling a SystemIR.
//!
//! Contains all analysis results: routing, layout, schedule, execution plan,
//! plus materialization artifacts (signal-to-port map, block interfaces, etc.).
//!
//! The Python-facing [`PyCompiledPlan`](crate::ffi::compiled::PyCompiledPlan) wraps this struct.

use std::collections::HashMap;

use serde::{Deserialize, Serialize};

use crate::compiler::diagnostics::Diagnostic;
use crate::compiler::execution_slice::ExecutionSlices;
use crate::compiler::jacobian::JacobianPlan;
use crate::compiler::layout::{EffectLayout, VectorLayout};
use crate::compiler::plan::ExecutionPlan;
use crate::compiler::route::RoutingTable;
use crate::compiler::schedule::ExecutionSchedule;
use crate::ids::{BlockId, PortId};
use crate::ir::interface::BlockInterface;
use crate::ir::{ExprNode, PortIr, ResourceIr};

/// Runtime expression program for one semantic block.
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct BlockProgram {
    pub path: String,
    pub state_outputs: HashMap<String, ExprNode>,
    pub input_outputs: HashMap<String, ExprNode>,
    pub dynamics: HashMap<String, ExprNode>,
    pub next_step: HashMap<String, ExprNode>,
    pub constraints: HashMap<String, ExprNode>,
    pub effects: HashMap<String, ExprNode>,
    /// Runtime/public path for each local effect root.
    pub effect_output_paths: HashMap<String, String>,
}

/// All analysis and materialization results for a compiled system.
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct CompiledPlan {
    // --- Analysis ---
    pub routing: Option<RoutingTable>,
    pub schedule: Option<ExecutionSchedule>,
    pub layout: Option<VectorLayout>,
    pub execution_plan: Option<ExecutionPlan>,
    pub execution_order: Vec<BlockId>,
    pub execution_slices: ExecutionSlices,
    pub jacobian_plans: Vec<JacobianPlan>,

    // --- Materialization ---
    pub signal_to_port: HashMap<String, PortId>,
    pub port_metadata: HashMap<String, PortIr>,
    pub param_defaults: HashMap<String, serde_json::Value>,
    pub block_interfaces: HashMap<String, BlockInterface>,
    pub block_programs: HashMap<String, BlockProgram>,
    pub resources: HashMap<String, ResourceIr>,

    // --- Static effect layout ---
    pub effect_layout: EffectLayout,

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
}
