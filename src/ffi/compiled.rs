//! FFI layer for the compiler.
//!
//! This module keeps the Rust compiler entry points and the Python-facing
//! `PyCompiledPlan` wrapper together.  The heavy work stays in pure Rust
//! (`ir` + `compiler`); PyO3 code only adapts inputs and exposes
//! read-only compiled metadata to Python.

use std::collections::HashMap;

use pyo3::exceptions::PyRuntimeError;
use pyo3::prelude::*;
use pyo3::types::PyDict;

use crate::compiler::artifact::CompiledPlan;
use crate::compiler::check::validate;
use crate::compiler::diagnostics::{Diagnostic, DiagnosticLevel};
use crate::compiler::layout::VectorLayout;
use crate::compiler::materialize::{build_block_programs, build_probe_layout, materialize};
use crate::compiler::plan::ExecutionPlan;
use crate::compiler::route::RoutingTable;
use crate::compiler::schedule::ExecutionSchedule;
use crate::ffi::block_interface::PyBlockInterface;
use crate::ffi::builder::PyIrBuilder;
use crate::ffi::diagnostic::PyDiagnostic;
use crate::ffi::runtime::{
    PyBlockContext, PyConnectionPlan, PyProbeMapping, PySlicePlan, PyVariableSpacePlan,
    PyVectorLayout,
};
use crate::ffi::utils::{
    build_probe_space_plan, build_variable_space_plan, expr_node_to_py, local_name_from_path,
    serde_json_to_py,
};
use crate::ids::PortId;
use crate::ir::ops::OP_REGISTRY;
use crate::ir::{ExprNode, OutputSource, SystemIr};

/// Python-facing port metadata (strongly typed).
#[pyclass]
pub struct PyPortMetadata {
    #[pyo3(get)]
    pub name: String,
    #[pyo3(get)]
    pub path: String,
    #[pyo3(get)]
    pub dim: Vec<usize>,
    #[pyo3(get)]
    pub dtype: String,
    #[pyo3(get)]
    pub unit: String,
    #[pyo3(get)]
    pub description: String,
    #[pyo3(get)]
    pub default_value: Option<Py<PyAny>>,
    #[pyo3(get)]
    pub manifold: Option<String>,
}

#[pymethods]
impl PyPortMetadata {
    fn __repr__(&self) -> String {
        format!(
            "PyPortMetadata(name='{}', path='{}', dim={:?})",
            self.name, self.path, self.dim
        )
    }
}

#[pyclass]
#[derive(Clone)]
pub struct PyExprNode {
    inner: ExprNode,
}

#[pymethods]
impl PyExprNode {
    #[getter]
    pub fn kind(&self) -> &'static str {
        match self.inner {
            ExprNode::List { .. } => "list",
            ExprNode::Expr { .. } => "expr",
            ExprNode::Signal { .. } => "signal",
            ExprNode::Literal { .. } => "literal",
            ExprNode::Resource { .. } => "resource",
        }
    }

    #[getter]
    pub fn name(&self) -> Option<String> {
        match &self.inner {
            ExprNode::Signal { name, .. } => Some(name.clone()),
            ExprNode::Resource { name, .. } => Some(name.clone()),
            _ => None,
        }
    }

    #[getter]
    pub fn path(&self) -> Option<String> {
        match &self.inner {
            ExprNode::Signal { path, .. } => Some(path.clone()),
            ExprNode::Resource { path, .. } => Some(path.clone()),
            _ => None,
        }
    }

    #[getter]
    pub fn signal_kind(&self) -> Option<String> {
        match &self.inner {
            ExprNode::Signal { signal_kind, .. } => Some(signal_kind.to_string()),
            _ => None,
        }
    }

    #[getter]
    pub fn dim(&self) -> Option<Vec<usize>> {
        match &self.inner {
            ExprNode::Signal { dim, .. } => Some(dim.to_vec()),
            _ => None,
        }
    }

    #[getter]
    pub fn dtype(&self) -> Option<String> {
        match &self.inner {
            ExprNode::Signal { dtype, .. } => Some(dtype.to_string()),
            ExprNode::Expr { dtype, .. } => dtype.map(|item| item.to_string()),
            ExprNode::Literal { dtype, .. } => Some(dtype.to_string()),
            _ => None,
        }
    }

    #[getter]
    pub fn unit(&self) -> Option<String> {
        match &self.inner {
            ExprNode::Signal { unit, .. } => Some(unit.clone()),
            _ => None,
        }
    }

    #[getter]
    pub fn description(&self) -> Option<String> {
        match &self.inner {
            ExprNode::Signal { description, .. } => Some(description.clone()),
            _ => None,
        }
    }

    #[getter]
    pub fn expr(&self) -> Option<PyExprNode> {
        match &self.inner {
            ExprNode::Signal { expr, .. } => {
                expr.as_ref().map(|item| PyExprNode::new((**item).clone()))
            }
            _ => None,
        }
    }

    #[getter]
    pub fn expr_id(&self) -> Option<String> {
        match &self.inner {
            ExprNode::Signal { expr_id, .. } => expr_id.clone(),
            ExprNode::Expr { expr_id, .. } => expr_id.clone(),
            _ => None,
        }
    }

    #[getter]
    pub fn op(&self) -> Option<String> {
        match &self.inner {
            ExprNode::Expr { op, .. } => Some(op.clone()),
            _ => None,
        }
    }

    #[getter]
    pub fn args(&self) -> Option<Vec<PyExprNode>> {
        match &self.inner {
            ExprNode::Expr { args, .. } => {
                Some(args.iter().cloned().map(PyExprNode::new).collect())
            }
            _ => None,
        }
    }

    #[getter]
    pub fn kwargs(&self) -> Option<HashMap<String, PyExprNode>> {
        match &self.inner {
            ExprNode::Expr { kwargs, .. } => Some(
                kwargs
                    .iter()
                    .map(|(key, value)| (key.clone(), PyExprNode::new(value.clone())))
                    .collect(),
            ),
            _ => None,
        }
    }

    #[getter]
    pub fn shape(&self) -> Option<Vec<usize>> {
        match &self.inner {
            ExprNode::Expr { shape, .. } => shape.map(|item| item.to_vec()),
            ExprNode::Literal { shape, .. } => Some(shape.to_vec()),
            _ => None,
        }
    }

    #[getter]
    pub fn value(&self, py: Python<'_>) -> PyResult<Option<Py<PyAny>>> {
        match &self.inner {
            ExprNode::Literal { value, .. } => serde_json_to_py(value, py).map(Some),
            _ => Ok(None),
        }
    }

    #[getter]
    pub fn items(&self) -> Option<Vec<PyExprNode>> {
        match &self.inner {
            ExprNode::List { items } => Some(items.iter().cloned().map(PyExprNode::new).collect()),
            _ => None,
        }
    }

    #[getter]
    pub fn resource_kind(&self) -> Option<String> {
        match &self.inner {
            ExprNode::Resource { resource_kind, .. } => Some(resource_kind.to_string()),
            _ => None,
        }
    }

    #[getter]
    pub fn data(&self, py: Python<'_>) -> PyResult<Option<Py<PyAny>>> {
        match &self.inner {
            ExprNode::Resource { data, .. } => serde_json_to_py(data, py).map(Some),
            _ => Ok(None),
        }
    }

    pub fn to_dict(&self, py: Python<'_>) -> PyResult<Py<PyAny>> {
        expr_node_to_py(&self.inner, py)
    }
}

impl PyExprNode {
    fn new(inner: crate::ir::ExprNode) -> Self {
        Self { inner }
    }
}

#[pyclass]
#[derive(Clone)]
pub struct PyBlockProgramEntry {
    #[pyo3(get)]
    pub path: String,
    #[pyo3(get)]
    pub name: String,
    #[pyo3(get)]
    pub expr: PyExprNode,
}

#[pyclass]
#[derive(Clone)]
pub struct PyBlockProgram {
    #[pyo3(get)]
    pub path: String,
    #[pyo3(get)]
    pub state_outputs: HashMap<String, PyExprNode>,
    #[pyo3(get)]
    pub input_outputs: HashMap<String, PyExprNode>,
    #[pyo3(get)]
    pub dynamics_entries: Vec<PyBlockProgramEntry>,
    #[pyo3(get)]
    pub next_step_entries: Vec<PyBlockProgramEntry>,
    #[pyo3(get)]
    pub constraint_entries: Vec<PyBlockProgramEntry>,
    #[pyo3(get)]
    pub effects: HashMap<String, PyExprNode>,
}

impl PyBlockProgram {
    fn from_program(program: &crate::compiler::artifact::BlockProgram) -> Self {
        let make_entry = |path: &String, expr: &crate::ir::ExprNode| PyBlockProgramEntry {
            path: path.clone(),
            name: local_name_from_path(path),
            expr: PyExprNode::new(expr.clone()),
        };

        Self {
            path: program.path.clone(),
            state_outputs: program
                .state_outputs
                .iter()
                .map(|(key, value)| (key.clone(), PyExprNode::new(value.clone())))
                .collect(),
            input_outputs: program
                .input_outputs
                .iter()
                .map(|(key, value)| (key.clone(), PyExprNode::new(value.clone())))
                .collect(),
            dynamics_entries: program
                .dynamics
                .iter()
                .map(|(path, expr)| make_entry(path, expr))
                .collect(),
            next_step_entries: program
                .next_step
                .iter()
                .map(|(path, expr)| make_entry(path, expr))
                .collect(),
            constraint_entries: program
                .constraints
                .iter()
                .map(|(path, expr)| make_entry(path, expr))
                .collect(),
            effects: program
                .effects
                .iter()
                .map(|(key, value)| (key.clone(), PyExprNode::new(value.clone())))
                .collect(),
        }
    }
}

fn has_error_diagnostic(diagnostics: &[Diagnostic]) -> bool {
    diagnostics
        .iter()
        .any(|diag| diag.level == DiagnosticLevel::Error)
}

fn py_runtime_error(stage: &str, err: impl std::fmt::Display) -> PyErr {
    PyRuntimeError::new_err(format!("{stage} failed: {err}"))
}

fn compile_system_ir_inner(system_ir: SystemIr) -> PyResult<PyCompiledPlan> {
    let diagnostics = validate(&system_ir, &OP_REGISTRY);

    if has_error_diagnostic(&diagnostics) {
        return Ok(PyCompiledPlan::new(CompiledPlan {
            diagnostics,
            ..CompiledPlan::default()
        }));
    }

    let mat = materialize(&system_ir).map_err(|err| py_runtime_error("Materialization", err))?;

    let topology = mat.topology;
    let routing =
        RoutingTable::from_topology(&topology).map_err(|err| py_runtime_error("Routing", err))?;
    let layout =
        VectorLayout::from_topology(&topology).map_err(|err| py_runtime_error("Layout", err))?;
    let schedule = ExecutionSchedule::from_topology(&topology, &routing)
        .map_err(|err| py_runtime_error("Schedule", err))?;
    let execution_plan = ExecutionPlan::from_analysis(
        &topology,
        &routing,
        &schedule,
        &layout,
        Some(&mat.block_interfaces),
    )
    .map_err(|err| py_runtime_error("Execution plan", err))?;
    let execution_order = schedule.order().to_vec();

    let probe_layout = build_probe_layout(&system_ir);
    let block_programs = build_block_programs(&system_ir);

    Ok(PyCompiledPlan::new(CompiledPlan {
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
    }))
}

/// Python-facing compiler entry points.
#[pyclass]
pub struct PyCompiler;

#[pymethods]
impl PyCompiler {
    #[new]
    fn new() -> Self {
        Self
    }

    /// Compile directly from a PyIrBuilder (no JSON roundtrip).
    #[staticmethod]
    pub fn compile_from_builder(builder: PyRef<'_, PyIrBuilder>) -> PyResult<PyCompiledPlan> {
        compile_system_ir_inner(builder.ir.clone())
    }

    fn __repr__(&self) -> String {
        "PyCompiler".to_string()
    }
}

/// Python-facing result of `PyCompiler` compilation.
#[pyclass]
pub struct PyCompiledPlan {
    inner: CompiledPlan,
}

impl PyCompiledPlan {
    pub fn new(inner: CompiledPlan) -> Self {
        Self { inner }
    }

    /// Build signal_to_port → port_to_path reverse mapping.
    fn port_to_path(&self) -> std::collections::HashMap<PortId, String> {
        self.inner
            .signal_to_port
            .iter()
            .map(|(path, port_id)| (*port_id, path.clone()))
            .collect()
    }
}

#[pymethods]
impl PyCompiledPlan {
    // --- Analysis getters (path-keyed) ---

    #[getter]
    pub fn routing(&self) -> Option<PyConnectionPlan> {
        self.inner
            .routing
            .as_ref()
            .map(|r| PyConnectionPlan::new(r, &self.inner.signal_to_port))
    }

    #[getter]
    pub fn layout(&self) -> Option<PyVectorLayout> {
        self.inner
            .layout
            .as_ref()
            .map(|l| PyVectorLayout::new(l.clone(), &self.inner.signal_to_port))
    }

    #[getter]
    pub fn contexts(&self) -> Vec<PyBlockContext> {
        let port_to_path = self.port_to_path();
        self.inner
            .execution_plan
            .as_ref()
            .map(|plan| {
                plan.contexts
                    .iter()
                    .cloned()
                    .map(|ctx| PyBlockContext::new(ctx, &self.inner.signal_to_port, &port_to_path))
                    .collect()
            })
            .unwrap_or_default()
    }

    #[getter]
    pub fn continuous_states_plan(&self) -> Option<PySlicePlan> {
        self.inner
            .execution_plan
            .as_ref()
            .map(|plan| PySlicePlan::new(plan.continuous_states_plan.clone()))
    }

    #[getter]
    pub fn continuous_tangents_plan(&self) -> Option<PySlicePlan> {
        self.inner
            .execution_plan
            .as_ref()
            .map(|plan| PySlicePlan::new(plan.continuous_tangents_plan.clone()))
    }

    #[getter]
    pub fn discrete_states_plan(&self) -> Option<PySlicePlan> {
        self.inner
            .execution_plan
            .as_ref()
            .map(|plan| PySlicePlan::new(plan.discrete_states_plan.clone()))
    }

    #[getter]
    pub fn parameters_plan(&self) -> Option<PySlicePlan> {
        self.inner
            .execution_plan
            .as_ref()
            .map(|plan| PySlicePlan::new(plan.parameters_plan.clone()))
    }

    #[getter]
    pub fn inputs_plan(&self) -> Option<PySlicePlan> {
        self.inner
            .execution_plan
            .as_ref()
            .map(|plan| PySlicePlan::new(plan.inputs_plan.clone()))
    }

    #[getter]
    pub fn outputs_plan(&self) -> Option<PySlicePlan> {
        self.inner
            .execution_plan
            .as_ref()
            .map(|plan| PySlicePlan::new(plan.outputs_plan.clone()))
    }

    /// Execution order as stable block paths.
    #[getter]
    pub fn execution_order(&self) -> Vec<String> {
        self.inner
            .execution_plan
            .as_ref()
            .map(|plan| {
                plan.contexts
                    .iter()
                    .map(|ctx| ctx.block_path.clone())
                    .collect()
            })
            .unwrap_or_default()
    }

    #[getter]
    pub fn x_plan(&self, py: Python<'_>) -> PyResult<Option<PyVariableSpacePlan>> {
        self.inner
            .execution_plan
            .as_ref()
            .map(|plan| {
                build_variable_space_plan(
                    py,
                    "x",
                    &plan.continuous_states_plan,
                    &self.inner.port_metadata,
                    &self.inner.param_defaults,
                )
            })
            .transpose()
    }

    #[getter]
    pub fn xdot_plan(&self, py: Python<'_>) -> PyResult<Option<PyVariableSpacePlan>> {
        self.inner
            .execution_plan
            .as_ref()
            .map(|plan| {
                build_variable_space_plan(
                    py,
                    "xdot",
                    &plan.continuous_tangents_plan,
                    &self.inner.port_metadata,
                    &self.inner.param_defaults,
                )
            })
            .transpose()
    }

    #[getter]
    pub fn xd_plan(&self, py: Python<'_>) -> PyResult<Option<PyVariableSpacePlan>> {
        self.inner
            .execution_plan
            .as_ref()
            .map(|plan| {
                build_variable_space_plan(
                    py,
                    "xd",
                    &plan.discrete_states_plan,
                    &self.inner.port_metadata,
                    &self.inner.param_defaults,
                )
            })
            .transpose()
    }

    #[getter]
    pub fn u_plan(&self, py: Python<'_>) -> PyResult<Option<PyVariableSpacePlan>> {
        self.inner
            .execution_plan
            .as_ref()
            .map(|plan| {
                build_variable_space_plan(
                    py,
                    "u",
                    &plan.inputs_plan,
                    &self.inner.port_metadata,
                    &self.inner.param_defaults,
                )
            })
            .transpose()
    }

    #[getter]
    pub fn p_plan(&self, py: Python<'_>) -> PyResult<Option<PyVariableSpacePlan>> {
        self.inner
            .execution_plan
            .as_ref()
            .map(|plan| {
                build_variable_space_plan(
                    py,
                    "p",
                    &plan.parameters_plan,
                    &self.inner.port_metadata,
                    &self.inner.param_defaults,
                )
            })
            .transpose()
    }

    #[getter]
    pub fn y_plan(&self, py: Python<'_>) -> PyResult<Option<PyVariableSpacePlan>> {
        self.inner
            .execution_plan
            .as_ref()
            .map(|plan| {
                build_variable_space_plan(
                    py,
                    "y",
                    &plan.outputs_plan,
                    &self.inner.port_metadata,
                    &self.inner.param_defaults,
                )
            })
            .transpose()
    }

    #[getter]
    pub fn probe_plan(&self) -> PyVariableSpacePlan {
        build_probe_space_plan("monitor", &self.inner.probe_layout)
    }

    // --- Materialization getters (path-keyed) ---

    /// Get diagnostics as a list of typed PyDiagnostic objects.
    #[getter]
    pub fn diagnostics_list(&self) -> Vec<PyDiagnostic> {
        self.inner
            .diagnostics
            .iter()
            .map(PyDiagnostic::from)
            .collect()
    }

    /// Get block programs as a dict[block_path, PyBlockProgram].
    #[getter]
    pub fn block_programs(&self) -> HashMap<String, PyBlockProgram> {
        let mut result = HashMap::new();
        for (path, program) in &self.inner.block_programs {
            result.insert(path.clone(), PyBlockProgram::from_program(program));
        }
        result
    }

    /// Get a single block program by block path.
    pub fn block_program(&self, block_path: &str) -> Option<PyBlockProgram> {
        self.inner
            .block_programs
            .get(block_path)
            .map(PyBlockProgram::from_program)
    }

    /// Get a single block interface by block path.
    pub fn block_interface(&self, block_path: &str) -> Option<PyBlockInterface> {
        self.inner.block_interfaces.get(block_path).map(|iface| {
            let mut py_iface = PyBlockInterface::from_block_interface(iface);
            py_iface.type_id = self
                .inner
                .block_programs
                .get(block_path)
                .map(|prog| prog.path.clone())
                .unwrap_or_default();
            py_iface
        })
    }

    /// Get port metadata for a given port path as a typed PyPortMetadata.
    pub fn port_metadata(&self, py: Python<'_>, port_path: &str) -> Option<PyPortMetadata> {
        self.inner
            .port_metadata
            .get(port_path)
            .map(|port_ir| PyPortMetadata {
                name: port_ir.name.clone(),
                path: port_ir.path.clone(),
                dim: port_ir.dim.to_vec(),
                dtype: port_ir.dtype.to_string(),
                unit: port_ir.unit.clone(),
                description: port_ir.description.clone(),
                default_value: port_ir
                    .default_value
                    .as_ref()
                    .and_then(|v| serde_json_to_py(v, py).ok()),
                manifold: port_ir.manifold.map(|m| m.to_string()),
            })
    }

    /// Get parameter default value for a given port path.
    pub fn param_default(&self, py: Python<'_>, port_path: &str) -> Option<Py<PyAny>> {
        self.inner
            .param_defaults
            .get(port_path)
            .and_then(|v| serde_json_to_py(v, py).ok())
    }

    /// Get all parameter defaults as a dict.
    #[getter]
    pub fn param_defaults(&self, py: Python<'_>) -> PyResult<Py<PyAny>> {
        let dict = PyDict::new(py);
        for (path, value) in &self.inner.param_defaults {
            dict.set_item(path, serde_json_to_py(value, py)?)?;
        }
        Ok(dict.into())
    }

    /// Get output source classification for a block by path.
    /// Returns dict[output_name, "state" | "input"].
    pub fn output_sources(&self, block_path: &str) -> Option<HashMap<String, String>> {
        self.inner.block_interfaces.get(block_path).map(|iface| {
            iface
                .outputs
                .iter()
                .map(|(name, spec)| {
                    let source = match spec.source {
                        OutputSource::State => "state",
                        OutputSource::Input => "input",
                    };
                    (name.clone(), source.to_string())
                })
                .collect()
        })
    }

    /// Static probe layout (computed from effects IR — no dummy-data execution needed).
    #[getter]
    pub fn probe_layout(&self) -> PyProbeMapping {
        PyProbeMapping::from_inner(self.inner.probe_layout.clone())
    }

    #[getter]
    pub fn has_errors(&self) -> bool {
        self.inner.has_errors()
    }

    pub fn __repr__(&self) -> String {
        let (nx, nz, np, nu, ny) = if let Some(ref layout) = self.inner.layout {
            let dims = layout.dimensions();
            (
                dims.n_continuous_states,
                dims.n_discrete_states,
                dims.n_parameters,
                dims.n_inputs,
                dims.n_outputs,
            )
        } else {
            (0, 0, 0, 0, 0)
        };
        format!(
            "PyCompiledPlan(blocks={}, x={}, z={}, p={}, u={}, y={}, diags={})",
            self.inner.execution_order.len(),
            nx,
            nz,
            np,
            nu,
            ny,
            self.inner.diagnostics.len(),
        )
    }
}
