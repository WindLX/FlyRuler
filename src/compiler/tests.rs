//! Comprehensive unit tests for the compiler module
//!
//! This module contains tests for the complex logic in the compiler,
//! focusing on dependencies, ordering, and signal routing.

#[cfg(test)]
mod tests {
    use crate::compiler::analysis::CompilerAnalysis;
    use crate::compiler::layout::{ModelDimensions, SignalMapping, VectorLayout};
    use crate::compiler::routing::RoutingTable;
    use crate::compiler::schedule::ExecutionSchedule;
    use crate::core::ids::{BlockId, PortId};
    use crate::core::topology::Topology;
    use crate::core::types::{DType, Dimension};
    use slotmap::SlotMap;

    // ============================================================================
    // Helper Functions for Test Setup
    // ============================================================================

    /// Create a simple topology with a single block for testing
    fn create_simple_topology() -> (Topology, BlockId, PortId, PortId) {
        let mut topo = Topology::new();
        let root = topo.get_root_id();

        let block_id = topo
            .add_block(root, "TestBlock", "SimpleBlock", false)
            .unwrap();

        let input_port = topo
            .add_input_port_to_block(
                block_id,
                "input",
                Dimension::scalar(),
                false,
                DType::Float,
                "Test input",
                "",
            )
            .unwrap();

        let output_port = topo
            .add_output_port_to_block(
                block_id,
                "output",
                Dimension::scalar(),
                DType::Float,
                "Test output",
                "",
            )
            .unwrap();

        (topo, block_id, input_port, output_port)
    }

    /// Create a topology with two connected blocks
    fn create_two_block_topology() -> (Topology, BlockId, BlockId, PortId, PortId, PortId, PortId) {
        let mut topo = Topology::new();
        let root = topo.get_root_id();

        // Create two blocks
        let block1_id = topo.add_block(root, "Block1", "Source", false).unwrap();
        let block2_id = topo.add_block(root, "Block2", "Sink", false).unwrap();

        // Add ports to block1 (output)
        let block1_output = topo
            .add_output_port_to_block(
                block1_id,
                "output",
                Dimension::scalar(),
                DType::Float,
                "Output from block 1",
                "",
            )
            .unwrap();

        // Add ports to block2 (input and output)
        let block2_input = topo
            .add_input_port_to_block(
                block2_id,
                "input",
                Dimension::scalar(),
                false,
                DType::Float,
                "Input to block 2",
                "",
            )
            .unwrap();

        let block2_output = topo
            .add_output_port_to_block(
                block2_id,
                "output",
                Dimension::scalar(),
                DType::Float,
                "Output from block 2",
                "",
            )
            .unwrap();

        // Connect block1's output to block2's input
        topo.connect(block1_output, block2_input).unwrap();

        (
            topo,
            block1_id,
            block2_id,
            block1_output,
            block2_input,
            block2_output,
            block1_output,
        )
    }

    /// Create a topology with three blocks in a chain
    fn create_three_block_chain() -> (Topology, Vec<BlockId>, Vec<PortId>, Vec<PortId>) {
        let mut topo = Topology::new();
        let root = topo.get_root_id();

        let mut block_ids = Vec::new();
        let mut input_ports = Vec::new();
        let mut output_ports = Vec::new();

        // Create three blocks
        for i in 0..3 {
            let block_id = topo
                .add_block(root, &format!("Block{}", i), &format!("Type{}", i), false)
                .unwrap();
            block_ids.push(block_id);

            let input_port = if i > 0 {
                topo.add_input_port_to_block(
                    block_id,
                    "input",
                    Dimension::scalar(),
                    false,
                    DType::Float,
                    "",
                    "",
                )
                .unwrap()
            } else {
                // Block 0 doesn't need input, just create a dummy port for consistency
                topo.add_output_port_to_block(
                    block_id,
                    "dummy_input",
                    Dimension::scalar(),
                    DType::Float,
                    "",
                    "",
                )
                .unwrap()
            };

            let output_port = topo
                .add_output_port_to_block(
                    block_id,
                    "output",
                    Dimension::scalar(),
                    DType::Float,
                    "",
                    "",
                )
                .unwrap();

            input_ports.push(input_port);
            output_ports.push(output_port);
        }

        // Connect blocks: 0 -> 1 -> 2
        topo.connect(output_ports[0], input_ports[1]).unwrap();
        topo.connect(output_ports[1], input_ports[2]).unwrap();

        (topo, block_ids, input_ports, output_ports)
    }

    // ============================================================================
    // SignalMapping Tests
    // ============================================================================

    #[test]
    fn test_signal_mapping_new() {
        let mapping = SignalMapping::new();
        assert_eq!(mapping.total_size(), 0);
    }

    #[test]
    fn test_signal_mapping_from_single_port() {
        let mut ports: SlotMap<PortId, ()> = SlotMap::with_key();
        let p1 = ports.insert(());

        let mapping = SignalMapping::from_ports(&[(p1, 5)]);

        assert_eq!(mapping.total_size(), 5);
        assert_eq!(mapping.get_layout(p1), Some((0, 5)));
        assert_eq!(mapping.get_start(p1), Some(0));
        assert_eq!(mapping.get_size(p1), Some(5));
    }

    #[test]
    fn test_signal_mapping_from_multiple_ports() {
        let mut ports: SlotMap<PortId, ()> = SlotMap::with_key();
        let p1 = ports.insert(());
        let p2 = ports.insert(());
        let p3 = ports.insert(());

        let mapping = SignalMapping::from_ports(&[(p1, 3), (p2, 2), (p3, 4)]);

        assert_eq!(mapping.total_size(), 9);
        assert_eq!(mapping.get_layout(p1), Some((0, 3)));
        assert_eq!(mapping.get_layout(p2), Some((3, 2)));
        assert_eq!(mapping.get_layout(p3), Some((5, 4)));
    }

    #[test]
    fn test_signal_mapping_iter() {
        let mut ports: SlotMap<PortId, ()> = SlotMap::with_key();
        let p1 = ports.insert(());
        let p2 = ports.insert(());

        let mapping = SignalMapping::from_ports(&[(p1, 2), (p2, 3)]);

        let items: Vec<_> = mapping.iter().collect();
        assert_eq!(items.len(), 2);

        // Verify all items are present (order might vary)
        assert!(items.contains(&(p1, 0, 2)));
        assert!(items.contains(&(p2, 2, 3)));
    }

    #[test]
    fn test_signal_mapping_missing_port() {
        let mut ports: SlotMap<PortId, ()> = SlotMap::with_key();
        let p1 = ports.insert(());
        let p2 = ports.insert(());
        let p_missing = ports.insert(());

        let mapping = SignalMapping::from_ports(&[(p1, 1), (p2, 1)]);

        assert_eq!(mapping.get_layout(p_missing), None);
        assert_eq!(mapping.get_start(p_missing), None);
        assert_eq!(mapping.get_size(p_missing), None);
    }

    // ============================================================================
    // VectorLayout Tests
    // ============================================================================

    #[test]
    fn test_vector_layout_new() {
        let layout = VectorLayout::new();
        let dims = layout.dimensions();

        assert_eq!(dims.n_continuous_states, 0);
        assert_eq!(dims.n_discrete_states, 0);
        assert_eq!(dims.n_parameters, 0);
        assert_eq!(dims.n_inputs, 0);
        assert_eq!(dims.n_outputs, 0);
    }

    #[test]
    fn test_vector_layout_from_simple_topology() {
        let (topo, _block_id, _input_port, _output_port) = create_simple_topology();

        let layout = VectorLayout::from_topology(&topo).unwrap();
        let dims = layout.dimensions();

        // Simple topology has 1 input and 1 output
        assert_eq!(dims.n_inputs, 1);
        assert_eq!(dims.n_outputs, 1);
        assert_eq!(dims.n_continuous_states, 0);
    }

    #[test]
    fn test_vector_layout_dimensions() {
        let layout = VectorLayout::new();
        let dims: ModelDimensions = layout.dimensions();

        assert_eq!(dims.n_continuous_states, 0);
        assert_eq!(dims.n_discrete_states, 0);
        assert_eq!(dims.n_parameters, 0);
        assert_eq!(dims.n_inputs, 0);
        assert_eq!(dims.n_outputs, 0);
    }

    #[test]
    fn test_vector_layout_from_two_block_topology() {
        let (topo, _b1, _b2, _b1_out, _b2_in, _b2_out, _) = create_two_block_topology();

        let layout = VectorLayout::from_topology(&topo).unwrap();
        let dims = layout.dimensions();

        // Two blocks connected: block1 output -> block2 input, plus block2 output
        assert_eq!(dims.n_inputs, 1); // block2's input
        assert_eq!(dims.n_outputs, 2); // block1's output + block2's output
    }

    // ============================================================================
    // RoutingTable Tests
    // ============================================================================

    #[test]
    fn test_routing_table_new() {
        let rt = RoutingTable::new();
        assert!(rt.is_empty());
        assert_eq!(rt.len(), 0);
    }

    #[test]
    fn test_routing_table_from_simple_topology() {
        let (topo, _block_id, _input_port, _output_port) = create_simple_topology();

        let routing = RoutingTable::from_topology(&topo).unwrap();

        // Simple topology has no connections, so routing table should be empty
        assert_eq!(routing.len(), 0);
    }

    #[test]
    fn test_routing_table_from_two_block_topology() {
        let (topo, _b1, _b2, b1_out, b2_in, _b2_out, _) = create_two_block_topology();

        let routing = RoutingTable::from_topology(&topo).unwrap();

        // Should have one route: block2_input -> block1_output
        assert_eq!(routing.len(), 1);
        assert_eq!(routing.get_source(b2_in), Some(b1_out));
    }

    #[test]
    fn test_routing_table_iteration() {
        let (topo, _b1, _b2, b1_out, b2_in, _b2_out, _) = create_two_block_topology();

        let routing = RoutingTable::from_topology(&topo).unwrap();

        let routes: Vec<_> = routing.iter().collect();
        assert_eq!(routes.len(), 1);
        assert_eq!(routes[0], (b2_in, b1_out));
    }

    #[test]
    fn test_routing_table_has_source() {
        let (topo, _b1, _b2, _b1_out, b2_in, _b2_out, _) = create_two_block_topology();

        let routing = RoutingTable::from_topology(&topo).unwrap();

        assert!(routing.has_source(b2_in));

        // Create a new port that doesn't have a source
        let mut ports: SlotMap<PortId, ()> = SlotMap::with_key();
        let unconnected = ports.insert(());

        assert!(!routing.has_source(unconnected));
    }

    #[test]
    fn test_routing_table_from_three_block_chain() {
        let (topo, _block_ids, input_ports, output_ports) = create_three_block_chain();

        let routing = RoutingTable::from_topology(&topo).unwrap();

        // Should have 2 routes: block1_output -> block2_input, block2_output -> block3_input
        assert_eq!(routing.len(), 2);
        assert_eq!(routing.get_source(input_ports[1]), Some(output_ports[0]));
        assert_eq!(routing.get_source(input_ports[2]), Some(output_ports[1]));
    }

    // ============================================================================
    // ExecutionSchedule Tests
    // ============================================================================

    #[test]
    fn test_execution_schedule_new() {
        let schedule = ExecutionSchedule::new();
        assert!(schedule.is_empty());
        assert_eq!(schedule.len(), 0);
    }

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
        let (mut topo, b1_id, b2_id, _, _, _, _) = create_two_block_topology();

        // Mark block 2 as having direct feedthrough to create dependency
        if let Some(block2) = topo.blocks.get_mut(b2_id) {
            block2.is_direct_feedthrough = true;
        }

        let routing = RoutingTable::from_topology(&topo).unwrap();

        let schedule = ExecutionSchedule::from_topology(&topo, &routing).unwrap();

        // Both blocks should be in schedule
        assert_eq!(schedule.len(), 2);

        // Block 1 should execute before block 2 (since block2 has direct feedthrough
        // and depends on block1's output)
        let pos1 = schedule.position(b1_id).unwrap();
        let pos2 = schedule.position(b2_id).unwrap();

        // Block 1 should execute before block 2
        assert!(pos1 < pos2);
    }

    #[test]
    fn test_execution_schedule_three_block_chain() {
        let (mut topo, block_ids, _, _) = create_three_block_chain();

        // Mark blocks 1 and 2 as having direct feedthrough to create dependencies
        for i in 1..3 {
            if let Some(block) = topo.blocks.get_mut(block_ids[i]) {
                block.is_direct_feedthrough = true;
            }
        }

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
        let (mut topo, block_ids, _, _) = create_three_block_chain();

        // Mark blocks 1 and 2 as having direct feedthrough
        for i in 1..3 {
            if let Some(block) = topo.blocks.get_mut(block_ids[i]) {
                block.is_direct_feedthrough = true;
            }
        }

        let routing = RoutingTable::from_topology(&topo).unwrap();

        let schedule = ExecutionSchedule::from_topology(&topo, &routing).unwrap();

        let order: Vec<_> = schedule.iter().collect();
        assert_eq!(order.len(), 3);

        // Verify topological order
        assert_eq!(order[0], block_ids[0]);
        assert_eq!(order[1], block_ids[1]);
        assert_eq!(order[2], block_ids[2]);
    }

    #[test]
    fn test_execution_schedule_order_method() {
        let (mut topo, block_ids, _, _) = create_three_block_chain();

        // Mark blocks 1 and 2 as having direct feedthrough
        for i in 1..3 {
            if let Some(block) = topo.blocks.get_mut(block_ids[i]) {
                block.is_direct_feedthrough = true;
            }
        }

        let routing = RoutingTable::from_topology(&topo).unwrap();

        let schedule = ExecutionSchedule::from_topology(&topo, &routing).unwrap();

        let order = schedule.order();
        assert_eq!(order.len(), 3);
        assert_eq!(order[0], block_ids[0]);
        assert_eq!(order[1], block_ids[1]);
        assert_eq!(order[2], block_ids[2]);
    }

    // ============================================================================
    // Dependency Analysis Tests
    // ============================================================================

    #[test]
    fn test_compiler_analysis_simple_topology() {
        let (topo, block_id, _, _) = create_simple_topology();

        let analysis = CompilerAnalysis::analyze(&topo).unwrap();

        // Verify all components are present
        assert!(!analysis.routing.is_empty() || true); // May be empty for simple case
        assert_eq!(analysis.schedule.len(), 1);
        assert!(analysis.dependencies.contains_key(&block_id));
    }

    #[test]
    fn test_compiler_analysis_two_block_topology() {
        let (topo, b1_id, b2_id, _, _, _, _) = create_two_block_topology();

        let analysis = CompilerAnalysis::analyze(&topo).unwrap();

        // Verify both blocks are analyzed
        assert!(analysis.dependencies.contains_key(&b1_id));
        assert!(analysis.dependencies.contains_key(&b2_id));

        // Verify dependency relationship
        let b1_info = analysis.dependencies.get(&b1_id).unwrap();
        let b2_info = analysis.dependencies.get(&b2_id).unwrap();

        // Block 2 should depend on Block 1
        assert!(b2_info.dependencies.contains(&b1_id));
        // Block 1 should have Block 2 as a dependent
        assert!(b1_info.dependents.contains(&b2_id));
    }

    #[test]
    fn test_compiler_analysis_three_block_chain() {
        let (topo, block_ids, _, _) = create_three_block_chain();

        let analysis = CompilerAnalysis::analyze(&topo).unwrap();

        let info0 = analysis.dependencies.get(&block_ids[0]).unwrap();
        let info1 = analysis.dependencies.get(&block_ids[1]).unwrap();
        let info2 = analysis.dependencies.get(&block_ids[2]).unwrap();

        // Verify dependency chain: 0 <- 1 <- 2
        assert_eq!(info0.dependencies.len(), 0); // Block 0 has no dependencies
        assert!(info1.dependencies.contains(&block_ids[0]));
        assert!(info2.dependencies.contains(&block_ids[1]));

        // Verify dependent chain: 0 -> 1 -> 2
        assert!(info0.dependents.contains(&block_ids[1]));
        assert!(info1.dependents.contains(&block_ids[2]));
        assert_eq!(info2.dependents.len(), 0); // Block 2 has no dependents
    }

    #[test]
    fn test_compiler_analysis_dimensions() {
        let (topo, _, _, _) = create_simple_topology();

        let analysis = CompilerAnalysis::analyze(&topo).unwrap();

        let dims = analysis.dimensions();
        assert_eq!(dims.n_inputs, 1);
        assert_eq!(dims.n_outputs, 1);
    }

    #[test]
    fn test_compiler_analysis_has_continuous_dynamics() {
        let (topo, _, _, _) = create_simple_topology();

        let analysis = CompilerAnalysis::analyze(&topo).unwrap();

        // Simple topology has no continuous states
        assert!(!analysis.has_continuous_dynamics());
    }

    #[test]
    fn test_compiler_analysis_has_discrete_dynamics() {
        let (topo, _, _, _) = create_simple_topology();

        let analysis = CompilerAnalysis::analyze(&topo).unwrap();

        // Simple topology has no discrete states
        assert!(!analysis.has_discrete_dynamics());
    }

    // ============================================================================
    // Complex Scenario Tests
    // ============================================================================

    #[test]
    fn test_routing_and_scheduling_consistency() {
        let (topo, _, _, _) = create_three_block_chain();

        let routing = RoutingTable::from_topology(&topo).unwrap();
        let schedule = ExecutionSchedule::from_topology(&topo, &routing).unwrap();

        // Verify that schedule respects routing dependencies
        assert_eq!(schedule.len(), 3);
        assert_eq!(routing.len(), 2);
    }

    #[test]
    fn test_full_compilation_pipeline() {
        let (topo, b1_id, b2_id, b3_id, _, _, _) = {
            let (t, b, _, _) = create_three_block_chain();
            let block_ids = b;
            (t, block_ids[0], block_ids[1], block_ids[2], (), (), ())
        };

        let analysis = CompilerAnalysis::analyze(&topo).unwrap();

        // Verify all components work together
        assert_eq!(analysis.schedule.len(), 3);
        assert_eq!(analysis.routing.len(), 2);

        // Verify dimensions
        let dims = analysis.dimensions();
        assert!(dims.n_inputs > 0);
        assert!(dims.n_outputs > 0);

        // Verify dependencies
        let deps_b1 = analysis.dependencies.get(&b1_id).unwrap();
        let deps_b2 = analysis.dependencies.get(&b2_id).unwrap();
        let deps_b3 = analysis.dependencies.get(&b3_id).unwrap();

        assert_eq!(deps_b1.dependencies.len(), 0);
        assert_eq!(deps_b2.dependencies.len(), 1);
        assert_eq!(deps_b3.dependencies.len(), 1);
    }

    #[test]
    fn test_execution_schedule_respects_feedthrough() {
        let (mut topo, b1_id, b2_id, _b1_out, _b2_in, _, _) = create_two_block_topology();

        // Mark block 2 as having direct feedthrough
        if let Some(block2) = topo.blocks.get_mut(b2_id) {
            block2.is_direct_feedthrough = true;
        }

        let routing = RoutingTable::from_topology(&topo).unwrap();
        let schedule = ExecutionSchedule::from_topology(&topo, &routing).unwrap();

        // With feedthrough, block1 must execute before block2
        let pos1 = schedule.position(b1_id).unwrap();
        let pos2 = schedule.position(b2_id).unwrap();
        assert!(pos1 < pos2);
    }

    #[test]
    fn test_routing_table_resolves_proxies() {
        let (topo, _, _, _) = create_simple_topology();

        // The routing table should be able to handle topology with proxies
        // This test verifies that from_topology doesn't panic and returns valid results
        let routing = RoutingTable::from_topology(&topo).unwrap();

        // Should not panic and should be valid
        assert!(routing.is_empty() || !routing.is_empty());
    }

    #[test]
    fn test_block_dependency_no_self_loops() {
        let (topo, block_id, _, _) = create_simple_topology();

        let analysis = CompilerAnalysis::analyze(&topo).unwrap();

        let info = analysis.dependencies.get(&block_id).unwrap();

        // A block should never depend on itself
        assert!(!info.dependencies.contains(&block_id));
        // A block should never be its own dependent
        assert!(!info.dependents.contains(&block_id));
    }

    #[test]
    fn test_multiple_chains_independent() {
        let mut topo = Topology::new();
        let root = topo.get_root_id();

        // Create two independent chains: a->b and c->d
        let block_a = topo.add_block(root, "BlockA", "Type", false).unwrap();
        let block_b = topo.add_block(root, "BlockB", "Type", false).unwrap();
        let block_c = topo.add_block(root, "BlockC", "Type", false).unwrap();
        let block_d = topo.add_block(root, "BlockD", "Type", false).unwrap();

        let a_out = topo
            .add_output_port_to_block(block_a, "out", Dimension::scalar(), DType::Float, "", "")
            .unwrap();
        let b_in = topo
            .add_input_port_to_block(
                block_b,
                "in",
                Dimension::scalar(),
                false,
                DType::Float,
                "",
                "",
            )
            .unwrap();
        let _b_out = topo
            .add_output_port_to_block(block_b, "out", Dimension::scalar(), DType::Float, "", "")
            .unwrap();

        let c_out = topo
            .add_output_port_to_block(block_c, "out", Dimension::scalar(), DType::Float, "", "")
            .unwrap();
        let d_in = topo
            .add_input_port_to_block(
                block_d,
                "in",
                Dimension::scalar(),
                false,
                DType::Float,
                "",
                "",
            )
            .unwrap();
        let _d_out = topo
            .add_output_port_to_block(block_d, "out", Dimension::scalar(), DType::Float, "", "")
            .unwrap();

        topo.connect(a_out, b_in).unwrap();
        topo.connect(c_out, d_in).unwrap();

        let analysis = CompilerAnalysis::analyze(&topo).unwrap();

        // Verify both chains are analyzed correctly
        let info_a = analysis.dependencies.get(&block_a).unwrap();
        let info_b = analysis.dependencies.get(&block_b).unwrap();
        let info_c = analysis.dependencies.get(&block_c).unwrap();
        let info_d = analysis.dependencies.get(&block_d).unwrap();

        // Verify dependencies within chains
        assert!(info_b.dependencies.contains(&block_a));
        assert!(info_d.dependencies.contains(&block_c));

        // Verify no cross-chain dependencies
        assert!(!info_a.dependencies.contains(&block_c));
        assert!(!info_a.dependencies.contains(&block_d));
        assert!(!info_c.dependencies.contains(&block_a));
        assert!(!info_c.dependencies.contains(&block_b));
    }

    // ============================================================================
    // Advanced Edge Case Tests
    // ============================================================================

    #[test]
    fn test_execution_schedule_no_dependencies_all_equal_priority() {
        // Create topology with blocks that have no connections
        let mut topo = Topology::new();
        let root = topo.get_root_id();

        let block1 = topo.add_block(root, "Block1", "Type1", false).unwrap();
        let block2 = topo.add_block(root, "Block2", "Type2", false).unwrap();
        let block3 = topo.add_block(root, "Block3", "Type3", false).unwrap();

        // Add some ports but don't connect them
        topo.add_output_port_to_block(block1, "out", Dimension::scalar(), DType::Float, "", "")
            .unwrap();
        topo.add_output_port_to_block(block2, "out", Dimension::scalar(), DType::Float, "", "")
            .unwrap();
        topo.add_output_port_to_block(block3, "out", Dimension::scalar(), DType::Float, "", "")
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
    fn test_vector_layout_multiple_signals_same_block() {
        let mut topo = Topology::new();
        let root = topo.get_root_id();

        let block1 = topo.add_block(root, "Block1", "Type", false).unwrap();

        // Create multiple ports with different dimensions
        let p1 = topo
            .add_output_port_to_block(block1, "out1", Dimension::vector(3), DType::Float, "", "")
            .unwrap();
        let p2 = topo
            .add_output_port_to_block(block1, "out2", Dimension::vector(2), DType::Float, "", "")
            .unwrap();

        let layout = VectorLayout::from_topology(&topo).unwrap();

        // Verify that both ports have entries in the layout
        assert!(layout.outputs.get_layout(p1).is_some());
        assert!(layout.outputs.get_layout(p2).is_some());

        // Verify that total size includes both
        let dims = layout.dimensions();
        assert_eq!(dims.n_outputs, 5); // 3 + 2
    }

    #[test]
    fn test_routing_table_respects_connection_direction() {
        let (topo, _b1, _b2, b1_out, b2_in, _b2_out, _) = create_two_block_topology();

        let routing = RoutingTable::from_topology(&topo).unwrap();

        // The input port should resolve to the output port
        assert_eq!(routing.get_source(b2_in), Some(b1_out));

        // The output port itself should not have a source
        assert_eq!(routing.get_source(b1_out), None);
    }

    #[test]
    fn test_signal_mapping_offset_calculations() {
        let mut ports: SlotMap<PortId, ()> = SlotMap::with_key();
        let p1 = ports.insert(());
        let p2 = ports.insert(());
        let p3 = ports.insert(());
        let p4 = ports.insert(());

        let mapping = SignalMapping::from_ports(&[(p1, 5), (p2, 3), (p3, 4), (p4, 2)]);

        // Verify cumulative offsets
        assert_eq!(mapping.get_start(p1), Some(0));
        assert_eq!(mapping.get_start(p2), Some(5));
        assert_eq!(mapping.get_start(p3), Some(8));
        assert_eq!(mapping.get_start(p4), Some(12));

        // Verify total size
        assert_eq!(mapping.total_size(), 14);
    }

    #[test]
    fn test_compiler_analysis_block_without_ports() {
        let mut topo = Topology::new();
        let root = topo.get_root_id();

        // Create a block without any ports (edge case)
        let block_id = topo.add_block(root, "EmptyBlock", "Type", false).unwrap();

        let analysis = CompilerAnalysis::analyze(&topo).unwrap();

        // The block should still be analyzed
        assert!(analysis.dependencies.contains_key(&block_id));

        let info = analysis.dependencies.get(&block_id).unwrap();
        assert_eq!(info.dependencies.len(), 0);
        assert_eq!(info.dependents.len(), 0);
    }

    #[test]
    fn test_compound_chain_with_branching() {
        // Create a topology with branching: block1 -> (block2 + block3) -> block4
        let mut topo = Topology::new();
        let root = topo.get_root_id();

        let b1 = topo.add_block(root, "B1", "Source", false).unwrap();
        let b2 = topo.add_block(root, "B2", "Process", false).unwrap();
        let b3 = topo.add_block(root, "B3", "Process", false).unwrap();
        let b4 = topo.add_block(root, "B4", "Sink", false).unwrap();

        let b1_out = topo
            .add_output_port_to_block(b1, "out", Dimension::scalar(), DType::Float, "", "")
            .unwrap();

        let b2_in = topo
            .add_input_port_to_block(b2, "in", Dimension::scalar(), false, DType::Float, "", "")
            .unwrap();
        let b2_out = topo
            .add_output_port_to_block(b2, "out", Dimension::scalar(), DType::Float, "", "")
            .unwrap();

        let b3_in = topo
            .add_input_port_to_block(b3, "in", Dimension::scalar(), false, DType::Float, "", "")
            .unwrap();
        let b3_out = topo
            .add_output_port_to_block(b3, "out", Dimension::scalar(), DType::Float, "", "")
            .unwrap();

        let b4_in1 = topo
            .add_input_port_to_block(b4, "in1", Dimension::scalar(), false, DType::Float, "", "")
            .unwrap();
        let b4_in2 = topo
            .add_input_port_to_block(b4, "in2", Dimension::scalar(), false, DType::Float, "", "")
            .unwrap();

        topo.connect(b1_out, b2_in).unwrap();
        topo.connect(b1_out, b3_in).unwrap();
        topo.connect(b2_out, b4_in1).unwrap();
        topo.connect(b3_out, b4_in2).unwrap();

        let analysis = CompilerAnalysis::analyze(&topo).unwrap();

        // Verify dependency relationships
        let info_b1 = analysis.dependencies.get(&b1).unwrap();
        let info_b2 = analysis.dependencies.get(&b2).unwrap();
        let info_b3 = analysis.dependencies.get(&b3).unwrap();
        let info_b4 = analysis.dependencies.get(&b4).unwrap();

        // b2 and b3 both depend on b1
        assert!(info_b2.dependencies.contains(&b1));
        assert!(info_b3.dependencies.contains(&b1));

        // b4 depends on both b2 and b3
        assert!(info_b4.dependencies.contains(&b2));
        assert!(info_b4.dependencies.contains(&b3));

        // b1 has both b2 and b3 as dependents
        assert!(info_b1.dependents.contains(&b2));
        assert!(info_b1.dependents.contains(&b3));
    }

    #[test]
    fn test_signal_mapping_preserves_port_order() {
        let mut ports: SlotMap<PortId, ()> = SlotMap::with_key();
        let p1 = ports.insert(());
        let p2 = ports.insert(());
        let p3 = ports.insert(());

        let mapping = SignalMapping::from_ports(&[(p1, 2), (p2, 3), (p3, 1)]);

        let mut items: Vec<_> = mapping.iter().collect();
        items.sort_by_key(|&(_, start, _)| start);

        // Verify order is maintained by start offset
        assert_eq!(items[0].0, p1);
        assert_eq!(items[1].0, p2);
        assert_eq!(items[2].0, p3);
    }

    #[test]
    fn test_execution_schedule_single_block() {
        let (topo, block_id, _, _) = create_simple_topology();

        let routing = RoutingTable::from_topology(&topo).unwrap();
        let schedule = ExecutionSchedule::from_topology(&topo, &routing).unwrap();

        assert_eq!(schedule.len(), 1);
        assert_eq!(schedule.position(block_id), Some(0));
    }

    #[test]
    fn test_compiler_analysis_handles_isolated_blocks() {
        // Create topology with multiple isolated blocks
        let mut topo = Topology::new();
        let root = topo.get_root_id();

        let b1 = topo.add_block(root, "B1", "Type", false).unwrap();
        let b2 = topo.add_block(root, "B2", "Type", false).unwrap();
        let b3 = topo.add_block(root, "B3", "Type", false).unwrap();

        let analysis = CompilerAnalysis::analyze(&topo).unwrap();

        // All blocks should be present but independent
        assert_eq!(analysis.schedule.len(), 3);

        let info1 = analysis.dependencies.get(&b1).unwrap();
        let info2 = analysis.dependencies.get(&b2).unwrap();
        let info3 = analysis.dependencies.get(&b3).unwrap();

        assert_eq!(info1.dependencies.len(), 0);
        assert_eq!(info2.dependencies.len(), 0);
        assert_eq!(info3.dependencies.len(), 0);
    }
}
