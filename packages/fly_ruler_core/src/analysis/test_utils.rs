use crate::model::types::{DType, Dimension};
use crate::model::{BlockId, PortId, Topology};

// ============================================================================
// Helper Functions for Test Setup
// ============================================================================

/// Create a simple topology with a single block for testing
pub(crate) fn create_simple_topology() -> (Topology, BlockId, PortId, PortId) {
    let mut topo = Topology::new();
    let root = topo.get_root_id();

    let block_id = topo.add_block(root, "TestBlock", false).unwrap();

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
        )
        .unwrap();

    let _ = topo.expose_input_for_system(root, "input", input_port);
    let _ = topo.expose_output_for_system(root, "output", output_port);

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
        .add_output_to_block(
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
        )
        .unwrap();

    // Connect block1's output to block2's input
    topo.connect(block1_output, block2_input).unwrap();

    let _ = topo.expose_output_for_system(root, "output", block2_output);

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
            )
            .unwrap();

        input_ports.push(input_port);
        output_ports.push(output_port);
    }

    // Connect blocks: 0 -> 1 -> 2
    topo.connect(output_ports[0], input_ports[1]).unwrap();
    topo.connect(output_ports[1], input_ports[2]).unwrap();

    let _ = topo.expose_output_for_system(root, "output", output_ports[2]);
    let _ = topo.expose_input_for_system(root, "input", input_ports[0]);

    (topo, block_ids, input_ports, output_ports)
}

/// Create a topology with states and parameters
pub(crate) fn create_topology_with_states() -> (Topology, BlockId, PortId, PortId, PortId) {
    let mut topo = Topology::new();
    let root = topo.get_root_id();

    let block_id = topo.add_block(root, "StateBlock", false).unwrap();

    let input_port = topo
        .add_input_to_block(
            block_id,
            "input",
            Dimension::Scalar(),
            DType::Float,
            "Input",
            "",
        )
        .unwrap();

    let state_port = topo
        .add_state_to_block(
            block_id,
            "state",
            Dimension::Vector(3),
            "Euclidean".into(),
            DType::Float,
            "Continuous state",
            "",
        )
        .unwrap();

    let param_port = topo
        .add_param_to_block(
            block_id,
            "gain",
            Dimension::Scalar(),
            DType::Float,
            "Gain parameter",
            "",
        )
        .unwrap();

    let output_port = topo
        .add_output_to_block(
            block_id,
            "output",
            Dimension::Scalar(),
            DType::Float,
            "Output",
            "",
        )
        .unwrap();

    let _ = topo.expose_input_for_system(root, "input", input_port);
    let _ = topo.expose_output_for_system(root, "output", output_port);

    (topo, block_id, state_port, param_port, output_port)
}

/// Create a topology with discrete states
pub(crate) fn create_topology_with_discrete_states() -> (Topology, BlockId, PortId, PortId, PortId)
{
    let mut topo = Topology::new();
    let root = topo.get_root_id();

    let block_id = topo.add_block(root, "DiscreteBlock", false).unwrap();

    let input_port = topo
        .add_input_to_block(
            block_id,
            "enable",
            Dimension::Scalar(),
            DType::Float,
            "Enable signal",
            "",
        )
        .unwrap();

    let dstate_port = topo
        .add_discrete_state_to_block(
            block_id,
            "counter",
            Dimension::Scalar(),
            DType::Float,
            "Counter state",
            "",
        )
        .unwrap();

    let output_port = topo
        .add_output_to_block(
            block_id,
            "count",
            Dimension::Scalar(),
            DType::Float,
            "Count output",
            "",
        )
        .unwrap();

    let _ = topo.expose_input_for_system(root, "enable", input_port);
    let _ = topo.expose_output_for_system(root, "count", output_port);

    (topo, block_id, dstate_port, input_port, output_port)
}

/// Create a complex topology with multiple blocks, states, and connections
pub(crate) fn create_complex_topology() -> (
    Topology,
    Vec<BlockId>,
    Vec<PortId>,
    Vec<PortId>,
    Vec<PortId>,
) {
    let mut topo = Topology::new();
    let root = topo.get_root_id();

    let mut block_ids = Vec::new();
    let mut state_ports = Vec::new();
    let mut param_ports = Vec::new();
    let mut output_ports = Vec::new();

    // Block 0: Input source with parameter
    let b0 = topo.add_block(root, "Source", false).unwrap();
    block_ids.push(b0);

    let p0 = topo
        .add_param_to_block(
            b0,
            "amplitude",
            Dimension::Scalar(),
            DType::Float,
            "Amplitude",
            "",
        )
        .unwrap();
    param_ports.push(p0);

    let o0 = topo
        .add_output_to_block(b0, "out", Dimension::Scalar(), DType::Float, "Output", "")
        .unwrap();
    output_ports.push(o0);

    // Block 1: Integrator with state
    let b1 = topo.add_block(root, "Integrator", false).unwrap();
    block_ids.push(b1);

    let i1 = topo
        .add_input_to_block(b1, "in", Dimension::Scalar(), DType::Float, "Input", "")
        .unwrap();

    let s1 = topo
        .add_state_to_block(
            b1,
            "x",
            Dimension::Scalar(),
            "Euclidean".into(),
            DType::Float,
            "State",
            "",
        )
        .unwrap();
    state_ports.push(s1);

    let o1 = topo
        .add_output_to_block(b1, "out", Dimension::Scalar(), DType::Float, "Output", "")
        .unwrap();
    output_ports.push(o1);

    // Block 2: Gain with parameter
    let b2 = topo.add_block(root, "Gain", true).unwrap();
    block_ids.push(b2);

    let i2 = topo
        .add_input_to_block(b2, "in", Dimension::Scalar(), DType::Float, "Input", "")
        .unwrap();

    let p2 = topo
        .add_param_to_block(b2, "K", Dimension::Scalar(), DType::Float, "Gain", "")
        .unwrap();
    param_ports.push(p2);

    let o2 = topo
        .add_output_to_block(b2, "out", Dimension::Scalar(), DType::Float, "Output", "")
        .unwrap();
    output_ports.push(o2);

    // Connect blocks: Source -> Integrator -> Gain
    topo.connect(o0, i1).unwrap();
    topo.connect(o1, i2).unwrap();

    // Expose system output
    let _ = topo.expose_output_for_system(root, "output", o2);

    (topo, block_ids, state_ports, param_ports, output_ports)
}
