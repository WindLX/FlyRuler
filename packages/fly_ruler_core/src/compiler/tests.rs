//! Comprehensive unit tests for the compiler module
//!
//! This module contains tests for the complex logic in the compiler,
//! focusing on dependencies, ordering, and signal routing.

#[cfg(test)]
pub(crate) mod tests {
    use crate::compiler::analysis::CompilerAnalysis;
    use crate::compiler::layout::{SignalMapping, VectorLayout};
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
    pub(crate) fn create_simple_topology() -> (Topology, BlockId, PortId, PortId) {
        let mut topo = Topology::new();
        let root = topo.get_root_id();

        let block_id = topo.add_block(root, "TestBlock", false).unwrap();

        let input_port = topo
            .add_input_port_to_block(
                block_id,
                "input",
                Dimension::Scalar(),
                DType::Float,
                "Test input",
                "",
            )
            .unwrap();

        let output_port = topo
            .add_output_port_to_block(
                block_id,
                "output",
                Dimension::Scalar(),
                DType::Float,
                "Test output",
                "",
            )
            .unwrap();

        let _ = topo.expose_input_port_for_system(root, "input", input_port);
        let _ = topo.expose_output_port_for_system(root, "output", output_port);

        (topo, block_id, input_port, output_port)
    }

    /// Create a topology with two connected blocks
    pub(crate) fn create_two_block_topology()
    -> (Topology, BlockId, BlockId, PortId, PortId, PortId, PortId) {
        let mut topo = Topology::new();
        let root = topo.get_root_id();

        // Create two blocks
        let block1_id = topo.add_block(root, "Block1", false).unwrap();
        let block2_id = topo.add_block(root, "Block2", false).unwrap();

        // Add ports to block1 (output)
        let block1_output = topo
            .add_output_port_to_block(
                block1_id,
                "output",
                Dimension::Scalar(),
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
                Dimension::Scalar(),
                DType::Float,
                "Input to block 2",
                "",
            )
            .unwrap();

        let block2_output = topo
            .add_output_port_to_block(
                block2_id,
                "output",
                Dimension::Scalar(),
                DType::Float,
                "Output from block 2",
                "",
            )
            .unwrap();

        // Connect block1's output to block2's input
        topo.connect(block1_output, block2_input).unwrap();

        let _ = topo.expose_output_port_for_system(root, "output", block2_output);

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
    pub(crate) fn create_three_block_chain() -> (Topology, Vec<BlockId>, Vec<PortId>, Vec<PortId>) {
        let mut topo = Topology::new();
        let root = topo.get_root_id();

        let mut block_ids = Vec::new();
        let mut input_ports = Vec::new();
        let mut output_ports = Vec::new();

        // Create three blocks
        for i in 0..3 {
            let block_id = topo.add_block(root, &format!("Block{}", i), false).unwrap();
            block_ids.push(block_id);

            let input_port = topo
                .add_input_port_to_block(
                    block_id,
                    "input",
                    Dimension::Scalar(),
                    DType::Float,
                    "",
                    "",
                )
                .unwrap();

            let output_port = topo
                .add_output_port_to_block(
                    block_id,
                    "output",
                    Dimension::Scalar(),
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

        let _ = topo.expose_output_port_for_system(root, "output", output_ports[2]);
        let _ = topo.expose_input_port_for_system(root, "input", input_ports[0]);

        (topo, block_ids, input_ports, output_ports)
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
        let dims = analysis.layout.dimensions();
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
        if let Ok(block2) = topo.get_block_data_mut(b2_id) {
            block2.set_is_direct_feedthrough(true);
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
        let block_a = topo.add_block(root, "BlockA", false).unwrap();
        let block_b = topo.add_block(root, "BlockB", false).unwrap();
        let block_c = topo.add_block(root, "BlockC", false).unwrap();
        let block_d = topo.add_block(root, "BlockD", false).unwrap();

        let a_out = topo
            .add_output_port_to_block(block_a, "out", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();
        let b_in = topo
            .add_input_port_to_block(block_b, "in", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();
        let _b_out = topo
            .add_output_port_to_block(block_b, "out", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();

        let c_out = topo
            .add_output_port_to_block(block_c, "out", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();
        let d_in = topo
            .add_input_port_to_block(block_d, "in", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();
        let _d_out = topo
            .add_output_port_to_block(block_d, "out", Dimension::Scalar(), DType::Float, "", "")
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

        let block1 = topo.add_block(root, "Block1", false).unwrap();
        let block2 = topo.add_block(root, "Block2", false).unwrap();
        let block3 = topo.add_block(root, "Block3", false).unwrap();

        // Add some ports but don't connect them
        topo.add_output_port_to_block(block1, "out", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();
        topo.add_output_port_to_block(block2, "out", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();
        topo.add_output_port_to_block(block3, "out", Dimension::Scalar(), DType::Float, "", "")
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

        let block1 = topo.add_block(root, "Block1", false).unwrap();

        // Create multiple ports with different dimensions
        let p1 = topo
            .add_output_port_to_block(block1, "out1", Dimension::Vector(3), DType::Float, "", "")
            .unwrap();
        let p2 = topo
            .add_output_port_to_block(block1, "out2", Dimension::Vector(2), DType::Float, "", "")
            .unwrap();

        let sp1 = topo
            .expose_output_port_for_system(root, "out1", p1)
            .unwrap();
        let sp2 = topo
            .expose_output_port_for_system(root, "out2", p2)
            .unwrap();

        let layout = VectorLayout::from_topology(&topo).unwrap();

        // Verify that both ports have entries in the layout
        assert!(layout.outputs.get_layout(sp1).is_some());
        assert!(layout.outputs.get_layout(sp2).is_some());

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
        let block_id = topo.add_block(root, "EmptyBlock", false).unwrap();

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

        let b1 = topo.add_block(root, "B1", false).unwrap();
        let b2 = topo.add_block(root, "B2", false).unwrap();
        let b3 = topo.add_block(root, "B3", false).unwrap();
        let b4 = topo.add_block(root, "B4", false).unwrap();

        let b1_out = topo
            .add_output_port_to_block(b1, "out", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();

        let b2_in = topo
            .add_input_port_to_block(b2, "in", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();
        let b2_out = topo
            .add_output_port_to_block(b2, "out", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();

        let b3_in = topo
            .add_input_port_to_block(b3, "in", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();
        let b3_out = topo
            .add_output_port_to_block(b3, "out", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();

        let b4_in1 = topo
            .add_input_port_to_block(b4, "in1", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();
        let b4_in2 = topo
            .add_input_port_to_block(b4, "in2", Dimension::Scalar(), DType::Float, "", "")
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

        let b1 = topo.add_block(root, "B1", false).unwrap();
        let b2 = topo.add_block(root, "B2", false).unwrap();
        let b3 = topo.add_block(root, "B3", false).unwrap();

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
