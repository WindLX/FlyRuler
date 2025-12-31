//! Python FFI for compiler functionality.
//!
//! The Compiler traces Python Block's compute_* methods and generates IR.
//!
//! Workflow:
//! 1. Python creates Compiler with a Topology
//! 2. Python registers all Block instances
//! 3. Python calls compile() which:
//!    - Creates Source symbols for each block's inputs/states/params
//!    - Calls block.compute_outputs(t, x, xd, u, p) -> y (Python drives, Rust traces)
//!    - Calls block.compute_derivatives(t, x, xd, u, p) -> x_dot
//!    - Calls block.compute_next_step(t, x, xd, u, p) -> xd_next
//!    - Records the returned Symbols as Sinks (Output, Derivative, NextState)
//! 4. Returns the compiled IrGraph

use pyo3::prelude::*;
use pyo3::types::PyDict;
use std::collections::HashMap;

use super::symbol::PySymbol;
use super::topology::PyTopology;
use super::types::PySignalGroup;
use crate::compiler::CompilerAnalysis;
use crate::core::ids::{BlockId, PortId};
use crate::core::ir::{IrGraph, OpType};
use crate::core::topology::Topology;
use crate::core::tracer::{start_tracing, stop_tracing_full, with_tracer};
use crate::core::types::Dimension;
use crate::error::{FlyRulerError, IntoPyResult};

/// Python-facing compiler that traces Block compute methods and generates IR.
///
/// This class is called from Python side. When compile() is called,
/// it creates symbolic inputs and calls Python's compute_* methods,
/// tracing all operations into an IR graph.
#[pyclass(name = "PyCompiler")]
pub struct PyCompiler {
    /// Reference to the topology
    topology: Py<PyTopology>,

    /// Compiled analysis results (routing, layout, schedule)
    analysis: Option<CompilerAnalysis>,

    /// Map from BlockId to Python Block instance
    /// Python must register all blocks before compilation
    block_instances: HashMap<BlockId, Py<PyAny>>,

    /// The compiled IR graph (after compile() is called)
    ir_graph: Option<IrGraph>,
}

#[pymethods]
impl PyCompiler {
    /// Create a new compiler for the given topology.
    #[new]
    pub fn new(topology: Py<PyTopology>) -> Self {
        Self {
            topology,
            analysis: None,
            block_instances: HashMap::new(),
            ir_graph: None,
        }
    }

    /// Register a Python Block instance for a given BlockId.
    ///
    /// Python must register all blocks before compilation.
    pub fn register_block(&mut self, block_id: BlockId, block_instance: Py<PyAny>) {
        self.block_instances.insert(block_id, block_instance);
    }

    /// Analyze the topology and prepare for compilation.
    ///
    /// This computes routing table, execution schedule, and vector layout.
    pub fn analyze(&mut self, py: Python) -> PyResult<()> {
        let topo_ref = self.topology.borrow(py);
        let topology: &Topology = &topo_ref.inner;

        let analysis = CompilerAnalysis::analyze(topology)?;

        self.analysis = Some(analysis);
        Ok(())
    }

    /// Get the execution order (list of BlockIds).
    pub fn get_execution_order(&self) -> PyResult<Vec<BlockId>> {
        match &self.analysis {
            Some(analysis) => Ok(analysis.schedule.order().to_vec()),
            None => Err(FlyRulerError::CompilationError(
                "Must call analyze() before getting execution order".to_string(),
            )
            .into()),
        }
    }

    /// Get model dimensions.
    pub fn get_dimensions(&self) -> PyResult<(usize, usize, usize, usize, usize)> {
        match &self.analysis {
            Some(analysis) => {
                let dims = analysis.dimensions();
                Ok((
                    dims.n_continuous_states,
                    dims.n_discrete_states,
                    dims.n_parameters,
                    dims.n_inputs,
                    dims.n_outputs,
                ))
            }
            None => Err(FlyRulerError::CompilationError(
                "Must call analyze() before getting dimensions".to_string(),
            )
            .into()),
        }
    }

    /// Get the Python Block instance for a given BlockId.
    pub fn get_block(&self, block_id: BlockId, py: Python) -> PyResult<Py<PyAny>> {
        self.block_instances
            .get(&block_id)
            .map(|obj| obj.clone_ref(py))
            .ok_or(
                FlyRulerError::CompilationError(format!("Block {:?} not registered", block_id))
                    .into(),
            )
    }

    /// Check if all blocks are registered.
    pub fn check_all_blocks_registered(&self, py: Python) -> PyResult<bool> {
        let topo_ref = self.topology.borrow(py);
        let topology: &Topology = &topo_ref.inner;

        for (block_id, _) in topology.blocks.iter() {
            if !self.block_instances.contains_key(&block_id) {
                return Ok(false);
            }
        }
        Ok(true)
    }

    /// Get vector layout information.
    ///
    /// Returns a dictionary with layout information for each signal type.
    pub fn get_vector_layout(&self, py: Python) -> PyResult<Py<PyAny>> {
        match &self.analysis {
            Some(analysis) => {
                let layout = &analysis.layout;
                let dict = pyo3::types::PyDict::new(py);

                // Continuous states
                let x_dict = pyo3::types::PyDict::new(py);
                for (port_id, start, size) in layout.continuous_states.iter() {
                    x_dict.set_item(format!("{:?}", port_id), (start, size))?;
                }
                dict.set_item("x", x_dict)?;

                // Discrete states
                let xd_dict = pyo3::types::PyDict::new(py);
                for (port_id, start, size) in layout.discrete_states.iter() {
                    xd_dict.set_item(format!("{:?}", port_id), (start, size))?;
                }
                dict.set_item("xd", xd_dict)?;

                // Parameters
                let p_dict = pyo3::types::PyDict::new(py);
                for (port_id, start, size) in layout.parameters.iter() {
                    p_dict.set_item(format!("{:?}", port_id), (start, size))?;
                }
                dict.set_item("p", p_dict)?;

                // Inputs
                let u_dict = pyo3::types::PyDict::new(py);
                for (port_id, start, size) in layout.inputs.iter() {
                    u_dict.set_item(format!("{:?}", port_id), (start, size))?;
                }
                dict.set_item("u", u_dict)?;

                // Outputs
                let y_dict = pyo3::types::PyDict::new(py);
                for (port_id, start, size) in layout.outputs.iter() {
                    y_dict.set_item(format!("{:?}", port_id), (start, size))?;
                }
                dict.set_item("y", y_dict)?;

                Ok(dict.into())
            }
            None => Err(FlyRulerError::CompilationError(
                "Must call analyze() before getting vector layout".to_string(),
            )
            .into()),
        }
    }

    /// Get routing information (which ports connect to which).
    pub fn get_routing(&self, py: Python) -> PyResult<Py<PyAny>> {
        match &self.analysis {
            Some(analysis) => {
                let dict = pyo3::types::PyDict::new(py);

                for (sink, source) in analysis.routing.iter() {
                    dict.set_item(format!("{:?}", sink), format!("{:?}", source))?;
                }

                Ok(dict.into())
            }
            None => Err(FlyRulerError::CompilationError(
                "Must call analyze() before getting routing".to_string(),
            )
            .into()),
        }
    }

    /// Compile all blocks into an IR graph.
    ///
    /// This method:
    /// 1. Starts a tracing session
    /// 2. For each block in execution order:
    ///    - Creates Source symbols (t, x, xd, u, p)
    ///    - Calls Python's compute_outputs, compute_derivatives, compute_next_step
    ///    - Records the returned symbols as Sinks
    /// 3. Returns the compiled IR graph
    pub fn compile(&mut self, py: Python) -> PyResult<()> {
        // Ensure we have analysis results
        if self.analysis.is_none() {
            self.analyze(py)?;
        }

        let analysis = self.analysis.as_ref().unwrap();
        let execution_order = analysis.schedule.order().to_vec();

        // Begin tracing session
        start_tracing()?;

        let result = self.trace_all_blocks(py, &execution_order);

        let tracer = stop_tracing_full()?;
        self.ir_graph = Some(tracer.graph);

        result
    }

    /// Get the compiled IR graph node count.
    pub fn get_ir_node_count(&self) -> PyResult<usize> {
        match &self.ir_graph {
            Some(graph) => Ok(graph.nodes.len()),
            None => Err(FlyRulerError::CompilationError(
                "Must call compile() first".to_string(),
            )),
        }
        .into_py()
    }

    /// Get a summary of the compiled IR.
    pub fn get_ir_summary(&self, py: Python) -> PyResult<Py<PyAny>> {
        match &self.ir_graph {
            Some(graph) => {
                let dict = PyDict::new(py);
                dict.set_item("node_count", graph.nodes.len())?;

                // Count node types
                let mut sources = 0usize;
                let mut sinks = 0usize;
                let mut ops = 0usize;

                for (_, node) in graph.nodes.iter() {
                    match &node.op {
                        OpType::Input { .. }
                        | OpType::State { .. }
                        | OpType::DiscreteState { .. }
                        | OpType::Parameter { .. }
                        | OpType::Constant { .. }
                        | OpType::Zeros
                        | OpType::Ones
                        | OpType::Eye => sources += 1,

                        OpType::Output { .. }
                        | OpType::Derivative { .. }
                        | OpType::NextState { .. }
                        | OpType::Probe { .. } => sinks += 1,

                        _ => ops += 1,
                    }
                }

                dict.set_item("sources", sources)?;
                dict.set_item("sinks", sinks)?;
                dict.set_item("ops", ops)?;

                Ok(dict.into())
            }
            None => Err(FlyRulerError::CompilationError(
                "Must call compile() first".to_string(),
            )),
        }
        .into_py()
    }
}

impl PyCompiler {
    /// Trace all blocks and record their compute methods into IR.
    fn trace_all_blocks(&self, py: Python, execution_order: &[BlockId]) -> PyResult<()> {
        let topo_ref = self.topology.borrow(py);
        let topology: &Topology = &topo_ref.inner;

        // Create time symbol (scalar)
        let t_symbol = self.create_time_symbol()?;

        for &block_id in execution_order {
            // Set current block in tracer
            with_tracer(|t| {
                t.set_current_block(Some(block_id));
                Ok(())
            })?;

            self.trace_single_block(py, topology, block_id, &t_symbol)?;
        }

        Ok(())
    }

    /// Create the time symbol (t).
    fn create_time_symbol(&self) -> PyResult<PySymbol> {
        // Time is a scalar constant source (will be replaced at runtime)
        let id = with_tracer(|t| {
            t.create_source(OpType::Constant { value: vec![0.0] }, Dimension::Scalar())
        })?;

        Ok(PySymbol { id })
    }

    /// Trace a single block's compute methods.
    fn trace_single_block(
        &self,
        py: Python,
        topology: &Topology,
        block_id: BlockId,
        t_symbol: &PySymbol,
    ) -> PyResult<()> {
        let block_data = topology
            .blocks
            .get(block_id)
            .ok_or(FlyRulerError::BlockNotFound { block_id })?;

        let py_block = self
            .block_instances
            .get(&block_id)
            .ok_or(FlyRulerError::BlockNotFound { block_id })?;

        // Create SignalGroup for each category
        let x_group =
            self.create_state_symbols(topology, block_id, &block_data.continuous_states)?;
        let xd_group =
            self.create_discrete_state_symbols(topology, block_id, &block_data.discrete_states)?;
        let u_group = self.create_input_symbols(topology, block_id, &block_data.inputs)?;
        let p_group = self.create_param_symbols(topology, block_id, &block_data.parameters)?;

        // Call compute_outputs
        let y_result = py_block.call_method1(
            py,
            "compute_outputs",
            (
                t_symbol.clone(),
                x_group.clone(),
                xd_group.clone(),
                u_group.clone(),
                p_group.clone(),
            ),
        )?;

        // Record outputs as Sink nodes
        self.record_outputs(py, topology, block_id, &block_data.outputs, &y_result)?;

        // Call compute_derivatives (if block has states)
        if !block_data.continuous_states.is_empty() {
            let xdot_result = py_block.call_method1(
                py,
                "compute_derivatives",
                (
                    t_symbol.clone(),
                    x_group.clone(),
                    xd_group.clone(),
                    u_group.clone(),
                    p_group.clone(),
                ),
            )?;

            self.record_derivatives(
                py,
                topology,
                block_id,
                &block_data.continuous_states,
                &xdot_result,
            )?;
        }

        // Call compute_next_step (if block has discrete states)
        if !block_data.discrete_states.is_empty() {
            let xd_next_result = py_block.call_method1(
                py,
                "compute_next_step",
                (t_symbol.clone(), x_group, xd_group, u_group, p_group),
            )?;

            self.record_next_states(
                py,
                topology,
                block_id,
                &block_data.discrete_states,
                &xd_next_result,
            )?;
        }

        Ok(())
    }

    /// Create Source symbols for continuous states.
    fn create_state_symbols(
        &self,
        topology: &Topology,
        block_id: BlockId,
        state_ports: &[PortId],
    ) -> PyResult<PySignalGroup> {
        let mut signals = HashMap::new();

        for &port_id in state_ports {
            let port_data = topology
                .ports
                .get(port_id)
                .ok_or(FlyRulerError::PortNotFound { port_id })?;

            let id = with_tracer(|t| {
                t.create_source(OpType::State { block_id, port_id }, port_data.dim)
            })?;

            signals.insert(port_data.name.clone(), PySymbol { id });
        }

        Ok(PySignalGroup::from_map(signals))
    }

    /// Create Source symbols for discrete states.
    fn create_discrete_state_symbols(
        &self,
        topology: &Topology,
        block_id: BlockId,
        discrete_state_ports: &[PortId],
    ) -> PyResult<PySignalGroup> {
        let mut signals = HashMap::new();

        for &port_id in discrete_state_ports {
            let port_data = topology
                .ports
                .get(port_id)
                .ok_or(FlyRulerError::PortNotFound { port_id })?;

            let id = with_tracer(|t| {
                t.create_source(OpType::DiscreteState { block_id, port_id }, port_data.dim)
            })?;

            signals.insert(port_data.name.clone(), PySymbol { id });
        }

        Ok(PySignalGroup::from_map(signals))
    }

    /// Create Source symbols for inputs.
    fn create_input_symbols(
        &self,
        topology: &Topology,
        block_id: BlockId,
        input_ports: &[PortId],
    ) -> PyResult<PySignalGroup> {
        let mut signals = HashMap::new();

        for &port_id in input_ports {
            let port_data = topology
                .ports
                .get(port_id)
                .ok_or(FlyRulerError::PortNotFound { port_id })?;

            let id = with_tracer(|t| {
                t.create_source(OpType::Input { block_id, port_id }, port_data.dim)
            })?;

            signals.insert(port_data.name.clone(), PySymbol { id });
        }

        Ok(PySignalGroup::from_map(signals))
    }

    /// Create Source symbols for parameters.
    fn create_param_symbols(
        &self,
        topology: &Topology,
        block_id: BlockId,
        param_ports: &[PortId],
    ) -> PyResult<PySignalGroup> {
        let mut signals = HashMap::new();

        for &port_id in param_ports {
            let port_data = topology
                .ports
                .get(port_id)
                .ok_or(FlyRulerError::PortNotFound { port_id })?;

            let id = with_tracer(|t| {
                t.create_source(OpType::Parameter { block_id, port_id }, port_data.dim)
            })?;

            signals.insert(port_data.name.clone(), PySymbol { id });
        }

        Ok(PySignalGroup::from_map(signals))
    }

    /// Record output symbols as Sink nodes.
    fn record_outputs(
        &self,
        py: Python,
        topology: &Topology,
        block_id: BlockId,
        output_ports: &[PortId],
        y_result: &Py<PyAny>,
    ) -> PyResult<()> {
        for &port_id in output_ports {
            let port_data = topology
                .ports
                .get(port_id)
                .ok_or(FlyRulerError::PortNotFound { port_id })?;

            // Get the symbol from the result SignalGroup
            let symbol: PySymbol = y_result.getattr(py, port_data.name.as_str())?.extract(py)?;

            // Create a Sink node for this output
            with_tracer(|t| t.create_sink(OpType::Output { block_id, port_id }, symbol.id))?;
        }

        Ok(())
    }

    /// Record derivative symbols as Sink nodes.
    fn record_derivatives(
        &self,
        py: Python,
        topology: &Topology,
        block_id: BlockId,
        state_ports: &[PortId],
        xdot_result: &Py<PyAny>,
    ) -> PyResult<()> {
        for &port_id in state_ports {
            let port_data = topology
                .ports
                .get(port_id)
                .ok_or(FlyRulerError::PortNotFound { port_id })?;

            // Get the symbol from the result SignalGroup
            let symbol: PySymbol = xdot_result
                .getattr(py, port_data.name.as_str())?
                .extract(py)?;

            // Create a Sink node for this derivative
            with_tracer(|t| t.create_sink(OpType::Derivative { block_id, port_id }, symbol.id))?;
        }

        Ok(())
    }

    /// Record next state symbols as Sink nodes.
    fn record_next_states(
        &self,
        py: Python,
        topology: &Topology,
        block_id: BlockId,
        discrete_state_ports: &[PortId],
        xd_next_result: &Py<PyAny>,
    ) -> PyResult<()> {
        for &port_id in discrete_state_ports {
            let port_data = topology
                .ports
                .get(port_id)
                .ok_or(FlyRulerError::PortNotFound { port_id })?;

            // Get the symbol from the result SignalGroup
            let symbol: PySymbol = xd_next_result
                .getattr(py, port_data.name.as_str())?
                .extract(py)?;

            // Create a Sink node for this next state
            with_tracer(|t| t.create_sink(OpType::NextState { block_id, port_id }, symbol.id))?;
        }

        Ok(())
    }
}
