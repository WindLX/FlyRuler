//! `CompiledPlan` —— 编译 SystemIR 得到的 Rust 侧结果。
//!
//! 包含全部分析结果：路由、布局、调度、执行计划，
//! 以及物化产物（信号到端口的映射、块接口等）。
//!
//! 面向 Python 的 [`PyCompiledPlan`](crate::ffi::compiled::PyCompiledPlan) 包装此结构体。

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

/// 单个语义块的运行时表达式程序。
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct BlockProgram {
    pub path: String,
    pub state_outputs: HashMap<String, ExprNode>,
    pub input_outputs: HashMap<String, ExprNode>,
    pub dynamics: HashMap<String, ExprNode>,
    pub next_step: HashMap<String, ExprNode>,
    pub constraints: HashMap<String, ExprNode>,
    pub effects: HashMap<String, ExprNode>,
    /// 各局部效应根的运行时/公开路径。
    pub effect_output_paths: HashMap<String, String>,
}

/// 已编译系统的全部分析与物化结果。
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
    #[serde(default)]
    pub state_defaults: HashMap<String, serde_json::Value>,
    #[serde(default)]
    pub discrete_state_defaults: HashMap<String, serde_json::Value>,
    pub block_interfaces: HashMap<String, BlockInterface>,
    pub block_programs: HashMap<String, BlockProgram>,
    pub resources: HashMap<String, ResourceIr>,

    // --- Static effect layout ---
    pub effect_layout: EffectLayout,

    // --- Diagnostics ---
    pub diagnostics: Vec<Diagnostic>,
}

impl CompiledPlan {
    /// 是否存在错误级别的诊断。
    pub(crate) fn has_errors(&self) -> bool {
        self.diagnostics
            .iter()
            .any(|d| d.level == crate::compiler::diagnostics::DiagnosticLevel::Error)
    }
}
