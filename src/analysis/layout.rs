use std::collections::HashMap;

use crate::error::FlyRulerResult;
use crate::model::{PortId, Topology};

/// Maps port IDs to indices in flat signal vectors.
///
/// This is used to manage the layout of state vectors, input vectors,
/// output vectors, etc. for efficient computation.
#[derive(Debug, Clone, Default)]
pub struct SignalMapping {
    /// Map from port ID to (start_index, size)
    port_layout: HashMap<PortId, (usize, usize)>,
    /// Total size of the flat vector
    total_size: usize,
}

impl SignalMapping {
    pub fn from_ports_iter(ports: impl Iterator<Item = (PortId, usize)>) -> Self {
        let (port_layout, offset) = ports.fold(
            (HashMap::new(), 0),
            |(mut layout, mut offset), (port_id, size)| {
                layout.insert(port_id, (offset, size));
                offset += size;
                (layout, offset)
            },
        );

        Self {
            port_layout,
            total_size: offset,
        }
    }

    /// Build signal mapping from a list of ports with their sizes.
    pub fn from_ports(ports: &[(PortId, usize)]) -> Self {
        Self::from_ports_iter(ports.iter().copied())
    }

    /// Get the (start_index, size) for a port.
    pub fn get_layout(&self, port: PortId) -> Option<(usize, usize)> {
        self.port_layout.get(&port).copied()
    }

    /// Get the start index for a port.
    pub fn get_start(&self, port: PortId) -> Option<usize> {
        self.port_layout.get(&port).map(|(start, _)| *start)
    }

    /// Get the size for a port.
    pub fn get_size(&self, port: PortId) -> Option<usize> {
        self.port_layout.get(&port).map(|(_, size)| *size)
    }

    /// Total size of the flat vector.
    pub fn total_size(&self) -> usize {
        self.total_size
    }

    /// Iterate over all (port_id, start, size) tuples.
    pub fn iter(&self) -> impl Iterator<Item = (PortId, usize, usize)> {
        self.port_layout
            .iter()
            .map(|(&k, &(start, size))| (k, start, size))
    }
}

/// Dimensions of a compiled model.
#[derive(Debug, Clone, Default)]
pub struct ModelDimensions {
    /// Number of continuous states (x)
    pub n_continuous_states: usize,
    /// Number of discrete states (z)
    pub n_discrete_states: usize,
    /// Number of parameters (p)
    pub n_parameters: usize,
    /// Number of inputs (u)
    pub n_inputs: usize,
    /// Number of outputs (y)
    pub n_outputs: usize,
}

/// Manages the layout of various signal vectors in the compiled model.
#[derive(Debug, Clone, Default)]
pub struct VectorLayout {
    /// Continuous state vector layout: x
    pub continuous_states: SignalMapping,
    /// Discrete state vector layout: z
    pub discrete_states: SignalMapping,
    /// Parameter vector layout: p
    pub parameters: SignalMapping,
    /// Input vector layout: u
    pub inputs: SignalMapping,
    /// Output vector layout: y
    pub outputs: SignalMapping,
}

impl VectorLayout {
    /// Build vector layout from topology.
    pub fn from_topology(topo: &Topology) -> FlyRulerResult<Self> {
        let sorted_block_ids = topo.sorted_block_ids();

        let mut continuous_states_ports = Vec::new();
        let mut discrete_states_ports = Vec::new();
        let mut parameter_ports = Vec::new();

        // Collect ports from all blocks
        for block_id in sorted_block_ids {
            let block = topo.get_block_data(block_id)?;

            // Collect continuous states, discrete states, and parameters using iterators
            continuous_states_ports.extend(block.iter_continuous_states().filter_map(|&port_id| {
                topo.get_port_data(port_id)
                    .ok()
                    .map(|port| (port_id, port.dim().num_elements()))
            }));

            discrete_states_ports.extend(block.iter_discrete_states().filter_map(|&port_id| {
                topo.get_port_data(port_id)
                    .ok()
                    .map(|port| (port_id, port.dim().num_elements()))
            }));

            parameter_ports.extend(block.iter_parameters().filter_map(|&port_id| {
                topo.get_port_data(port_id)
                    .ok()
                    .map(|port| (port_id, port.dim().num_elements()))
            }));
        }

        // Also collect top-level system inputs/outputs
        // These are SystemProxy ports that connect to external world
        let root_system = topo.get_root_system()?;
        let inputs = SignalMapping::from_ports_iter(root_system.iter_inputs().filter_map(
            |(_, &port_id)| {
                topo.get_port_data(port_id).ok().map(|port| {
                    let size = port.dim().num_elements();
                    (port_id, size)
                })
            },
        ));

        let outputs = SignalMapping::from_ports_iter(root_system.iter_outputs().filter_map(
            |(_, &port_id)| {
                topo.get_port_data(port_id).ok().map(|port| {
                    let size = port.dim().num_elements();
                    (port_id, size)
                })
            },
        ));

        Ok(Self {
            continuous_states: SignalMapping::from_ports(&continuous_states_ports),
            discrete_states: SignalMapping::from_ports(&discrete_states_ports),
            parameters: SignalMapping::from_ports(&parameter_ports),
            inputs,
            outputs,
        })
    }

    /// Get dimension info for the model.
    pub fn dimensions(&self) -> ModelDimensions {
        ModelDimensions {
            n_continuous_states: self.continuous_states.total_size(),
            n_discrete_states: self.discrete_states.total_size(),
            n_parameters: self.parameters.total_size(),
            n_inputs: self.inputs.total_size(),
            n_outputs: self.outputs.total_size(),
        }
    }

    /// Check if the model has any continuous states.
    pub fn has_continuous_dynamics(&self) -> bool {
        self.continuous_states.total_size() > 0
    }

    /// Check if the model has any discrete states.
    pub fn has_discrete_dynamics(&self) -> bool {
        self.discrete_states.total_size() > 0
    }
}

#[cfg(test)]
mod tests {
    use slotmap::SlotMap;

    use crate::analysis::test_utils::{create_simple_topology, create_two_block_topology};
    use crate::analysis::{ModelDimensions, SignalMapping, VectorLayout};
    use crate::model::types::{DType, Dimension};
    use crate::model::{PortId, Topology};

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

    #[test]
    fn test_vector_layout_new() {
        let layout = VectorLayout::default();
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
        let layout = VectorLayout::default();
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

        // Two blocks connected: system input: None, system output: block2's output
        assert_eq!(dims.n_inputs, 0); // No exposed inputs
        assert_eq!(dims.n_outputs, 1); // block2's output
    }

    #[test]
    fn test_compiler_analysis_dimensions() {
        let (topo, _, _, _) = create_simple_topology();

        let layout = VectorLayout::from_topology(&topo).unwrap();

        let dims = layout.dimensions();
        assert_eq!(dims.n_inputs, 1);
        assert_eq!(dims.n_outputs, 1);
    }

    #[test]
    fn test_compiler_analysis_has_continuous_dynamics() {
        let (topo, _, _, _) = create_simple_topology();

        let layout = VectorLayout::from_topology(&topo).unwrap();

        // Simple topology has no continuous states
        assert!(!layout.has_continuous_dynamics());
    }

    #[test]
    fn test_compiler_analysis_has_discrete_dynamics() {
        let (topo, _, _, _) = create_simple_topology();

        let layout = VectorLayout::from_topology(&topo).unwrap();

        // Simple topology has no discrete states
        assert!(!layout.has_discrete_dynamics());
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
}
