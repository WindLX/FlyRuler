//! FFI layer for the semantic compiler.
//!
//! Wraps [`CompiledPlan`](crate::semantic::planned::CompiledPlan) in a
//! [`PyCompiledPlan`] pyclass, following the same pattern as
//! `ffi::analysis` (PyRoutingTable wraps RoutingTable, etc.).

use std::collections::HashMap;

use pyo3::prelude::*;
use pyo3::types::{PyBool, PyDict};

use crate::ffi::analysis::{PyExecutionSchedule, PyProbeMapping, PyRoutingTable, PyVectorLayout};
use crate::ffi::block_interface::PyBlockInterface;
use crate::ffi::context::PyExecutionPlan;
use crate::ffi::diagnostic::PyDiagnostic;
use crate::ffi::topology::PyTopology;
use crate::model::BlockId;
use crate::semantic::planned::CompiledPlan;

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

/// Serialize a Rust value to a JSON string and return it as a Python string.
fn to_py_json_string(py: Python<'_>, value: &impl serde::Serialize) -> PyResult<Py<PyAny>> {
    let json_str = serde_json::to_string(value)
        .map_err(|e| pyo3::exceptions::PyValueError::new_err(e.to_string()))?;
    Ok(json_str.into_pyobject(py)?.into_any().unbind())
}

/// Convert a serde_json::Value to a PyObject.
fn serde_json_to_py(value: &serde_json::Value, py: Python) -> PyResult<Py<PyAny>> {
    match value {
        serde_json::Value::Null => Ok(py.None()),
        serde_json::Value::Bool(b) => Ok(PyBool::new(py, *b).to_owned().into_any().unbind()),
        serde_json::Value::Number(n) => {
            if let Some(i) = n.as_i64() {
                Ok(i.into_pyobject(py)?.into_any().unbind())
            } else if let Some(f) = n.as_f64() {
                Ok(f.into_pyobject(py)?.into_any().unbind())
            } else {
                Ok(n.to_string().into_pyobject(py)?.into_any().unbind())
            }
        }
        serde_json::Value::String(s) => Ok(s.into_pyobject(py)?.into_any().unbind()),
        serde_json::Value::Array(arr) => {
            let items: Vec<Py<PyAny>> = arr
                .iter()
                .map(|v| serde_json_to_py(v, py))
                .collect::<Result<_, _>>()?;
            let py_list = pyo3::types::PyList::new(py, &items)?;
            Ok(py_list.into_any().unbind())
        }
        serde_json::Value::Object(obj) => {
            let dict = PyDict::new(py);
            for (k, v) in obj {
                dict.set_item(k, serde_json_to_py(v, py)?)?;
            }
            Ok(dict.into_any().unbind())
        }
    }
}

/// Convert ExprNode to Python dict directly (bypassing JSON serialization).
fn expr_node_to_py(node: &crate::semantic::ir::ExprNode, py: Python) -> PyResult<Py<PyAny>> {
    let dict = PyDict::new(py);
    match node {
        crate::semantic::ir::ExprNode::List { items } => {
            dict.set_item("kind", "list")?;
            let py_items_vals: Vec<Py<PyAny>> = items
                .iter()
                .map(|item| expr_node_to_py(item, py))
                .collect::<Result<_, _>>()?;
            let py_items = pyo3::types::PyList::new(py, &py_items_vals)?;
            dict.set_item("items", py_items)?;
        }
        crate::semantic::ir::ExprNode::Expr {
            op,
            args,
            kwargs,
            shape,
            dtype,
            expr_id,
        } => {
            dict.set_item("kind", "expr")?;
            dict.set_item("op", op)?;
            let py_args_vals: Vec<Py<PyAny>> = args
                .iter()
                .map(|arg| expr_node_to_py(arg, py))
                .collect::<Result<_, _>>()?;
            let py_args = pyo3::types::PyList::new(py, &py_args_vals)?;
            dict.set_item("args", py_args)?;
            let py_kwargs = PyDict::new(py);
            for (k, v) in kwargs {
                py_kwargs.set_item(k, expr_node_to_py(v, py)?)?;
            }
            dict.set_item("kwargs", py_kwargs)?;
            if let Some(s) = shape {
                dict.set_item("shape", s.to_vec())?;
            }
            if let Some(dt) = dtype {
                dict.set_item("dtype", format!("{:?}", dt))?;
            }
            if let Some(id) = expr_id {
                dict.set_item("expr_id", id)?;
            }
        }
        crate::semantic::ir::ExprNode::Signal {
            name,
            path,
            signal_kind,
            dim,
            dtype,
            unit,
            description,
            expr,
            expr_id,
        } => {
            dict.set_item("kind", "signal")?;
            dict.set_item("name", name)?;
            dict.set_item("path", path)?;
            dict.set_item("signal_kind", format!("{:?}", signal_kind))?;
            dict.set_item("dim", dim.to_vec())?;
            dict.set_item("dtype", format!("{:?}", dtype))?;
            dict.set_item("unit", unit)?;
            dict.set_item("description", description)?;
            if let Some(e) = expr {
                dict.set_item("expr", expr_node_to_py(e, py)?)?;
            }
            if let Some(id) = expr_id {
                dict.set_item("expr_id", id)?;
            }
        }
        crate::semantic::ir::ExprNode::Literal {
            dtype,
            shape,
            value,
        } => {
            dict.set_item("kind", "literal")?;
            dict.set_item("dtype", format!("{:?}", dtype))?;
            dict.set_item("shape", shape.to_vec())?;
            dict.set_item("value", serde_json_to_py(value, py)?)?;
        }
        crate::semantic::ir::ExprNode::Resource {
            path,
            name,
            resource_kind,
            data,
        } => {
            dict.set_item("kind", "resource")?;
            dict.set_item("path", path)?;
            dict.set_item("name", name)?;
            dict.set_item(
                "resource_kind",
                format!("{:?}", resource_kind),
            )?;
            dict.set_item("data", serde_json_to_py(data, py)?)?;
        }
    }
    Ok(dict.into())
}

/// Convert a BlockProgram to a Python dict.
fn block_program_to_py(
    program: &crate::semantic::planned::BlockProgram,
    py: Python,
) -> PyResult<Py<PyAny>> {
    let dict = PyDict::new(py);
    dict.set_item("path", &program.path)?;

    let state_outputs = PyDict::new(py);
    for (k, v) in &program.state_outputs {
        state_outputs.set_item(k, expr_node_to_py(v, py)?)?;
    }
    dict.set_item("state_outputs", state_outputs)?;

    let input_outputs = PyDict::new(py);
    for (k, v) in &program.input_outputs {
        input_outputs.set_item(k, expr_node_to_py(v, py)?)?;
    }
    dict.set_item("input_outputs", input_outputs)?;

    let dynamics = PyDict::new(py);
    for (k, v) in &program.dynamics {
        dynamics.set_item(k, expr_node_to_py(v, py)?)?;
    }
    dict.set_item("dynamics", dynamics)?;

    let next_step = PyDict::new(py);
    for (k, v) in &program.next_step {
        next_step.set_item(k, expr_node_to_py(v, py)?)?;
    }
    dict.set_item("next_step", next_step)?;

    let constraints = PyDict::new(py);
    for (k, v) in &program.constraints {
        constraints.set_item(k, expr_node_to_py(v, py)?)?;
    }
    dict.set_item("constraints", constraints)?;

    let effects = PyDict::new(py);
    for (k, v) in &program.effects {
        effects.set_item(k, expr_node_to_py(v, py)?)?;
    }
    dict.set_item("effects", effects)?;

    Ok(dict.into())
}

// ---------------------------------------------------------------------------
// SystemIr → schema dict (for Python serializers, bypassing JSON)
// ---------------------------------------------------------------------------

fn dim_to_schema_vec(dim: crate::model::Dimension) -> Vec<usize> {
    match dim {
        crate::model::Dimension::Scalar() => Vec::new(),
        crate::model::Dimension::Vector(n) => vec![n],
        crate::model::Dimension::Matrix(m, n) => vec![m, n],
    }
}

fn port_decl_to_py_dict<'a>(
    port: &crate::semantic::ir::PortDecl,
    py: Python<'a>,
) -> PyResult<Bound<'a, PyDict>> {
    let dict = PyDict::new(py);
    dict.set_item("name", &port.name)?;
    dict.set_item("path", &port.path)?;
    dict.set_item("dim", dim_to_schema_vec(port.dim))?;
    dict.set_item("dtype", format!("{:?}", port.dtype))?;
    dict.set_item("kind", format!("{:?}", port.kind))?;
    dict.set_item("description", &port.description)?;
    dict.set_item("unit", &port.unit)?;
    if let Some(ref val) = port.default_value {
        dict.set_item("default_value", serde_json_to_py(val, py)?)?;
    }
    if let Some(man) = port.manifold {
        dict.set_item("manifold", format!("{:?}", man))?;
    }
    Ok(dict)
}

fn port_ir_to_py_dict<'a>(
    port: &crate::semantic::ir::PortIr,
    py: Python<'a>,
) -> PyResult<Bound<'a, PyDict>> {
    let dict = PyDict::new(py);
    dict.set_item("name", &port.name)?;
    dict.set_item("path", &port.path)?;
    dict.set_item("dim", dim_to_schema_vec(port.dim))?;
    dict.set_item("dtype", format!("{:?}", port.dtype))?;
    dict.set_item("description", &port.description)?;
    dict.set_item("unit", &port.unit)?;
    if let Some(ref kind) = port.signal_kind {
        dict.set_item("signal_kind", format!("{:?}", kind))?;
    }
    if let Some(ref val) = port.default_value {
        dict.set_item("default_value", serde_json_to_py(val, py)?)?;
    }
    if let Some(man) = port.manifold {
        dict.set_item("manifold", format!("{:?}", man))?;
    }
    Ok(dict)
}

fn port_decls_to_py_dict<'a>(
    ports: &std::collections::HashMap<String, crate::semantic::ir::PortDecl>,
    py: Python<'a>,
) -> PyResult<Bound<'a, PyDict>> {
    let dict = PyDict::new(py);
    for (name, port) in ports {
        dict.set_item(name, port_decl_to_py_dict(port, py)?)?;
    }
    Ok(dict)
}

fn expr_nodes_to_py_dict<'a>(
    nodes: &std::collections::HashMap<String, crate::semantic::ir::ExprNode>,
    py: Python<'a>,
) -> PyResult<Bound<'a, PyDict>> {
    let dict = PyDict::new(py);
    for (name, node) in nodes {
        dict.set_item(name, expr_node_to_py(node, py)?)?;
    }
    Ok(dict)
}

/// Convert a `SystemIr` to a Python dict matching `SystemSchema` format.
pub fn system_ir_to_schema_dict<'a>(
    ir: &crate::semantic::ir::SystemIr,
    py: Python<'a>,
) -> PyResult<Bound<'a, PyDict>> {
    let dict = PyDict::new(py);
    dict.set_item("schema", &ir.schema_)?;
    dict.set_item("name", &ir.name)?;

    // blocks
    let blocks = PyDict::new(py);
    for (path, blk) in &ir.blocks {
        let b = PyDict::new(py);
        b.set_item("key", &blk.key)?;
        b.set_item("type_id", &blk.type_id)?;
        let cfg = if blk.config.is_null() || blk.config == serde_json::Value::Object(serde_json::Map::new()) {
            PyDict::new(py).into_any().unbind()
        } else {
            serde_json_to_py(&blk.config, py)?
        };
        b.set_item("config", cfg)?;
        b.set_item("inputs", port_decls_to_py_dict(&blk.inputs, py)?)?;
        b.set_item("outputs", port_decls_to_py_dict(&blk.outputs, py)?)?;
        b.set_item("states", port_decls_to_py_dict(&blk.states, py)?)?;
        b.set_item("discrete_states", port_decls_to_py_dict(&blk.discrete_states, py)?)?;
        b.set_item("params", port_decls_to_py_dict(&blk.params, py)?)?;
        b.set_item("output_exprs", expr_nodes_to_py_dict(&blk.output_exprs, py)?)?;
        b.set_item("dynamics", expr_nodes_to_py_dict(&blk.dynamics, py)?)?;
        b.set_item("next_step", expr_nodes_to_py_dict(&blk.next_step, py)?)?;
        b.set_item("constraints", expr_nodes_to_py_dict(&blk.constraints, py)?)?;
        b.set_item("effects", expr_nodes_to_py_dict(&blk.effects, py)?)?;
        blocks.set_item(path, b)?;
    }
    dict.set_item("blocks", blocks)?;

    // connections
    let connections = pyo3::types::PyList::empty(py);
    for conn in &ir.connections {
        let c = PyDict::new(py);
        c.set_item("src", &conn.src)?;
        c.set_item("dst", &conn.dst)?;
        connections.append(c)?;
    }
    dict.set_item("connections", connections)?;

    // system_inputs
    let sys_inputs = pyo3::types::PyList::empty(py);
    for p in &ir.system_inputs {
        sys_inputs.append(port_ir_to_py_dict(p, py)?)?;
    }
    dict.set_item("system_inputs", sys_inputs)?;

    // system_outputs
    let sys_outputs = pyo3::types::PyList::empty(py);
    for p in &ir.system_outputs {
        sys_outputs.append(port_ir_to_py_dict(p, py)?)?;
    }
    dict.set_item("system_outputs", sys_outputs)?;

    // resources
    let resources = PyDict::new(py);
    for (path, res) in &ir.resources {
        let r = PyDict::new(py);
        r.set_item("path", &res.path)?;
        r.set_item("name", &res.name)?;
        r.set_item("kind", format!("{:?}", res.kind).to_lowercase())?;
        r.set_item("data", serde_json_to_py(&res.data, py)?)?;
        let input_dims = pyo3::types::PyList::empty(py);
        for dim in &res.input_dims {
            input_dims.append(dim_to_schema_vec(*dim).into_pyobject(py)?.into_any().unbind())?;
        }
        r.set_item("input_dims", input_dims)?;
        if let Some(od) = res.output_dim {
            r.set_item("output_dim", dim_to_schema_vec(od).into_pyobject(py)?.into_any().unbind())?;
        } else {
            r.set_item("output_dim", py.None())?;
        }
        if let Some(vs) = res.value_shape {
            r.set_item("value_shape", dim_to_schema_vec(vs).into_pyobject(py)?.into_any().unbind())?;
        } else {
            r.set_item("value_shape", py.None())?;
        }
        if let Some(gs) = res.grid_shape {
            r.set_item("grid_shape", dim_to_schema_vec(gs).into_pyobject(py)?.into_any().unbind())?;
        } else {
            r.set_item("grid_shape", py.None())?;
        }
        if let Some(ref method) = res.method {
            r.set_item("method", method)?;
        } else {
            r.set_item("method", "linear")?;
        }
        resources.set_item(path, r)?;
    }
    dict.set_item("resources", resources)?;

    Ok(dict)
}

/// Python-facing result of `compile_system_ir`.
#[pyclass]
pub struct PyCompiledPlan {
    inner: CompiledPlan,
    topology: Py<PyTopology>,
}

#[pymethods]
impl PyCompiledPlan {
    // --- Analysis getters ---

    #[getter]
    pub fn routing(&self) -> Option<PyRoutingTable> {
        self.inner.routing.clone().map(PyRoutingTable::new)
    }

    #[getter]
    pub fn schedule(&self) -> Option<PyExecutionSchedule> {
        self.inner.schedule.clone().map(PyExecutionSchedule::new)
    }

    #[getter]
    pub fn layout(&self) -> Option<PyVectorLayout> {
        self.inner.layout.clone().map(PyVectorLayout::new)
    }

    #[getter]
    pub fn execution_plan(&self) -> Option<PyExecutionPlan> {
        self.inner.execution_plan.clone().map(PyExecutionPlan::new)
    }

    #[getter]
    pub fn execution_order(&self) -> Vec<BlockId> {
        self.inner.execution_order.clone()
    }

    #[getter]
    pub fn topology(&self, py: Python) -> Py<PyTopology> {
        self.topology.clone_ref(py)
    }

    // --- Materialization getters (typed) ---

    /// Signal path → PortId, as a Python dict.
    #[getter]
    pub fn signal_to_port(&self, py: Python) -> PyResult<Py<PyAny>> {
        let dict = PyDict::new(py);
        for (path, port_id) in &self.inner.signal_to_port {
            dict.set_item(path, *port_id)?;
        }
        Ok(dict.into())
    }

    /// Get diagnostics as a list of typed PyDiagnostic objects.
    #[getter]
    pub fn diagnostics_list(&self) -> Vec<PyDiagnostic> {
        self.inner.diagnostics.iter().map(PyDiagnostic::from).collect()
    }

    /// Get block programs as a dict[BlockId, PyDict] (direct PyO3 conversion, no JSON).
    #[getter]
    pub fn block_programs(&self, py: Python) -> PyResult<Py<PyAny>> {
        let dict = PyDict::new(py);
        // Map block path to block id
        let topo = self.topology.bind(py).borrow();
        let path_to_id: HashMap<String, BlockId> = self
            .inner
            .execution_order
            .iter()
            .map(|bid| {
                let path = topo.get_block_path(*bid);
                (path, *bid)
            })
            .collect();

        for (path, program) in &self.inner.block_programs {
            if let Some(&bid) = path_to_id.get(path) {
                dict.set_item(bid, block_program_to_py(program, py)?)?;
            }
        }
        Ok(dict.into())
    }

    /// Get a single block program by BlockId (returns PyDict).
    pub fn block_program(&self, py: Python, block_id: BlockId) -> PyResult<Option<Py<PyAny>>> {
        let path = self.topology.bind(py).borrow().get_block_path(block_id);
        self.inner
            .block_programs
            .get(&path)
            .map(|p| block_program_to_py(p, py).map(Some))
            .unwrap_or(Ok(None))
    }

    /// Get a single block interface by block path.
    pub fn block_interface(&self, _py: Python, block_path: &str) -> PyResult<Option<PyBlockInterface>> {
        self.inner
            .block_interfaces
            .get(block_path)
            .map(|iface| {
                let mut py_iface = PyBlockInterface::from_block_interface(iface);
                // Try to get type_id from block_programs
                if let Some(prog) = self.inner.block_programs.get(block_path) {
                    py_iface.type_id = prog.path.clone();
                }
                Ok(Some(py_iface))
            })
            .unwrap_or(Ok(None))
    }

    /// Get port metadata for a given port path as a typed PyPortMetadata.
    pub fn port_metadata(&self, py: Python, port_path: &str) -> Option<PyPortMetadata> {
        self.inner.port_metadata.get(port_path).map(|port_ir| {
            PyPortMetadata {
                name: port_ir.name.clone(),
                path: port_ir.path.clone(),
                dim: port_ir.dim.to_vec(),
                dtype: format!("{:?}", port_ir.dtype),
                unit: port_ir.unit.clone(),
                description: port_ir.description.clone(),
                default_value: port_ir
                    .default_value
                    .as_ref()
                    .and_then(|v| serde_json_to_py(v, py).ok()),
                manifold: port_ir.manifold.map(|m| format!("{:?}", m)),
            }
        })
    }

    /// Get block interfaces keyed by BlockId.
    #[getter]
    pub fn block_interfaces_by_id(&self, py: Python) -> PyResult<Py<PyAny>> {
        let dict = PyDict::new(py);
        let topo = self.topology.bind(py).borrow();
        for bid in &self.inner.execution_order {
            let path = topo.get_block_path(*bid);
            if let Some(iface) = self.inner.block_interfaces.get(&path) {
                let py_iface = PyBlockInterface::from_block_interface(iface);
                dict.set_item(*bid, py_iface)?;
            }
        }
        Ok(dict.into())
    }

    /// Get parameter default value for a given port path.
    pub fn param_default(&self, py: Python, port_path: &str) -> Option<Py<PyAny>> {
        self.inner
            .param_defaults
            .get(port_path)
            .and_then(|v| serde_json_to_py(v, py).ok())
    }

    /// Get all parameter defaults as a dict.
    #[getter]
    pub fn param_defaults(&self, py: Python) -> PyResult<Py<PyAny>> {
        let dict = PyDict::new(py);
        for (path, value) in &self.inner.param_defaults {
            dict.set_item(path, serde_json_to_py(value, py)?)?;
        }
        Ok(dict.into())
    }

    /// Get the block path for a given BlockId.
    pub fn block_path(&self, py: Python, block_id: BlockId) -> String {
        self.topology.bind(py).borrow().get_block_path(block_id)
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
                        crate::semantic::interface::OutputSource::State => "state",
                        crate::semantic::interface::OutputSource::Input => "input",
                    };
                    (name.clone(), source.to_string())
                })
                .collect()
        })
    }

    // --- Materialization getters (JSON — kept for debug/serializer only) ---

    /// Signal path → PortId, as a JSON string.
    #[getter]
    pub fn signal_to_port_json(&self, py: Python) -> PyResult<Py<PyAny>> {
        let map: HashMap<&str, String> = self
            .inner
            .signal_to_port
            .iter()
            .map(|(k, v)| (k.as_str(), format!("{:?}", v)))
            .collect();
        to_py_json_string(py, &map)
    }

    #[getter]
    pub fn port_metadata_json(&self, py: Python) -> PyResult<Py<PyAny>> {
        to_py_json_string(py, &self.inner.port_metadata)
    }

    #[getter]
    pub fn param_defaults_json(&self, py: Python) -> PyResult<Py<PyAny>> {
        to_py_json_string(py, &self.inner.param_defaults)
    }

    #[getter]
    pub fn block_interfaces_json(&self, py: Python) -> PyResult<Py<PyAny>> {
        to_py_json_string(py, &self.inner.block_interfaces)
    }

    #[getter]
    pub fn block_programs_json(&self, py: Python) -> PyResult<Py<PyAny>> {
        to_py_json_string(py, &self.inner.block_programs)
    }

    /// Static probe layout (computed from effects IR — no dummy-data execution needed).
    #[getter]
    pub fn probe_layout(&self) -> PyProbeMapping {
        PyProbeMapping::from_inner(self.inner.probe_layout.clone())
    }

    #[getter]
    pub fn probe_layout_json(&self, py: Python) -> PyResult<Py<PyAny>> {
        let entries: Vec<_> = self
            .inner
            .probe_layout
            .iter()
            .map(|(path, start, dim)| {
                serde_json::json!({
                    "path": path,
                    "start": start,
                    "size": dim.num_elements(),
                    "shape": dim.to_vec(),
                })
            })
            .collect();
        to_py_json_string(py, &entries)
    }

    #[getter]
    pub fn summary_json(&self, py: Python) -> PyResult<Py<PyAny>> {
        to_py_json_string(py, &self.inner.summary())
    }

    // --- Diagnostics ---

    /// JSON string of diagnostics (legacy, use diagnostics_list instead).
    #[getter]
    pub fn diagnostics(&self, py: Python) -> PyResult<Py<PyAny>> {
        let diags: Vec<serde_json::Value> = self
            .inner
            .diagnostics
            .iter()
            .map(|d| {
                serde_json::json!({
                    "level": match d.level {
                        crate::semantic::diagnostics::DiagnosticLevel::Error => "error",
                        crate::semantic::diagnostics::DiagnosticLevel::Warning => "warning",
                        crate::semantic::diagnostics::DiagnosticLevel::Info => "info",
                    },
                    "code": d.code,
                    "message": d.message,
                    "location": d.location,
                    "help": d.help,
                })
            })
            .collect();
        to_py_json_string(py, &diags)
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

impl PyCompiledPlan {
    pub fn new(inner: CompiledPlan, topology: Py<PyTopology>) -> Self {
        Self { inner, topology }
    }
}
