//! PyIrBuilder — Rust-backed incremental SystemIR builder for Python trace.
//!
//! During `@fr.system` / `@fr.block` execution, Python declaration functions
//! (`fr.input`, `fr.state`, `fr.connect`, `fr.export`, etc.) call methods on
//! a `PyIrBuilder` instance. The builder accumulates a Rust `SystemIr` struct
//! directly, eliminating the Python-dataclass → JSON → Rust deserialization
//! roundtrip.

use std::cell::RefCell;
use std::collections::HashMap;

use pyo3::prelude::*;
use pyo3::types::PyDict;
use serde_json::Value;

use crate::compiler::lower::{
    SyntheticExprBlock, auto_expr_block, substitute_signal_refs, synth_to_block_ir,
};
use crate::error::FlyRulerError;
use crate::ir::kind::{ResourceKind, SignalKind};
use crate::ir::{BlockIr, ConnectionIr, ExprNode, PortDecl, PortIr, ResourceIr, SystemIr};
use crate::model::path::{ROOT_NAME, block_local_name, make_block_path, make_port_path};
use crate::model::{DType, Dimension, Manifold};

use super::authoring::{
    PyBlockHandle, PyResource, PySignal, PySubsystemHandle, PySystemIr, py_to_expr_node,
    py_to_json_value,
};

// ---------------------------------------------------------------------------
// Thread-local builder store
// ---------------------------------------------------------------------------

thread_local! {
    /// Holds the currently-active `PyIrBuilder` for the current thread.
    ///
    /// Populated by `begin_system` / cleared by `end_system`.
    /// Must always be accessed while the Python GIL is held.
    /// `RefCell` provides runtime borrow checking; `Py<T>` ensures
    /// the Python object is kept alive while registered.
    static CURRENT_BUILDER: RefCell<Option<Py<PyIrBuilder>>> = const { RefCell::new(None) };
}

/// Borrow the current builder from TLS, or return a clear error.
/// `fn_name` is included in error messages (e.g. "fr.input").
pub(crate) fn with_current_builder<F, R>(py: Python<'_>, fn_name: &str, f: F) -> PyResult<R>
where
    F: FnOnce(&mut PyIrBuilder) -> PyResult<R>,
{
    CURRENT_BUILDER.with(|cell| {
        let guard = cell.borrow();
        match guard.as_ref() {
            Some(py_builder) => {
                let bound = py_builder.bind(py);
                let mut builder = bound.borrow_mut();
                f(&mut builder)
            }
            None => Err(FlyRulerError::BuilderError {
                message: format!(
                    "{fn_name}: no active FlyRuler builder. \
                     Declarations must run inside @fr.system or @fr.block.",
                ),
            }
            .into()),
        }
    })
}

// ---------------------------------------------------------------------------
// Scope frame
// ---------------------------------------------------------------------------

enum ScopeFrame {
    System,
    Subsystem { name: String, path: String },
    Block { path: String },
}

impl ScopeFrame {
    fn kind_str(&self) -> &'static str {
        match self {
            ScopeFrame::System => "system",
            ScopeFrame::Subsystem { .. } => "subsystem",
            ScopeFrame::Block { .. } => "block",
        }
    }
    fn path(&self) -> &str {
        match self {
            ScopeFrame::System => "Root",
            ScopeFrame::Subsystem { path, .. } => path.as_str(),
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
    /// Saved parent IRs when entering a subsystem. Pushed by `begin_subsystem`
    /// and popped by `end_subsystem`.
    subsystem_save: Vec<SystemIr>,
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
            _ => Err(FlyRulerError::BuilderError {
                message: "Not in a block scope.".into(),
            }
            .into()),
        }
    }

    fn current_block_mut(&mut self) -> Result<&mut BlockIr, PyErr> {
        let path = self.current_block_path()?.to_string();
        self.ir.blocks.get_mut(&path).ok_or_else(|| {
            FlyRulerError::BuilderError {
                message: format!("Block '{path}' not found in IR."),
            }
            .into()
        })
    }

    fn require_block_scope(&self, fn_name: &str) -> Result<(), PyErr> {
        match self.scope_stack.last() {
            Some(ScopeFrame::Block { .. }) => Ok(()),
            _ => Err(FlyRulerError::BuilderError {
                message: format!("{fn_name}: only valid inside @fr.block."),
            }
            .into()),
        }
    }

    /// Allow operations that are valid in both `System` and `Subsystem` scopes
    /// (e.g., `fr.connect`, `fr.export`).
    fn require_system_or_subsystem_scope(&self, fn_name: &str) -> Result<(), PyErr> {
        match self.scope_stack.last() {
            Some(ScopeFrame::System) | Some(ScopeFrame::Subsystem { .. }) => Ok(()),
            _ => Err(FlyRulerError::BuilderError {
                message: format!("{fn_name}: only valid inside @fr.system or a subsystem."),
            }
            .into()),
        }
    }

    fn next_expr_name(&mut self, hint: &str) -> String {
        self.expr_counter += 1;
        format!("_expr_{}_{}", hint, self.expr_counter)
    }

    fn register_synthetic_block(&mut self, synth: &SyntheticExprBlock) -> String {
        // Use current scope path as the block key prefix (not always ROOT_NAME).
        let scope_path = self
            .scope_stack
            .last()
            .map(|s| s.path().to_string())
            .unwrap_or_else(|| ROOT_NAME.to_string());
        let local_name = block_local_name(&synth.path);
        let key = make_block_path(&scope_path, local_name);
        let (blk, connections) = synth_to_block_ir(synth);
        // Re-write all internal port paths and connection paths to use the
        // correct scope-prefixed key instead of synth.path.
        let mut blk = blk;
        let mut fixed_connections = Vec::new();
        let old_prefix = &synth.path;
        for (_, decl) in blk.inputs.iter_mut() {
            decl.path = decl.path.replacen(old_prefix, &key, 1);
        }
        for (_, _decl) in blk.outputs.iter_mut() {
            _decl.path = _decl.path.replacen(old_prefix, &key, 1);
        }
        for conn in &connections {
            fixed_connections.push(ConnectionIr {
                src: conn.src.replacen(old_prefix, &key, 1),
                dst: conn.dst.replacen(old_prefix, &key, 1),
            });
        }
        // Also fix output_exprs — substitute old paths with new paths
        for (_, expr) in blk.output_exprs.iter_mut() {
            let mut map = std::collections::HashMap::new();
            for pname in blk.inputs.keys() {
                let old_in_path = make_port_path(old_prefix, pname);
                let new_in_path = make_port_path(&key, pname);
                map.insert(old_in_path, new_in_path);
            }
            *expr = substitute_signal_refs(expr, &map);
        }
        self.ir.blocks.insert(key.clone(), blk);
        for conn in fixed_connections {
            self.ir.connections.push(conn);
        }
        key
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
                subsystems: HashMap::new(),
                connections: Vec::new(),
                system_inputs: Vec::new(),
                system_outputs: Vec::new(),
                resources: HashMap::new(),
            },
            scope_stack: Vec::new(),
            subsystem_save: Vec::new(),
            current_signals: HashMap::new(),
            expr_counter: 0,
        }
    }

    // --- Scope management ---

    fn begin_system(mut slf: PyRefMut<'_, Self>, name: &str) -> PyResult<()> {
        if !slf.scope_stack.is_empty() {
            return Err(FlyRulerError::BuilderError {
                message: "begin_system: already inside a scope.".into(),
            }
            .into());
        }
        slf.ir.name = name.to_string();
        slf.scope_stack.push(ScopeFrame::System);
        // Register in thread-local so #[pyfunction] free functions can find it.
        // SAFETY: as_ptr() returns the underlying PyObject pointer (borrowed).
        // We manually incref it so that Py<T> owns a valid reference that outlives
        // this method call. The GIL is held throughout.
        let ptr = slf.as_ptr();
        unsafe { pyo3::ffi::Py_INCREF(ptr) };
        let py_builder = unsafe { Py::<PyIrBuilder>::from_owned_ptr(slf.py(), ptr) };
        CURRENT_BUILDER.with(|cell| {
            *cell.borrow_mut() = Some(py_builder);
        });
        Ok(())
    }

    fn end_system(mut slf: PyRefMut<'_, Self>) -> PyResult<()> {
        match slf.scope_stack.last() {
            Some(ScopeFrame::System) => {
                slf.scope_stack.pop();
                // Deregister from thread-local.
                CURRENT_BUILDER.with(|cell| {
                    *cell.borrow_mut() = None;
                });
                Ok(())
            }
            _ => Err(FlyRulerError::BuilderError {
                message: "end_system: not in a system scope.".into(),
            }
            .into()),
        }
    }

    /// Begin a nested subsystem scope. Must be inside a system or subsystem.
    ///
    /// Saves the current `self.ir` and replaces it with a fresh `SystemIr`
    /// for the subsystem. All subsequent declarations (`fr.input`, `fr.block`,
    /// etc.) operate on the subsystem IR until `end_subsystem` is called.
    fn begin_subsystem(&mut self, name: &str) -> PyResult<String> {
        match self.scope_stack.last() {
            Some(ScopeFrame::System) | Some(ScopeFrame::Subsystem { .. }) => {}
            _ => {
                return Err(FlyRulerError::BuilderError {
                    message: "begin_subsystem: must be inside a system or subsystem scope.".into(),
                }
                .into());
            }
        }
        let parent_path = self.scope_stack.last().unwrap().path().to_string();
        let path = make_block_path(&parent_path, name);

        // Save the current IR and swap in a fresh one for the subsystem.
        let saved = std::mem::replace(
            &mut self.ir,
            SystemIr {
                schema_: "fly-ruler.system-ir".to_string(),
                name: name.to_string(),
                blocks: HashMap::new(),
                subsystems: HashMap::new(),
                connections: Vec::new(),
                system_inputs: Vec::new(),
                system_outputs: Vec::new(),
                resources: HashMap::new(),
            },
        );
        self.subsystem_save.push(saved);
        self.scope_stack.push(ScopeFrame::Subsystem {
            name: name.to_string(),
            path: path.clone(),
        });
        Ok(path)
    }

    /// End a subsystem scope.
    ///
    /// Pops the subsystem scope, takes the completed subsystem IR, restores
    /// the parent IR, inserts the subsystem IR into the parent's
    /// `subsystems` map, and returns a ``PySubsystemHandle`` populated with
    /// the subsystem's exposed ``system_outputs``.
    fn end_subsystem(&mut self) -> PyResult<PySubsystemHandle> {
        let (sub_path, sub_name, sub_ir) = match self.scope_stack.last() {
            Some(ScopeFrame::Subsystem { name, path }) => {
                let sub_name = name.clone();
                let sub_path = path.clone();
                self.scope_stack.pop();
                let sub_ir = std::mem::replace(
                    &mut self.ir,
                    self.subsystem_save
                        .pop()
                        .ok_or_else(|| FlyRulerError::BuilderError {
                            message: "end_subsystem: internal error — no saved parent IR.".into(),
                        })?,
                );
                (sub_path, sub_name, sub_ir)
            }
            _ => {
                return Err(FlyRulerError::BuilderError {
                    message: "end_subsystem: not in a subsystem scope.".into(),
                }
                .into());
            }
        };

        // Build port handles from the subsystem IR's system_outputs
        // AND system_inputs (both are externally visible ports).
        let mut ports = HashMap::new();
        for port_ir in &sub_ir.system_outputs {
            let sig = PySignal::from_parts(
                port_ir.name.clone(),
                make_port_path(&sub_path, &port_ir.name),
                SignalKind::SystemOutput,
                port_ir.dim,
                port_ir.dtype,
                port_ir.unit.clone(),
                port_ir.description.clone(),
                None,
                None,
                port_ir.manifold,
                port_ir.default_value.clone(),
            );
            ports.insert(port_ir.name.clone(), sig);
        }
        for port_ir in &sub_ir.system_inputs {
            let sig = PySignal::from_parts(
                port_ir.name.clone(),
                make_port_path(&sub_path, &port_ir.name),
                SignalKind::SystemInput,
                port_ir.dim,
                port_ir.dtype,
                port_ir.unit.clone(),
                port_ir.description.clone(),
                None,
                None,
                port_ir.manifold,
                port_ir.default_value.clone(),
            );
            ports.insert(port_ir.name.clone(), sig);
        }

        // Insert into the (now-restored) parent IR.
        self.ir.subsystems.insert(sub_name.clone(), sub_ir);

        Ok(PySubsystemHandle::new(sub_path, sub_name, ports))
    }

    fn begin_block(&mut self, name: &str, type_id: &str) -> PyResult<String> {
        let parent_path = self
            .scope_stack
            .last()
            .map(|s| s.path().to_string())
            .unwrap_or_else(|| ROOT_NAME.to_string());
        let path = make_block_path(&parent_path, name);
        self.ir.blocks.insert(
            path.clone(),
            BlockIr {
                name: name.to_string(),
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
        self.scope_stack
            .push(ScopeFrame::Block { path: path.clone() });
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
            _ => Err(FlyRulerError::BuilderError {
                message: "end_block: not in a block scope.".into(),
            }
            .into()),
        }
    }

    // --- Finalization / serialization ---

    fn finalize(&self) -> PyResult<PySystemIr> {
        if !self.scope_stack.is_empty() {
            return Err(FlyRulerError::BuilderError {
                message: "Cannot finalize: scope stack is not empty.".into(),
            }
            .into());
        }
        Ok(PySystemIr::from_ir(self.ir.clone()))
    }

    fn to_json(&self) -> PyResult<String> {
        serde_json::to_string(&self.ir).map_err(|e| {
            FlyRulerError::SerializationError {
                message: format!("Serialization failed: {e}"),
            }
            .into()
        })
    }

    /// Build a normalized schema dict directly (bypassing JSON round-trip).
    #[pyo3(signature = (*, include_exprs=true))]
    fn to_schema_dict<'py>(
        &self,
        py: Python<'py>,
        include_exprs: bool,
    ) -> PyResult<Bound<'py, PyDict>> {
        crate::ffi::utils::system_ir_to_schema_dict(&self.ir, py, include_exprs)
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
            .map(|(p, b)| (p.clone(), b.name.clone(), b.type_id.clone()))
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

    // --- Scope introspection (queries the Rust scope_stack) ---

    /// Return the current scope kind: ``"system"``, ``"subsystem"``, or ``"block"``.
    /// Raises RuntimeError if no scope is active.
    #[getter]
    fn scope_kind(&self) -> PyResult<&'static str> {
        self.scope_stack
            .last()
            .map(|s| s.kind_str())
            .ok_or_else(|| {
                FlyRulerError::BuilderError {
                    message: "No active scope.".into(),
                }
                .into()
            })
    }

    /// Return the current scope path.
    /// Raises RuntimeError if no scope is active.
    #[getter]
    fn scope_path(&self) -> PyResult<&str> {
        self.scope_stack.last().map(|s| s.path()).ok_or_else(|| {
            FlyRulerError::BuilderError {
                message: "No active scope.".into(),
            }
            .into()
        })
    }

    /// Return the paths of all resources declared in this IR.
    #[getter]
    fn resource_paths(&self) -> Vec<String> {
        self.ir.resources.keys().cloned().collect()
    }
}

// ---------------------------------------------------------------------------
// #[pyfunction] declaration functions — look up builder via TLS
// ---------------------------------------------------------------------------

/// Declare an input port. In a system/subystem scope this creates a
/// system input; in a block scope it creates a block input.
#[pyfunction(name = "_fr_input")]
#[pyo3(signature = (name, dim, *, dtype="Float", unit="", description=""))]
pub fn fr_input(
    py: Python<'_>,
    name: &str,
    dim: Vec<usize>,
    dtype: &str,
    unit: &str,
    description: &str,
) -> PyResult<PySignal> {
    let dim = Dimension::try_from_vec(&dim)?;
    let dtype_enum = DType::try_from_str(dtype)?;
    with_current_builder(py, "fr.input", |builder| {
        let kind = match builder.scope_stack.last() {
            Some(ScopeFrame::System) | Some(ScopeFrame::Subsystem { .. }) => {
                SignalKind::SystemInput
            }
            Some(ScopeFrame::Block { .. }) => SignalKind::Input,
            None => {
                return Err(FlyRulerError::BuilderError {
                    message: "fr.input: no active scope.".into(),
                }
                .into());
            }
        };
        let scope_path = builder.scope_stack.last().unwrap().path().to_string();
        let port_path = make_port_path(&scope_path, name);

        match kind {
            SignalKind::SystemInput => {
                builder.ir.system_inputs.push(PortIr {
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
                let blk = builder.current_block_mut()?;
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
            builder
                .current_signals
                .insert(name.to_string(), sig.clone());
        }
        Ok(sig)
    })
}

#[pyfunction(name = "_fr_state")]
#[pyo3(signature = (name, dim, *, manifold="Euclidean", dtype="Float", unit="", description=""))]
pub fn fr_state(
    py: Python<'_>,
    name: &str,
    dim: Vec<usize>,
    manifold: &str,
    dtype: &str,
    unit: &str,
    description: &str,
) -> PyResult<PySignal> {
    let dim = Dimension::try_from_vec(&dim)?;
    let dtype_enum = DType::try_from_str(dtype)?;
    let manifold_enum = Manifold::try_from_str(manifold)?;
    with_current_builder(py, "fr.state", |builder| {
        builder.require_block_scope("fr.state")?;
        let block_path = builder.current_block_path()?.to_string();
        let blk = builder.current_block_mut()?;
        let port_path = make_port_path(&block_path, name);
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
                manifold: Some(manifold_enum),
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
            Some(manifold_enum),
            None,
        );
        builder
            .current_signals
            .insert(name.to_string(), sig.clone());
        Ok(sig)
    })
}

#[pyfunction(name = "_fr_dstate")]
#[pyo3(signature = (name, dim, *, dtype="Float", unit="", description=""))]
pub fn fr_dstate(
    py: Python<'_>,
    name: &str,
    dim: Vec<usize>,
    dtype: &str,
    unit: &str,
    description: &str,
) -> PyResult<PySignal> {
    let dim = Dimension::try_from_vec(&dim)?;
    let dtype_enum = DType::try_from_str(dtype)?;
    with_current_builder(py, "fr.dstate", |builder| {
        builder.require_block_scope("fr.dstate")?;
        let block_path = builder.current_block_path()?.to_string();
        let blk = builder.current_block_mut()?;
        let port_path = make_port_path(&block_path, name);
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
        builder
            .current_signals
            .insert(name.to_string(), sig.clone());
        Ok(sig)
    })
}

#[pyfunction(name = "_fr_param")]
#[pyo3(signature = (name, dim, *, default_value=None, dtype="Float", unit="", description=""))]
pub fn fr_param(
    py: Python<'_>,
    name: &str,
    dim: Vec<usize>,
    default_value: Option<Py<PyAny>>,
    dtype: &str,
    unit: &str,
    description: &str,
) -> PyResult<PySignal> {
    let dim = Dimension::try_from_vec(&dim)?;
    let dtype_enum = DType::try_from_str(dtype)?;
    // Resolve default_value BEFORE entering the closure (the py token lifetime).
    let default_json = default_value
        .as_ref()
        .map(|v| py_to_json_value(py, v.bind(py)))
        .transpose()?;
    with_current_builder(py, "fr.param", |builder| {
        builder.require_block_scope("fr.param")?;
        let block_path = builder.current_block_path()?.to_string();
        let blk = builder.current_block_mut()?;
        let port_path = make_port_path(&block_path, name);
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
            default_json.clone(),
        );
        builder
            .current_signals
            .insert(name.to_string(), sig.clone());
        Ok(sig)
    })
}

#[pyfunction(name = "_fr_output")]
#[pyo3(signature = (name, signal, dim, *, dtype="Float", unit="", description=""))]
pub fn fr_output(
    py: Python<'_>,
    name: &str,
    signal: &Bound<'_, PySignal>,
    dim: Vec<usize>,
    dtype: &str,
    unit: &str,
    description: &str,
) -> PyResult<PySignal> {
    // Extract signal data BEFORE entering the closure (borrow lifetime).
    let expr_node = signal.borrow().to_expr_node();
    let dim = Dimension::try_from_vec(&dim)?;
    let dtype_enum = DType::try_from_str(dtype)?;
    // Override the expr_node's shape/dtype with the explicitly declared ones.
    let expr_node = override_expr_meta(expr_node, dim, dtype_enum);
    with_current_builder(py, "fr.output", |builder| {
        builder.require_block_scope("fr.output")?;
        let block_path = builder.current_block_path()?.to_string();
        let blk = builder.current_block_mut()?;
        let port_path = make_port_path(&block_path, name);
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
        builder
            .current_signals
            .insert(name.to_string(), sig.clone());
        Ok(sig)
    })
}

// --- Semantics (block scope) ---

#[pyfunction(name = "_fr_dynamics")]
pub fn fr_dynamics(py: Python<'_>, mapping: &Bound<'_, PyDict>) -> PyResult<()> {
    with_current_builder(py, "fr.dynamics", |builder| {
        builder.require_block_scope("fr.dynamics")?;
        let blk = builder.current_block_mut()?;
        for (key, value) in mapping.iter() {
            blk.dynamics
                .insert(extract_signal_path(py, &key)?, py_to_expr_node(py, &value)?);
        }
        Ok(())
    })
}

#[pyfunction(name = "_fr_next_step")]
pub fn fr_next_step(py: Python<'_>, mapping: &Bound<'_, PyDict>) -> PyResult<()> {
    with_current_builder(py, "fr.next_step", |builder| {
        builder.require_block_scope("fr.next_step")?;
        let blk = builder.current_block_mut()?;
        for (key, value) in mapping.iter() {
            blk.next_step
                .insert(extract_signal_path(py, &key)?, py_to_expr_node(py, &value)?);
        }
        Ok(())
    })
}

#[pyfunction(name = "_fr_constrain")]
pub fn fr_constrain(py: Python<'_>, mapping: &Bound<'_, PyDict>) -> PyResult<()> {
    with_current_builder(py, "fr.constrain", |builder| {
        builder.require_block_scope("fr.constrain")?;
        let blk = builder.current_block_mut()?;
        for (key, value) in mapping.iter() {
            blk.constraints
                .insert(extract_signal_path(py, &key)?, py_to_expr_node(py, &value)?);
        }
        Ok(())
    })
}

#[pyfunction(name = "_fr_effects")]
pub fn fr_effects(py: Python<'_>, items: &Bound<'_, PyDict>) -> PyResult<()> {
    with_current_builder(py, "fr.effects", |builder| {
        builder.require_block_scope("fr.effects")?;
        let blk = builder.current_block_mut()?;
        for (key, value) in items.iter() {
            blk.effects
                .insert(key.extract::<String>()?, py_to_expr_node(py, &value)?);
        }
        Ok(())
    })
}

// --- Connections (system scope) ---

#[pyfunction(name = "_fr_connect")]
#[pyo3(signature = (src_signal, dst_signal))]
pub fn fr_connect(py: Python<'_>, src_signal: PySignal, dst_signal: PySignal) -> PyResult<()> {
    let src_path = src_signal.path().to_string();
    let dst_path = dst_signal.path().to_string();
    let dst_kind = dst_signal.kind().to_string();
    let src_kind = src_signal.kind().to_string();
    let src_expr_node = if src_path.is_empty() && (src_kind == "expr" || src_kind == "const") {
        Some(src_signal.to_expr_node())
    } else {
        None
    };

    with_current_builder(py, "fr.connect", |builder| {
        builder.require_system_or_subsystem_scope("fr.connect")?;
        if dst_kind != "input" && dst_kind != "system_input" {
            return Err(FlyRulerError::BuilderError {
                message: "fr.connect: destination must be a block input or subsystem input signal."
                    .into(),
            }
            .into());
        }

        // If src is an expression (no path), auto-lower to ExprBlock
        if src_path.is_empty()
            && let Some(expr_node) = src_expr_node
        {
            let synth_name = builder.next_expr_name("connect");
            let synth = auto_expr_block(&synth_name, &expr_node, &builder.ir);
            let correct_path = builder.register_synthetic_block(&synth);
            builder.ir.connections.push(ConnectionIr {
                src: make_port_path(&correct_path, "out"),
                dst: dst_path,
            });
            return Ok(());
        }

        if src_path.is_empty() {
            return Err(FlyRulerError::BuilderError {
                message: "fr.connect: source signal has no path — cannot connect.".into(),
            }
            .into());
        }
        builder.ir.connections.push(ConnectionIr {
            src: src_path,
            dst: dst_path,
        });
        Ok(())
    })
}

// --- System outputs ---

#[pyfunction(name = "_fr_system_output")]
#[pyo3(signature = (name, signal, dim, *, dtype="Float", unit="", description=""))]
pub fn fr_system_output(
    py: Python<'_>,
    name: &str,
    signal: &Bound<'_, PySignal>,
    dim: Vec<usize>,
    dtype: &str,
    unit: &str,
    description: &str,
) -> PyResult<PySignal> {
    // Extract signal data BEFORE entering the closure.
    let expr_node = signal.borrow().to_expr_node();
    let dim = Dimension::try_from_vec(&dim)?;
    let dtype_enum = DType::try_from_str(dtype)?;

    with_current_builder(py, "fr.export", |builder| {
        builder.require_system_or_subsystem_scope("fr.export")?;
        let scope_path = builder.scope_stack.last().unwrap().path().to_string();
        let out_path = make_port_path(&scope_path, name);

        if !is_simple_identity_ref(&expr_node) {
            let synth_name = builder.next_expr_name(name);
            let synth = auto_expr_block(&synth_name, &expr_node, &builder.ir);
            let correct_path = builder.register_synthetic_block(&synth);
            builder.ir.connections.push(ConnectionIr {
                src: make_port_path(&correct_path, "out"),
                dst: out_path.clone(),
            });
        } else if let Some(src_path) = expr_node.signal_path()
            && !src_path.is_empty()
        {
            builder.ir.connections.push(ConnectionIr {
                src: src_path.to_string(),
                dst: out_path.clone(),
            });
        }

        builder.ir.system_outputs.push(PortIr {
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
    })
}

// --- Resources ---

fn dim_from_vec(value: Option<Vec<usize>>) -> PyResult<Option<Dimension>> {
    value
        .as_deref()
        .map(Dimension::try_from_vec)
        .transpose()
        .map_err(Into::into)
}

fn dims_from_vecs(value: Option<Vec<Vec<usize>>>) -> PyResult<Vec<Dimension>> {
    value
        .unwrap_or_default()
        .iter()
        .map(|dims| Dimension::try_from_vec(dims).map_err(Into::into))
        .collect()
}

#[pyfunction(name = "_fr_resource")]
#[allow(clippy::too_many_arguments)]
#[pyo3(signature = (
    path,
    name,
    kind,
    *,
    data=None,
    input_dims=None,
    output_dim=None,
    value_shape=None,
    grid_shape=None,
    method=None,
    n_out=None,
    output_shape=None
))]
pub fn fr_resource(
    py: Python<'_>,
    path: &str,
    name: &str,
    kind: &str,
    data: Option<Bound<'_, PyAny>>,
    input_dims: Option<Vec<Vec<usize>>>,
    output_dim: Option<Vec<usize>>,
    value_shape: Option<Vec<usize>>,
    grid_shape: Option<Vec<usize>>,
    method: Option<String>,
    n_out: Option<usize>,
    output_shape: Option<Vec<usize>>,
) -> PyResult<PyResource> {
    let resource_kind = match kind {
        "interpolator" => ResourceKind::Interpolator,
        other => {
            return Err(FlyRulerError::InvalidResourceKind {
                kind: other.to_string(),
            }
            .into());
        }
    };
    let data_value = match data {
        Some(value) => py_to_json_value(py, &value)?,
        None => Value::Null,
    };
    let input_dims = dims_from_vecs(input_dims)?;
    let output_dim = dim_from_vec(output_dim)?;
    let value_shape = dim_from_vec(value_shape)?;
    let grid_shape = dim_from_vec(grid_shape)?;
    let output_shape = dim_from_vec(output_shape)?;
    with_current_builder(py, "fr.resource", |builder| {
        let resource = PyResource::from_parts(path.to_string(), name.to_string(), resource_kind);
        builder.ir.resources.insert(
            path.to_string(),
            ResourceIr {
                path: path.to_string(),
                name: name.to_string(),
                kind: resource_kind,
                data: data_value,
                input_dims,
                output_dim,
                value_shape,
                grid_shape,
                method,
                n_out,
                output_shape,
            },
        );
        Ok(resource)
    })
}

/// Return the currently-active PyIrBuilder from TLS.
/// For Python code that needs direct builder access (begin_block, end_block, etc.).
#[pyfunction(name = "_get_current_builder")]
pub fn get_current_builder(py: Python<'_>) -> PyResult<Py<PyIrBuilder>> {
    CURRENT_BUILDER.with(|cell| {
        let guard = cell.borrow();
        match guard.as_ref() {
            Some(py_builder) => Ok(py_builder.clone_ref(py)),
            None => Err(FlyRulerError::BuilderError {
                message: "No active builder. Declarations must run inside @fr.system or @fr.block."
                    .into(),
            }
            .into()),
        }
    })
}

// ---------------------------------------------------------------------------
// Private free functions
// ---------------------------------------------------------------------------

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
    Err(FlyRulerError::BuilderError {
        message: "Expected a PySignal with a non-empty path.".into(),
    }
    .into())
}

#[allow(clippy::too_many_arguments)]
fn make_port_signal(
    name: &str,
    path: &str,
    kind: SignalKind,
    dim: Dimension,
    dtype: DType,
    unit: &str,
    description: &str,
    manifold: Option<Manifold>,
    default_value: Option<Value>,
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

// ---------------------------------------------------------------------------
// Override expression node metadata with explicitly declared shape/dtype
// ---------------------------------------------------------------------------

/// Recursively override the top-level shape/dtype fields of an ExprNode with
/// the explicitly declared ones.
fn override_expr_meta(node: ExprNode, dim: Dimension, dtype: DType) -> ExprNode {
    match node {
        ExprNode::Expr {
            op,
            args,
            kwargs,
            shape: _,
            dtype: _,
            expr_id,
        } => ExprNode::Expr {
            op,
            args,
            kwargs,
            shape: Some(dim),
            dtype: Some(dtype),
            expr_id,
        },
        ExprNode::Signal {
            name,
            path,
            signal_kind,
            dim: _,
            dtype: _,
            unit,
            description,
            expr,
            expr_id,
        } => ExprNode::Signal {
            name,
            path,
            signal_kind,
            dim,
            dtype,
            unit,
            description,
            expr,
            expr_id,
        },
        other => other,
    }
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
        _ => false,
    }
}
