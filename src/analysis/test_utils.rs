use crate::model::types::{DType, Dimension};
use crate::model::{BlockId, PortId, Topology};

// ============================================================================
// Helper Functions for Test Setup
// ============================================================================

/// Create a simple topology with a single block for testing
pub(crate) fn create_simple_topology() -> (Topology, BlockId, PortId, PortId) {
    let mut topo = Topology::new();
    let root = topo.get_root_id();

    let block_id = topo.add_block(root, "TestBlock").unwrap();

    let input_port = topo
        .add_input_to_block(
            block_id,
            "input",
            Dimension::Scalar(),
            DType::Float,
            "Test input",
            "",
        )
        .unwrap();

    let output_port = topo
        .add_output_to_block(
            block_id,
            "output",
            Dimension::Scalar(),
            DType::Float,
            "Test output",
            "",
            false,
        )
        .unwrap();

    let sys_input = topo
        .add_input_to_system(
            root,
            "input",
            Dimension::Scalar(),
            DType::Float,
            "Test system input",
            "",
        )
        .unwrap();
    let sys_output = topo
        .add_output_to_system(
            root,
            "output",
            Dimension::Scalar(),
            DType::Float,
            "Test system output",
            "",
        )
        .unwrap();
    topo.connect(sys_input, input_port).unwrap();
    topo.connect(output_port, sys_output).unwrap();

    (topo, block_id, input_port, output_port)
}

/// Create a topology with two connected blocks
pub(crate) fn create_two_block_topology()
-> (Topology, BlockId, BlockId, PortId, PortId, PortId, PortId) {
    let mut topo = Topology::new();
    let root = topo.get_root_id();

    // Create two blocks
    let block1_id = topo.add_block(root, "Block1").unwrap();
    let block2_id = topo.add_block(root, "Block2").unwrap();

    // Add ports to block1 (output)
    let block1_output = topo
        .add_output_to_block(
            block1_id,
            "output",
            Dimension::Scalar(),
            DType::Float,
            "Output from block 1",
            "",
            true,
        )
        .unwrap();

    // Add ports to block2 (input and output)
    let block2_input = topo
        .add_input_to_block(
            block2_id,
            "input",
            Dimension::Scalar(),
            DType::Float,
            "Input to block 2",
            "",
        )
        .unwrap();

    let block2_output = topo
        .add_output_to_block(
            block2_id,
            "output",
            Dimension::Scalar(),
            DType::Float,
            "Output from block 2",
            "",
            false,
        )
        .unwrap();

    // Connect block1's output to block2's input
    topo.connect(block1_output, block2_input).unwrap();

    let sys_output = topo
        .add_output_to_system(
            root,
            "output",
            Dimension::Scalar(),
            DType::Float,
            "System output",
            "",
        )
        .unwrap();
    topo.connect(block2_output, sys_output).unwrap();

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
        let block_id = topo.add_block(root, &format!("Block{}", i)).unwrap();
        block_ids.push(block_id);

        let input_port = topo
            .add_input_to_block(block_id, "input", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();

        let output_port = topo
            .add_output_to_block(
                block_id,
                "output",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
                true,
            )
            .unwrap();

        input_ports.push(input_port);
        output_ports.push(output_port);
    }

    // Connect blocks: 0 -> 1 -> 2
    topo.connect(output_ports[0], input_ports[1]).unwrap();
    topo.connect(output_ports[1], input_ports[2]).unwrap();

    let sys_input = topo
        .add_input_to_system(
            root,
            "input",
            Dimension::Scalar(),
            DType::Float,
            "System input",
            "",
        )
        .unwrap();
    let sys_output = topo
        .add_output_to_system(
            root,
            "output",
            Dimension::Scalar(),
            DType::Float,
            "System output",
            "",
        )
        .unwrap();
    topo.connect(sys_input, input_ports[0]).unwrap();
    topo.connect(output_ports[2], sys_output).unwrap();

    (topo, block_ids, input_ports, output_ports)
}
