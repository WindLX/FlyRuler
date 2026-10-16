//! 生成系统内核的依赖切片。
//!
//! 普通执行调度回答的是块级别的问题：各块可以按什么
//! 顺序运行？积分需要更精细的答案：某个动力学阶段、约束
//! 投影或最终观测究竟需要哪些具体输出与状态更新？对每个
//! Runge--Kutta 阶段重放完整调度虽然正确，但也会遍历无法
//! 影响 `xdot` 的遥测、传感器与效应。
//!
//! 本模块对物化后的块程序做一次按路径回溯的遍历。某个必需的
//! 块输入会先被路由到其物理来源；若来源是另一个块的输出，
//! 则对应的输出表达式成为必需，遍历继续。状态、参数、资源
//! 与根系统输入信号会终止遍历。结果仍按既有调度排序，因此
//! 切片不会改变模型执行语义。

use std::collections::{BTreeSet, HashMap, HashSet};

use serde::{Deserialize, Serialize};

use crate::compiler::artifact::BlockProgram;
use crate::compiler::plan::ExecutionPlan;
use crate::error::{FlyRulerError, FlyRulerResult};
use crate::ir::analysis::signal_ref_paths;
use crate::model::Topology;

/// 一个生成内核从单个块所需的根集合。
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct BlockExecutionSlice {
    pub block_path: String,
    pub input_routes: BTreeSet<String>,
    pub state_outputs: BTreeSet<String>,
    pub input_outputs: BTreeSet<String>,
    pub dynamics: BTreeSet<String>,
    pub next_step: BTreeSet<String>,
    pub constraints: BTreeSet<String>,
    pub effects: BTreeSet<String>,
}

/// 一个保持调度顺序、依赖闭合的内核切片。
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct ExecutionSlice {
    pub blocks: Vec<BlockExecutionSlice>,
}

/// 生成的连续/离散函数使用的依赖闭包，包含独立步初和步末候选。
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct ExecutionSlices {
    pub full: ExecutionSlice,
    pub continuous: ExecutionSlice,
    pub dynamics: ExecutionSlice,
    pub transition: ExecutionSlice,
    pub start_transition: ExecutionSlice,
    pub end_transition: ExecutionSlice,
    pub constraint: ExecutionSlice,
    pub observation: ExecutionSlice,
    #[serde(default)]
    pub output: Option<ExecutionSlice>,
}

#[derive(Clone, Copy)]
enum RootKind {
    StateOutput,
    InputOutput,
    Dynamics,
    NextStep,
    Constraint,
    Effect,
}

struct SliceBuilder<'a> {
    programs: &'a HashMap<String, BlockProgram>,
    input_sources: HashMap<String, String>,
    output_owners: HashMap<String, (String, String, RootKind)>,
    required: HashMap<String, BlockExecutionSlice>,
    visited: HashSet<(String, String, u8)>,
}

impl<'a> SliceBuilder<'a> {
    fn new(
        topo: &Topology,
        plan: &ExecutionPlan,
        programs: &'a HashMap<String, BlockProgram>,
    ) -> FlyRulerResult<Self> {
        let mut input_sources = HashMap::new();
        let mut output_owners = HashMap::new();
        for context in &plan.contexts {
            for (name, source_id) in &context.input_routes {
                let input_path = format!("{}::{name}", context.block_path);
                input_sources.insert(input_path, topo.get_port_path(*source_id));
            }
            for (name, output_id) in &context.output_ports {
                let kind = if context.output_sources.get(name).map(String::as_str) == Some("input")
                {
                    RootKind::InputOutput
                } else {
                    RootKind::StateOutput
                };
                output_owners.insert(
                    topo.get_port_path(*output_id),
                    (context.block_path.clone(), name.clone(), kind),
                );
            }
        }
        Ok(Self {
            programs,
            input_sources,
            output_owners,
            required: HashMap::new(),
            visited: HashSet::new(),
        })
    }

    fn require(&mut self, block_path: &str, name: &str, kind: RootKind) -> FlyRulerResult<()> {
        let tag = kind as u8;
        if !self
            .visited
            .insert((block_path.to_string(), name.to_string(), tag))
        {
            return Ok(());
        }
        let program = self
            .programs
            .get(block_path)
            .ok_or_else(|| FlyRulerError::Internal {
                message: format!("missing block program for execution slice '{block_path}'"),
            })?;
        let expression = match kind {
            RootKind::StateOutput => program.state_outputs.get(name),
            RootKind::InputOutput => program.input_outputs.get(name),
            RootKind::Dynamics => program.dynamics.get(name),
            RootKind::NextStep => program.next_step.get(name),
            RootKind::Constraint => program.constraints.get(name),
            RootKind::Effect => program.effects.get(name),
        }
        .ok_or_else(|| FlyRulerError::Internal {
            message: format!("missing expression root '{block_path}::{name}'"),
        })?;

        let block = self
            .required
            .entry(block_path.to_string())
            .or_insert_with(|| BlockExecutionSlice {
                block_path: block_path.to_string(),
                ..BlockExecutionSlice::default()
            });
        let selected_name = match kind {
            RootKind::Dynamics | RootKind::NextStep | RootKind::Constraint => {
                name.rsplit("::").next().unwrap_or(name)
            }
            _ => name,
        };
        match kind {
            RootKind::StateOutput => &mut block.state_outputs,
            RootKind::InputOutput => &mut block.input_outputs,
            RootKind::Dynamics => &mut block.dynamics,
            RootKind::NextStep => &mut block.next_step,
            RootKind::Constraint => &mut block.constraints,
            RootKind::Effect => &mut block.effects,
        }
        .insert(selected_name.to_string());

        // Clone the small reference set before recursively mutating `self`.
        // Output wrappers are deliberately not expanded here: their physical
        // path identifies the producer root that this slice must retain.
        let references = signal_ref_paths(expression, false);
        for reference in references {
            if self.input_sources.contains_key(&reference)
                && let Some((_, input_name)) = reference.rsplit_once("::")
            {
                self.required
                    .entry(block_path.to_string())
                    .or_insert_with(|| BlockExecutionSlice {
                        block_path: block_path.to_string(),
                        ..BlockExecutionSlice::default()
                    })
                    .input_routes
                    .insert(input_name.to_string());
            }
            let source = self
                .input_sources
                .get(&reference)
                .cloned()
                .unwrap_or(reference);
            if let Some((owner, output, output_kind)) = self.output_owners.get(&source).cloned() {
                self.require(&owner, &output, output_kind)?;
            }
        }
        Ok(())
    }

    fn finish(self, plan: &ExecutionPlan) -> ExecutionSlice {
        let mut required = self.required;
        ExecutionSlice {
            blocks: plan
                .contexts
                .iter()
                .filter_map(|context| required.remove(&context.block_path))
                .collect(),
        }
    }
}

fn build_slice(
    topo: &Topology,
    plan: &ExecutionPlan,
    programs: &HashMap<String, BlockProgram>,
    roots: impl IntoIterator<Item = (String, String, RootKind)>,
) -> FlyRulerResult<ExecutionSlice> {
    let mut builder = SliceBuilder::new(topo, plan, programs)?;
    for (block_path, name, kind) in roots {
        builder.require(&block_path, &name, kind)?;
    }
    Ok(builder.finish(plan))
}

/// 在路由与块程序就绪后计算全部内部内核切片。
pub(crate) fn build_execution_slices(
    topo: &Topology,
    plan: &ExecutionPlan,
    programs: &HashMap<String, BlockProgram>,
) -> FlyRulerResult<ExecutionSlices> {
    let dynamics_roots = programs.iter().flat_map(|(path, program)| {
        program
            .dynamics
            .keys()
            .cloned()
            .map(|name| (path.clone(), name, RootKind::Dynamics))
    });
    let transition_roots = programs.iter().flat_map(|(path, program)| {
        program
            .next_step
            .keys()
            .cloned()
            .map(|name| (path.clone(), name, RootKind::NextStep))
    });
    let phase_roots = |phase| {
        programs.iter().flat_map(move |(path, program)| {
            program
                .next_step
                .keys()
                .filter(move |name| {
                    program
                        .next_step_sample_at
                        .get(*name)
                        .copied()
                        .unwrap_or_default()
                        == phase
                })
                .cloned()
                .map(|name| (path.clone(), name, RootKind::NextStep))
        })
    };
    let constraint_roots = programs.iter().flat_map(|(path, program)| {
        program
            .constraints
            .keys()
            .cloned()
            .map(|name| (path.clone(), name, RootKind::Constraint))
    });
    let continuous_roots = programs.iter().flat_map(|(path, program)| {
        program
            .dynamics
            .keys()
            .cloned()
            .map(|name| (path.clone(), name, RootKind::Dynamics))
            .chain(
                program
                    .next_step
                    .keys()
                    .cloned()
                    .map(|name| (path.clone(), name, RootKind::NextStep)),
            )
    });
    let mut observation_roots = Vec::new();
    for (_, source_id) in &plan.output_routes {
        if let Some(source_id) = source_id {
            for context in &plan.contexts {
                if let Some((name, _)) = context
                    .output_ports
                    .iter()
                    .find(|(_, port_id)| port_id == source_id)
                {
                    let kind =
                        if context.output_sources.get(name).map(String::as_str) == Some("input") {
                            RootKind::InputOutput
                        } else {
                            RootKind::StateOutput
                        };
                    observation_roots.push((context.block_path.clone(), name.clone(), kind));
                    break;
                }
            }
        }
    }
    let output = build_slice(topo, plan, programs, observation_roots.iter().cloned())?;
    observation_roots.extend(programs.iter().flat_map(|(path, program)| {
        program
            .effects
            .keys()
            .cloned()
            .map(|name| (path.clone(), name, RootKind::Effect))
    }));

    let mut continuous_roots: Vec<_> = continuous_roots.collect();
    continuous_roots.extend(observation_roots.iter().cloned());
    let full_roots = programs.iter().flat_map(|(path, program)| {
        program
            .state_outputs
            .keys()
            .cloned()
            .map(|name| (path.clone(), name, RootKind::StateOutput))
            .chain(
                program
                    .input_outputs
                    .keys()
                    .cloned()
                    .map(|name| (path.clone(), name, RootKind::InputOutput)),
            )
            .chain(
                program
                    .dynamics
                    .keys()
                    .cloned()
                    .map(|name| (path.clone(), name, RootKind::Dynamics)),
            )
            .chain(
                program
                    .next_step
                    .keys()
                    .cloned()
                    .map(|name| (path.clone(), name, RootKind::NextStep)),
            )
            .chain(
                program
                    .constraints
                    .keys()
                    .cloned()
                    .map(|name| (path.clone(), name, RootKind::Constraint)),
            )
            .chain(
                program
                    .effects
                    .keys()
                    .cloned()
                    .map(|name| (path.clone(), name, RootKind::Effect)),
            )
    });
    Ok(ExecutionSlices {
        full: build_slice(topo, plan, programs, full_roots)?,
        continuous: build_slice(topo, plan, programs, continuous_roots)?,
        dynamics: build_slice(topo, plan, programs, dynamics_roots)?,
        transition: build_slice(topo, plan, programs, transition_roots)?,
        start_transition: build_slice(
            topo,
            plan,
            programs,
            phase_roots(crate::ir::system::SampleAt::Start),
        )?,
        end_transition: build_slice(
            topo,
            plan,
            programs,
            phase_roots(crate::ir::system::SampleAt::End),
        )?,
        constraint: build_slice(topo, plan, programs, constraint_roots)?,
        observation: build_slice(topo, plan, programs, observation_roots)?,
        output: Some(output),
    })
}

#[cfg(test)]
mod tests {
    use super::{ExecutionSlice, ExecutionSlices};

    #[test]
    fn output_slice_capability_survives_serialization_and_is_absent_in_old_plans() {
        let current = ExecutionSlices {
            output: Some(ExecutionSlice::default()),
            ..ExecutionSlices::default()
        };
        let mut encoded = serde_json::to_value(&current).expect("serialize slices");
        let restored: ExecutionSlices =
            serde_json::from_value(encoded.clone()).expect("restore current slices");
        assert!(restored.output.is_some());
        encoded
            .as_object_mut()
            .expect("slice object")
            .remove("output");
        let old: ExecutionSlices = serde_json::from_value(encoded).expect("restore old slices");
        assert!(old.output.is_none());
    }
}
