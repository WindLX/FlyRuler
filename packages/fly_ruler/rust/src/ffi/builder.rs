//! PyIrBuilder —— 由 Rust 支撑的增量 SystemIR 构建器。
//!
//! `@fr.system` / `@fr.block` 执行期间，Python 声明函数（`fr.input`、`fr.state`、
//! `fr.connect`、`fr.export` 等）调用 builder 方法，builder 直接把声明累加成 Rust
//! `SystemIr`，省去 Python dataclass → JSON → Rust 反序列化的往返。
use std::cell::RefCell;
use std::collections::{BTreeMap, BTreeSet, HashMap};

use pyo3::prelude::*;
use pyo3::types::PyDict;
use serde_json::Value;

use crate::compiler::lower::{SyntheticExprBlock, auto_expr_block, synth_to_block_ir};
use crate::error::FlyRulerError;
use crate::ir::kind::{ResourceKind, SignalKind};
use crate::ir::{
    BlockIr, ConnectionIr, ExprNode, JacobianRequestIr, PortDecl, PortIr, ResourceIr, SystemIr,
};
use crate::model::path::{ROOT_NAME, make_block_path, make_port_path};
use crate::model::{DType, Dimension, Manifold};

use super::authoring::{
    PyBlockHandle, PyResource, PySignal, PySubsystemHandle, PySystemIr, py_to_json_value,
    py_to_root_expr_node,
};

// ---------------------------------------------------------------------------
// Thread-local builder store
// ---------------------------------------------------------------------------

thread_local! {
    /// 保存当前线程中处于活动状态的 `PyIrBuilder`。
    ///
    /// 由 `begin_system` 写入、由 `end_system` 清除。
    /// 访问时必须持有 Python GIL。
    /// `RefCell` 提供运行时借用检查；`Py<T>` 确保
    /// 已注册的 Python 对象保持存活。
    static CURRENT_BUILDER: RefCell<Option<Py<PyIrBuilder>>> = const { RefCell::new(None) };
}

/// 从线程局部存储取出当前 builder 并调用闭包；没有活跃 builder 时抛出 `BuilderError`，`fn_name` 用于拼错误信息。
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
                let result = f(&mut builder);
                if result.is_err() {
                    builder.failed = true;
                }
                result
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

/// Python 侧的增量 SystemIR 构建器：把 `@fr.system` / `@fr.block` 执行期间的声明调用直接累加为 Rust `SystemIr`。
#[pyclass(name = "PyIrBuilder")]
pub struct PyIrBuilder {
    /// 正在构建的系统 IR，供编译器与其他 FFI 模块读取。
    pub ir: SystemIr,
    scope_stack: Vec<ScopeFrame>,
    /// 进入子系统时保存的父 IR。由 `begin_subsystem` 压栈，
    /// 由 `end_subsystem` 弹栈。
    subsystem_save: Vec<SystemIr>,
    current_signals: HashMap<String, PySignal>,
    expr_counter: u64,
    failed: bool,
    budget: super::budget::Budget,
    effect_selection: EffectSelection,
    effect_catalog: BTreeMap<String, String>,
}

enum EffectSelection {
    All,
    None,
    Groups(BTreeSet<String>),
}

fn validate_effect_group(group: &str) -> PyResult<()> {
    if group.split('.').all(|part| {
        let mut bytes = part.bytes();
        bytes
            .next()
            .is_some_and(|first| first.is_ascii_alphabetic())
            && bytes.all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'_' | b'-'))
    }) {
        Ok(())
    } else {
        Err(pyo3::exceptions::PyValueError::new_err(format!(
            "invalid effect group: {group:?}"
        )))
    }
}

fn validate_declaration_name(name: &str) -> PyResult<()> {
    if name.is_empty() || name.contains('.') || name.contains("::") {
        return Err(FlyRulerError::BuilderError {
            message: "declaration names must be non-empty and cannot contain '.' or '::'.".into(),
        }
        .into());
    }
    Ok(())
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

    /// 允许在 `System` 与 `Subsystem` 两种作用域下都合法的操作
    /// （如 `fr.connect`、`fr.export`）。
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
        let key = synth.path.clone();
        let (blk, connections) = synth_to_block_ir(synth);
        self.ir.blocks.insert(key.clone(), blk);
        for conn in connections {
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
    /// 创建空的构建器：无作用域、无块、无信号。
    #[new]
    #[pyo3(signature = (*, include_effects=true, effect_groups=None))]
    fn new(include_effects: bool, effect_groups: Option<Vec<String>>) -> PyResult<Self> {
        let effect_selection = match (include_effects, effect_groups) {
            (true, None) => EffectSelection::All,
            (false, None) => EffectSelection::None,
            (true, Some(groups)) => {
                for group in &groups {
                    validate_effect_group(group)?;
                }
                EffectSelection::Groups(groups.into_iter().collect())
            }
            (false, Some(_)) => {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "effect_groups cannot be used with include_effects=False",
                ));
            }
        };
        Ok(Self {
            ir: SystemIr {
                schema_: "fly-ruler.system-ir".to_string(),
                name: String::new(),
                description: String::new(),
                blocks: HashMap::new(),
                subsystems: HashMap::new(),
                connections: Vec::new(),
                system_inputs: Vec::new(),
                system_outputs: Vec::new(),
                resources: HashMap::new(),
                effect_catalog: None,
            },
            scope_stack: Vec::new(),
            subsystem_save: Vec::new(),
            current_signals: HashMap::new(),
            expr_counter: 0,
            failed: false,
            budget: super::budget::Budget::default(),
            effect_selection,
            effect_catalog: BTreeMap::new(),
        })
    }

    /// 进入系统作用域前设置声明节点数和依赖深度预算。
    fn set_build_limits(
        &mut self,
        max_expression_nodes: usize,
        max_expression_depth: usize,
        max_total_nodes: usize,
    ) -> PyResult<()> {
        if !self.scope_stack.is_empty() {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "Set build limits before begin_system",
            ));
        }
        self.budget = super::budget::Budget::new(
            max_expression_nodes,
            max_expression_depth,
            max_total_nodes,
        )?;
        Ok(())
    }

    /// 返回声明节点数与依赖深度统计，不写入数值 IR。
    #[getter]
    fn build_stats(&self) -> HashMap<String, usize> {
        let mut stats = self.budget.stats();
        stats.insert(
            "stored_expression_nodes".into(),
            self.ir.stored_expression_nodes(),
        );
        stats
    }

    // --- Scope management ---

    /// 进入系统作用域并设置系统名，同时把该 builder 注册到线程局部存储供 `_fr_*` 函数查找；已在作用域内时报错。
    #[pyo3(signature = (name, *, description=""))]
    fn begin_system(mut slf: PyRefMut<'_, Self>, name: &str, description: &str) -> PyResult<()> {
        validate_declaration_name(name)?;
        if !slf.scope_stack.is_empty() {
            return Err(FlyRulerError::BuilderError {
                message: "begin_system: already inside a scope.".into(),
            }
            .into());
        }
        super::budget::begin(slf.budget.clone(), name);
        slf.ir.name = name.to_string();
        slf.ir.description = description.to_string();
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

    /// 退出系统作用域并从线程局部存储注销；当前不是系统作用域时报错。
    fn end_system(mut slf: PyRefMut<'_, Self>) -> PyResult<()> {
        match slf.scope_stack.last() {
            Some(ScopeFrame::System) => {
                slf.scope_stack.pop();
                // Deregister from thread-local.
                CURRENT_BUILDER.with(|cell| {
                    *cell.borrow_mut() = None;
                });
                slf.budget = super::budget::finish();
                slf.failed |= slf.budget.failed;
                if slf.failed {
                    Err(FlyRulerError::BuilderError {
                        message: "system construction failed; its IR cannot be finalized.".into(),
                    }
                    .into())
                } else {
                    let nodes = slf.ir.stored_expression_nodes();
                    slf.budget.path = slf.ir.name.clone();
                    let result = slf.budget.check_retained(nodes);
                    slf.failed |= result.is_err();
                    result
                }
            }
            _ => Err(FlyRulerError::BuilderError {
                message: "end_system: not in a system scope.".into(),
            }
            .into()),
        }
    }

    /// 进入嵌套子系统作用域：保存当前 IR 并换入子系统的新 IR，后续声明作用于该子系统直到 `end_subsystem`；必须在系统或子系统作用域内调用，返回子系统路径。
    #[pyo3(signature = (name, *, description=""))]
    fn begin_subsystem(&mut self, name: &str, description: &str) -> PyResult<String> {
        validate_declaration_name(name)?;
        match self.scope_stack.last() {
            Some(ScopeFrame::System) | Some(ScopeFrame::Subsystem { .. }) => {}
            _ => {
                return Err(FlyRulerError::BuilderError {
                    message: "begin_subsystem: must be inside a system or subsystem scope.".into(),
                }
                .into());
            }
        }
        if self.ir.subsystems.contains_key(name)
            || self.ir.blocks.values().any(|block| block.name == name)
        {
            return Err(FlyRulerError::BuilderError {
                message: format!("declaration name '{name}' is already used in this parent scope."),
            }
            .into());
        }
        let parent_path = self.scope_stack.last().unwrap().path().to_string();
        let path = make_block_path(&parent_path, name);

        // Save the current IR and swap in a fresh one for the subsystem.
        let saved = std::mem::replace(
            &mut self.ir,
            SystemIr {
                schema_: "fly-ruler.system-ir".to_string(),
                name: name.to_string(),
                description: description.to_string(),
                blocks: HashMap::new(),
                subsystems: HashMap::new(),
                connections: Vec::new(),
                system_inputs: Vec::new(),
                system_outputs: Vec::new(),
                resources: HashMap::new(),
                effect_catalog: None,
            },
        );
        self.subsystem_save.push(saved);
        self.scope_stack.push(ScopeFrame::Subsystem {
            name: name.to_string(),
            path: path.clone(),
        });
        super::budget::path(&path);
        Ok(path)
    }

    /// 退出子系统作用域：取出完成的子系统 IR，恢复父 IR 并把子系统存入父 IR 的 `subsystems`，返回按该子系统导出的 `system_outputs` / `system_inputs` 填充的 `PySubsystemHandle`。
    fn end_subsystem(&mut self) -> PyResult<PySubsystemHandle> {
        let (sub_path, sub_name, sub_ir) = match self.scope_stack.last() {
            Some(ScopeFrame::Subsystem { name, path }) => {
                let sub_name = name.clone();
                let sub_path = path.clone();
                self.scope_stack.pop();
                super::budget::path(self.scope_stack.last().map_or("Root", ScopeFrame::path));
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

    /// 进入块作用域，按 `name` 与 `type_id` 在父作用域下插入空块并返回块路径，同时清空当前块信号表。
    #[pyo3(signature = (name, type_id, *, description=""))]
    fn begin_block(&mut self, name: &str, type_id: &str, description: &str) -> PyResult<String> {
        validate_declaration_name(name)?;
        if !matches!(
            self.scope_stack.last(),
            Some(ScopeFrame::System | ScopeFrame::Subsystem { .. })
        ) {
            return Err(FlyRulerError::BuilderError {
                message: "begin_block: blocks must be inside a system or subsystem scope.".into(),
            }
            .into());
        }
        if self.ir.subsystems.contains_key(name)
            || self.ir.blocks.values().any(|block| block.name == name)
        {
            return Err(FlyRulerError::BuilderError {
                message: format!("declaration name '{name}' is already used in this parent scope."),
            }
            .into());
        }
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
                description: description.to_string(),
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
                next_step_sample_at: HashMap::new(),
                constraints: HashMap::new(),
                effects: HashMap::new(),
                effect_output_paths: HashMap::new(),
                effect_metadata: HashMap::new(),
                jacobian: None,
            },
        );
        self.current_signals.clear();
        self.scope_stack
            .push(ScopeFrame::Block { path: path.clone() });
        super::budget::path(&path);
        Ok(path)
    }

    fn _mark_failed(&mut self) {
        self.failed = true;
    }

    /// 退出块作用域，返回按当前块已声明信号构造的 `PyBlockHandle`；当前不是块作用域时报错。
    fn end_block(&mut self) -> PyResult<PyBlockHandle> {
        match self.scope_stack.last() {
            Some(ScopeFrame::Block { path, .. }) => {
                let sigs = std::mem::take(&mut self.current_signals);
                let handle = PyBlockHandle::with_signals(path.clone(), sigs);
                self.scope_stack.pop();
                super::budget::path(self.scope_stack.last().map_or("Root", ScopeFrame::path));
                Ok(handle)
            }
            _ => Err(FlyRulerError::BuilderError {
                message: "end_block: not in a block scope.".into(),
            }
            .into()),
        }
    }

    // --- Finalization / serialization ---

    /// 在作用域栈为空时把当前 IR 冻结为 `PySystemIr`；仍有未退出作用域时报错。
    fn finalize(&self) -> PyResult<PySystemIr> {
        if self.failed {
            return Err(FlyRulerError::BuilderError {
                message: "system construction failed; its IR cannot be finalized.".into(),
            }
            .into());
        }
        if !self.scope_stack.is_empty() {
            return Err(FlyRulerError::BuilderError {
                message: "Cannot finalize: scope stack is not empty.".into(),
            }
            .into());
        }
        if let EffectSelection::Groups(groups) = &self.effect_selection {
            let available: BTreeSet<_> = self.effect_catalog.values().cloned().collect();
            let unknown: Vec<_> = groups.difference(&available).cloned().collect();
            if !unknown.is_empty() {
                return Err(pyo3::exceptions::PyValueError::new_err(format!(
                    "unknown effect groups: {unknown:?}; available effect groups: {available:?}"
                )));
            }
        }
        let mut ir = self.ir.clone();
        ir.effect_catalog = Some(self.effect_catalog.clone());
        Ok(PySystemIr::from_ir(ir))
    }

    /// 把当前 IR 序列化为 JSON 字符串。
    fn to_json(&self) -> PyResult<String> {
        serde_json::to_string(&self.ir).map_err(|e| {
            FlyRulerError::SerializationError {
                message: format!("Serialization failed: {e}"),
            }
            .into()
        })
    }

    /// 返回用户算子调用列表，不导出整棵 IR。
    fn _operator_calls_json(&self) -> PyResult<String> {
        serde_json::to_string(&crate::ir::call::system_calls(&self.ir))
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))
    }

    /// 直接按规范化 schema 构造 Python dict，跳过 JSON 往返；`include_exprs` 控制是否包含表达式。
    #[pyo3(signature = (*, include_exprs=true, canonical=false))]
    fn _artifact_schema<'py>(
        &self,
        py: Python<'py>,
        include_exprs: bool,
        canonical: bool,
    ) -> PyResult<Bound<'py, PyDict>> {
        let schema = crate::ffi::utils::system_ir_to_artifact_schema(&self.ir, py, include_exprs)?;
        if canonical {
            crate::ffi::utils::canonicalize_artifact_schema(schema.as_any())?;
        }
        Ok(schema)
    }

    /// 当前系统名。
    #[getter]
    fn name(&self) -> &str {
        &self.ir.name
    }

    /// 当前 IR 中块的数量。
    #[getter]
    fn block_count(&self) -> usize {
        self.ir.blocks.len()
    }

    /// 按路径排序返回全部块的 `(path, name, type_id)` 三元组。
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

    /// 显示构建器名、块数与当前作用域种类。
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

    /// 返回当前作用域种类：`"system"`、`"subsystem"` 或 `"block"`；无活跃作用域时报错。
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

    /// 返回当前作用域的路径；无活跃作用域时报错。
    #[getter]
    fn scope_path(&self) -> PyResult<&str> {
        self.scope_stack.last().map(|s| s.path()).ok_or_else(|| {
            FlyRulerError::BuilderError {
                message: "No active scope.".into(),
            }
            .into()
        })
    }

    /// 返回当前 IR 中所有资源的路径列表。
    #[getter]
    fn resource_paths(&self) -> Vec<String> {
        self.ir.resources.keys().cloned().collect()
    }
}

// ---------------------------------------------------------------------------
// #[pyfunction] declaration functions — look up builder via TLS
// ---------------------------------------------------------------------------

/// 声明输入端口：系统/子系统作用域下创建系统输入，块作用域下创建块输入，返回对应信号。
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

/// 在块作用域内声明连续状态端口并返回其信号；必须在 `@fr.block` 内调用。
#[pyfunction(name = "_fr_state")]
#[pyo3(signature = (name, dim, *, default_value=None, manifold="Euclidean", dtype="Float", unit="", description=""))]
pub fn fr_state(
    py: Python<'_>,
    name: &str,
    dim: Vec<usize>,
    default_value: Option<Py<PyAny>>,
    manifold: &str,
    dtype: &str,
    unit: &str,
    description: &str,
) -> PyResult<PySignal> {
    let dim = Dimension::try_from_vec(&dim)?;
    let dtype_enum = DType::try_from_str(dtype)?;
    let manifold_enum = Manifold::try_from_str(manifold)?;
    let default_json = default_value
        .as_ref()
        .map(|value| py_to_json_value(py, value.bind(py)))
        .transpose()?;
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
                default_value: default_json.clone(),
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
            default_json,
        );
        builder
            .current_signals
            .insert(name.to_string(), sig.clone());
        Ok(sig)
    })
}

/// 在块作用域内声明离散状态端口并返回其信号；必须在 `@fr.block` 内调用。
#[pyfunction(name = "_fr_dstate")]
#[pyo3(signature = (name, dim, *, default_value=None, dtype="Float", unit="", description=""))]
pub fn fr_dstate(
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
    let default_json = default_value
        .as_ref()
        .map(|value| py_to_json_value(py, value.bind(py)))
        .transpose()?;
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
                default_value: default_json.clone(),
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
            default_json,
        );
        builder
            .current_signals
            .insert(name.to_string(), sig.clone());
        Ok(sig)
    })
}

/// 在块作用域内声明参数端口，`default_value` 先转成 JSON 存入 IR，返回参数信号。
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

/// 在块作用域内声明输出端口：把信号表达式写入 `output_exprs`，并用显式声明的维度与 dtype 覆盖表达式元数据。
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
    let borrowed = signal.borrow();
    let expr_node = borrowed.to_expr_node()?;
    super::budget::check_expression("output", &expr_node)?;
    let manifold = borrowed.manifold_value().unwrap_or(Manifold::Euclidean);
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
                manifold: Some(manifold),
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
            Some(manifold),
            None,
        );
        builder
            .current_signals
            .insert(name.to_string(), sig.clone());
        Ok(sig)
    })
}

// --- Semantics (block scope) ---

/// 在块作用域内把「状态 → 导数」映射记入块的 `dynamics`，键取信号的物理路径。
#[pyfunction(name = "_fr_dynamics")]
pub fn fr_dynamics(py: Python<'_>, mapping: &Bound<'_, PyDict>) -> PyResult<()> {
    with_current_builder(py, "fr.dynamics", |builder| {
        builder.require_block_scope("fr.dynamics")?;
        let blk = builder.current_block_mut()?;
        for (key, value) in mapping.iter() {
            blk.dynamics.insert(
                extract_signal_path(py, &key)?,
                py_to_root_expr_node(py, &value)?,
            );
        }
        Ok(())
    })
}

/// 在块作用域内把「离散状态 → 下一时刻值」映射记入块的 `next_step`。
#[pyfunction(name = "_fr_next_step", signature = (mapping, *, sample_at="end"))]
pub fn fr_next_step(py: Python<'_>, mapping: &Bound<'_, PyDict>, sample_at: &str) -> PyResult<()> {
    let phase = match sample_at {
        "start" => crate::ir::system::SampleAt::Start,
        "end" => crate::ir::system::SampleAt::End,
        _ => {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "sample_at must be 'start' or 'end'",
            ));
        }
    };
    with_current_builder(py, "fr.next_step", |builder| {
        builder.require_block_scope("fr.next_step")?;
        let blk = builder.current_block_mut()?;
        for (key, value) in mapping.iter() {
            let path = extract_signal_path(py, &key)?;
            let expression = py_to_root_expr_node(py, &value)?;
            blk.next_step_sample_at.insert(path.clone(), phase);
            blk.next_step.insert(path, expression);
        }
        Ok(())
    })
}

/// 在块作用域内把约束映射记入块的 `constraints`。
#[pyfunction(name = "_fr_constrain")]
pub fn fr_constrain(py: Python<'_>, mapping: &Bound<'_, PyDict>) -> PyResult<()> {
    with_current_builder(py, "fr.constrain", |builder| {
        builder.require_block_scope("fr.constrain")?;
        let blk = builder.current_block_mut()?;
        for (key, value) in mapping.iter() {
            blk.constraints.insert(
                extract_signal_path(py, &key)?,
                py_to_root_expr_node(py, &value)?,
            );
        }
        Ok(())
    })
}

/// 声明一个持久诊断量，不创建连接端口；显式 dim/dtype 只做一致性检查。
#[pyfunction(name = "_fr_effect", signature=(name, value, *, unit="", description="", dim=None, dtype=None, group="default"))]
#[allow(clippy::too_many_arguments)]
pub fn fr_effect(
    py: Python<'_>,
    name: &str,
    value: &Bound<'_, PyAny>,
    unit: &str,
    description: &str,
    dim: Option<Vec<usize>>,
    dtype: Option<&str>,
    group: &str,
) -> PyResult<()> {
    with_current_builder(py, "fr.effect", |builder| {
        validate_declaration_name(name)?;
        validate_effect_group(group)?;
        let signal = value.extract::<PyRef<'_, PySignal>>()?;
        let actual_dim = signal.dimension();
        let actual_dtype = signal.dtype_value();
        if let Some(dim) = dim
            && Dimension::try_from_vec(&dim)? != actual_dim
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "fr.effect: dim does not match expression shape",
            ));
        }
        if let Some(dtype) = dtype
            && DType::try_from_str(dtype)? != actual_dtype
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "fr.effect: dtype does not match expression type",
            ));
        }
        let scope = builder.scope_stack.last().ok_or_else(|| {
            pyo3::exceptions::PyValueError::new_err("fr.effect: no active system or block scope")
        })?;
        let in_block = matches!(scope, ScopeFrame::Block { .. });
        let scope_path = scope.path().to_string();
        let effect_path = make_port_path(&scope_path, name);
        let std::collections::btree_map::Entry::Vacant(entry) =
            builder.effect_catalog.entry(effect_path.clone())
        else {
            return Err(pyo3::exceptions::PyValueError::new_err(format!(
                "fr.effect: effect '{effect_path}' is already declared"
            )));
        };
        entry.insert(group.into());
        let retained = match &builder.effect_selection {
            EffectSelection::All => true,
            EffectSelection::None => false,
            EffectSelection::Groups(groups) => groups.contains(group),
        };
        if !retained {
            return Ok(());
        }
        let expression = py_to_root_expr_node(py, value)?;
        let metadata = crate::ir::system::EffectMetadata {
            dtype: actual_dtype,
            unit: unit.into(),
            description: description.into(),
        };
        if in_block {
            let block = builder.current_block_mut()?;
            block.effects.insert(name.into(), expression);
            block.effect_metadata.insert(name.into(), metadata);
        } else {
            // 合成块只负责调度，公开路径始终属于声明系统。
            let synth_name = builder.next_expr_name(&format!("effect_{name}"));
            let signals = builder.ir.signal_index();
            let synth = auto_expr_block(&synth_name, &scope_path, &expression, &signals)?;
            let (mut block, connections) = synth_to_block_ir(&synth);
            block.type_id = "Effect".into();
            block.outputs.clear();
            block.output_exprs.clear();
            block.effects.insert(name.into(), synth.output_expr_node);
            block.effect_metadata.insert(name.into(), metadata);
            block.effect_output_paths.insert(name.into(), effect_path);
            builder.ir.blocks.insert(synth.path, block);
            builder.ir.connections.extend(connections);
        }
        Ok(())
    })
}

// --- Connections (system scope) ---

/// 连接两个信号：在系统/子系统作用域内把 `src` 连到块输入或子系统输入；`src` 是临时表达式时先自动降为合成 ExprBlock 再连线。
#[pyfunction(name = "_fr_connect")]
#[pyo3(signature = (src_signal, dst_signal))]
pub fn fr_connect(
    py: Python<'_>,
    src_signal: PyRef<'_, PySignal>,
    dst_signal: PyRef<'_, PySignal>,
) -> PyResult<()> {
    connect_signals(py, &src_signal, &dst_signal)
}

/// Borrow handles so the Python boundary cannot deep-clone before the budget check.
pub(crate) fn connect_signals(
    py: Python<'_>,
    src_signal: &PySignal,
    dst_signal: &PySignal,
) -> PyResult<()> {
    let src_path = src_signal.path().to_string();
    let dst_path = dst_signal.path().to_string();
    let dst_kind = dst_signal.kind().to_string();
    let src_kind = src_signal.kind().to_string();
    let src_expr_node = if src_path.is_empty() && (src_kind == "expr" || src_kind == "const") {
        let node = src_signal.to_expr_node()?;
        super::budget::check_expression("connection", &node)?;
        Some(node)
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
            let scope_path = builder.scope_stack.last().unwrap().path().to_string();
            let signals = builder.ir.signal_index();
            let synth = auto_expr_block(&synth_name, &scope_path, &expr_node, &signals)?;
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

/// 记录系统级导数（Jacobian）查询：只登记类型化的公开路径并创建 `type_id = "Jacobian"` 的合成块，拓扑物化阶段再展开成作用域感知的输入边。
#[pyfunction(name = "_fr_jacobian")]
#[pyo3(signature = (output_signal, wrt_signal, *, name=None))]
pub fn fr_jacobian(
    py: Python<'_>,
    output_signal: PySignal,
    wrt_signal: PySignal,
    name: Option<&str>,
) -> PyResult<PySignal> {
    with_current_builder(py, "fr.jacobian", |builder| {
        builder.require_system_or_subsystem_scope("fr.jacobian")?;
        let scope_path = builder.scope_stack.last().unwrap().path().to_string();
        let local_name = match name {
            Some(value) if !value.is_empty() => value.to_string(),
            Some(_) => {
                return Err(FlyRulerError::InvalidJacobianQuery {
                    query_path: scope_path,
                    reason: "name must not be empty".into(),
                }
                .into());
            }
            None => builder.next_expr_name("jacobian"),
        };
        let block_path = make_block_path(&scope_path, &local_name);
        if local_name.contains('.') || local_name.contains("::") {
            return Err(FlyRulerError::InvalidJacobianQuery {
                query_path: block_path,
                reason: "name must be a local identifier without '.' or '::'".into(),
            }
            .into());
        }
        if builder.ir.blocks.contains_key(&block_path) {
            return Err(FlyRulerError::InvalidJacobianQuery {
                query_path: block_path,
                reason: "a block with this name already exists in the current system".into(),
            }
            .into());
        }

        let output_path = output_signal.path().to_string();
        let wrt_path = wrt_signal.path().to_string();
        if output_path.is_empty() || wrt_path.is_empty() {
            return Err(FlyRulerError::InvalidJacobianQuery {
                query_path: block_path,
                reason: "output and wrt must be physical signals, not temporary expressions".into(),
            }
            .into());
        }
        let belongs_to_scope = |path: &str| {
            path.starts_with(&format!("{scope_path}."))
                || path.starts_with(&format!("{scope_path}::"))
        };
        if !belongs_to_scope(&output_path) || !belongs_to_scope(&wrt_path) {
            return Err(FlyRulerError::InvalidJacobianQuery {
                query_path: block_path,
                reason: format!(
                    "signals must be visible descendants of '{scope_path}', got output='{output_path}', wrt='{wrt_path}'"
                ),
            }
            .into());
        }

        let signals = builder.ir.signal_index();
        let output_meta = signals.get(&output_path).cloned().ok_or_else(|| {
            FlyRulerError::InvalidJacobianQuery {
                query_path: block_path.clone(),
                reason: format!("unknown output signal '{output_path}'"),
            }
        })?;
        let wrt_meta =
            signals
                .get(&wrt_path)
                .cloned()
                .ok_or_else(|| FlyRulerError::InvalidJacobianQuery {
                    query_path: block_path.clone(),
                    reason: format!("unknown wrt signal '{wrt_path}'"),
                })?;
        if output_signal.dimension() != output_meta.dim
            || output_signal.dtype_value() != output_meta.dtype
            || output_signal
                .manifold_value()
                .unwrap_or(Manifold::Euclidean)
                != output_meta.manifold.unwrap_or(Manifold::Euclidean)
        {
            return Err(FlyRulerError::InvalidJacobianQuery {
                query_path: block_path.clone(),
                reason: format!("stale output metadata for '{output_path}'"),
            }
            .into());
        }
        if wrt_signal.dimension() != wrt_meta.dim
            || wrt_signal.dtype_value() != wrt_meta.dtype
            || wrt_signal.manifold_value().unwrap_or(Manifold::Euclidean)
                != wrt_meta.manifold.unwrap_or(Manifold::Euclidean)
        {
            return Err(FlyRulerError::InvalidJacobianQuery {
                query_path: block_path.clone(),
                reason: format!("stale wrt metadata for '{wrt_path}'"),
            }
            .into());
        }
        if output_meta.dtype != DType::Float || wrt_meta.dtype != DType::Float {
            return Err(FlyRulerError::InvalidJacobianQuery {
                query_path: block_path.clone(),
                reason: "output and wrt must both have Float dtype".into(),
            }
            .into());
        }

        let output_manifold = output_meta.manifold.unwrap_or(Manifold::Euclidean);
        let wrt_manifold = wrt_meta.manifold.unwrap_or(Manifold::Euclidean);
        let output_tangent = output_manifold.try_get_tangent_dim(output_meta.dim)?;
        let wrt_tangent = wrt_manifold.try_get_tangent_dim(wrt_meta.dim)?;
        let result_dim =
            Dimension::Matrix(output_tangent.num_elements(), wrt_tangent.num_elements());
        let result_path = make_port_path(&block_path, "value");
        let request = JacobianRequestIr {
            name: local_name.clone(),
            scope_path,
            block_path: block_path.clone(),
            result_path: result_path.clone(),
            output_path: output_path.clone(),
            wrt_path: wrt_path.clone(),
            output_dim: output_meta.dim,
            wrt_dim: wrt_meta.dim,
            output_manifold,
            wrt_manifold,
            output_representation: output_meta.representation,
            wrt_representation: wrt_meta.representation,
        };
        let mut outputs = HashMap::new();
        outputs.insert(
            "value".into(),
            PortDecl {
                name: "value".into(),
                path: result_path.clone(),
                dim: result_dim,
                dtype: DType::Float,
                description: format!("d({output_path}) / d({wrt_path}) in tangent coordinates"),
                unit: String::new(),
                kind: SignalKind::Output,
                manifold: Some(Manifold::Euclidean),
                default_value: None,
            },
        );
        builder.ir.blocks.insert(
            block_path.clone(),
            BlockIr {
                name: local_name,
                description: String::new(),
                type_id: "Jacobian".into(),
                config: serde_json::to_value(&request).map_err(|error| {
                    FlyRulerError::SerializationError {
                        message: error.to_string(),
                    }
                })?,
                inputs: HashMap::new(),
                states: HashMap::new(),
                discrete_states: HashMap::new(),
                params: HashMap::new(),
                outputs,
                output_exprs: HashMap::new(),
                dynamics: HashMap::new(),
                next_step: HashMap::new(),
                next_step_sample_at: HashMap::new(),
                constraints: HashMap::new(),
                effects: HashMap::new(),
                effect_output_paths: HashMap::new(),
                effect_metadata: HashMap::new(),
                jacobian: Some(request),
            },
        );
        Ok(make_port_signal(
            "value",
            &result_path,
            SignalKind::Output,
            result_dim,
            DType::Float,
            "",
            "System-level tangent Jacobian",
            Some(Manifold::Euclidean),
            None,
        ))
    })
}

// --- System outputs ---

/// 导出系统输出：把信号接到公开输出路径并追加到 IR 的 `system_outputs`；非简单恒等引用会先降为合成 ExprBlock。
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
    let borrowed = signal.borrow();
    let expr_node = borrowed.to_expr_node()?;
    super::budget::check_expression("output", &expr_node)?;
    let manifold = borrowed.manifold_value().unwrap_or(Manifold::Euclidean);
    let dim = Dimension::try_from_vec(&dim)?;
    let dtype_enum = DType::try_from_str(dtype)?;

    with_current_builder(py, "fr.export", |builder| {
        builder.require_system_or_subsystem_scope("fr.export")?;
        let scope_path = builder.scope_stack.last().unwrap().path().to_string();
        let out_path = make_port_path(&scope_path, name);

        if !is_simple_identity_ref(&expr_node) {
            let synth_name = builder.next_expr_name(name);
            let signals = builder.ir.signal_index();
            let synth = auto_expr_block(&synth_name, &scope_path, &expr_node, &signals)?;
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
            manifold: Some(manifold),
        });

        Ok(make_port_signal(
            name,
            &out_path,
            SignalKind::SystemOutput,
            dim,
            dtype_enum,
            unit,
            description,
            Some(manifold),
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
/// 声明插值或静态稀疏模式资源并存入 IR 的 `resources`，返回可在表达式中调用的 `PyResource` 句柄。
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
        "matrix" => ResourceKind::Matrix,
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
        let resource = PyResource::from_parts(
            path.to_string(),
            name.to_string(),
            resource_kind,
            output_dim,
            input_dims.len(),
        );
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

/// 查询线程局部构建器；required=false 允许纯表达式在作用域外构造，默认仍拒绝无作用域的声明。
#[pyfunction(name = "_get_current_builder", signature = (*, required=true))]
pub fn get_current_builder(py: Python<'_>, required: bool) -> PyResult<Option<Py<PyIrBuilder>>> {
    CURRENT_BUILDER.with(|cell| {
        let guard = cell.borrow();
        match guard.as_ref() {
            Some(py_builder) => Ok(Some(py_builder.clone_ref(py))),
            None if !required => Ok(None),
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

/// 用显式声明的形状/dtype 递归覆盖 ExprNode 的顶层
/// shape/dtype 字段。
fn override_expr_meta(node: ExprNode, dim: Dimension, dtype: DType) -> ExprNode {
    match node {
        ExprNode::Expr {
            call,
            op,
            args,
            kwargs,
            shape: _,
            dtype: _,
            expr_id,
        } => ExprNode::Expr {
            call,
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
