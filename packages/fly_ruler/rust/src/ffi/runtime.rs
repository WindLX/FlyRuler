//! Python FFI for runtime execution metadata.
//!
//! These wrappers expose pre-computed analysis results that the Python
//! simulation runtime consumes to assemble backend closures. They are
//! **read-only views**: Rust does the analysis, Python only iterates
//! over the results.
//!
//! All runtime-facing types are **path-keyed** — they use stable string paths
//! (e.g. "Root.block::port") instead of internal Rust IDs (BlockId, PortId).
//! Conversion from internal IDs to string paths is done on-the-fly in getters,
//! not eagerly at construction time.
//!
//! # Design
//!
//! Every PyXXX type wraps the corresponding Rust compiler type via an `inner`
//! field.  No data is duplicated — the Rust type is the single source of truth.
//! PortId → path and BlockId → path mappings are shared via `Arc` so that
//! nested types (e.g. `PySignalMapping` inside `PyVectorLayout`) re-use the
//! same reverse-lookup tables.

use std::collections::HashMap;
use std::sync::Arc;

use pyo3::prelude::*;
use pyo3::types::PyDict;

use crate::compiler::layout::{EffectLayout, ModelDimensions, SignalMapping, VectorLayout};
use crate::compiler::plan::{BlockContext, SlicePlan};
use crate::compiler::route::RoutingTable;
use crate::compiler::schedule::ExecutionSchedule;
use crate::ids::{BlockId, PortId};

// =============================================================================
// Shared mapping types
// =============================================================================

/// Reverse lookup: PortId → stable string path.
pub(crate) type PortPathMap = Arc<HashMap<PortId, String>>;

/// Reverse lookup: BlockId → stable string path.
pub(crate) type BlockPathMap = Arc<HashMap<BlockId, String>>;

/// Build a `PortPathMap` from the `signal_to_port` forward mapping.
pub(crate) fn build_port_to_path(signal_to_port: &HashMap<String, PortId>) -> PortPathMap {
    Arc::new(
        signal_to_port
            .iter()
            .map(|(path, port_id)| (*port_id, path.clone()))
            .collect(),
    )
}

/// Convert a `PortId` to a string path using the reverse mapping.
fn port_to_path_str(port_id: PortId, port_to_path: &HashMap<PortId, String>) -> String {
    port_to_path
        .get(&port_id)
        .cloned()
        .unwrap_or_else(|| format!("{:?}", port_id))
}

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
    #[pyo3(get)]
    pub manifold: Option<String>,
    #[pyo3(get)]
    pub representation: Option<String>,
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
/// The `inner` `BlockContext` is the single source of truth; path conversions
/// happen on-the-fly in each getter.
#[pyclass]
#[derive(Clone)]
pub struct PyBlockContext {
    inner: BlockContext,
    port_to_path: PortPathMap,
}

#[pymethods]
impl PyBlockContext {
    #[getter]
    pub fn block_path(&self) -> String {
        self.inner.block_path.clone()
    }

    /// (input_name, source_signal_path)
    #[getter]
    pub fn input_routes(&self) -> Vec<(String, String)> {
        self.inner
            .input_routes
            .iter()
            .map(|(name, port_id)| (name.clone(), port_to_path_str(*port_id, &self.port_to_path)))
            .collect()
    }

    /// (output_name, output_signal_path)
    #[getter]
    pub fn output_ports(&self) -> Vec<(String, String)> {
        self.inner
            .output_ports
            .iter()
            .map(|(name, port_id)| (name.clone(), port_to_path_str(*port_id, &self.port_to_path)))
            .collect()
    }

    /// (state_name, start, size, shape)
    #[getter]
    pub fn state_slices(&self) -> Vec<(String, usize, usize, Vec<usize>)> {
        self.inner
            .state_slices
            .iter()
            .map(|(name, start, dim)| (name.clone(), *start, dim.num_elements(), dim.to_vec()))
            .collect()
    }

    /// (state_path, start, size, shape)
    #[getter]
    pub fn state_slice_paths(&self) -> Vec<(String, usize, usize, Vec<usize>)> {
        self.inner
            .state_port_ids
            .iter()
            .filter_map(|(_name, port_id)| {
                self.inner
                    .state_slices
                    .iter()
                    .find(|(slice_name, _, _)| {
                        let path = port_to_path_str(*port_id, &self.port_to_path);
                        path.ends_with(&format!("::{slice_name}"))
                    })
                    .map(|(_name, start, dim)| {
                        (
                            port_to_path_str(*port_id, &self.port_to_path),
                            *start,
                            dim.num_elements(),
                            dim.to_vec(),
                        )
                    })
            })
            .collect()
    }

    /// (dstate_name, start, size, shape)
    #[getter]
    pub fn discrete_state_slices(&self) -> Vec<(String, usize, usize, Vec<usize>)> {
        self.inner
            .discrete_state_slices
            .iter()
            .map(|(name, start, dim)| (name.clone(), *start, dim.num_elements(), dim.to_vec()))
            .collect()
    }

    /// (dstate_path, start, size, shape)
    #[getter]
    pub fn discrete_state_slice_paths(&self) -> Vec<(String, usize, usize, Vec<usize>)> {
        self.inner
            .dstate_port_ids
            .iter()
            .filter_map(|(_name, port_id)| {
                self.inner
                    .discrete_state_slices
                    .iter()
                    .find(|(slice_name, _, _)| {
                        let path = port_to_path_str(*port_id, &self.port_to_path);
                        path.ends_with(&format!("::{slice_name}"))
                    })
                    .map(|(_name, start, dim)| {
                        (
                            port_to_path_str(*port_id, &self.port_to_path),
                            *start,
                            dim.num_elements(),
                            dim.to_vec(),
                        )
                    })
            })
            .collect()
    }

    /// (param_name, start, size, shape)
    #[getter]
    pub fn param_slices(&self) -> Vec<(String, usize, usize, Vec<usize>)> {
        self.inner
            .param_slices
            .iter()
            .map(|(name, start, dim)| (name.clone(), *start, dim.num_elements(), dim.to_vec()))
            .collect()
    }

    /// (param_path, start, size, shape)
    #[getter]
    pub fn param_slice_paths(&self) -> Vec<(String, usize, usize, Vec<usize>)> {
        self.inner
            .param_slices
            .iter()
            .map(|(name, start, dim)| {
                (
                    format!("{}::{}", self.inner.block_path, name),
                    *start,
                    dim.num_elements(),
                    dim.to_vec(),
                )
            })
            .collect()
    }

    /// (state_name, state_signal_path)
    #[getter]
    pub fn state_port_paths(&self) -> Vec<(String, String)> {
        self.inner
            .state_port_ids
            .iter()
            .map(|(name, port_id)| (name.clone(), port_to_path_str(*port_id, &self.port_to_path)))
            .collect()
    }

    /// (dstate_name, dstate_signal_path)
    #[getter]
    pub fn dstate_port_paths(&self) -> Vec<(String, String)> {
        self.inner
            .dstate_port_ids
            .iter()
            .map(|(name, port_id)| (name.clone(), port_to_path_str(*port_id, &self.port_to_path)))
            .collect()
    }

    /// output_name -> "state" | "input"
    #[getter]
    pub fn output_sources(&self) -> HashMap<String, String> {
        self.inner.output_sources.clone()
    }
}

impl PyBlockContext {
    pub(crate) fn new(inner: BlockContext, port_to_path: PortPathMap) -> Self {
        Self {
            inner,
            port_to_path,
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
    inner: SignalMapping,
    port_to_path: PortPathMap,
}

#[pymethods]
impl PySignalMapping {
    fn __iter__(slf: PyRef<'_, Self>) -> PySignalMappingIterator {
        let items: Vec<_> = slf
            .inner
            .iter()
            .map(|(port_id, start, dim)| {
                let path = port_to_path_str(port_id, &slf.port_to_path);
                (path, start, dim.num_elements(), dim.to_vec())
            })
            .collect();
        PySignalMappingIterator {
            inner: items.into_iter(),
        }
    }

    #[getter]
    fn keys(&self) -> Vec<String> {
        self.inner
            .iter()
            .map(|(port_id, _, _)| port_to_path_str(port_id, &self.port_to_path))
            .collect()
    }

    #[getter]
    fn total_size(&self) -> usize {
        self.inner.total_size()
    }

    /// Return `(start, size, shape)` for a signal path.
    pub fn get_layout(&self, path: &str) -> Option<(usize, usize, Vec<usize>)> {
        // Linear scan — acceptable for the small number of signals per category.
        self.inner
            .iter()
            .find(|(port_id, _, _)| port_to_path_str(*port_id, &self.port_to_path) == path)
            .map(|(_, start, dim)| (start, dim.num_elements(), dim.to_vec()))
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
        for (port_id, start, dim) in self.inner.iter() {
            let path = port_to_path_str(port_id, &self.port_to_path);
            dict.set_item(path, (start, dim.num_elements(), dim.to_vec()))?;
        }
        Ok(dict.into())
    }

    fn __len__(&self) -> usize {
        self.inner.iter().count()
    }

    fn __repr__(&self) -> String {
        format!(
            "SignalMapping(items={}, total_size={})",
            self.inner.iter().count(),
            self.inner.total_size()
        )
    }
}

impl PySignalMapping {
    pub(crate) fn new(inner: SignalMapping, port_to_path: PortPathMap) -> Self {
        Self {
            inner,
            port_to_path,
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
// PyRouting — path-keyed routing table (was: PyConnectionPlan)
// =============================================================================

/// Resolved connection table: sink_path → source_path.
///
/// Proxy chains through subsystem boundaries have already been flattened.
/// Wraps the Rust `RoutingTable` directly — no data is copied eagerly.
#[pyclass]
#[derive(Clone)]
pub struct PyRouting {
    inner: RoutingTable,
    port_to_path: PortPathMap,
    /// Forward lookup: path → PortId (for reverse lookups in getter methods)
    path_to_port: Arc<HashMap<String, PortId>>,
}

#[pymethods]
impl PyRouting {
    /// Get the source signal path for a sink signal path.
    pub fn get_source(&self, sink: &str) -> Option<String> {
        let sink_port = self.path_to_port.get(sink)?;
        let src_port = self.inner.get_source(*sink_port)?;
        Some(port_to_path_str(src_port, &self.port_to_path))
    }

    /// Resolve a sink path through the full proxy chain to the ultimate source.
    ///
    /// Unlike `get_source` which returns the immediate source, this follows
    /// the proxy chain recursively until reaching a non-proxy source port.
    pub fn resolve_source(&self, sink: &str) -> Option<String> {
        let sink_port = self.path_to_port.get(sink)?;
        let src_port = self.inner.resolve_source(*sink_port)?;
        Some(port_to_path_str(src_port, &self.port_to_path))
    }

    /// Check whether a sink has a source.
    pub fn has_source(&self, sink: &str) -> bool {
        self.path_to_port
            .get(sink)
            .is_some_and(|sink_port| self.inner.has_source(*sink_port))
    }

    /// Get all routes as a dict.
    pub fn dump(&self, py: Python<'_>) -> PyResult<Py<PyDict>> {
        let dict = PyDict::new(py);
        for (sink_port, src_port) in self.inner.iter() {
            let sink_path = port_to_path_str(sink_port, &self.port_to_path);
            let src_path = port_to_path_str(src_port, &self.port_to_path);
            dict.set_item(sink_path, src_path)?;
        }
        Ok(dict.into())
    }

    fn __len__(&self) -> usize {
        self.inner.len()
    }

    fn __bool__(&self) -> bool {
        !self.inner.is_empty()
    }

    fn __repr__(&self) -> String {
        format!("Routing(routes={})", self.inner.len())
    }
}

impl PyRouting {
    pub(crate) fn new(
        inner: RoutingTable,
        port_to_path: PortPathMap,
        path_to_port: Arc<HashMap<String, PortId>>,
    ) -> Self {
        Self {
            inner,
            port_to_path,
            path_to_port,
        }
    }
}

// =============================================================================
// PyEffectLayout
// =============================================================================

/// Layout for effect signals.
///
/// Uses string paths such as `"Root.plant::gravity_norm"`.
/// EffectLayout is already string-keyed, so no PortId conversion is needed.
#[pyclass]
#[derive(Clone)]
pub struct PyEffectLayout {
    inner: EffectLayout,
}

#[pymethods]
impl PyEffectLayout {
    #[getter]
    fn paths(&self) -> Vec<String> {
        self.inner.paths().to_vec()
    }

    #[getter]
    fn total_size(&self) -> usize {
        self.inner.total_size()
    }

    fn __iter__(slf: PyRef<'_, Self>) -> PyEffectLayoutIterator {
        let items: Vec<_> = slf
            .inner
            .iter()
            .map(|(path, start, dim)| (path.to_string(), start, dim.num_elements(), dim.to_vec()))
            .collect();
        PyEffectLayoutIterator {
            inner: items.into_iter(),
        }
    }

    pub fn get_layout(&self, path: &str) -> Option<(usize, usize, Vec<usize>)> {
        self.inner
            .get_layout(path)
            .map(|(start, dim)| (start, dim.num_elements(), dim.to_vec()))
    }

    pub fn get_start(&self, path: &str) -> Option<usize> {
        self.inner.get_start(path)
    }

    pub fn get_size(&self, path: &str) -> Option<usize> {
        self.inner.get_size(path)
    }

    pub fn contains(&self, path: &str) -> bool {
        self.inner.contains(path)
    }

    pub fn dump(&self, py: Python<'_>) -> PyResult<Py<PyDict>> {
        let dict = PyDict::new(py);
        for (path, start, dim) in self.inner.iter() {
            dict.set_item(path, (start, dim.num_elements(), dim.to_vec()))?;
        }
        Ok(dict.into())
    }

    fn __len__(&self) -> usize {
        self.inner.len()
    }

    fn __repr__(&self) -> String {
        format!(
            "EffectLayout(effects={}, total_size={})",
            self.inner.len(),
            self.inner.total_size()
        )
    }
}

impl PyEffectLayout {
    pub(crate) fn new(inner: EffectLayout) -> Self {
        Self { inner }
    }
}

#[pyclass]
pub struct PyEffectLayoutIterator {
    inner: std::vec::IntoIter<(String, usize, usize, Vec<usize>)>,
}

#[pymethods]
impl PyEffectLayoutIterator {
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

    pub fn dump(&self, py: Python<'_>) -> PyResult<Py<PyDict>> {
        let dict = PyDict::new(py);
        dict.set_item("n_continuous_states", self.inner.n_continuous_states)?;
        dict.set_item("n_discrete_states", self.inner.n_discrete_states)?;
        dict.set_item("n_parameters", self.inner.n_parameters)?;
        dict.set_item("n_inputs", self.inner.n_inputs)?;
        dict.set_item("n_outputs", self.inner.n_outputs)?;
        Ok(dict.into())
    }

    fn __repr__(&self) -> String {
        format!(
            "ModelDimensions(x={}, z={}, p={}, u={}, y={})",
            self.inner.n_continuous_states,
            self.inner.n_discrete_states,
            self.inner.n_parameters,
            self.inner.n_inputs,
            self.inner.n_outputs,
        )
    }
}

impl PyModelDimensions {
    pub(crate) fn new(inner: ModelDimensions) -> Self {
        Self { inner }
    }
}

// =============================================================================
// PyVectorLayout
// =============================================================================

#[pyclass]
#[derive(Clone)]
pub struct PyManifoldSegment {
    #[pyo3(get)]
    pub path: String,
    #[pyo3(get)]
    pub manifold: String,
    #[pyo3(get)]
    pub representation: Option<String>,
    #[pyo3(get)]
    pub storage_start: usize,
    #[pyo3(get)]
    pub storage_end: usize,
    #[pyo3(get)]
    pub tangent_start: usize,
    #[pyo3(get)]
    pub tangent_end: usize,
    #[pyo3(get)]
    pub storage_shape: Vec<usize>,
}

/// Complete memory layout for all signal vectors in a model.
///
/// Contains one `PySignalMapping` per signal category, all path-keyed.
/// The `inner` `VectorLayout` is the single source of truth.
#[pyclass]
#[derive(Clone)]
pub struct PyVectorLayout {
    inner: VectorLayout,
    port_to_path: PortPathMap,
}

#[pymethods]
impl PyVectorLayout {
    #[getter]
    pub fn inputs(&self) -> PySignalMapping {
        PySignalMapping::new(self.inner.inputs.clone(), self.port_to_path.clone())
    }

    #[getter]
    pub fn continuous_states(&self) -> PySignalMapping {
        PySignalMapping::new(
            self.inner.continuous_states.clone(),
            self.port_to_path.clone(),
        )
    }

    #[getter]
    pub fn continuous_tangents(&self) -> PySignalMapping {
        PySignalMapping::new(
            self.inner.continuous_tangents.clone(),
            self.port_to_path.clone(),
        )
    }

    #[getter]
    pub fn discrete_states(&self) -> PySignalMapping {
        PySignalMapping::new(
            self.inner.discrete_states.clone(),
            self.port_to_path.clone(),
        )
    }

    #[getter]
    pub fn outputs(&self) -> PySignalMapping {
        PySignalMapping::new(self.inner.outputs.clone(), self.port_to_path.clone())
    }

    #[getter]
    pub fn parameters(&self) -> PySignalMapping {
        PySignalMapping::new(self.inner.parameters.clone(), self.port_to_path.clone())
    }

    #[getter]
    pub fn dimensions(&self) -> PyModelDimensions {
        PyModelDimensions::new(self.inner.dimensions())
    }

    #[getter]
    pub fn manifold_segments_plan(&self) -> PyResult<Vec<PyManifoldSegment>> {
        self.inner
            .build_manifold_segments_plan()
            .map(|segments| {
                segments
                    .into_iter()
                    .map(|segment| PyManifoldSegment {
                        path: port_to_path_str(segment.port_id, &self.port_to_path),
                        manifold: segment.manifold.to_string(),
                        representation: segment
                            .representation
                            .map(|representation| representation.to_string()),
                        storage_start: segment.storage_start,
                        storage_end: segment.storage_end,
                        tangent_start: segment.tangent_start,
                        tangent_end: segment.tangent_end,
                        storage_shape: segment.storage_shape,
                    })
                    .collect()
            })
            .map_err(Into::into)
    }

    pub fn has_continuous_dynamics(&self) -> bool {
        self.inner.dimensions().n_continuous_states > 0
    }

    pub fn has_discrete_dynamics(&self) -> bool {
        self.inner.dimensions().n_discrete_states > 0
    }

    fn __repr__(&self) -> String {
        let dims = self.inner.dimensions();
        format!(
            "VectorLayout(x={}, z={}, p={}, u={}, y={})",
            dims.n_continuous_states,
            dims.n_discrete_states,
            dims.n_parameters,
            dims.n_inputs,
            dims.n_outputs,
        )
    }
}

impl PyVectorLayout {
    pub(crate) fn new(inner: VectorLayout, port_to_path: PortPathMap) -> Self {
        Self {
            inner,
            port_to_path,
        }
    }
}

// =============================================================================
// PySlicePlan
// =============================================================================

#[pyclass]
#[derive(Clone)]
pub struct PySlicePlan {
    inner: SlicePlan,
}

#[pymethods]
impl PySlicePlan {
    #[getter]
    pub fn slices(&self) -> Vec<(usize, usize, Vec<usize>, String)> {
        self.inner
            .iter()
            .map(|(start, dim, key)| (start, dim.num_elements(), dim.to_vec(), key.to_string()))
            .collect()
    }

    #[getter]
    pub fn total_size(&self) -> usize {
        self.inner.total_size()
    }

    #[getter]
    pub fn keys(&self) -> Vec<String> {
        self.inner
            .keys()
            .into_iter()
            .map(|s| s.to_string())
            .collect()
    }

    pub fn __len__(&self) -> usize {
        self.inner.len()
    }

    pub fn __bool__(&self) -> bool {
        !self.inner.is_empty()
    }

    pub fn __iter__(&self) -> PySlicePlanIterator {
        PySlicePlanIterator {
            inner: self.slices().into_iter(),
        }
    }

    pub fn __repr__(&self) -> String {
        format!(
            "SlicePlan(slices={}, total_size={})",
            self.inner.len(),
            self.inner.total_size()
        )
    }
}

impl PySlicePlan {
    pub(crate) fn new(inner: SlicePlan) -> Self {
        Self { inner }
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

// =============================================================================
// PyExecutionSchedule — path-keyed execution schedule
// =============================================================================

/// Iterator for ExecutionSchedule: yields block paths in execution order.
#[pyclass]
pub struct PyExecutionScheduleIterator {
    inner: std::vec::IntoIter<String>,
}

#[pymethods]
impl PyExecutionScheduleIterator {
    fn __iter__(slf: PyRef<'_, Self>) -> PyRef<'_, Self> {
        slf
    }
    fn __next__(&mut self) -> Option<String> {
        self.inner.next()
    }
}

/// Python-facing execution schedule.
///
/// Provides the topologically sorted order in which blocks should be
/// executed. All block identities are **path-keyed** strings.
/// Wraps the Rust `ExecutionSchedule` directly — dependency lookups go
/// through petgraph on demand rather than being eagerly materialised.
#[pyclass]
#[derive(Clone)]
pub struct PyExecutionSchedule {
    inner: ExecutionSchedule,
    block_to_path: BlockPathMap,
    path_to_block: Arc<HashMap<String, BlockId>>,
}

#[pymethods]
impl PyExecutionSchedule {
    /// Execution order as a list of stable block paths.
    #[getter]
    pub fn order(&self) -> Vec<String> {
        self.inner
            .order()
            .iter()
            .filter_map(|id| self.block_to_path.get(id).cloned())
            .collect()
    }

    /// Get the position (0-based index) of a block in the schedule.
    pub fn position(&self, block_path: &str) -> Option<usize> {
        let id = self.path_to_block.get(block_path)?;
        self.inner.position(*id)
    }

    /// Get the list of block paths that `block_path` directly depends on.
    pub fn dependencies_of(&self, block_path: &str) -> Vec<String> {
        match self.path_to_block.get(block_path) {
            Some(id) => self
                .inner
                .dependencies_of(*id)
                .filter_map(|dep_id| self.block_to_path.get(&dep_id).cloned())
                .collect(),
            None => vec![],
        }
    }

    /// Get the list of block paths that directly depend on `block_path`.
    pub fn dependents_of(&self, block_path: &str) -> Vec<String> {
        match self.path_to_block.get(block_path) {
            Some(id) => self
                .inner
                .dependents_of(*id)
                .filter_map(|dep_id| self.block_to_path.get(&dep_id).cloned())
                .collect(),
            None => vec![],
        }
    }

    /// Number of blocks in the schedule.
    pub fn __len__(&self) -> usize {
        self.inner.len()
    }

    /// Whether the schedule is non-empty.
    pub fn __bool__(&self) -> bool {
        !self.inner.is_empty()
    }

    pub fn __iter__(&self) -> PyExecutionScheduleIterator {
        PyExecutionScheduleIterator {
            inner: self.order().into_iter(),
        }
    }

    pub fn __repr__(&self) -> String {
        format!("ExecutionSchedule(blocks={})", self.inner.len())
    }
}

impl PyExecutionSchedule {
    pub(crate) fn new(
        inner: ExecutionSchedule,
        block_to_path: BlockPathMap,
        path_to_block: Arc<HashMap<String, BlockId>>,
    ) -> Self {
        Self {
            inner,
            block_to_path,
            path_to_block,
        }
    }
}
