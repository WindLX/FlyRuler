//! Python FFI for execution context functionality.
//!
//! Provides pre-computed execution plans and slice information for efficient
//! Python-side closure assembly.

use pyo3::prelude::*;

use crate::analysis::{BlockContext, ExecutionPlan, SlicePlan};
use crate::model::{BlockId, PortId};

// Iterator for SlicePlan (start, size, shape, key)
#[pyclass]
pub struct PySlicePlanIterator {
    inner: std::vec::IntoIter<(usize, usize, Vec<usize>, String)>,
}

#[pymethods]
impl PySlicePlanIterator {
    fn __iter__(slf: PyRef<Self>) -> PyRef<Self> {
        slf
    }

    fn __next__(&mut self) -> Option<(usize, usize, Vec<usize>, String)> {
        self.inner.next()
    }
}

/// Python-facing slice plan.
///
/// Describes how to slice a flat vector into named signals,
/// or pack named signals into a flat vector.
#[pyclass]
#[derive(Clone)]
pub struct PySlicePlan {
    inner: SlicePlan,
}

#[pymethods]
impl PySlicePlan {
    /// Get all slices with shape as a list of (start, size, shape, key) tuples.
    #[getter]
    pub fn slices(&self) -> Vec<(usize, usize, Vec<usize>, String)> {
        self.inner
            .iter()
            .map(|(start, dim, key)| (start, dim.num_elements(), dim.to_vec(), key.to_string()))
            .collect()
    }

    /// Total size of the flat vector.
    #[getter]
    pub fn total_size(&self) -> usize {
        self.inner.total_size()
    }

    /// Get all slice keys.
    #[getter]
    pub fn keys(&self) -> Vec<String> {
        self.inner
            .keys()
            .into_iter()
            .map(|s| s.to_string())
            .collect()
    }

    /// Number of slices.
    pub fn __len__(&self) -> usize {
        self.inner.len()
    }

    /// Check if the plan is empty.
    pub fn __bool__(&self) -> bool {
        !self.inner.is_empty()
    }

    /// Iterate over all (start, size, shape, key) tuples - backward compatible.
    pub fn __iter__(&self) -> PySlicePlanIterator {
        PySlicePlanIterator {
            inner: self.slices().into_iter(),
        }
    }

    /// Iterate over all (start, size, shape, key) tuples - with shape info.
    pub fn iter(&self) -> PySlicePlanIterator {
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

/// Python-facing block execution context.
///
/// Contains all pre-computed information needed to execute a single Block.
/// This includes:
/// - Block identification (ID, name)
/// - Input routing (which source port provides each input)
/// - State slices (where each state is located in the flat state vector)
/// - Parameter slices (where each parameter is located in the flat parameter vector)
/// - Output port IDs (for writing computed outputs)
///
/// The context is used during simulation to efficiently map between
/// flat vectors and individual block signals.
#[pyclass]
#[derive(Clone)]
pub struct PyBlockContext {
    inner: BlockContext,
}

#[pymethods]
impl PyBlockContext {
    /// Get the Block ID.
    #[getter]
    pub fn block_id(&self) -> BlockId {
        self.inner.block_id
    }

    /// Get the Block name.
    #[getter]
    pub fn block_name(&self) -> String {
        self.inner.block_name.clone()
    }

    /// Get input routes as [(input_port_name, source_port_id)].
    #[getter]
    pub fn input_routes(&self) -> Vec<(String, PortId)> {
        self.inner.input_routes.clone()
    }

    /// Get continuous state slices as [(state_name, start, size, shape)]
    #[getter]
    pub fn state_slices(&self) -> Vec<(String, usize, usize, Vec<usize>)> {
        self.inner
            .state_slices
            .iter()
            .map(|(name, start, dim)| (name.clone(), *start, dim.num_elements(), dim.to_vec()))
            .collect()
    }

    /// Get discrete state slices as [(dstate_name, start, size, shape)].
    #[getter]
    pub fn discrete_state_slices(&self) -> Vec<(String, usize, usize, Vec<usize>)> {
        self.inner
            .discrete_state_slices
            .iter()
            .map(|(name, start, dim)| (name.clone(), *start, dim.num_elements(), dim.to_vec()))
            .collect()
    }

    /// Get parameter slices as [(param_name, start, size, shape)].
    #[getter]
    pub fn param_slices(&self) -> Vec<(String, usize, usize, Vec<usize>)> {
        self.inner
            .param_slices
            .iter()
            .map(|(name, start, dim)| (name.clone(), *start, dim.num_elements(), dim.to_vec()))
            .collect()
    }

    /// Get output ports as [(output_name, port_id)].
    #[getter]
    pub fn output_ports(&self) -> Vec<(String, PortId)> {
        self.inner.output_ports.clone()
    }

    /// Get continuous state name → PortId mapping.
    #[getter]
    pub fn state_port_ids(&self) -> Vec<(String, PortId)> {
        self.inner.state_port_ids.clone()
    }

    /// Get discrete state name → PortId mapping.
    #[getter]
    pub fn dstate_port_ids(&self) -> Vec<(String, PortId)> {
        self.inner.dstate_port_ids.clone()
    }

    /// Get output source classification: {output_name → "state" | "input"}.
    #[getter]
    pub fn output_sources(&self) -> std::collections::HashMap<String, String> {
        self.inner.output_sources.clone()
    }

    /// Get the block's IR path (e.g., "Root.block_name").
    #[getter]
    pub fn block_path(&self) -> String {
        self.inner.block_path.clone()
    }

    pub fn __repr__(&self) -> String {
        format!(
            "BlockContext(name='{}', inputs={}, outputs={}, states={}, dstates={}, params={})",
            self.inner.block_name,
            self.inner.input_routes.len(),
            self.inner.output_ports.len(),
            self.inner.state_slices.len(),
            self.inner.discrete_state_slices.len(),
            self.inner.param_slices.len(),
        )
    }
}

impl PyBlockContext {
    pub(crate) fn new(inner: BlockContext) -> Self {
        Self { inner }
    }
}

/// Python-facing execution plan.
///
/// Contains all pre-computed information needed to execute the entire system:
/// - Block contexts in execution order
/// - Slice plans for each signal type (states, inputs, outputs, parameters)
/// - Port ID mappings for system inputs/outputs
///
/// This is the complete "compiled" form of a model, ready for simulation.
#[pyclass]
#[derive(Clone)]
pub struct PyExecutionPlan {
    inner: ExecutionPlan,
}

#[pymethods]
impl PyExecutionPlan {
    /// Get the list of block contexts in execution order.
    #[getter]
    pub fn contexts(&self) -> Vec<PyBlockContext> {
        self.inner
            .contexts
            .iter()
            .map(|ctx| PyBlockContext::new(ctx.clone()))
            .collect()
    }

    /// Get the continuous states slice plan.
    #[getter]
    pub fn continuous_states_plan(&self) -> PySlicePlan {
        PySlicePlan::new(self.inner.continuous_states_plan.clone())
    }

    /// Get the continuous tangent/velocity slice plan.
    #[getter]
    pub fn continuous_tangents_plan(&self) -> PySlicePlan {
        PySlicePlan::new(self.inner.continuous_tangents_plan.clone())
    }

    /// Get the discrete states slice plan.
    #[getter]
    pub fn discrete_states_plan(&self) -> PySlicePlan {
        PySlicePlan::new(self.inner.discrete_states_plan.clone())
    }

    /// Get the parameters slice plan.
    #[getter]
    pub fn parameters_plan(&self) -> PySlicePlan {
        PySlicePlan::new(self.inner.parameters_plan.clone())
    }

    /// Get the system inputs slice plan.
    #[getter]
    pub fn inputs_plan(&self) -> PySlicePlan {
        PySlicePlan::new(self.inner.inputs_plan.clone())
    }

    /// Get the system outputs slice plan.
    #[getter]
    pub fn outputs_plan(&self) -> PySlicePlan {
        PySlicePlan::new(self.inner.outputs_plan.clone())
    }

    /// Get the system input port IDs as [(port_name, port_id)].
    #[getter]
    pub fn input_port_ids(&self) -> Vec<(String, PortId)> {
        self.inner.input_port_ids.clone()
    }

    /// Get the system output routes as [(output_port_id, source_port_id)].
    /// source_port_id is None if the output is not connected.
    #[getter]
    pub fn output_routes(&self) -> Vec<(PortId, Option<PortId>)> {
        self.inner.output_routes.clone()
    }

    /// Get the number of blocks in the execution plan.
    pub fn __len__(&self) -> usize {
        self.inner.contexts.len()
    }

    /// Check if the plan is not empty.
    pub fn __bool__(&self) -> bool {
        !self.inner.contexts.is_empty()
    }

    pub fn __repr__(&self) -> String {
        format!(
            "ExecutionPlan(blocks={}, x={}, xd={}, p={}, u={}, y={})",
            self.inner.contexts.len(),
            self.inner.continuous_states_plan.total_size(),
            self.inner.discrete_states_plan.total_size(),
            self.inner.parameters_plan.total_size(),
            self.inner.inputs_plan.total_size(),
            self.inner.outputs_plan.total_size(),
        )
    }
}

impl PyExecutionPlan {
    pub(crate) fn new(inner: ExecutionPlan) -> Self {
        Self { inner }
    }
}
