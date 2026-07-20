use petgraph::algo::{tarjan_scc, toposort};
use petgraph::graph::{DiGraph, NodeIndex};
use serde::{Deserialize, Serialize};
use std::collections::HashMap;

use crate::error::{FlyRulerError, FlyRulerResult};
use crate::ids::BlockId;
use crate::model::Topology;
use crate::model::entity::PortKind;

use super::route::RoutingTable;

/// A topologically sorted execution schedule for blocks.
///
/// Blocks are sorted based on their data dependencies, ensuring that
/// a block's inputs are computed before the block itself executes.
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct ExecutionSchedule {
    /// Blocks in execution order
    order: Vec<BlockId>,
    /// Map from block to its position in the schedule
    position: HashMap<BlockId, usize>,
    /// The actual dependency graph
    graph: DiGraph<BlockId, ()>,
    /// Helper maps for graph queries
    block_to_node: HashMap<BlockId, NodeIndex>,
    node_to_block: HashMap<NodeIndex, BlockId>,
}

impl ExecutionSchedule {
    /// Build execution schedule from topology using petgraph's topological sort.
    ///
    /// This performs a topological sort based on:
    /// 1. Direct connections between block outputs and inputs
    /// 2. Per-output dependency: an edge is added only if the source output
    ///    is `input_dependent` (its value depends on current inputs).
    ///    State-dependent outputs do not create scheduling dependencies.
    pub(crate) fn from_topology(topo: &Topology, routing: &RoutingTable) -> FlyRulerResult<Self> {
        // Create a directed graph
        let mut graph: DiGraph<BlockId, ()> = DiGraph::new();

        let sorted_block_ids = topo.sorted_block_ids();

        // Add all blocks as nodes
        let (block_to_node, node_to_block): (
            HashMap<BlockId, NodeIndex>,
            HashMap<NodeIndex, BlockId>,
        ) = sorted_block_ids
            .iter()
            .map(|block_id| {
                let node = graph.add_node(*block_id);
                ((*block_id, node), (node, *block_id))
            })
            .unzip();

        // Build dependency edges based on per-output dependency
        for &block_id in &sorted_block_ids {
            let block = topo.get_block_data(block_id)?;

            // For each input, check if its source output is input-dependent.
            // Only input-dependent outputs create scheduling edges.
            block.iter_inputs().try_for_each(|&input_port| {
                if let Some(source_port) = routing.get_source(input_port)
                    && let Some(source_block) = topo.get_port_owner_block(source_port)?
                {
                    let src_port_data = topo.get_port_data(source_port)?;
                    let is_input_dep = match src_port_data.kind() {
                        PortKind::Output(spec) => spec.is_input_dependent(),
                        // SystemOutput / other kinds default to input-dependent
                        _ => true,
                    };
                    if is_input_dep {
                        let source_node = block_to_node[&source_block];
                        let target_node = block_to_node[&block_id];
                        graph.add_edge(source_node, target_node, ());
                    }
                }
                Ok::<(), FlyRulerError>(())
            })?;
        }

        // Perform topological sort using petgraph
        let sorted_nodes = match toposort(&graph, None) {
            Ok(nodes) => nodes,
            Err(cycle) => {
                // Toposort 失败，我们去找完整的环
                let sccs = tarjan_scc(&graph);
                let cycle_path_str = sccs
                    .iter()
                    .find(|scc| scc.contains(&cycle.node_id()))
                    .map(|cycle_nodes| {
                        cycle_nodes
                            .iter()
                            .map(|&node_idx| topo.get_block_path(node_to_block[&node_idx]))
                            .collect::<Vec<_>>()
                            .join(" -> ")
                    })
                    .unwrap_or_else(|| "Unknown cycle path".to_string());

                return Err(FlyRulerError::AlgebraicLoop {
                    message: format!(
                        "Algebraic loop detected involving these blocks: {}",
                        cycle_path_str
                    ),
                });
            }
        };

        // Convert nodes back to block IDs
        let (order, position) = sorted_nodes
            .iter()
            .enumerate()
            .map(|(idx, node)| (node_to_block[node], idx))
            .fold(
                (Vec::new(), HashMap::new()),
                |(mut order, mut position), (block_id, idx)| {
                    order.push(block_id);
                    position.insert(block_id, idx);
                    (order, position)
                },
            );

        Ok(Self {
            order,
            position,
            graph,
            block_to_node,
            node_to_block,
        })
    }

    /// Get the execution order.
    pub(crate) fn order(&self) -> &[BlockId] {
        &self.order
    }

    /// Get the position of a block in the schedule.
    pub(crate) fn position(&self, block: BlockId) -> Option<usize> {
        self.position.get(&block).copied()
    }

    /// Number of blocks in the schedule.
    pub(crate) fn len(&self) -> usize {
        self.order.len()
    }

    /// Check if the schedule is empty.
    pub(crate) fn is_empty(&self) -> bool {
        self.order.is_empty()
    }

    /// 获取一个 Block 的直接前向依赖 (它依赖谁)
    pub(crate) fn dependencies_of(&self, block_id: BlockId) -> impl Iterator<Item = BlockId> {
        let node_idx = self.block_to_node[&block_id];
        self.graph
            .neighbors_directed(node_idx, petgraph::Direction::Incoming)
            .map(move |neighbor_idx| self.node_to_block[&neighbor_idx])
    }

    /// 获取一个 Block 的直接反向依赖 (谁依赖它)
    pub(crate) fn dependents_of(&self, block_id: BlockId) -> impl Iterator<Item = BlockId> {
        let node_idx = self.block_to_node[&block_id];
        self.graph
            .neighbors_directed(node_idx, petgraph::Direction::Outgoing)
            .map(move |neighbor_idx| self.node_to_block[&neighbor_idx])
    }
}

#[cfg(test)]
mod tests {
    use crate::compiler::route::RoutingTable;
    use crate::compiler::schedule::ExecutionSchedule;
    use crate::compiler::test_utils::{
        create_simple_topology, create_three_block_chain, create_two_block_topology,
    };
    use crate::model::Topology;
    use crate::model::types::{DType, Dimension, OutputSource};

    #[test]
    fn test_execution_schedule_from_simple_topology() {
        let (topo, block_id, _, _) = create_simple_topology();
        let routing = RoutingTable::from_topology(&topo).unwrap();

        let schedule = ExecutionSchedule::from_topology(&topo, &routing).unwrap();

        // Simple block with no dependencies should be included
        assert_eq!(schedule.len(), 1);
        assert!(schedule.position(block_id).is_some());
    }

    #[test]
    fn test_execution_schedule_two_block_chain() {
        let (topo, b1_id, b2_id, _, _, _, _) = create_two_block_topology();

        // Block1's output is input-dependent (true), creating a dependency edge.
        let routing = RoutingTable::from_topology(&topo).unwrap();

        let schedule = ExecutionSchedule::from_topology(&topo, &routing).unwrap();

        // Both blocks should be in schedule
        assert_eq!(schedule.len(), 2);

        // Block 1 should execute before block 2
        let pos1 = schedule.position(b1_id).unwrap();
        let pos2 = schedule.position(b2_id).unwrap();
        assert!(pos1 < pos2);
    }

    #[test]
    fn test_execution_schedule_three_block_chain() {
        let (topo, block_ids, _, _) = create_three_block_chain();

        // All outputs are input-dependent (true), creating dependency edges.
        let routing = RoutingTable::from_topology(&topo).unwrap();

        let schedule = ExecutionSchedule::from_topology(&topo, &routing).unwrap();

        // All three blocks should be in schedule
        assert_eq!(schedule.len(), 3);

        let pos0 = schedule.position(block_ids[0]).unwrap();
        let pos1 = schedule.position(block_ids[1]).unwrap();
        let pos2 = schedule.position(block_ids[2]).unwrap();

        // Verify topological order: 0 -> 1 -> 2
        assert!(pos0 < pos1);
        assert!(pos1 < pos2);
    }

    #[test]
    fn test_execution_schedule_iteration() {
        let (topo, block_ids, _, _) = create_three_block_chain();

        // All outputs are input-dependent (true).
        let routing = RoutingTable::from_topology(&topo).unwrap();

        let schedule = ExecutionSchedule::from_topology(&topo, &routing).unwrap();

        let order: Vec<_> = schedule.order().to_vec();
        assert_eq!(order.len(), 3);

        // Verify topological order
        assert_eq!(order[0], block_ids[0]);
        assert_eq!(order[1], block_ids[1]);
        assert_eq!(order[2], block_ids[2]);
    }

    #[test]
    fn test_execution_schedule_order_method() {
        let (topo, block_ids, _, _) = create_three_block_chain();

        // All outputs are input-dependent (true).
        let routing = RoutingTable::from_topology(&topo).unwrap();

        let schedule = ExecutionSchedule::from_topology(&topo, &routing).unwrap();

        let order = schedule.order();
        assert_eq!(order.len(), 3);
        assert_eq!(order[0], block_ids[0]);
        assert_eq!(order[1], block_ids[1]);
        assert_eq!(order[2], block_ids[2]);
    }

    #[test]
    fn test_schedule_dependencies_simple_topology() {
        let (topo, block_id, _, _) = create_simple_topology();
        let routing = RoutingTable::from_topology(&topo).unwrap();
        let schedule = ExecutionSchedule::from_topology(&topo, &routing).unwrap();
        // 简单拓扑无依赖
        let deps: Vec<_> = schedule.dependencies_of(block_id).collect();
        let dependents: Vec<_> = schedule.dependents_of(block_id).collect();
        assert_eq!(deps.len(), 0);
        // 只有一个 block，无 dependents
        assert_eq!(dependents.len(), 0);
    }

    #[test]
    fn test_schedule_dependencies_two_block_topology() {
        let (topo, b1_id, b2_id, _, _, _, _) = create_two_block_topology();
        // Block1's output is input-dependent, creating a dependency.
        let routing = RoutingTable::from_topology(&topo).unwrap();
        let schedule = ExecutionSchedule::from_topology(&topo, &routing).unwrap();
        // b2 依赖 b1
        let deps_b2: Vec<_> = schedule.dependencies_of(b2_id).collect();
        assert!(deps_b2.contains(&b1_id));
        // b1 的 dependents 包含 b2
        let dependents_b1: Vec<_> = schedule.dependents_of(b1_id).collect();
        assert!(dependents_b1.contains(&b2_id));
    }

    #[test]
    fn test_schedule_dependencies_three_block_chain() {
        let (topo, block_ids, _, _) = create_three_block_chain();
        // All outputs are input-dependent.
        let routing = RoutingTable::from_topology(&topo).unwrap();
        let schedule = ExecutionSchedule::from_topology(&topo, &routing).unwrap();
        // 依赖链: 0 <- 1 <- 2
        let deps0: Vec<_> = schedule.dependencies_of(block_ids[0]).collect();
        let deps1: Vec<_> = schedule.dependencies_of(block_ids[1]).collect();
        let deps2: Vec<_> = schedule.dependencies_of(block_ids[2]).collect();
        assert_eq!(deps0.len(), 0);
        assert!(deps1.contains(&block_ids[0]));
        assert!(deps2.contains(&block_ids[1]));
        // 反向依赖链: 0 -> 1 -> 2
        let dependents0: Vec<_> = schedule.dependents_of(block_ids[0]).collect();
        let dependents1: Vec<_> = schedule.dependents_of(block_ids[1]).collect();
        let dependents2: Vec<_> = schedule.dependents_of(block_ids[2]).collect();
        assert!(dependents0.contains(&block_ids[1]));
        assert!(dependents1.contains(&block_ids[2]));
        assert_eq!(dependents2.len(), 0);
    }

    #[test]
    fn test_routing_and_scheduling_consistency() {
        let (topo, _, _, _) = create_three_block_chain();

        let routing = RoutingTable::from_topology(&topo).unwrap();
        let schedule = ExecutionSchedule::from_topology(&topo, &routing).unwrap();

        // Verify that schedule respects routing dependencies
        assert_eq!(schedule.len(), 3);
        // Three block chain has:
        // - 2 block-to-block connections
        // - 1 exposed input (input_proxy -> block0_input)
        // - 1 exposed output (block2_output -> output_proxy)
        assert_eq!(routing.len(), 4);
    }

    #[test]
    fn test_execution_schedule_respects_input_dependency() {
        let (topo, b1_id, b2_id, _b1_out, _b2_in, _, _) = create_two_block_topology();

        // Block1's output is input-dependent (true), creating a dependency edge.
        let routing = RoutingTable::from_topology(&topo).unwrap();
        let schedule = ExecutionSchedule::from_topology(&topo, &routing).unwrap();

        // With input-dependent output, block1 must execute before block2
        let pos1 = schedule.position(b1_id).unwrap();
        let pos2 = schedule.position(b2_id).unwrap();
        assert!(pos1 < pos2);
    }

    #[test]
    fn test_execution_schedule_no_dependencies_all_equal_priority() {
        // Create topology with blocks that have no connections
        let mut topo = Topology::new();
        let root = topo.get_root_id();

        let block1 = topo.add_block(root, "Block1").unwrap();
        let block2 = topo.add_block(root, "Block2").unwrap();
        let block3 = topo.add_block(root, "Block3").unwrap();

        // Add some ports but don't connect them
        topo.add_output_to_block(
            block1,
            "out",
            Dimension::Scalar(),
            DType::Float,
            OutputSource::State,
        )
        .unwrap();
        topo.add_output_to_block(
            block2,
            "out",
            Dimension::Scalar(),
            DType::Float,
            OutputSource::State,
        )
        .unwrap();
        topo.add_output_to_block(
            block3,
            "out",
            Dimension::Scalar(),
            DType::Float,
            OutputSource::State,
        )
        .unwrap();

        let routing = RoutingTable::from_topology(&topo).unwrap();
        let schedule = ExecutionSchedule::from_topology(&topo, &routing).unwrap();

        // All blocks should be in schedule but in any order since no dependencies
        assert_eq!(schedule.len(), 3);
        assert!(schedule.position(block1).is_some());
        assert!(schedule.position(block2).is_some());
        assert!(schedule.position(block3).is_some());
    }

    #[test]
    fn test_execution_schedule_single_block() {
        let (topo, block_id, _, _) = create_simple_topology();

        let routing = RoutingTable::from_topology(&topo).unwrap();
        let schedule = ExecutionSchedule::from_topology(&topo, &routing).unwrap();

        assert_eq!(schedule.len(), 1);
        assert_eq!(schedule.position(block_id), Some(0));
    }
}
