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
use crate::ffi::authoring::PySystemIr;
use crate::ffi::builder::PyIrBuilder;
use crate::ffi::context::PyExecutionPlan;
use crate::ffi::topology::PyTopology;
use crate::semantic::ir::SystemIr;

fn compile_system_ir_inner(
    py: Python,
    system_ir: SystemIr,
) -> PyResult<crate::ffi::semantic::PyCompiledPlan> {
    use crate::analysis::{ExecutionPlan, ExecutionSchedule, RoutingTable, VectorLayout};
    use crate::semantic::checker::validate;
    use crate::semantic::materializer::materialize;
    use crate::semantic::planned::CompiledPlan;

    // 1. Validate
    let ops = crate::semantic::ops::OpRegistry::new();
    let diagnostics = validate(&system_ir, &ops);

    // 2. Materialize (SystemIR → Topology)
    let mat = materialize(&system_ir).map_err(|e| {
        pyo3::exceptions::PyRuntimeError::new_err(format!("Materialization failed: {e}"))
    })?;

    let topo_inner = mat.topology;

    // 3. Analyze (existing Rust pipeline)
    let routing = RoutingTable::from_topology(&topo_inner)
        .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(format!("Routing: {e}")))?;
    let layout = VectorLayout::from_topology(&topo_inner)
        .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(format!("Layout: {e}")))?;
    let schedule = ExecutionSchedule::from_topology(&topo_inner, &routing)
        .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(format!("Schedule: {e}")))?;
    let execution_plan = ExecutionPlan::from_analysis(&topo_inner, &routing, &schedule, &layout, Some(&mat.block_interfaces))
        .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(format!("Execution plan: {e}")))?;
    let execution_order: Vec<crate::model::BlockId> = schedule.order().to_vec();

    let py_topo = Py::new(py, PyTopology::from_inner(topo_inner))?;

    // 4. Static probe layout from effects IR
    let probe_layout = crate::semantic::materializer::build_probe_layout(&system_ir);
    let block_programs = crate::semantic::materializer::build_block_programs(&system_ir);

    Ok(crate::ffi::semantic::PyCompiledPlan::new(
        CompiledPlan {
            routing: Some(routing),
            schedule: Some(schedule),
            layout: Some(layout),
            execution_plan: Some(execution_plan),
            execution_order,
            signal_to_port: mat.signal_to_port,
            port_metadata: mat.port_metadata,
            param_defaults: mat.param_defaults,
            block_interfaces: mat.block_interfaces,
            block_programs,
            probe_layout,
            diagnostics,
        },
        py_topo,
    ))
}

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
            None,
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

    /// Compile directly from SystemIR JSON, bypassing Python TopologyMaterializer.
    ///
    /// This is the new unified entry point: deserialize → validate →
    /// materialize → analyze — all in Rust. Returns a [`PyCompiledPlan`].
    #[staticmethod]
    pub fn compile_system_ir(
        py: Python,
        ir_json: &str,
    ) -> PyResult<crate::ffi::semantic::PyCompiledPlan> {
        let system_ir: SystemIr = serde_json::from_str(ir_json).map_err(|e| {
            pyo3::exceptions::PyValueError::new_err(format!("Invalid SystemIR JSON: {e}"))
        })?;
        compile_system_ir_inner(py, system_ir)
    }

    /// Compile directly from a Rust-owned PySystemIr object.
    #[staticmethod]
    pub fn compile_py_system_ir(
        py: Python,
        system_ir: PyRef<'_, PySystemIr>,
    ) -> PyResult<crate::ffi::semantic::PyCompiledPlan> {
        compile_system_ir_inner(py, system_ir.clone_inner())
    }

    /// Compile directly from a PyIrBuilder (no JSON roundtrip).
    #[staticmethod]
    pub fn compile_from_builder(
        py: Python,
        builder: PyRef<'_, PyIrBuilder>,
    ) -> PyResult<crate::ffi::semantic::PyCompiledPlan> {
        let system_ir = builder.ir.clone();
        compile_system_ir_inner(py, system_ir)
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
