//! Python FFI for compiler functionality.
//!
//! The Compiler orchestrates topology analysis and provides compiled model information.
//!
//! Workflow:
//! 1. Python creates Compiler with a Topology
//! 2. Python calls analyze() which computes:
//!    - Routing table (which ports connect to which)
//!    - Execution schedule (topologically sorted block execution order)
//!    - Vector layout (memory layout for state vectors, inputs, outputs, etc.)
//!    - Execution plan (pre-computed slicing and routing info for Python closures)
//! 3. Python can query the compiled results to understand the model structure

use pyo3::prelude::*;
use pyo3::types::PyDict;

use crate::analysis::ExecutionPlan;
use crate::error::{FlyRulerError, IntoPyResult};
use crate::ffi::analysis::{PyExecutionSchedule, PyRoutingTable, PyVectorLayout};
use crate::ffi::context::PyExecutionPlan;
use crate::ffi::topology::PyTopology;

/// Python-facing compiler that orchestrates topology analysis.
///
/// This class analyzes the topology and provides access to:
/// - Routing table: maps input ports to their source output ports
/// - Execution schedule: topologically sorted block execution order
/// - Vector layout: memory layout for all signal vectors
/// - Execution plan: pre-computed slicing and routing info for Python closures
#[pyclass]
pub struct PyCompiler {
    /// Reference to the topology
    topology: Py<PyTopology>,

    /// Routing table (computed during analysis)
    routing: Option<PyRoutingTable>,

    /// Execution schedule (computed during analysis)
    schedule: Option<PyExecutionSchedule>,

    /// Vector layout (computed during analysis)
    layout: Option<PyVectorLayout>,

    /// Execution plan (computed during analysis)
    execution_plan: Option<PyExecutionPlan>,
}

#[pymethods]
impl PyCompiler {
    /// Create a new compiler for the given topology.
    #[new]
    pub fn new(topology: Py<PyTopology>) -> Self {
        Self {
            topology,
            routing: None,
            schedule: None,
            layout: None,
            execution_plan: None,
        }
    }

    /// Analyze the topology and prepare all compiled information.
    ///
    /// This computes:
    /// - Routing table: resolves proxy chains and maps inputs to outputs
    /// - Connection validation: ensures all block inputs are properly connected
    /// - Vector layout: computes memory layout for all signal vectors
    /// - Execution schedule: topologically sorts blocks based on dependencies
    /// - Execution plan: pre-computed slicing and routing info for Python closures
    ///
    /// # Errors
    ///
    /// Returns error if:
    /// - Any block input is not connected to a source
    /// - Any non-root system proxy is not connected
    /// - Algebraic loop is detected
    pub fn analyze(&mut self, py: Python) -> PyResult<()> {
        let topo_ref = self.topology.borrow(py);

        // Build routing table
        let routing = PyRoutingTable::from_topology(&topo_ref)?;

        // Build vector layout
        let layout = PyVectorLayout::from_topology(&topo_ref)?;

        // Build execution schedule (needs routing table)
        let schedule = PyExecutionSchedule::from_topology(&topo_ref, &routing)?;

        // Build execution plan
        let execution_plan = ExecutionPlan::from_analysis(
            topo_ref.inner(),
            routing.inner(),
            schedule.inner(),
            layout.inner(),
        )?;

        // Store results
        self.routing = Some(routing);
        self.layout = Some(layout);
        self.schedule = Some(schedule);
        self.execution_plan = Some(PyExecutionPlan::new(execution_plan));

        Ok(())
    }

    /// Check if the topology has been analyzed.
    #[getter]
    pub fn is_analyzed(&self) -> bool {
        self.routing.is_some()
            && self.schedule.is_some()
            && self.layout.is_some()
            && self.execution_plan.is_some()
    }

    /// Get the routing table.
    ///
    /// Returns the routing table that maps input ports to their source output ports.
    /// Must call analyze() first.
    #[getter]
    pub fn get_routing(&self) -> PyResult<PyRoutingTable> {
        self.routing
            .clone()
            .ok_or(FlyRulerError::AnalysisNotPerformed)
            .into_py()
    }

    /// Get the execution schedule.
    ///
    /// Returns the topologically sorted execution schedule.
    /// Must call analyze() first.
    #[getter]
    pub fn get_schedule(&self) -> PyResult<PyExecutionSchedule> {
        self.schedule
            .clone()
            .ok_or(FlyRulerError::AnalysisNotPerformed)
            .into_py()
    }

    /// Get the vector layout.
    ///
    /// Returns the memory layout information for all signal vectors.
    /// Must call analyze() first.
    #[getter]
    pub fn get_layout(&self) -> PyResult<PyVectorLayout> {
        self.layout
            .clone()
            .ok_or(FlyRulerError::AnalysisNotPerformed)
            .into_py()
    }

    /// Get the execution plan.
    ///
    /// Returns the pre-computed execution plan with slicing and routing info.
    /// Must call analyze() first.
    #[getter]
    pub fn get_execution_plan(&self) -> PyResult<PyExecutionPlan> {
        self.execution_plan
            .clone()
            .ok_or(FlyRulerError::AnalysisNotPerformed)
            .into_py()
    }

    /// Get the execution order (list of BlockIds).
    ///
    /// Convenience method that returns just the block execution order.
    /// Must call analyze() first.
    #[getter]
    pub fn get_execution_order(&self) -> PyResult<Vec<crate::model::BlockId>> {
        match &self.schedule {
            Some(schedule) => Ok(schedule.order()),
            None => Err(FlyRulerError::AnalysisNotPerformed).into_py(),
        }
    }

    /// Get model dimensions.
    ///
    /// Returns a tuple of (n_continuous_states, n_discrete_states, n_parameters, n_inputs, n_outputs).
    /// Must call analyze() first.
    #[getter]
    pub fn get_dimensions(&self, py: Python) -> PyResult<Py<PyDict>> {
        match &self.layout {
            Some(layout) => Ok(layout.dimensions().dump(py)?),
            None => Err(FlyRulerError::AnalysisNotPerformed).into_py(),
        }
    }

    /// Get a reference to the topology.
    #[getter]
    pub fn get_topology(&self, py: Python) -> Py<PyTopology> {
        self.topology.clone_ref(py)
    }

    pub fn __bool__(&self) -> bool {
        self.is_analyzed()
    }

    pub fn __repr__(&self) -> String {
        if self.is_analyzed() {
            "Compiler(analyzed=true)".to_string()
        } else {
            "Compiler(analyzed=false)".to_string()
        }
    }
}
