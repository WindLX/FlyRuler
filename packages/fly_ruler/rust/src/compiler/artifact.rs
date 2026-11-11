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
    #[serde(default)]
    pub next_step_sample_at: HashMap<String, crate::ir::system::SampleAt>,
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
    /// 收集当前执行切片所需的用户算子及系统 Jacobian 的导数需求。
    pub(crate) fn operator_calls(&self, prune_unused: bool) -> Vec<crate::ir::call::CallSite> {
        use crate::ir::call::collect_calls;
        let plan = self;
        let mut result = Vec::new();
        let mut blocks: Vec<_> = plan.block_programs.iter().collect();
        blocks.sort_by_key(|(path, _)| *path);
        for (path, block) in blocks {
            let selected: Vec<_> = [
                &plan.execution_slices.continuous,
                &plan.execution_slices.constraint,
            ]
            .iter()
            .flat_map(|slice| &slice.blocks)
            .filter(|slice| &slice.block_path == path)
            .collect();
            if prune_unused && selected.is_empty() {
                continue;
            }
            let mut seen = std::collections::HashSet::new();
            for (expressions, names, state_path) in [
                (
                    &block.state_outputs,
                    selected
                        .iter()
                        .flat_map(|b| b.state_outputs.iter().map(String::as_str))
                        .collect::<std::collections::BTreeSet<_>>(),
                    false,
                ),
                (
                    &block.input_outputs,
                    selected
                        .iter()
                        .flat_map(|b| b.input_outputs.iter().map(String::as_str))
                        .collect(),
                    false,
                ),
                (
                    &block.dynamics,
                    selected
                        .iter()
                        .flat_map(|b| b.dynamics.iter().map(String::as_str))
                        .collect(),
                    true,
                ),
                (
                    &block.next_step,
                    selected
                        .iter()
                        .flat_map(|b| b.next_step.iter().map(String::as_str))
                        .collect(),
                    true,
                ),
                (
                    &block.constraints,
                    selected
                        .iter()
                        .flat_map(|b| b.constraints.iter().map(String::as_str))
                        .collect(),
                    true,
                ),
                (
                    &block.effects,
                    selected
                        .iter()
                        .flat_map(|b| b.effects.iter().map(String::as_str))
                        .collect(),
                    false,
                ),
            ] {
                let mut roots: Vec<_> = expressions.iter().collect();
                roots.sort_by_key(|(name, _)| *name);
                for (name, expr) in roots {
                    // 状态方程按完整路径存储，执行切片按块内名称选择；输出/效应保持原名。
                    let selected_name = if state_path {
                        name.rsplit("::").next().unwrap_or(name)
                    } else {
                        name.as_str()
                    };
                    if !prune_unused || names.contains(selected_name) {
                        collect_calls(expr, &format!("{path}::{name}"), 0, &mut seen, &mut result);
                    }
                }
            }
        }
        for query in &plan.jacobian_plans {
            let path = &query.request.block_path;
            let live = [
                &plan.execution_slices.continuous,
                &plan.execution_slices.constraint,
            ]
            .iter()
            .flat_map(|slice| &slice.blocks)
            .any(|block| &block.block_path == path && block.input_outputs.contains("value"));
            if !prune_unused || live {
                collect_calls(
                    &query.expression,
                    path,
                    1,
                    &mut std::collections::HashSet::new(),
                    &mut result,
                );
            }
        }
        result
    }

    /// 是否存在错误级别的诊断。
    pub(crate) fn has_errors(&self) -> bool {
        self.diagnostics
            .iter()
            .any(|d| d.level == crate::compiler::diagnostics::DiagnosticLevel::Error)
    }
}
