use std::collections::HashMap;

use crate::error::{FlyRulerError, FlyRulerResult};
use crate::model::types::{Dimension, Manifold};
use crate::model::{PortId, Topology};

/// Manifold index plan for integration.
///
/// Groups state indices by their manifold type for proper geometric integration.
/// Key: Manifold type, Value: List of index ranges (start, end)
/// (storage_start, storage_end, tangent_start, tangent_end)
pub type ManifoldIndicesPlan = HashMap<Manifold, Vec<(usize, usize, usize, usize)>>;

/// Maps port IDs to indices in flat signal vectors.
///
/// This is used to manage the layout of state vectors, input vectors,
/// output vectors, etc. for efficient computation.
#[derive(Debug, Clone, Default)]
pub struct SignalMapping {
    /// Map from port ID to (start_index, dimension)
    port_layout: HashMap<PortId, (usize, Dimension)>,
    /// Total size of the flat vector
    total_size: usize,
}

impl SignalMapping {
    pub fn from_ports_iter(ports: impl Iterator<Item = (PortId, Dimension)>) -> Self {
        let (port_layout, offset) = ports.fold(
            (HashMap::new(), 0),
            |(mut layout, mut offset), (port_id, dim)| {
                let size = dim.num_elements();
                layout.insert(port_id, (offset, dim));
                offset += size;
                (layout, offset)
            },
        );

        Self {
            port_layout,
            total_size: offset,
        }
    }

    /// Build signal mapping from a list of ports with their dimensions.
    pub fn from_ports(ports: &[(PortId, Dimension)]) -> Self {
        Self::from_ports_iter(ports.iter().cloned())
    }

    /// Get the (start_index,shape) for a port.
    pub fn get_layout(&self, port: PortId) -> Option<(usize, Dimension)> {
        self.port_layout
            .get(&port)
            .map(|(start, dim)| (*start, *dim))
    }

    /// Get the start index for a port.
    pub fn get_start(&self, port: PortId) -> Option<usize> {
        self.port_layout.get(&port).map(|(start, _)| *start)
    }

    /// Get the size for a port.
    pub fn get_size(&self, port: PortId) -> Option<usize> {
        self.port_layout
            .get(&port)
            .map(|(_, dim)| dim.num_elements())
    }

    /// Get the dimension for a port.
    pub fn get_dim(&self, port: PortId) -> Option<Dimension> {
        self.port_layout.get(&port).map(|(_, dim)| *dim)
    }

    /// Total size of the flat vector.
    pub fn total_size(&self) -> usize {
        self.total_size
    }

    /// Iterate over all (port_id, start, dimension) tuples.
    pub fn iter(&self) -> impl Iterator<Item = (PortId, usize, Dimension)> {
        self.port_layout
            .iter()
            .map(|(&k, &(start, dim))| (k, start, dim))
    }
}

/// Maps port IDs to their manifold information.
///
/// This is used to track the manifold type (Euclidean, SO3, etc.)
/// for each state port, which is essential for proper state integration
/// and numerical computation.
#[derive(Debug, Clone, Default)]
pub struct ManifoldMapping {
    /// Map from port ID to manifold type
    port_manifolds: HashMap<PortId, Manifold>,
}

impl ManifoldMapping {
    /// Build manifold mapping from a list of ports with their manifolds.
    pub fn from_ports(ports: &[(PortId, Manifold)]) -> Self {
        let port_manifolds = ports.iter().copied().collect();
        Self { port_manifolds }
    }

    /// Get the manifold for a port.
    pub fn get_manifold(&self, port: PortId) -> Option<Manifold> {
        self.port_manifolds.get(&port).copied()
    }

    /// Check if a port has manifold information.
    pub fn has_manifold(&self, port: PortId) -> bool {
        self.port_manifolds.contains_key(&port)
    }

    /// Iterate over all (port_id, manifold) tuples.
    pub fn iter(&self) -> impl Iterator<Item = (PortId, Manifold)> + '_ {
        self.port_manifolds.iter().map(|(&k, &v)| (k, v))
    }

    /// Number of ports with manifold information.
    pub fn len(&self) -> usize {
        self.port_manifolds.len()
    }

    /// Check if the mapping is empty.
    pub fn is_empty(&self) -> bool {
        self.port_manifolds.is_empty()
    }
}

/// Maps string keys (probe names) to indices in flat signal vectors.
///
/// This is used for dynamic probe/monitor signals that are discovered
/// during tracing phase of compilation. Unlike SignalMapping which uses
/// PortId, this uses string paths like "block_name.probe_name".
#[derive(Debug, Clone, Default)]
pub struct ProbeMapping {
    /// Map from probe path to (start_index, dimension)
    probe_layout: HashMap<String, (usize, Dimension)>,
    /// Ordered list of probe paths (preserves insertion order)
    ordered_paths: Vec<String>,
    /// Total size of the flat vector
    total_size: usize,
}

impl ProbeMapping {
    /// Create a new empty probe mapping.
    pub fn new() -> Self {
        Self::default()
    }

    /// Add a probe entry with given path and size.
    /// Returns the start index of the added probe.
    pub fn add(&mut self, path: impl Into<String>, dim: Dimension) -> usize {
        let path = path.into();
        let start = self.total_size;
        self.probe_layout.insert(path.clone(), (start, dim));
        self.ordered_paths.push(path);
        self.total_size += dim.num_elements();
        start
    }

    /// Get the (start_index, dimension) for a probe path.
    pub fn get_layout(&self, path: &str) -> Option<(usize, Dimension)> {
        self.probe_layout.get(path).copied()
    }

    /// Get the start index for a probe path.
    pub fn get_start(&self, path: &str) -> Option<usize> {
        self.probe_layout.get(path).map(|(start, _)| *start)
    }

    /// Get the size for a probe path.
    pub fn get_size(&self, path: &str) -> Option<usize> {
        self.probe_layout
            .get(path)
            .map(|(_, dim)| dim.num_elements())
    }

    /// Check if a probe path exists.
    pub fn contains(&self, path: &str) -> bool {
        self.probe_layout.contains_key(path)
    }

    /// Total size of the flat vector.
    pub fn total_size(&self) -> usize {
        self.total_size
    }

    /// Number of probes.
    pub fn len(&self) -> usize {
        self.probe_layout.len()
    }

    /// Check if the mapping is empty.
    pub fn is_empty(&self) -> bool {
        self.probe_layout.is_empty()
    }

    /// Iterate over all (path, start, shape) tuples in insertion order.
    pub fn iter(&self) -> impl Iterator<Item = (&str, usize, Dimension)> {
        self.ordered_paths.iter().map(|path| {
            let (start, dim) = self.probe_layout[path];
            (path.as_str(), start, dim)
        })
    }

    /// Get the ordered paths.
    pub fn paths(&self) -> &[String] {
        &self.ordered_paths
    }
}

/// Dimensions of a compiled model.
#[derive(Debug, Clone, Default)]
pub struct ModelDimensions {
    /// Number of continuous states (x)
    pub(crate) n_continuous_states: usize,
    /// Number of discrete states (z)
    pub(crate) n_discrete_states: usize,
    /// Number of parameters (p)
    pub(crate) n_parameters: usize,
    /// Number of inputs (u)
    pub(crate) n_inputs: usize,
    /// Number of outputs (y)
    pub(crate) n_outputs: usize,
}

/// Manages the layout of various signal vectors in the compiled model.
#[derive(Debug, Clone, Default)]
pub struct VectorLayout {
    /// Continuous state vector layout: x
    pub(crate) continuous_states: SignalMapping,
    /// Continuous tangent/velocity vector layout: xdot
    pub(crate) continuous_tangents: SignalMapping,
    /// Discrete state vector layout: z
    pub(crate) discrete_states: SignalMapping,
    /// Parameter vector layout: p
    pub(crate) parameters: SignalMapping,
    /// Input vector layout: u
    pub(crate) inputs: SignalMapping,
    /// Output vector layout: y
    pub(crate) outputs: SignalMapping,
    /// Manifold information for continuous states
    pub(crate) continuous_manifolds: ManifoldMapping,
}

impl VectorLayout {
    /// Build vector layout from topology.
    pub fn from_topology(topo: &Topology) -> FlyRulerResult<Self> {
        let sorted_block_ids = topo.sorted_block_ids();

        let mut continuous_states_ports = Vec::new();
        let mut continuous_tangent_ports = Vec::new();
        let mut discrete_states_ports = Vec::new();
        let mut parameter_ports = Vec::new();
        let mut continuous_manifolds_data = Vec::new();

        // Collect ports from all blocks
        for block_id in sorted_block_ids {
            let block = topo.get_block_data(block_id)?;

            // Collect continuous states, discrete states, and parameters using iterators
            for &port_id in block.iter_continuous_states() {
                let port = topo.get_port_data(port_id)?;
                let storage_dim = port.dim();
                let manifold = if let crate::model::entity::PortKind::State(spec) = port.kind() {
                    spec.manifold()
                } else {
                    Manifold::Euclidean
                };
                let tangent_dim = manifold
                    .tangent_dim(storage_dim)
                    .map_err(|message| FlyRulerError::InvalidManifold { message })?;
                continuous_states_ports.push((port_id, storage_dim));
                continuous_tangent_ports.push((port_id, tangent_dim));
            }

            // Collect continuous state manifolds
            continuous_manifolds_data.extend(block.iter_continuous_states().filter_map(
                |&port_id| {
                    topo.get_port_data(port_id).ok().and_then(|port| {
                        if let crate::model::entity::PortKind::State(spec) = port.kind() {
                            Some((port_id, spec.manifold()))
                        } else {
                            None
                        }
                    })
                },
            ));

            discrete_states_ports.extend(block.iter_discrete_states().filter_map(|&port_id| {
                topo.get_port_data(port_id)
                    .ok()
                    .map(|port| (port_id, port.dim()))
            }));

            parameter_ports.extend(block.iter_parameters().filter_map(|&port_id| {
                topo.get_port_data(port_id)
                    .ok()
                    .map(|port| (port_id, port.dim()))
            }));
        }

        // Also collect top-level system inputs/outputs
        // These are SystemInput / SystemOutput ports that connect to external world
        let root_system = topo.get_root_system()?;
        let mut root_inputs: Vec<_> = root_system.iter_inputs().collect();
        root_inputs.sort_by(|(left_name, _), (right_name, _)| left_name.cmp(right_name));
        let inputs =
            SignalMapping::from_ports_iter(root_inputs.into_iter().filter_map(|(_, &port_id)| {
                topo.get_port_data(port_id)
                    .ok()
                    .map(|port| (port_id, port.dim()))
            }));

        let mut root_outputs: Vec<_> = root_system.iter_outputs().collect();
        root_outputs.sort_by(|(left_name, _), (right_name, _)| left_name.cmp(right_name));
        let outputs =
            SignalMapping::from_ports_iter(root_outputs.into_iter().filter_map(|(_, &port_id)| {
                topo.get_port_data(port_id)
                    .ok()
                    .map(|port| (port_id, port.dim()))
            }));

        Ok(Self {
            continuous_states: SignalMapping::from_ports(&continuous_states_ports),
            continuous_tangents: SignalMapping::from_ports(&continuous_tangent_ports),
            discrete_states: SignalMapping::from_ports(&discrete_states_ports),
            parameters: SignalMapping::from_ports(&parameter_ports),
            inputs,
            outputs,
            continuous_manifolds: ManifoldMapping::from_ports(&continuous_manifolds_data),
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

    /// Build manifold indices plan for integration.
    ///
    /// Groups state indices by their manifold type. Each manifold type
    /// maps to a list of (start, end) index ranges in the flat state vector.
    ///
    /// This is used by the integrator to apply geometric integration
    /// methods.
    pub fn build_manifold_indices_plan(&self) -> ManifoldIndicesPlan {
        let mut plan: ManifoldIndicesPlan = HashMap::new();

        for (port_id, manifold) in self.continuous_manifolds.iter() {
            if let (Some((state_start, state_dim)), Some((tangent_start, tangent_dim))) = (
                self.continuous_states.get_layout(port_id),
                self.continuous_tangents.get_layout(port_id),
            ) {
                let state_end = state_start + state_dim.num_elements();
                let tangent_end = tangent_start + tangent_dim.num_elements();
                plan.entry(manifold).or_default().push((
                    state_start,
                    state_end,
                    tangent_start,
                    tangent_end,
                ));
            }
        }

        // Sort indices within each manifold type for deterministic order
        for indices in plan.values_mut() {
            indices.sort_by_key(|(start, _, _, _)| *start);
        }

        plan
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

        let mapping = SignalMapping::from_ports(&[(p1, Dimension::Vector(5))]);

        assert_eq!(mapping.total_size(), 5);
        assert_eq!(mapping.get_layout(p1), Some((0, Dimension::Vector(5))));
        assert_eq!(mapping.get_start(p1), Some(0));
        assert_eq!(mapping.get_size(p1), Some(5));
    }

    #[test]
    fn test_signal_mapping_from_multiple_ports() {
        let mut ports: SlotMap<PortId, ()> = SlotMap::with_key();
        let p1 = ports.insert(());
        let p2 = ports.insert(());
        let p3 = ports.insert(());

        let mapping = SignalMapping::from_ports(&[
            (p1, Dimension::Vector(3)),
            (p2, Dimension::Vector(2)),
            (p3, Dimension::Vector(4)),
        ]);

        assert_eq!(mapping.total_size(), 9);
        assert_eq!(mapping.get_layout(p1), Some((0, Dimension::Vector(3))));
        assert_eq!(mapping.get_layout(p2), Some((3, Dimension::Vector(2))));
        assert_eq!(mapping.get_layout(p3), Some((5, Dimension::Vector(4))));
    }

    #[test]
    fn test_signal_mapping_iter() {
        let mut ports: SlotMap<PortId, ()> = SlotMap::with_key();
        let p1 = ports.insert(());
        let p2 = ports.insert(());

        let mapping =
            SignalMapping::from_ports(&[(p1, Dimension::Vector(2)), (p2, Dimension::Vector(3))]);

        let items: Vec<_> = mapping.iter().collect();
        assert_eq!(items.len(), 2);

        // Verify all items are present (order might vary)
        assert!(items.contains(&(p1, 0, Dimension::Vector(2))));
        assert!(items.contains(&(p2, 2, Dimension::Vector(3))));
    }

    #[test]
    fn test_signal_mapping_missing_port() {
        let mut ports: SlotMap<PortId, ()> = SlotMap::with_key();
        let p1 = ports.insert(());
        let p2 = ports.insert(());
        let p_missing = ports.insert(());

        let mapping =
            SignalMapping::from_ports(&[(p1, Dimension::Scalar()), (p2, Dimension::Scalar())]);

        assert_eq!(mapping.get_layout(p_missing), None);
        assert_eq!(mapping.get_start(p_missing), None);
        assert_eq!(mapping.get_size(p_missing), None);
    }

    #[test]
    fn test_so3_state_has_three_dimensional_tangent_layout() {
        let mut topo = Topology::new();
        let root = topo.get_root_id();
        let block = topo.add_block(root, "attitude").unwrap();
        topo.add_state_to_block(
            block,
            "quat",
            Dimension::Vector(4),
            crate::model::types::Manifold::SO3,
            DType::Float,
            "SO3 attitude",
            "",
        )
        .unwrap();

        let layout = VectorLayout::from_topology(&topo).unwrap();

        assert_eq!(layout.continuous_states.total_size(), 4);
        assert_eq!(layout.continuous_tangents.total_size(), 3);
        assert_eq!(
            layout
                .build_manifold_indices_plan()
                .get(&crate::model::types::Manifold::SO3),
            Some(&vec![(0, 4, 0, 3)])
        );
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

        let block1 = topo.add_block(root, "Block1").unwrap();

        // Create multiple ports with different dimensions
        let p1 = topo
            .add_output_to_block(
                block1,
                "out1",
                Dimension::Vector(3),
                DType::Float,
                "",
                "",
                false,
            )
            .unwrap();
        let p2 = topo
            .add_output_to_block(
                block1,
                "out2",
                Dimension::Vector(2),
                DType::Float,
                "",
                "",
                false,
            )
            .unwrap();

        let sp1 = topo
            .add_output_to_system(root, "out1", Dimension::Vector(3), DType::Float, "", "")
            .unwrap();
        let sp2 = topo
            .add_output_to_system(root, "out2", Dimension::Vector(2), DType::Float, "", "")
            .unwrap();
        topo.connect(p1, sp1).unwrap();
        topo.connect(p2, sp2).unwrap();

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

        let mapping = SignalMapping::from_ports(&[
            (p1, Dimension::Vector(5)),
            (p2, Dimension::Vector(3)),
            (p3, Dimension::Vector(4)),
            (p4, Dimension::Vector(2)),
        ]);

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

        let mapping = SignalMapping::from_ports(&[
            (p1, Dimension::Vector(2)),
            (p2, Dimension::Vector(3)),
            (p3, Dimension::Scalar()),
        ]);

        let mut items: Vec<_> = mapping.iter().collect();
        items.sort_by_key(|&(_, start, _)| start);

        // Verify order is maintained by start offset
        assert_eq!(items[0].0, p1);
        assert_eq!(items[1].0, p2);
        assert_eq!(items[2].0, p3);
    }
}
