use std::collections::HashMap;

use crate::core::ids::PortId;
use crate::core::topology::Topology;
use crate::error::FlyRulerError;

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
    /// Create a new empty signal mapping.
    pub fn new() -> Self {
        Self {
            port_layout: HashMap::new(),
            total_size: 0,
        }
    }

    /// Build signal mapping from a list of ports with their sizes.
    pub fn from_ports(ports: &[(PortId, usize)]) -> Self {
        let mut port_layout = HashMap::new();
        let mut offset = 0;

        for &(port_id, size) in ports {
            port_layout.insert(port_id, (offset, size));
            offset += size;
        }

        Self {
            port_layout,
            total_size: offset,
        }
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
    pub fn iter(&self) -> impl Iterator<Item = (PortId, usize, usize)> + '_ {
        self.port_layout
            .iter()
            .map(|(&k, &(start, size))| (k, start, size))
    }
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
    /// Create a new empty vector layout.
    pub fn new() -> Self {
        Self::default()
    }

    /// Build vector layout from topology.
    pub fn from_topology(topo: &Topology) -> Result<Self, FlyRulerError> {
        let mut continuous_states_ports = Vec::new();
        let mut discrete_states_ports = Vec::new();
        let mut parameter_ports = Vec::new();
        let mut input_ports = Vec::new();
        let mut output_ports = Vec::new();

        // Collect ports from all blocks
        for (_block_id, block) in topo.blocks.iter() {
            // Continuous states
            for &port_id in &block.continuous_states {
                if let Some(port) = topo.ports.get(port_id) {
                    let size = port.dim.num_elements();
                    continuous_states_ports.push((port_id, size));
                }
            }

            // Discrete states
            for &port_id in &block.discrete_states {
                if let Some(port) = topo.ports.get(port_id) {
                    let size = port.dim.num_elements();
                    discrete_states_ports.push((port_id, size));
                }
            }

            // Parameters
            for &port_id in &block.parameters {
                if let Some(port) = topo.ports.get(port_id) {
                    let size = port.dim.num_elements();
                    parameter_ports.push((port_id, size));
                }
            }

            // Inputs
            for &port_id in &block.inputs {
                if let Some(port) = topo.ports.get(port_id) {
                    let size = port.dim.num_elements();
                    input_ports.push((port_id, size));
                }
            }

            // Outputs
            for &port_id in &block.outputs {
                if let Some(port) = topo.ports.get(port_id) {
                    let size = port.dim.num_elements();
                    output_ports.push((port_id, size));
                }
            }
        }

        // Also collect top-level system inputs/outputs
        // These are SystemProxy ports that connect to external world

        Ok(Self {
            continuous_states: SignalMapping::from_ports(&continuous_states_ports),
            discrete_states: SignalMapping::from_ports(&discrete_states_ports),
            parameters: SignalMapping::from_ports(&parameter_ports),
            inputs: SignalMapping::from_ports(&input_ports),
            outputs: SignalMapping::from_ports(&output_ports),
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

#[cfg(test)]
mod tests {
    use super::*;
    use slotmap::SlotMap;

    #[test]
    fn test_signal_mapping_from_ports() {
        // Create some test port IDs
        let mut ports: SlotMap<PortId, ()> = SlotMap::with_key();
        let p1 = ports.insert(());
        let p2 = ports.insert(());
        let p3 = ports.insert(());

        let mapping = SignalMapping::from_ports(&[(p1, 3), (p2, 2), (p3, 1)]);

        assert_eq!(mapping.total_size(), 6);
        assert_eq!(mapping.get_layout(p1), Some((0, 3)));
        assert_eq!(mapping.get_layout(p2), Some((3, 2)));
        assert_eq!(mapping.get_layout(p3), Some((5, 1)));
    }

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
}
