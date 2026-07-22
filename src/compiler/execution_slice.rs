//! Dependency slices for generated system kernels.
//!
//! The ordinary execution schedule answers a block-level question: in which
//! order may blocks run?  Integration needs a narrower answer: which concrete
//! outputs and state updates are required for a dynamics stage, a constraint
//! projection, or the final observation?  Replaying the complete schedule for
//! every Runge--Kutta stage is correct, but it also traces telemetry, sensors,
//! and effects that cannot influence `xdot`.
//!
//! This module performs a backwards path-keyed walk over materialized block
//! programs.  A required block input is first routed to its physical source;
//! if that source is another block output, the corresponding output expression
//! becomes required and the walk continues.  State, parameter, resource, and
//! root-system input signals terminate the walk.  The result remains ordered by
//! the existing schedule, so slicing cannot alter model execution semantics.

use std::collections::{BTreeSet, HashMap, HashSet};

use serde::{Deserialize, Serialize};

use crate::compiler::artifact::BlockProgram;
use crate::compiler::plan::ExecutionPlan;
use crate::error::{FlyRulerError, FlyRulerResult};
use crate::ir::analysis::signal_ref_paths;
use crate::model::Topology;

/// Roots required from one block by one generated kernel.
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct BlockExecutionSlice {
    pub block_path: String,
    pub state_outputs: BTreeSet<String>,
    pub input_outputs: BTreeSet<String>,
    pub dynamics: BTreeSet<String>,
    pub next_step: BTreeSet<String>,
    pub constraints: BTreeSet<String>,
    pub effects: BTreeSet<String>,
}

/// One schedule-preserving, dependency-closed kernel slice.
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct ExecutionSlice {
    pub blocks: Vec<BlockExecutionSlice>,
}

/// The four internal kernels used by generated continuous/discrete functions.
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct ExecutionSlices {
    pub dynamics: ExecutionSlice,
    pub transition: ExecutionSlice,
    pub constraint: ExecutionSlice,
    pub observation: ExecutionSlice,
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

/// Compute all internal kernel slices after routing and block programs exist.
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
    let constraint_roots = programs.iter().flat_map(|(path, program)| {
        program
            .constraints
            .keys()
            .cloned()
            .map(|name| (path.clone(), name, RootKind::Constraint))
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
    observation_roots.extend(programs.iter().flat_map(|(path, program)| {
        program
            .effects
            .keys()
            .cloned()
            .map(|name| (path.clone(), name, RootKind::Effect))
    }));

    Ok(ExecutionSlices {
        dynamics: build_slice(topo, plan, programs, dynamics_roots)?,
        transition: build_slice(topo, plan, programs, transition_roots)?,
        constraint: build_slice(topo, plan, programs, constraint_roots)?,
        observation: build_slice(topo, plan, programs, observation_roots)?,
    })
}
