//! Python FFI for runtime execution metadata.
//!
//! These wrappers expose pre-computed analysis results that the Python
//! simulation runtime consumes to assemble backend closures. They are
//! **read-only views**: Rust does the analysis, Python only iterates
//! over the results.
//!
//! All runtime-facing types are **path-keyed** — they use stable string paths
//! (e.g. "Root.block::port") instead of internal Rust IDs (BlockId, PortId).
//! This makes the Python runtime simpler and ensures the boundary is suitable
//! for future code generation.

use std::collections::HashMap;

use pyo3::prelude::*;
use pyo3::types::PyDict;

use crate::compiler::layout::{ModelDimensions, ProbeMapping, SignalMapping, VectorLayout};
use crate::compiler::plan::{BlockContext, SlicePlan};
use crate::compiler::route::RoutingTable;
use crate::ids::PortId;

// =============================================================================
// Variable plans
// =============================================================================

/// A single user-facing variable entry in a compiled vector space.
#[pyclass]
#[derive(Clone)]
pub struct PyVariableRefPlan {
    #[pyo3(get)]
    pub name: String,
    #[pyo3(get)]
    pub path: String,
    #[pyo3(get)]
    pub kind: String,
    #[pyo3(get)]
    pub dim: Vec<usize>,
    #[pyo3(get)]
    pub unit: String,
    #[pyo3(get)]
    pub description: String,
    #[pyo3(get)]
    pub start: usize,
    #[pyo3(get)]
    pub size: usize,
    #[pyo3(get)]
    pub default_value: Option<String>,
}

#[pymethods]
impl PyVariableRefPlan {
    fn __repr__(&self) -> String {
        format!(
            "VariableRefPlan(name='{}', path='{}', kind='{}', start={}, size={})",
            self.name, self.path, self.kind, self.start, self.size
        )
    }
}

/// Full plan for one flat vector space such as `x`, `u`, `p` or `y`.
#[pyclass]
#[derive(Clone)]
pub struct PyVariableSpacePlan {
    #[pyo3(get)]
    pub kind: String,
    refs: Vec<PyVariableRefPlan>,
    #[pyo3(get)]
    pub total_size: usize,
}

#[pymethods]
impl PyVariableSpacePlan {
    #[getter]
    pub fn refs(&self) -> Vec<PyVariableRefPlan> {
        self.refs.clone()
    }

    #[getter]
    pub fn names(&self) -> Vec<String> {
        self.refs.iter().map(|item| item.name.clone()).collect()
    }

    fn __len__(&self) -> usize {
        self.refs.len()
    }

    fn __repr__(&self) -> String {
        format!(
            "VariableSpacePlan(kind='{}', refs={}, total_size={})",
            self.kind,
            self.refs.len(),
            self.total_size
        )
    }
}

impl PyVariableSpacePlan {
    pub(crate) fn new(
        kind: impl Into<String>,
        refs: Vec<PyVariableRefPlan>,
        total_size: usize,
    ) -> Self {
        Self {
            kind: kind.into(),
            refs,
            total_size,
        }
    }
}

// =============================================================================
// PyBlockContext — path-keyed block execution context
// =============================================================================

/// Pre-computed execution metadata for a single block.
///
/// All references are by stable string path, not internal Rust IDs.
/// Python runtime uses these paths as keys in signal buses.
#[pyclass]
#[derive(Clone)]
pub struct PyBlockContext {
    #[pyo3(get)]
    pub block_path: String,
    /// (input_name, source_signal_path) — source path is a full signal path like "Root.gain::y"
    #[pyo3(get)]
    pub input_routes: Vec<(String, String)>,
    /// (output_name, output_signal_path) — path like "Root.gain::y"
    #[pyo3(get)]
    pub output_ports: Vec<(String, String)>,
    /// (state_name, start, size, shape)
    #[pyo3(get)]
    pub state_slices: Vec<(String, usize, usize, Vec<usize>)>,
    /// (dstate_name, start, size, shape)
    #[pyo3(get)]
    pub discrete_state_slices: Vec<(String, usize, usize, Vec<usize>)>,
    /// (param_name, start, size, shape)
    #[pyo3(get)]
    pub param_slices: Vec<(String, usize, usize, Vec<usize>)>,
    /// (state_name, state_signal_path) — path like "Root.plant::x"
    #[pyo3(get)]
    pub state_port_paths: Vec<(String, String)>,
    /// (dstate_name, dstate_signal_path) — path like "Root.plant::counter"
    #[pyo3(get)]
    pub dstate_port_paths: Vec<(String, String)>,
    /// output_name -> "state" | "input"
    #[pyo3(get)]
    pub output_sources: HashMap<String, String>,
}

impl PyBlockContext {
    pub(crate) fn new(
        inner: BlockContext,
        _signal_to_port: &std::collections::HashMap<String, PortId>,
        port_to_path: &std::collections::HashMap<PortId, String>,
    ) -> Self {
        Self {
            block_path: inner.block_path,
            input_routes: inner
                .input_routes
                .into_iter()
                .map(|(name, port_id)| {
                    let path = port_to_path
                        .get(&port_id)
                        .cloned()
                        .unwrap_or_else(|| format!("{:?}", port_id));
                    (name, path)
                })
                .collect(),
            output_ports: inner
                .output_ports
                .into_iter()
                .map(|(name, port_id)| {
                    let path = port_to_path
                        .get(&port_id)
                        .cloned()
                        .unwrap_or_else(|| format!("{:?}", port_id));
                    (name, path)
                })
                .collect(),
            state_slices: inner
                .state_slices
                .iter()
                .map(|(name, start, dim)| (name.clone(), *start, dim.num_elements(), dim.to_vec()))
                .collect(),
            discrete_state_slices: inner
                .discrete_state_slices
                .iter()
                .map(|(name, start, dim)| (name.clone(), *start, dim.num_elements(), dim.to_vec()))
                .collect(),
            param_slices: inner
                .param_slices
                .iter()
                .map(|(name, start, dim)| (name.clone(), *start, dim.num_elements(), dim.to_vec()))
                .collect(),
            state_port_paths: inner
                .state_port_ids
                .into_iter()
                .map(|(name, port_id)| {
                    let path = port_to_path
                        .get(&port_id)
                        .cloned()
                        .unwrap_or_else(|| format!("{:?}", port_id));
                    (name, path)
                })
                .collect(),
            dstate_port_paths: inner
                .dstate_port_ids
                .into_iter()
                .map(|(name, port_id)| {
                    let path = port_to_path
                        .get(&port_id)
                        .cloned()
                        .unwrap_or_else(|| format!("{:?}", port_id));
                    (name, path)
                })
                .collect(),
            output_sources: inner.output_sources,
        }
    }
}

// =============================================================================
// PySignalMapping — path-keyed memory layout
// =============================================================================

/// Memory layout of a flat signal vector (states, inputs, outputs, etc.).
///
/// Yields `(signal_path, start, size, shape)` tuples when iterated.
/// All lookups are by stable signal path string.
#[pyclass]
#[derive(Clone)]
pub struct PySignalMapping {
    items: Vec<(String, usize, usize, Vec<usize>)>,
    total_size: usize,
}

#[pymethods]
impl PySignalMapping {
    fn __iter__(slf: PyRef<'_, Self>) -> PySignalMappingIterator {
        PySignalMappingIterator {
            inner: slf.items.clone().into_iter(),
        }
    }

    #[getter]
    fn keys(&self) -> Vec<String> {
        self.items
            .iter()
            .map(|(path, _, _, _)| path.clone())
            .collect()
    }

    #[getter]
    fn total_size(&self) -> usize {
        self.total_size
    }

    /// Return `(start, size, shape)` for a signal path.
    pub fn get_layout(&self, path: &str) -> Option<(usize, usize, Vec<usize>)> {
        self.items
            .iter()
            .find(|(p, _, _, _)| p == path)
            .map(|(_, start, size, shape)| (*start, *size, shape.clone()))
    }

    /// Return the start offset for a signal path.
    pub fn get_start(&self, path: &str) -> Option<usize> {
        self.get_layout(path).map(|(start, _, _)| start)
    }

    /// Return the flattened size for a signal path.
    pub fn get_size(&self, path: &str) -> Option<usize> {
        self.get_layout(path).map(|(_, size, _)| size)
    }

    /// Return the original shape for a signal path.
    pub fn get_shape(&self, path: &str) -> Option<Vec<usize>> {
        self.get_layout(path).map(|(_, _, shape)| shape)
    }

    pub fn dump(&self, py: Python<'_>) -> PyResult<Py<PyDict>> {
        let dict = PyDict::new(py);
        for (path, start, size, shape) in &self.items {
            dict.set_item(path, (*start, *size, shape.clone()))?;
        }
        Ok(dict.into())
    }

    fn __len__(&self) -> usize {
        self.items.len()
    }

    fn __repr__(&self) -> String {
        format!(
            "SignalMapping(items={}, total_size={})",
            self.items.len(),
            self.total_size
        )
    }
}

impl PySignalMapping {
    pub(crate) fn new(
        inner: &SignalMapping,
        signal_to_port: &std::collections::HashMap<String, PortId>,
    ) -> Self {
        // Build reverse mapping: PortId -> path
        let port_to_path: std::collections::HashMap<_, _> = signal_to_port
            .iter()
            .map(|(path, port_id)| (*port_id, path.clone()))
            .collect();

        let items: Vec<_> = inner
            .iter()
            .map(|(port_id, start, dim)| {
                let path = port_to_path
                    .get(&port_id)
                    .cloned()
                    .unwrap_or_else(|| format!("{:?}", port_id));
                (path, start, dim.num_elements(), dim.to_vec())
            })
            .collect();
        Self {
            items,
            total_size: inner.total_size(),
        }
    }
}

#[pyclass]
pub struct PySignalMappingIterator {
    inner: std::vec::IntoIter<(String, usize, usize, Vec<usize>)>,
}

#[pymethods]
impl PySignalMappingIterator {
    fn __iter__(slf: PyRef<'_, Self>) -> PyRef<'_, Self> {
        slf
    }
    fn __next__(&mut self) -> Option<(String, usize, usize, Vec<usize>)> {
        self.inner.next()
    }
}

// =============================================================================
// PyConnectionPlan — path-keyed routing table
// =============================================================================

/// Resolved connection table: sink_path → source_path.
///
/// Proxy chains through subsystem boundaries have already been flattened.
#[pyclass]
#[derive(Clone)]
pub struct PyConnectionPlan {
    routes: HashMap<String, String>,
}

#[pymethods]
impl PyConnectionPlan {
    /// Get the source signal path for a sink signal path.
    pub fn get_source(&self, sink: &str) -> Option<String> {
        self.routes.get(sink).cloned()
    }

    /// Check whether a sink has a source.
    pub fn has_source(&self, sink: &str) -> bool {
        self.routes.contains_key(sink)
    }

    /// Get all routes as a dict.
    pub fn dump(&self, py: Python<'_>) -> PyResult<Py<PyDict>> {
        let dict = PyDict::new(py);
        for (sink, source) in &self.routes {
            dict.set_item(sink, source.clone())?;
        }
        Ok(dict.into())
    }

    fn __repr__(&self) -> String {
        format!("ConnectionPlan(routes={})", self.routes.len())
    }
}

impl PyConnectionPlan {
    pub(crate) fn new(
        inner: &RoutingTable,
        signal_to_port: &std::collections::HashMap<String, PortId>,
    ) -> Self {
        let port_to_path: std::collections::HashMap<_, _> = signal_to_port
            .iter()
            .map(|(path, port_id)| (*port_id, path.clone()))
            .collect();

        let mut routes = HashMap::new();
        // We need to iterate all known ports and resolve routes.
        // Since RoutingTable only stores routes for sink ports, we need to
        // iterate all ports that are in signal_to_port.
        for (sink_path, sink_port) in signal_to_port {
            if let Some(src_port) = inner.get_source(*sink_port)
                && let Some(src_path) = port_to_path.get(&src_port)
            {
                routes.insert(sink_path.clone(), src_path.clone());
            }
        }

        Self { routes }
    }
}

// =============================================================================
// PyProbeMapping
// =============================================================================

/// Layout for monitor/effect probe signals.
///
/// Uses string paths such as `"Root.plant::gravity_norm"`.
#[pyclass]
#[derive(Clone)]
pub struct PyProbeMapping {
    paths: Vec<String>,
    items: Vec<(String, usize, usize, Vec<usize>)>,
    total_size: usize,
}

#[pymethods]
impl PyProbeMapping {
    #[getter]
    fn paths(&self) -> Vec<String> {
        self.paths.clone()
    }

    #[getter]
    fn total_size(&self) -> usize {
        self.total_size
    }

    fn __iter__(slf: PyRef<'_, Self>) -> PyProbeMappingIterator {
        PyProbeMappingIterator {
            inner: slf.items.clone().into_iter(),
        }
    }

    pub fn get_layout(&self, path: &str) -> Option<(usize, usize, Vec<usize>)> {
        self.items
            .iter()
            .find(|(p, _, _, _)| p == path)
            .map(|(_, start, size, shape)| (*start, *size, shape.clone()))
    }

    pub fn get_start(&self, path: &str) -> Option<usize> {
        self.get_layout(path).map(|(start, _, _)| start)
    }

    pub fn get_size(&self, path: &str) -> Option<usize> {
        self.get_layout(path).map(|(_, size, _)| size)
    }

    pub fn contains(&self, path: &str) -> bool {
        self.items.iter().any(|(p, _, _, _)| p == path)
    }

    pub fn dump(&self, py: Python<'_>) -> PyResult<Py<PyDict>> {
        let dict = PyDict::new(py);
        for (path, start, size, shape) in &self.items {
            dict.set_item(path, (*start, *size, shape.clone()))?;
        }
        Ok(dict.into())
    }

    fn __len__(&self) -> usize {
        self.items.len()
    }

    fn __repr__(&self) -> String {
        format!(
            "ProbeMapping(probes={}, total_size={})",
            self.items.len(),
            self.total_size
        )
    }
}

impl PyProbeMapping {
    pub(crate) fn from_inner(inner: ProbeMapping) -> Self {
        let total_size = inner.total_size();
        let items: Vec<_> = inner
            .iter()
            .map(|(path, start, dim)| (path.to_string(), start, dim.num_elements(), dim.to_vec()))
            .collect();
        let paths = items.iter().map(|(p, _, _, _)| p.clone()).collect();
        Self {
            paths,
            items,
            total_size,
        }
    }
}

#[pyclass]
pub struct PyProbeMappingIterator {
    inner: std::vec::IntoIter<(String, usize, usize, Vec<usize>)>,
}

#[pymethods]
impl PyProbeMappingIterator {
    fn __iter__(slf: PyRef<'_, Self>) -> PyRef<'_, Self> {
        slf
    }
    fn __next__(&mut self) -> Option<(String, usize, usize, Vec<usize>)> {
        self.inner.next()
    }
}

// =============================================================================
// PyModelDimensions
// =============================================================================

#[pyclass]
#[derive(Clone)]
pub struct PyModelDimensions {
    #[pyo3(get)]
    pub n_continuous_states: usize,
    #[pyo3(get)]
    pub n_discrete_states: usize,
    #[pyo3(get)]
    pub n_parameters: usize,
    #[pyo3(get)]
    pub n_inputs: usize,
    #[pyo3(get)]
    pub n_outputs: usize,
}

#[pymethods]
impl PyModelDimensions {
    pub fn dump(&self, py: Python<'_>) -> PyResult<Py<PyDict>> {
        let dict = PyDict::new(py);
        dict.set_item("n_continuous_states", self.n_continuous_states)?;
        dict.set_item("n_discrete_states", self.n_discrete_states)?;
        dict.set_item("n_parameters", self.n_parameters)?;
        dict.set_item("n_inputs", self.n_inputs)?;
        dict.set_item("n_outputs", self.n_outputs)?;
        Ok(dict.into())
    }

    fn __repr__(&self) -> String {
        format!(
            "ModelDimensions(x={}, z={}, p={}, u={}, y={})",
            self.n_continuous_states,
            self.n_discrete_states,
            self.n_parameters,
            self.n_inputs,
            self.n_outputs,
        )
    }
}

impl PyModelDimensions {
    fn new(inner: ModelDimensions) -> Self {
        Self {
            n_continuous_states: inner.n_continuous_states,
            n_discrete_states: inner.n_discrete_states,
            n_parameters: inner.n_parameters,
            n_inputs: inner.n_inputs,
            n_outputs: inner.n_outputs,
        }
    }
}

// =============================================================================
// PyVectorLayout
// =============================================================================

/// Complete memory layout for all signal vectors in a model.
///
/// Contains one `PySignalMapping` per signal category, all path-keyed.
#[pyclass]
#[derive(Clone)]
pub struct PyVectorLayout {
    #[pyo3(get)]
    pub inputs: PySignalMapping,
    #[pyo3(get)]
    pub continuous_states: PySignalMapping,
    #[pyo3(get)]
    pub continuous_tangents: PySignalMapping,
    #[pyo3(get)]
    pub discrete_states: PySignalMapping,
    #[pyo3(get)]
    pub outputs: PySignalMapping,
    #[pyo3(get)]
    pub parameters: PySignalMapping,
    #[pyo3(get)]
    pub dimensions: PyModelDimensions,
    manifold_indices_plan: HashMap<String, Vec<(usize, usize, usize, usize)>>,
}

#[pymethods]
impl PyVectorLayout {
    #[getter]
    pub fn manifold_indices_plan(&self) -> HashMap<String, Vec<(usize, usize, usize, usize)>> {
        self.manifold_indices_plan.clone()
    }

    pub fn has_continuous_dynamics(&self) -> bool {
        self.dimensions.n_continuous_states > 0
    }

    pub fn has_discrete_dynamics(&self) -> bool {
        self.dimensions.n_discrete_states > 0
    }

    fn __repr__(&self) -> String {
        format!(
            "VectorLayout(x={}, z={}, p={}, u={}, y={})",
            self.dimensions.n_continuous_states,
            self.dimensions.n_discrete_states,
            self.dimensions.n_parameters,
            self.dimensions.n_inputs,
            self.dimensions.n_outputs,
        )
    }
}

impl PyVectorLayout {
    pub(crate) fn new(
        inner: VectorLayout,
        signal_to_port: &std::collections::HashMap<String, PortId>,
    ) -> Self {
        let dimensions = PyModelDimensions::new(inner.dimensions());
        let manifold_indices_plan = inner
            .build_manifold_indices_plan()
            .into_iter()
            .map(|(manifold, indices)| (manifold.to_string(), indices))
            .collect();
        Self {
            inputs: PySignalMapping::new(&inner.inputs, signal_to_port),
            continuous_states: PySignalMapping::new(&inner.continuous_states, signal_to_port),
            continuous_tangents: PySignalMapping::new(&inner.continuous_tangents, signal_to_port),
            discrete_states: PySignalMapping::new(&inner.discrete_states, signal_to_port),
            outputs: PySignalMapping::new(&inner.outputs, signal_to_port),
            parameters: PySignalMapping::new(&inner.parameters, signal_to_port),
            dimensions,
            manifold_indices_plan,
        }
    }
}

// =============================================================================
// PySlicePlan
// =============================================================================

#[pyclass]
#[derive(Clone)]
pub struct PySlicePlan {
    slices: Vec<(usize, usize, Vec<usize>, String)>,
    total_size: usize,
    keys: Vec<String>,
}

#[pymethods]
impl PySlicePlan {
    #[getter]
    pub fn slices(&self) -> Vec<(usize, usize, Vec<usize>, String)> {
        self.slices.clone()
    }

    #[getter]
    pub fn total_size(&self) -> usize {
        self.total_size
    }

    #[getter]
    pub fn keys(&self) -> Vec<String> {
        self.keys.clone()
    }

    pub fn __len__(&self) -> usize {
        self.slices.len()
    }

    pub fn __bool__(&self) -> bool {
        !self.slices.is_empty()
    }

    pub fn __iter__(&self) -> PySlicePlanIterator {
        PySlicePlanIterator {
            inner: self.slices.clone().into_iter(),
        }
    }

    pub fn __repr__(&self) -> String {
        format!(
            "SlicePlan(slices={}, total_size={})",
            self.slices.len(),
            self.total_size
        )
    }
}

impl PySlicePlan {
    pub(crate) fn new(inner: SlicePlan) -> Self {
        let slices: Vec<_> = inner
            .iter()
            .map(|(start, dim, key)| (start, dim.num_elements(), dim.to_vec(), key.to_string()))
            .collect();
        let keys = slices.iter().map(|(_, _, _, k)| k.clone()).collect();
        Self {
            total_size: inner.total_size(),
            slices,
            keys,
        }
    }
}

#[pyclass]
pub struct PySlicePlanIterator {
    inner: std::vec::IntoIter<(usize, usize, Vec<usize>, String)>,
}

#[pymethods]
impl PySlicePlanIterator {
    fn __iter__(slf: PyRef<'_, Self>) -> PyRef<'_, Self> {
        slf
    }
    fn __next__(&mut self) -> Option<(usize, usize, Vec<usize>, String)> {
        self.inner.next()
    }
}
