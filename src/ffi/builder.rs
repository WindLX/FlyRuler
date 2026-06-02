//! PyIrBuilder — Rust-backed incremental SystemIR builder for Python trace.
//!
//! During `@fr.system` / `@fr.block` execution, Python declaration functions
//! (`fr.input`, `fr.state`, `fr.connect`, `fr.outputs`, etc.) call methods on
//! a `PyIrBuilder` instance. The builder accumulates a Rust `SystemIr` struct
//! directly, eliminating the Python-dataclass → JSON → Rust deserialization
//! roundtrip.

use std::collections::HashMap;

use pyo3::exceptions::{PyRuntimeError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::PyDict;
use serde_json::Value;

use crate::model::{DType, Dimension, Manifold};
use crate::semantic::expr_blocks::{auto_expr_block, block_local_name};
use crate::semantic::ir::{
    BlockIr, ConnectionIr, ExprNode, PortDecl, PortIr, ResourceIr, SystemIr,
};
use crate::semantic::kind::{ResourceKind, SignalKind};

use super::authoring::{
    PyBlockHandle, PyResource, PySignal, PySystemIr, py_to_expr_node, py_to_json_value,
};

// ---------------------------------------------------------------------------
// Scope frame
// ---------------------------------------------------------------------------

enum ScopeFrame {
    #[allow(dead_code)]
    System { name: String },
    #[allow(dead_code)]
    Block {
        key: String,
        type_id: String,
        path: String,
    },
}

impl ScopeFrame {
    fn kind_str(&self) -> &'static str {
        match self {
            ScopeFrame::System { .. } => "system",
            ScopeFrame::Block { .. } => "block",
        }
    }
    fn path(&self) -> &str {
        match self {
            ScopeFrame::System { .. } => "Root",
            ScopeFrame::Block { path, .. } => path.as_str(),
        }
    }
}

// ---------------------------------------------------------------------------
// PyIrBuilder
// ---------------------------------------------------------------------------

#[pyclass(name = "PyIrBuilder")]
pub struct PyIrBuilder {
    pub ir: SystemIr,
    scope_stack: Vec<ScopeFrame>,
    current_signals: HashMap<String, PySignal>,
    expr_counter: u64,
}

// ---------------------------------------------------------------------------
// Private helpers
// ---------------------------------------------------------------------------

impl PyIrBuilder {
    fn current_block_path(&self) -> Result<&str, PyErr> {
        match self.scope_stack.last() {
            Some(ScopeFrame::Block { path, .. }) => Ok(path),
            _ => Err(PyRuntimeError::new_err("Not in a block scope.")),
        }
    }

    fn current_block_mut(&mut self) -> Result<&mut BlockIr, PyErr> {
        let path = self.current_block_path()?.to_string();
        self.ir
            .blocks
            .get_mut(&path)
            .ok_or_else(|| PyRuntimeError::new_err(format!("Block '{path}' not found in IR.")))
    }

    fn require_block_scope(&self, fn_name: &str) -> Result<(), PyErr> {
        match self.scope_stack.last() {
            Some(ScopeFrame::Block { .. }) => Ok(()),
            _ => Err(PyRuntimeError::new_err(format!(
                "{fn_name}: only valid inside @fr.block."
            ))),
        }
    }

    fn require_system_scope(&self, fn_name: &str) -> Result<(), PyErr> {
        match self.scope_stack.last() {
            Some(ScopeFrame::System { .. }) => Ok(()),
            _ => Err(PyRuntimeError::new_err(format!(
                "{fn_name}: only valid inside @fr.system."
            ))),
        }
    }

    fn next_expr_name(&mut self, hint: &str) -> String {
        self.expr_counter += 1;
        format!("_expr_{}_{}", hint, self.expr_counter)
    }

    fn register_synthetic_block(
        &mut self,
        synth: &crate::semantic::expr_blocks::SyntheticExprBlock,
    ) {
        let local_name = block_local_name(&synth.path).to_string();
        let mut blk = BlockIr {
            key: local_name.clone(),
            type_id: synth.type_id.clone(),
            config: Value::Object(serde_json::Map::new()),
            inputs: HashMap::new(),
            states: HashMap::new(),
            discrete_states: HashMap::new(),
            params: HashMap::new(),
            outputs: HashMap::new(),
            output_exprs: HashMap::new(),
            dynamics: HashMap::new(),
            next_step: HashMap::new(),
            constraints: HashMap::new(),
            effects: HashMap::new(),
        };
        for port in &synth.input_ports {
            blk.inputs.insert(
                port.name.clone(),
                PortDecl {
                    name: port.name.clone(),
                    path: port.path.clone(),
                    dim: port.dim,
                    dtype: port.dtype,
                    description: port.description.clone(),
                    unit: port.unit.clone(),
                    kind: SignalKind::Input,
                    manifold: port.manifold,
                    default_value: None,
                },
            );
        }
        let out_path = format!("{}::out", synth.path);
        let out_decl = PortDecl {
            name: "out".to_string(),
            path: out_path,
            dim: Dimension::Scalar(),
            dtype: DType::Float,
            description: String::new(),
            unit: String::new(),
            kind: SignalKind::Output,
            manifold: Some(Manifold::Euclidean),
            default_value: None,
        };
        blk.outputs.insert("out".to_string(), out_decl);
        blk.output_exprs
            .insert("out".to_string(), synth.output_expr_node.clone());
        self.ir.blocks.insert(synth.path.clone(), blk);
    }
}

// ---------------------------------------------------------------------------
// Python-exposed methods
// ---------------------------------------------------------------------------

#[pymethods]
impl PyIrBuilder {
    #[new]
    fn new() -> Self {
        Self {
            ir: SystemIr {
                schema_: "fly-ruler.system-ir".to_string(),
                name: String::new(),
                blocks: HashMap::new(),
                connections: Vec::new(),
                system_inputs: Vec::new(),
                system_outputs: Vec::new(),
                resources: HashMap::new(),
            },
            scope_stack: Vec::new(),
            current_signals: HashMap::new(),
            expr_counter: 0,
        }
    }

    // --- Scope management ---

    fn begin_system(&mut self, name: &str) -> PyResult<()> {
        if !self.scope_stack.is_empty() {
            return Err(PyRuntimeError::new_err(
                "begin_system: already inside a scope.",
            ));
        }
        self.ir.name = name.to_string();
        self.scope_stack.push(ScopeFrame::System {
            name: name.to_string(),
        });
        Ok(())
    }

    fn end_system(&mut self) -> PyResult<()> {
        match self.scope_stack.last() {
            Some(ScopeFrame::System { .. }) => {
                self.scope_stack.pop();
                Ok(())
            }
            _ => Err(PyRuntimeError::new_err(
                "end_system: not in a system scope.",
            )),
        }
    }

    fn begin_block(&mut self, key: &str, type_id: &str) -> PyResult<String> {
        let parent_path = self
            .scope_stack
            .last()
            .map(|s| s.path().to_string())
            .unwrap_or_else(|| "Root".to_string());
        let path = format!("{parent_path}.{key}");
        self.ir.blocks.insert(
            path.clone(),
            BlockIr {
                key: key.to_string(),
                type_id: type_id.to_string(),
                config: Value::Object(serde_json::Map::new()),
                inputs: HashMap::new(),
                states: HashMap::new(),
                discrete_states: HashMap::new(),
                params: HashMap::new(),
                outputs: HashMap::new(),
                output_exprs: HashMap::new(),
                dynamics: HashMap::new(),
                next_step: HashMap::new(),
                constraints: HashMap::new(),
                effects: HashMap::new(),
            },
        );
        self.current_signals.clear();
        self.scope_stack.push(ScopeFrame::Block {
            key: key.to_string(),
            type_id: type_id.to_string(),
            path: path.clone(),
        });
        Ok(path)
    }

    fn end_block(&mut self) -> PyResult<PyBlockHandle> {
        match self.scope_stack.last() {
            Some(ScopeFrame::Block { path, .. }) => {
                let sigs = std::mem::take(&mut self.current_signals);
                let handle = PyBlockHandle::with_signals(path.clone(), sigs);
                self.scope_stack.pop();
                Ok(handle)
            }
            _ => Err(PyRuntimeError::new_err("end_block: not in a block scope.")),
        }
    }

    // --- Port declarations ---

    #[pyo3(signature = (name, dim, *, dtype="Float", unit="", description=""))]
    fn add_input(
        &mut self,
        name: &str,
        dim: Vec<usize>,
        dtype: &str,
        unit: &str,
        description: &str,
    ) -> PyResult<PySignal> {
        let dim = dim_from_vec(&dim)?;
        let dtype_enum = dtype_from_str(dtype);
        let kind = match self.scope_stack.last() {
            Some(ScopeFrame::System { .. }) => SignalKind::SystemInput,
            Some(ScopeFrame::Block { .. }) => SignalKind::Input,
            None => return Err(PyRuntimeError::new_err("fr.input: no active scope.")),
        };
        let scope_path = self.scope_stack.last().unwrap().path().to_string();
        let port_path = format!("{scope_path}::{name}");

        match kind {
            SignalKind::SystemInput => {
                self.ir.system_inputs.push(PortIr {
                    name: name.to_string(),
                    path: port_path.clone(),
                    dim,
                    dtype: dtype_enum,
                    description: description.to_string(),
                    unit: unit.to_string(),
                    expr: None,
                    expr_id: None,
                    signal_kind: Some(SignalKind::SystemInput),
                    default_value: None,
                    manifold: Some(Manifold::Euclidean),
                });
            }
            SignalKind::Input => {
                let blk = self.current_block_mut()?;
                blk.inputs.insert(
                    name.to_string(),
                    PortDecl {
                        name: name.to_string(),
                        path: port_path.clone(),
                        dim,
                        dtype: dtype_enum,
                        description: description.to_string(),
                        unit: unit.to_string(),
                        kind: SignalKind::Input,
                        manifold: Some(Manifold::Euclidean),
                        default_value: None,
                    },
                );
            }
            _ => unreachable!(),
        }

        let sig = make_port_signal(
            name,
            &port_path,
            kind,
            dim,
            dtype_enum,
            unit,
            description,
            None,
            None,
        );
        if kind == SignalKind::Input {
            self.current_signals.insert(name.to_string(), sig.clone());
        }
        Ok(sig)
    }

    #[pyo3(signature = (name, dim, *, manifold="Euclidean", dtype="Float", unit="", description=""))]
    fn add_state(
        &mut self,
        name: &str,
        dim: Vec<usize>,
        manifold: &str,
        dtype: &str,
        unit: &str,
        description: &str,
    ) -> PyResult<PySignal> {
        self.require_block_scope("fr.state")?;
        let dim = dim_from_vec(&dim)?;
        let dtype_enum = dtype_from_str(dtype);
        let mf = Manifold::try_from_str(manifold).map_err(PyValueError::new_err)?;
        let block_path = self.current_block_path()?.to_string();
        let blk = self.current_block_mut()?;
        let port_path = format!("{block_path}::{name}");
        blk.states.insert(
            name.to_string(),
            PortDecl {
                name: name.to_string(),
                path: port_path.clone(),
                dim,
                dtype: dtype_enum,
                description: description.to_string(),
                unit: unit.to_string(),
                kind: SignalKind::State,
                manifold: Some(mf),
                default_value: None,
            },
        );
        let sig = make_port_signal(
            name,
            &port_path,
            SignalKind::State,
            dim,
            dtype_enum,
            unit,
            description,
            Some(manifold.to_string()),
            None,
        );
        self.current_signals.insert(name.to_string(), sig.clone());
        Ok(sig)
    }

    #[pyo3(signature = (name, dim, *, dtype="Float", unit="", description=""))]
    fn add_dstate(
        &mut self,
        name: &str,
        dim: Vec<usize>,
        dtype: &str,
        unit: &str,
        description: &str,
    ) -> PyResult<PySignal> {
        self.require_block_scope("fr.dstate")?;
        let dim = dim_from_vec(&dim)?;
        let dtype_enum = dtype_from_str(dtype);
        let block_path = self.current_block_path()?.to_string();
        let blk = self.current_block_mut()?;
        let port_path = format!("{block_path}::{name}");
        blk.discrete_states.insert(
            name.to_string(),
            PortDecl {
                name: name.to_string(),
                path: port_path.clone(),
                dim,
                dtype: dtype_enum,
                description: description.to_string(),
                unit: unit.to_string(),
                kind: SignalKind::DiscreteState,
                manifold: Some(Manifold::Euclidean),
                default_value: None,
            },
        );
        let sig = make_port_signal(
            name,
            &port_path,
            SignalKind::DiscreteState,
            dim,
            dtype_enum,
            unit,
            description,
            None,
            None,
        );
        self.current_signals.insert(name.to_string(), sig.clone());
        Ok(sig)
    }

    #[pyo3(signature = (name, dim, *, default_value=None, dtype="Float", unit="", description=""))]
    fn add_param(
        &mut self,
        py: Python<'_>,
        name: &str,
        dim: Vec<usize>,
        default_value: Option<Py<PyAny>>,
        dtype: &str,
        unit: &str,
        description: &str,
    ) -> PyResult<PySignal> {
        self.require_block_scope("fr.param")?;
        let dim = dim_from_vec(&dim)?;
        let dtype_enum = dtype_from_str(dtype);
        let default_json = default_value
            .as_ref()
            .map(|v| py_to_json_value(py, v.bind(py)))
            .transpose()?;
        let block_path = self.current_block_path()?.to_string();
        let blk = self.current_block_mut()?;
        let port_path = format!("{block_path}::{name}");
        blk.params.insert(
            name.to_string(),
            PortDecl {
                name: name.to_string(),
                path: port_path.clone(),
                dim,
                dtype: dtype_enum,
                description: description.to_string(),
                unit: unit.to_string(),
                kind: SignalKind::Param,
                manifold: Some(Manifold::Euclidean),
                default_value: default_json.clone(),
            },
        );
        let sig = make_port_signal(
            name,
            &port_path,
            SignalKind::Param,
            dim,
            dtype_enum,
            unit,
            description,
            None,
            default_json.as_ref().map(|v| v.to_string()),
        );
        self.current_signals.insert(name.to_string(), sig.clone());
        Ok(sig)
    }

    // --- Output declaration (block scope) ---

    #[pyo3(signature = (name, signal, dim, *, dtype="Float", unit="", description=""))]
    fn add_output(
        &mut self,
        _py: Python<'_>,
        name: &str,
        signal: PyRef<'_, PySignal>,
        dim: Vec<usize>,
        dtype: &str,
        unit: &str,
        description: &str,
    ) -> PyResult<PySignal> {
        self.require_block_scope("fr.output")?;
        let dim = dim_from_vec(&dim)?;
        let dtype_enum = dtype_from_str(dtype);
        let expr_node = signal.to_expr_node();
        let block_path = self.current_block_path()?.to_string();
        let blk = self.current_block_mut()?;
        let port_path = format!("{block_path}::{name}");
        blk.outputs.insert(
            name.to_string(),
            PortDecl {
                name: name.to_string(),
                path: port_path.clone(),
                dim,
                dtype: dtype_enum,
                description: description.to_string(),
                unit: unit.to_string(),
                kind: SignalKind::Output,
                manifold: Some(Manifold::Euclidean),
                default_value: None,
            },
        );
        blk.output_exprs.insert(name.to_string(), expr_node);
        let sig = make_port_signal(
            name,
            &port_path,
            SignalKind::Output,
            dim,
            dtype_enum,
            unit,
            description,
            None,
            None,
        );
        self.current_signals.insert(name.to_string(), sig.clone());
        Ok(sig)
    }

    // --- Semantics (block scope) ---

    fn add_dynamics(&mut self, py: Python<'_>, mapping: &Bound<'_, PyDict>) -> PyResult<()> {
        self.require_block_scope("fr.dynamics")?;
        let blk = self.current_block_mut()?;
        for (key, value) in mapping.iter() {
            blk.dynamics
                .insert(extract_signal_path(py, &key)?, py_to_expr_node(py, &value)?);
        }
        Ok(())
    }

    fn add_next_step(&mut self, py: Python<'_>, mapping: &Bound<'_, PyDict>) -> PyResult<()> {
        self.require_block_scope("fr.next_step")?;
        let blk = self.current_block_mut()?;
        for (key, value) in mapping.iter() {
            blk.next_step
                .insert(extract_signal_path(py, &key)?, py_to_expr_node(py, &value)?);
        }
        Ok(())
    }

    fn add_constraints(&mut self, py: Python<'_>, mapping: &Bound<'_, PyDict>) -> PyResult<()> {
        self.require_block_scope("fr.constraints")?;
        let blk = self.current_block_mut()?;
        for (key, value) in mapping.iter() {
            blk.constraints
                .insert(extract_signal_path(py, &key)?, py_to_expr_node(py, &value)?);
        }
        Ok(())
    }

    fn add_effects(&mut self, py: Python<'_>, items: &Bound<'_, PyDict>) -> PyResult<()> {
        self.require_block_scope("fr.effects")?;
        let blk = self.current_block_mut()?;
        for (key, value) in items.iter() {
            blk.effects
                .insert(key.extract::<String>()?, py_to_expr_node(py, &value)?);
        }
        Ok(())
    }

    // --- Connections (system scope) ---

    #[pyo3(signature = (src_signal, dst_signal))]
    fn add_connection(
        &mut self,
        _py: Python<'_>,
        src_signal: PyRef<'_, PySignal>,
        dst_signal: PyRef<'_, PySignal>,
    ) -> PyResult<()> {
        self.require_system_scope("fr.connect")?;
        let src_path = src_signal.path().to_string();
        let dst_path = dst_signal.path().to_string();
        if dst_signal.kind() != "input" {
            return Err(PyValueError::new_err(
                "fr.connect: destination must be a block input signal.",
            ));
        }

        // If src is an expression (no path), auto-lower to ExprBlock
        if src_path.is_empty() {
            let src_kind = src_signal.kind();
            if src_kind == "expr" || src_kind == "const" {
                let expr_node = src_signal.to_expr_node();
                let synth_name = self.next_expr_name("connect");
                let synth = auto_expr_block(&synth_name, &expr_node);
                self.register_synthetic_block(&synth);
                for port in &synth.input_ports {
                    if !port.path.is_empty() {
                        self.ir.connections.push(ConnectionIr {
                            src: port.path.clone(),
                            dst: format!("{}::{}", synth.path, port.name),
                        });
                    }
                }
                self.ir.connections.push(ConnectionIr {
                    src: format!("{}::out", synth.path),
                    dst: dst_path,
                });
                return Ok(());
            }
        }

        if src_path.is_empty() {
            return Err(PyValueError::new_err(
                "fr.connect: source signal has no path — cannot connect.",
            ));
        }
        self.ir.connections.push(ConnectionIr {
            src: src_path,
            dst: dst_path,
        });
        Ok(())
    }

    // --- System outputs ---

    #[pyo3(signature = (name, signal, dim, *, dtype="Float", unit="", description=""))]
    fn add_system_output(
        &mut self,
        _py: Python<'_>,
        name: &str,
        signal: PyRef<'_, PySignal>,
        dim: Vec<usize>,
        dtype: &str,
        unit: &str,
        description: &str,
    ) -> PyResult<PySignal> {
        self.require_system_scope("fr.outputs")?;
        let dim = dim_from_vec(&dim)?;
        let dtype_enum = dtype_from_str(dtype);
        let out_path = format!("Root::{name}");
        let expr_node = signal.to_expr_node();

        if !is_simple_identity_ref(&expr_node) {
            let synth_name = self.next_expr_name(name);
            let synth = auto_expr_block(&synth_name, &expr_node);
            self.register_synthetic_block(&synth);
            for port in &synth.input_ports {
                if !port.path.is_empty() {
                    self.ir.connections.push(ConnectionIr {
                        src: port.path.clone(),
                        dst: format!("{}::{}", synth.path, port.name),
                    });
                }
            }
            self.ir.connections.push(ConnectionIr {
                src: format!("{}::out", synth.path),
                dst: out_path.clone(),
            });
        } else if let Some(src_path) = expr_node.signal_path()
            && !src_path.is_empty()
        {
            self.ir.connections.push(ConnectionIr {
                src: src_path.to_string(),
                dst: out_path.clone(),
            });
        }

        self.ir.system_outputs.push(PortIr {
            name: name.to_string(),
            path: out_path.clone(),
            dim,
            dtype: dtype_enum,
            description: description.to_string(),
            unit: unit.to_string(),
            expr: Some(expr_node),
            expr_id: None,
            signal_kind: Some(SignalKind::SystemOutput),
            default_value: None,
            manifold: Some(Manifold::Euclidean),
        });

        Ok(make_port_signal(
            name,
            &out_path,
            SignalKind::SystemOutput,
            dim,
            dtype_enum,
            unit,
            description,
            None,
            None,
        ))
    }

    // --- Resources ---

    #[pyo3(signature = (path, name, kind, data=None))]
    fn add_resource(
        &mut self,
        py: Python<'_>,
        path: &str,
        name: &str,
        kind: &str,
        data: Option<Py<PyAny>>,
    ) -> PyResult<PyResource> {
        let resource_kind = match kind {
            "interpolator" => ResourceKind::Interpolator,
            other => {
                return Err(PyValueError::new_err(format!(
                    "Unknown resource kind: {other}"
                )));
            }
        };
        let data_val = data
            .as_ref()
            .map(|v| py_to_json_value(py, v.bind(py)))
            .transpose()?
            .unwrap_or(Value::Object(serde_json::Map::new()));
        let resource = PyResource::from_parts(
            path.to_string(),
            name.to_string(),
            resource_kind,
            data_val.clone(),
        );
        self.ir.resources.insert(
            path.to_string(),
            ResourceIr {
                path: path.to_string(),
                name: name.to_string(),
                kind: resource_kind,
                data: data_val,
                input_dims: Vec::new(),
                output_dim: None,
                value_shape: None,
                grid_shape: None,
                method: None,
            },
        );
        Ok(resource)
    }

    // --- Finalization / serialization ---

    fn finalize(&self) -> PyResult<PySystemIr> {
        if !self.scope_stack.is_empty() {
            return Err(PyRuntimeError::new_err(
                "Cannot finalize: scope stack is not empty.",
            ));
        }
        Ok(PySystemIr::from_ir(self.ir.clone()))
    }

    fn to_json(&self) -> PyResult<String> {
        serde_json::to_string(&self.ir)
            .map_err(|e| PyValueError::new_err(format!("Serialization failed: {e}")))
    }

    /// Build a normalized schema dict directly (bypassing JSON round-trip).
    fn to_schema_dict<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        crate::ffi::semantic::system_ir_to_schema_dict(&self.ir, py)
    }

    #[getter]
    fn name(&self) -> &str {
        &self.ir.name
    }

    #[getter]
    fn block_count(&self) -> usize {
        self.ir.blocks.len()
    }

    fn iter_blocks(&self) -> Vec<(String, String, String)> {
        let mut blocks: Vec<_> = self
            .ir
            .blocks
            .iter()
            .map(|(p, b)| (p.clone(), b.key.clone(), b.type_id.clone()))
            .collect();
        blocks.sort_by(|a, b| a.0.cmp(&b.0));
        blocks
    }

    fn __repr__(&self) -> String {
        format!(
            "PyIrBuilder(name='{}', blocks={}, scope={})",
            self.ir.name,
            self.ir.blocks.len(),
            self.scope_stack
                .last()
                .map(|s| s.kind_str())
                .unwrap_or("none")
        )
    }
}

// ---------------------------------------------------------------------------
// Free functions
// ---------------------------------------------------------------------------

fn dim_from_vec(v: &[usize]) -> PyResult<Dimension> {
    Dimension::from_vec(v).map_err(|e| PyValueError::new_err(e.to_string()))
}

fn dtype_from_str(s: &str) -> DType {
    DType::from(s)
}

fn extract_signal_path(_py: Python<'_>, key: &Bound<'_, PyAny>) -> PyResult<String> {
    if let Ok(sig) = key.extract::<PyRef<'_, PySignal>>() {
        return Ok(sig.path().to_string());
    }
    if let Ok(path) = key.getattr("path") {
        let s: String = path.extract()?;
        if !s.is_empty() {
            return Ok(s);
        }
    }
    Err(PyValueError::new_err(
        "Expected a PySignal with a non-empty path.",
    ))
}

fn make_port_signal(
    name: &str,
    path: &str,
    kind: SignalKind,
    dim: Dimension,
    dtype: DType,
    unit: &str,
    description: &str,
    manifold: Option<String>,
    default_value: Option<String>,
) -> PySignal {
    PySignal::from_parts(
        name.to_string(),
        path.to_string(),
        kind,
        dim,
        dtype,
        unit.to_string(),
        description.to_string(),
        None,
        None,
        manifold,
        default_value,
    )
}

fn is_simple_identity_ref(node: &ExprNode) -> bool {
    match node {
        ExprNode::Signal {
            signal_kind,
            expr: None,
            ..
        } => signal_kind.is_physical(),
        ExprNode::Signal {
            signal_kind,
            expr: Some(inner),
            ..
        } => {
            if *signal_kind == SignalKind::Output || *signal_kind == SignalKind::Expr {
                return is_simple_identity_ref(inner);
            }
            false
        }
        ExprNode::Expr {
            op, args, kwargs, ..
        } => {
            op == "identity"
                && args.len() == 1
                && kwargs.is_empty()
                && is_simple_identity_ref(&args[0])
        }
        _ => false,
    }
}
