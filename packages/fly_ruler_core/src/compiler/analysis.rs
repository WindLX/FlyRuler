//! Compiler analysis and dependency tracking.

use std::collections::{HashMap, HashSet};

use crate::core::ids::{BlockId, PortId};
use crate::core::topology::Topology;
use crate::error::FlyRulerError;

use super::layout::{ModelDimensions, VectorLayout};
use super::routing::RoutingTable;
use super::schedule::ExecutionSchedule;

/// Information about a block's dependencies and dependents.
#[derive(Debug, Clone, Default)]
pub struct BlockDependencyInfo {
    /// Blocks that this block depends on (input providers)
    pub dependencies: Vec<BlockId>,
    /// Blocks that depend on this block (output consumers)
    pub dependents: Vec<BlockId>,
    /// Whether this block has direct feedthrough
    pub is_direct_feedthrough: bool,
}

/// Result of analyzing a topology for compilation.
///
/// This contains all the information needed to compile the topology
/// into an executable form.
#[derive(Debug, Clone)]
pub struct CompilerAnalysis {
    /// Routing table mapping sinks to sources
    pub routing: RoutingTable,
    /// Execution schedule (topological order)
    pub schedule: ExecutionSchedule,
    /// Vector layout for all signals
    pub layout: VectorLayout,
    /// Block dependency information
    pub dependencies: HashMap<BlockId, BlockDependencyInfo>,
}

impl CompilerAnalysis {
    /// Analyze a topology and produce compilation information.
    pub fn analyze(topo: &Topology) -> Result<Self, FlyRulerError> {
        // Build routing table
        let routing = RoutingTable::from_topology(topo)?;

        // Build execution schedule
        let schedule = ExecutionSchedule::from_topology(topo, &routing)?;

        // Build vector layout
        let layout = VectorLayout::from_topology(topo)?;

        // Build dependency information
        let dependencies = Self::build_dependencies(topo, &routing)?;

        Ok(Self {
            routing,
            schedule,
            layout,
            dependencies,
        })
    }

    /// Build dependency information for all blocks.
    fn build_dependencies(
        topo: &Topology,
        routing: &RoutingTable,
    ) -> Result<HashMap<BlockId, BlockDependencyInfo>, FlyRulerError> {
        let mut result = HashMap::new();

        // Build port -> owner block mapping
        let mut port_to_block: HashMap<PortId, BlockId> = HashMap::new();
        for (block_id, block) in topo.blocks.iter() {
            for &port_id in block.all_ports() {
                port_to_block.insert(port_id, block_id);
            }
        }

        // For each block, find its dependencies and dependents
        for (block_id, block) in topo.blocks.iter() {
            let mut dependencies = HashSet::new();
            let mut dependents = HashSet::new();

            // Find dependencies (blocks that provide inputs)
            for &input_port in &block.inputs {
                if let Some(source_port) = routing.get_source(input_port)
                    && let Some(&source_block) = port_to_block.get(&source_port)
                    && source_block != block_id
                {
                    dependencies.insert(source_block);
                }
            }

            // Find dependents (blocks that consume outputs)
            for &output_port in &block.outputs {
                // Check all routes to see if any use this output as source
                for (sink, source) in routing.iter() {
                    if source == output_port
                        && let Some(&sink_block) = port_to_block.get(&sink)
                        && sink_block != block_id
                    {
                        dependents.insert(sink_block);
                    }
                }
            }

            result.insert(
                block_id,
                BlockDependencyInfo {
                    dependencies: dependencies.into_iter().collect(),
                    dependents: dependents.into_iter().collect(),
                    is_direct_feedthrough: block.is_direct_feedthrough,
                },
            );
        }

        Ok(result)
    }

    /// Get model dimensions.
    pub fn dimensions(&self) -> ModelDimensions {
        self.layout.dimensions()
    }

    /// Check if the model has any continuous states.
    pub fn has_continuous_dynamics(&self) -> bool {
        self.layout.continuous_states.total_size() > 0
    }

    /// Check if the model has any discrete states.
    pub fn has_discrete_dynamics(&self) -> bool {
        self.layout.discrete_states.total_size() > 0
    }
}
