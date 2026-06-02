use pyo3::prelude::*;
use pyo3::types::PyDict;

use crate::analysis::{
    ExecutionSchedule, ManifoldMapping, ModelDimensions, ProbeMapping, RoutingTable, SignalMapping,
    VectorLayout,
};
use crate::ffi::topology::PyTopology;
use crate::model::types::Dimension;
use crate::model::{BlockId, PortId};

// Iterator classes for Python iteration protocol

/// Iterator for RoutingTable: yields (sink_port_id, source_port_id) tuples.
#[pyclass]
pub struct PyRoutingTableIterator {
    inner: std::vec::IntoIter<(PortId, PortId)>,
}

#[pymethods]
impl PyRoutingTableIterator {
    fn __iter__(slf: PyRef<Self>) -> PyRef<Self> {
        slf
    }

    fn __next__(&mut self) -> Option<(PortId, PortId)> {
        self.inner.next()
    }
}

/// Iterator for ExecutionSchedule: yields BlockId in execution order.
#[pyclass]
pub struct PyExecutionScheduleIterator {
    inner: std::vec::IntoIter<BlockId>,
}

#[pymethods]
impl PyExecutionScheduleIterator {
    fn __iter__(slf: PyRef<Self>) -> PyRef<Self> {
        slf
    }

    fn __next__(&mut self) -> Option<BlockId> {
        self.inner.next()
    }
}

/// Iterator for SignalMapping with Dimension info: (port_id, start, size, shape)
#[pyclass]
pub struct PySignalMappingIterator {
    inner: std::vec::IntoIter<(PortId, usize, usize, Vec<usize>)>,
}

#[pymethods]
impl PySignalMappingIterator {
    fn __iter__(slf: PyRef<Self>) -> PyRef<Self> {
        slf
    }

    fn __next__(&mut self) -> Option<(PortId, usize, usize, Vec<usize>)> {
        self.inner.next()
    }
}

/// Iterator for ManifoldMapping: yields (port_id, manifold_string) tuples.
#[pyclass]
pub struct PyManifoldMappingIterator {
    inner: std::vec::IntoIter<(PortId, String)>,
}

#[pymethods]
impl PyManifoldMappingIterator {
    fn __iter__(slf: PyRef<Self>) -> PyRef<Self> {
        slf
    }

    fn __next__(&mut self) -> Option<(PortId, String)> {
        self.inner.next()
    }
}

/// Iterator for ProbeMapping: (path, start, size, shape)
#[pyclass]
pub struct PyProbeMappingIterator {
    inner: std::vec::IntoIter<(String, usize, usize, Vec<usize>)>,
}

#[pymethods]
impl PyProbeMappingIterator {
    fn __iter__(slf: PyRef<Self>) -> PyRef<Self> {
        slf
    }

    fn __next__(&mut self) -> Option<(String, usize, usize, Vec<usize>)> {
        self.inner.next()
    }
}

/// Python-facing routing table.
///
/// Maps each input port to its resolved source output port, accounting for
/// proxy chains through subsystem boundaries.
///
/// Use `get_source(sink_port_id)` to find where an input gets its data from.
#[pyclass]
#[derive(Default, Clone)]
pub struct PyRoutingTable {
    inner: RoutingTable,
}

#[pymethods]
impl PyRoutingTable {
    #[new]
    pub fn from_topology(topo: &PyTopology) -> PyResult<Self> {
        Ok(Self {
            inner: RoutingTable::from_topology(topo.inner())?,
        })
    }

    pub fn get_source(&self, sink: PortId) -> Option<PortId> {
        self.inner.get_source(sink)
    }

    pub fn has_source(&self, sink: PortId) -> bool {
        self.inner.has_source(sink)
    }

    /// Get all routing as a dictionary.
    pub fn dump(&self, py: Python) -> PyResult<Py<PyDict>> {
        let dict = PyDict::new(py);
        for (sink, source) in self.inner.iter() {
            dict.set_item(sink.__str__(), source.__str__())?;
        }
        Ok(dict.into())
    }

    pub fn __len__(&self) -> usize {
        self.inner.len()
    }

    pub fn __bool__(&self) -> bool {
        !self.inner.is_empty()
    }

    pub fn __iter__(&self) -> PyRoutingTableIterator {
        PyRoutingTableIterator {
            inner: self.inner.iter().collect::<Vec<_>>().into_iter(),
        }
    }

    pub fn __repr__(&self) -> String {
        format!("RoutingTable(routes={})", self.__len__())
    }
}

impl PyRoutingTable {
    pub(crate) fn inner(&self) -> &RoutingTable {
        &self.inner
    }

    pub(crate) fn new(inner: RoutingTable) -> Self {
        Self { inner }
    }
}

/// Python-facing execution schedule.
///
/// Provides the topologically sorted order in which blocks should be executed.
/// The schedule respects both dependency order and direct feedthrough constraints.
///
/// Use `order` to get the execution sequence, or `position(block_id)` to find
/// where a specific block appears in the order.
#[pyclass]
#[derive(Default, Clone)]
pub struct PyExecutionSchedule {
    inner: ExecutionSchedule,
}

#[pymethods]
impl PyExecutionSchedule {
    #[new]
    pub fn from_topology(topo: &PyTopology, routing: &PyRoutingTable) -> PyResult<Self> {
        Ok(Self {
            inner: ExecutionSchedule::from_topology(topo.inner(), routing.inner())?,
        })
    }

    #[getter]
    pub fn order(&self) -> Vec<BlockId> {
        self.inner.order().to_vec()
    }

    pub fn position(&self, block: BlockId) -> Option<usize> {
        self.inner.position(block)
    }

    pub fn dependencies_of(&self, block: BlockId) -> Vec<BlockId> {
        self.inner.dependencies_of(block).collect()
    }

    pub fn dependents_of(&self, block: BlockId) -> Vec<BlockId> {
        self.inner.dependents_of(block).collect()
    }

    pub fn __len__(&self) -> usize {
        self.inner.len()
    }

    pub fn __bool__(&self) -> bool {
        !self.inner.is_empty()
    }

    pub fn __iter__(&self) -> PyExecutionScheduleIterator {
        PyExecutionScheduleIterator {
            inner: self.inner.order().to_vec().into_iter(),
        }
    }

    pub fn __repr__(&self) -> String {
        format!("ExecutionSchedule(blocks={})", self.__len__())
    }
}

impl PyExecutionSchedule {
    pub(crate) fn inner(&self) -> &ExecutionSchedule {
        &self.inner
    }

    pub(crate) fn new(inner: ExecutionSchedule) -> Self {
        Self { inner }
    }
}

/// Python-facing signal mapping.
///
/// Maps port IDs to their layout (start index, size, shape) in a flat signal vector.
/// Used for managing the memory layout of continuous states, discrete states,
/// inputs, outputs, and parameters.
#[pyclass]
#[derive(Default, Clone)]
pub struct PySignalMapping {
    inner: SignalMapping,
}

#[pymethods]
impl PySignalMapping {
    /// Get the (start_index, size, shape) for a port.
    pub fn get_layout(&self, port: PortId) -> Option<(usize, usize, Vec<usize>)> {
        self.inner
            .get_layout(port)
            .map(|(start, shape)| (start, shape.num_elements(), shape.to_vec()))
    }

    /// Get the start index for a port.
    pub fn get_start(&self, port: PortId) -> Option<usize> {
        self.inner.get_start(port)
    }

    /// Get the size for a port.
    pub fn get_size(&self, port: PortId) -> Option<usize> {
        self.inner.get_size(port)
    }

    /// Get the shape for a port.
    pub fn get_shape(&self, port: PortId) -> Option<Vec<usize>> {
        self.inner.get_dim(port).map(|dim| dim.to_vec())
    }

    /// Total size of the flat vector.
    #[getter]
    pub fn total_size(&self) -> usize {
        self.inner.total_size()
    }

    /// Get all port layouts as a dictionary.
    pub fn dump(&self, py: Python) -> PyResult<Py<PyDict>> {
        let dict = PyDict::new(py);
        for (port_id, start, shape) in self.inner.iter() {
            dict.set_item(
                port_id.__str__(),
                (start, shape.num_elements(), shape.to_vec()),
            )?;
        }
        Ok(dict.into())
    }

    pub fn __len__(&self) -> usize {
        self.inner.total_size()
    }

    pub fn __bool__(&self) -> bool {
        self.inner.total_size() > 0
    }

    /// Iterate over (port_id, start, size, shape) - for backward compatibility.
    pub fn __iter__(&self) -> PySignalMappingIterator {
        PySignalMappingIterator {
            inner: self
                .inner
                .iter()
                .map(|(port_id, start, dim)| (port_id, start, dim.num_elements(), dim.to_vec()))
                .collect::<Vec<_>>()
                .into_iter(),
        }
    }

    /// Iterate over (port_id, start, shape) - with full dimension info.
    pub fn iter(&self) -> PySignalMappingIterator {
        PySignalMappingIterator {
            inner: self
                .inner
                .iter()
                .map(|(port_id, start, dim)| (port_id, start, dim.num_elements(), dim.to_vec()))
                .collect::<Vec<_>>()
                .into_iter(),
        }
    }

    pub fn __repr__(&self) -> String {
        format!("SignalMapping(total_size={})", self.__len__())
    }
}

impl PySignalMapping {
    pub(crate) fn new(inner: SignalMapping) -> Self {
        Self { inner }
    }
}

/// Python-facing manifold mapping.
///
/// Maps port IDs to their manifold type (Euclidean, SO3).
/// This information is essential for proper geometric integration of states
/// with different constraints.
#[pyclass]
#[derive(Default, Clone)]
pub struct PyManifoldMapping {
    inner: ManifoldMapping,
}

#[pymethods]
impl PyManifoldMapping {
    /// Get the manifold for a port.
    pub fn get_manifold(&self, port: PortId) -> Option<String> {
        self.inner.get_manifold(port).map(|m| format!("{:?}", m))
    }

    /// Check if a port has manifold information.
    pub fn has_manifold(&self, port: PortId) -> bool {
        self.inner.has_manifold(port)
    }

    /// Get all port manifolds as a dictionary.
    pub fn dump(&self, py: Python) -> PyResult<Py<PyDict>> {
        let dict = PyDict::new(py);
        for (port_id, manifold) in self.inner.iter() {
            dict.set_item(port_id.__str__(), format!("{:?}", manifold))?;
        }
        Ok(dict.into())
    }

    pub fn __len__(&self) -> usize {
        self.inner.len()
    }

    pub fn __bool__(&self) -> bool {
        !self.inner.is_empty()
    }

    pub fn __iter__(&self) -> PyManifoldMappingIterator {
        PyManifoldMappingIterator {
            inner: self
                .inner
                .iter()
                .map(|(port_id, manifold)| (port_id, format!("{:?}", manifold)))
                .collect::<Vec<_>>()
                .into_iter(),
        }
    }

    pub fn __repr__(&self) -> String {
        format!("ManifoldMapping(ports={})", self.__len__())
    }
}

impl PyManifoldMapping {
    pub(crate) fn new(inner: ManifoldMapping) -> Self {
        Self { inner }
    }
}

/// Python-facing probe/monitor signal mapping.
///
/// Used for dynamic probe signals discovered during tracing phase.
/// Unlike SignalMapping which uses PortId, this uses string paths
/// like "block_name.probe_name".
#[pyclass]
#[derive(Default, Clone)]
pub struct PyProbeMapping {
    inner: ProbeMapping,
}

impl PyProbeMapping {
    pub(crate) fn from_inner(inner: ProbeMapping) -> Self {
        Self { inner }
    }
}

#[pymethods]
impl PyProbeMapping {
    /// Create a new empty probe mapping.
    #[new]
    pub fn new() -> Self {
        Self {
            inner: ProbeMapping::new(),
        }
    }

    /// Add a probe entry with given path and size.
    /// Returns the start index of the added probe.
    pub fn add(&mut self, path: &str, dim: Vec<usize>) -> PyResult<usize> {
        Ok(self.inner.add(path, Dimension::from_vec(&dim)?))
    }

    /// Get the (start_index, size, shape) for a probe path.
    pub fn get_layout(&self, path: &str) -> Option<(usize, usize, Vec<usize>)> {
        self.inner
            .get_layout(path)
            .map(|(start, dim)| (start, dim.num_elements(), dim.to_vec()))
    }

    /// Get the start index for a probe path.
    pub fn get_start(&self, path: &str) -> Option<usize> {
        self.inner.get_start(path)
    }

    /// Get the size for a probe path.
    pub fn get_size(&self, path: &str) -> Option<usize> {
        self.inner.get_size(path)
    }

    /// Check if a probe path exists.
    pub fn contains(&self, path: &str) -> bool {
        self.inner.contains(path)
    }

    /// Total size of the flat vector.
    #[getter]
    pub fn total_size(&self) -> usize {
        self.inner.total_size()
    }

    /// Get all probe layouts as a dictionary.
    pub fn dump(&self, py: Python) -> PyResult<Py<PyDict>> {
        let dict = PyDict::new(py);
        for (path, start, dim) in self.inner.iter() {
            dict.set_item(path, (start, dim.num_elements(), dim.to_vec()))?;
        }
        Ok(dict.into())
    }

    /// Get the ordered probe paths.
    #[getter]
    pub fn paths(&self) -> Vec<String> {
        self.inner.paths().to_vec()
    }

    pub fn __len__(&self) -> usize {
        self.inner.len()
    }

    pub fn __bool__(&self) -> bool {
        !self.inner.is_empty()
    }

    pub fn __iter__(&self) -> PyProbeMappingIterator {
        PyProbeMappingIterator {
            inner: self
                .inner
                .iter()
                .map(|(path, start, dim)| {
                    (path.to_string(), start, dim.num_elements(), dim.to_vec())
                })
                .collect::<Vec<_>>()
                .into_iter(),
        }
    }

    pub fn __repr__(&self) -> String {
        format!(
            "ProbeMapping(probes={}, total_size={})",
            self.inner.len(),
            self.inner.total_size()
        )
    }
}

/// Python-facing model dimensions.
///
/// Holds the dimensions (sizes) of all signal vectors in the model:
/// - Continuous states (x)
/// - Discrete states (z or xd)
/// - Parameters (p)
/// - Inputs (u)
/// - Outputs (y)
///
/// This is computed during topology analysis and used for allocating
/// memory and slicing vectors during simulation.
#[pyclass]
#[derive(Default, Clone)]
pub struct PyModelDimensions {
    inner: ModelDimensions,
}

#[pymethods]
impl PyModelDimensions {
    #[getter]
    pub fn n_continuous_states(&self) -> usize {
        self.inner.n_continuous_states
    }

    #[getter]
    pub fn n_discrete_states(&self) -> usize {
        self.inner.n_discrete_states
    }

    #[getter]
    pub fn n_parameters(&self) -> usize {
        self.inner.n_parameters
    }

    #[getter]
    pub fn n_inputs(&self) -> usize {
        self.inner.n_inputs
    }

    #[getter]
    pub fn n_outputs(&self) -> usize {
        self.inner.n_outputs
    }

    pub fn dump(&self, py: Python) -> PyResult<Py<PyDict>> {
        let dict = PyDict::new(py);
        dict.set_item("n_continuous_states", self.inner.n_continuous_states)?;
        dict.set_item("n_discrete_states", self.inner.n_discrete_states)?;
        dict.set_item("n_parameters", self.inner.n_parameters)?;
        dict.set_item("n_inputs", self.inner.n_inputs)?;
        dict.set_item("n_outputs", self.inner.n_outputs)?;
        Ok(dict.into())
    }

    pub fn __repr__(&self) -> String {
        format!(
            "ModelDimensions(x={}, z={}, p={}, u={}, y={})",
            self.inner.n_continuous_states,
            self.inner.n_discrete_states,
            self.inner.n_parameters,
            self.inner.n_inputs,
            self.inner.n_outputs
        )
    }
}

impl PyModelDimensions {
    pub(crate) fn new(inner: ModelDimensions) -> Self {
        Self { inner }
    }
}

/// Python-facing vector layout.
///
/// Contains all signal mappings for a model, organized by signal type:
/// - Continuous states (x)
/// - Discrete states (z)
/// - Inputs (u)
/// - Outputs (y)
/// - Parameters (p)
///
/// This is the complete layout information needed to manage flat signal
/// vectors during simulation.
#[pyclass]
#[derive(Default, Clone)]
pub struct PyVectorLayout {
    inner: VectorLayout,
}

#[pymethods]
impl PyVectorLayout {
    #[new]
    pub fn from_topology(topo: &PyTopology) -> PyResult<Self> {
        Ok(Self {
            inner: VectorLayout::from_topology(topo.inner())?,
        })
    }

    pub fn has_continuous_dynamics(&self) -> bool {
        self.inner.has_continuous_dynamics()
    }

    pub fn has_discrete_dynamics(&self) -> bool {
        self.inner.has_discrete_dynamics()
    }

    /// Get model dimensions.
    #[getter]
    pub fn dimensions(&self) -> PyModelDimensions {
        PyModelDimensions::new(self.inner.dimensions())
    }

    /// Get continuous states signal mapping.
    #[getter]
    pub fn continuous_states(&self) -> PySignalMapping {
        PySignalMapping::new(self.inner.continuous_states.clone())
    }

    /// Get continuous tangent/velocity signal mapping.
    #[getter]
    pub fn continuous_tangents(&self) -> PySignalMapping {
        PySignalMapping::new(self.inner.continuous_tangents.clone())
    }

    /// Get discrete states signal mapping.
    #[getter]
    pub fn discrete_states(&self) -> PySignalMapping {
        PySignalMapping::new(self.inner.discrete_states.clone())
    }

    /// Get parameters signal mapping.
    #[getter]
    pub fn parameters(&self) -> PySignalMapping {
        PySignalMapping::new(self.inner.parameters.clone())
    }

    /// Get inputs signal mapping.
    #[getter]
    pub fn inputs(&self) -> PySignalMapping {
        PySignalMapping::new(self.inner.inputs.clone())
    }

    /// Get outputs signal mapping.
    #[getter]
    pub fn outputs(&self) -> PySignalMapping {
        PySignalMapping::new(self.inner.outputs.clone())
    }

    /// Get continuous state manifolds mapping.
    #[getter]
    pub fn continuous_manifolds(&self) -> PyManifoldMapping {
        PyManifoldMapping::new(self.inner.continuous_manifolds.clone())
    }

    /// Get manifold indices plan for geometric integration.
    ///
    /// Returns a dictionary mapping manifold type strings to lists of
    /// (state_start, state_end, tangent_start, tangent_end) ranges.
    ///
    /// Example: {"SO3": [(0, 4, 0, 3)], "Euclidean": [(4, 7, 3, 6)]}
    #[getter]
    pub fn manifold_indices_plan(&self, py: Python) -> PyResult<Py<PyDict>> {
        let dict = PyDict::new(py);
        for (manifold, indices) in self.inner.build_manifold_indices_plan() {
            let manifold_str = format!("{:?}", manifold);
            dict.set_item(manifold_str, indices)?;
        }
        Ok(dict.into())
    }

    pub fn __repr__(&self) -> String {
        let dims = self.inner.dimensions();
        format!(
            "VectorLayout(x={}, z={}, p={}, u={}, y={})",
            dims.n_continuous_states,
            dims.n_discrete_states,
            dims.n_parameters,
            dims.n_inputs,
            dims.n_outputs
        )
    }
}

impl PyVectorLayout {
    pub(crate) fn inner(&self) -> &VectorLayout {
        &self.inner
    }

    pub(crate) fn new(inner: VectorLayout) -> Self {
        Self { inner }
    }
}
