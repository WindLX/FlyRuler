use petgraph::algo::toposort;
use petgraph::graph::{DiGraph, NodeIndex};
use std::collections::HashMap;

use super::routing::RoutingTable;
use crate::core::ids::{BlockId, PortId};
use crate::core::topology::Topology;
use crate::error::FlyRulerError;

/// A topologically sorted execution schedule for blocks.
///
/// Blocks are sorted based on their data dependencies, ensuring that
/// a block's inputs are computed before the block itself executes.
#[derive(Debug, Clone, Default)]
pub struct ExecutionSchedule {
    /// Blocks in execution order
    order: Vec<BlockId>,
    /// Map from block to its position in the schedule
    position: HashMap<BlockId, usize>,
}

impl ExecutionSchedule {
    /// Create a new empty schedule.
    pub fn new() -> Self {
        Self {
            order: Vec::new(),
            position: HashMap::new(),
        }
    }

    /// Build execution schedule from topology using petgraph's topological sort.
    ///
    /// This performs a topological sort based on:
    /// 1. Direct connections between block outputs and inputs
    /// 2. The `is_direct_feedthrough` flag which indicates if a block's
    ///    output depends directly on its current inputs (vs only on state)
    pub fn from_topology(topo: &Topology, routing: &RoutingTable) -> Result<Self, FlyRulerError> {
        // Create a directed graph
        let mut graph: DiGraph<BlockId, ()> = DiGraph::new();
        let mut block_to_node: HashMap<BlockId, NodeIndex> = HashMap::new();
        let mut node_to_block: HashMap<NodeIndex, BlockId> = HashMap::new();

        // Add all blocks as nodes
        for (block_id, _block) in topo.blocks.iter() {
            let node = graph.add_node(block_id);
            block_to_node.insert(block_id, node);
            node_to_block.insert(node, block_id);
        }

        // Build port -> owner block mapping
        let mut port_to_block: HashMap<PortId, BlockId> = HashMap::new();
        for (block_id, block) in topo.blocks.iter() {
            for &port_id in block.all_ports() {
                port_to_block.insert(port_id, block_id);
            }
        }

        // Build dependency edges based on connections and feedthrough
        for (block_id, block) in topo.blocks.iter() {
            // Check if this block has direct feedthrough
            let has_feedthrough = block.is_direct_feedthrough;

            // For blocks with direct feedthrough, output depends on current inputs
            // For blocks without, output only depends on state (computed in previous step)
            if has_feedthrough {
                // Find all blocks that provide inputs to this block
                for &input_port in &block.inputs {
                    if let Some(source_port) = routing.get_source(input_port) {
                        // Find which block owns the source port
                        if let Some(&source_block) = port_to_block.get(&source_port)
                            && source_block != block_id
                        {
                            // Add edge: source_block -> block_id
                            let source_node = block_to_node[&source_block];
                            let target_node = block_to_node[&block_id];
                            graph.add_edge(source_node, target_node, ());
                        }
                    }
                }
            }
        }

        // Perform topological sort using petgraph
        let sorted_nodes = toposort(&graph, None).map_err(|cycle| {
            // Extract the node involved in the cycle for better error message
            let cycle_block = node_to_block[&cycle.node_id()];
            FlyRulerError::AlgebraicLoop{ message: format!(
                "Algebraic loop detected: cyclic dependencies between blocks (block {:?} is involved)",
                cycle_block
            )}
        })?;

        // Convert nodes back to block IDs
        let mut order = Vec::new();
        let mut position = HashMap::new();

        for (idx, node) in sorted_nodes.iter().enumerate() {
            let block_id = node_to_block[node];
            order.push(block_id);
            position.insert(block_id, idx);
        }

        Ok(Self { order, position })
    }

    /// Get the execution order.
    pub fn order(&self) -> &[BlockId] {
        &self.order
    }

    /// Get the position of a block in the schedule.
    pub fn position(&self, block: BlockId) -> Option<usize> {
        self.position.get(&block).copied()
    }

    /// Iterate over blocks in execution order.
    pub fn iter(&self) -> impl Iterator<Item = BlockId> + '_ {
        self.order.iter().copied()
    }

    /// Number of blocks in the schedule.
    pub fn len(&self) -> usize {
        self.order.len()
    }

    /// Check if the schedule is empty.
    pub fn is_empty(&self) -> bool {
        self.order.is_empty()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_execution_schedule_new() {
        let schedule = ExecutionSchedule::new();
        assert!(schedule.is_empty());
        assert_eq!(schedule.len(), 0);
    }
}
