//! 编译器 FFI 层：Rust 编译入口与 Python 可见的编译产物包装。
//!
//! 真正的编译工作留在纯 Rust 的 `ir` 与 `compiler` 模块里；本模块只把
//! `PyIrBuilder` 的 IR 转成 `CompiledPlan`，并把只读的编译元数据（路由、布局、
//! 调度、执行切面、块程序、Jacobian 计划、诊断）适配成 Python 对象。
use std::collections::HashMap;
use std::sync::Arc;

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyBytes, PyDict};
use serde::{Deserialize, Serialize};

use crate::compiler::artifact::CompiledPlan;
use crate::compiler::check::validate;
use crate::compiler::diagnostics::{Diagnostic, DiagnosticLevel};
use crate::compiler::execution_slice::{
    BlockExecutionSlice, ExecutionSlice, build_execution_slices,
};
use crate::compiler::jacobian::JacobianPlan;
use crate::compiler::jacobian::prepare_jacobian_queries;
use crate::compiler::layout::VectorLayout;
use crate::compiler::materialize::{build_block_programs, build_effect_layout, materialize};
use crate::compiler::plan::ExecutionPlan;
use crate::compiler::route::RoutingTable;
use crate::compiler::schedule::ExecutionSchedule;
use crate::ffi::block_interface::PyBlockInterface;
use crate::ffi::diagnostic::PyDiagnostic;
use crate::ffi::runtime::{
    PyBlockContext, PyEffectLayout, PyExecutionSchedule, PyRouting, PySlicePlan,
    PyVariableSpacePlan, PyVectorLayout, build_port_to_path,
};
use crate::ffi::utils::{
    build_effect_space_plan, build_variable_space_plan, expr_node_to_py, local_name_from_path,
    serde_json_to_py,
};
use crate::ids::PortId;
use crate::ir::ops::OP_REGISTRY;
use crate::ir::{ExprNode, IndexItem, OutputSource, SystemIr};
use crate::model::types::{Dimension, Manifold, SO3Representation};

/// Python 侧的端口元数据，字段与 Rust 的 `PortMetadata` 一一对应。
#[pyclass]
pub struct PyPortMetadata {
    /// 端口名。
    #[pyo3(get)]
    pub name: String,
    /// 端口在系统里的完整路径。
    #[pyo3(get)]
    pub path: String,
    /// 端口维度。
    #[pyo3(get)]
    pub dim: Vec<usize>,
    /// 端口数据类型名。
    #[pyo3(get)]
    pub dtype: String,
    /// 量纲单位。
    #[pyo3(get)]
    pub unit: String,
    /// 端口说明文本。
    #[pyo3(get)]
    pub description: String,
    /// 参数端口的默认值，非参数端口为 `None`。
    #[pyo3(get)]
    pub default_value: Option<Py<PyAny>>,
    /// 流形名（如 `SO3`），无流形时为 `None`。
    #[pyo3(get)]
    pub manifold: Option<String>,
    /// 流形表示名（如四元数或旋转矩阵），无表示时为 `None`。
    #[pyo3(get)]
    pub representation: Option<String>,
}

#[pymethods]
impl PyPortMetadata {
    /// 显示端口名、路径与维度。
    fn __repr__(&self) -> String {
        format!(
            "PyPortMetadata(name='{}', path='{}', dim={:?})",
            self.name, self.path, self.dim
        )
    }
}

/// Python 侧的表达式节点包装，持有 Rust `ExprNode` 并按键暴露只读视图。
#[pyclass]
#[derive(Clone)]
pub struct PyExprNode {
    inner: ExprNode,
}

/// Python 侧的静态索引选择器，对应 `IndexItem` 的整数或切片形式。
#[pyclass]
#[derive(Clone)]
pub struct PyIndexItem {
    /// 选择器种类：`"integer"` 或 `"slice"`。
    #[pyo3(get)]
    pub kind: String,
    /// 整数选择器的值，切片时为 `None`。
    #[pyo3(get)]
    pub value: Option<isize>,
    /// 切片的起点，整数选择器时为 `None`。
    #[pyo3(get)]
    pub start: Option<isize>,
    /// 切片的终点，整数选择器时为 `None`。
    #[pyo3(get)]
    pub stop: Option<isize>,
    /// 切片的步长，整数选择器时为 `None`。
    #[pyo3(get)]
    pub step: Option<isize>,
}

impl From<&IndexItem> for PyIndexItem {
    fn from(item: &IndexItem) -> Self {
        match item {
            IndexItem::Integer { value } => Self {
                kind: "integer".into(),
                value: Some(*value),
                start: None,
                stop: None,
                step: None,
            },
            IndexItem::Slice { start, stop, step } => Self {
                kind: "slice".into(),
                value: None,
                start: *start,
                stop: *stop,
                step: *step,
            },
        }
    }
}

#[pymethods]
impl PyExprNode {
    /// 用户调用的 JSON 规格，普通节点为 None。
    #[getter]
    pub fn call_json(&self) -> PyResult<Option<String>> {
        match &self.inner {
            ExprNode::Expr {
                call: Some(call), ..
            } => serde_json::to_string(call)
                .map(Some)
                .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string())),
            _ => Ok(None),
        }
    }

    /// 节点种类：`list`、`index`、`expr`、`signal`、`literal` 或 `resource`。
    #[getter]
    pub fn kind(&self) -> &'static str {
        match self.inner {
            ExprNode::List { .. } => "list",
            ExprNode::Index { .. } => "index",
            ExprNode::Expr { .. } => "expr",
            ExprNode::Signal { .. } => "signal",
            ExprNode::Literal { .. } => "literal",
            ExprNode::Resource { .. } => "resource",
        }
    }

    /// 信号或资源的名字，其它节点为 `None`。
    #[getter]
    pub fn name(&self) -> Option<String> {
        match &self.inner {
            ExprNode::Signal { name, .. } => Some(name.clone()),
            ExprNode::Resource { name, .. } => Some(name.clone()),
            _ => None,
        }
    }

    /// 信号或资源的完整路径，其它节点为 `None`。
    #[getter]
    pub fn path(&self) -> Option<String> {
        match &self.inner {
            ExprNode::Signal { path, .. } => Some(path.clone()),
            ExprNode::Resource { path, .. } => Some(path.clone()),
            _ => None,
        }
    }

    /// 信号种类，非信号节点为 `None`。
    #[getter]
    pub fn signal_kind(&self) -> Option<String> {
        match &self.inner {
            ExprNode::Signal { signal_kind, .. } => Some(signal_kind.to_string()),
            _ => None,
        }
    }

    /// 信号的维度，非信号节点为 `None`。
    #[getter]
    pub fn dim(&self) -> Option<Vec<usize>> {
        match &self.inner {
            ExprNode::Signal { dim, .. } => Some(dim.to_vec()),
            _ => None,
        }
    }

    /// 节点数据类型：信号与字面量取自身 dtype，表达式取可选 dtype。
    #[getter]
    pub fn dtype(&self) -> Option<String> {
        match &self.inner {
            ExprNode::Signal { dtype, .. } => Some(dtype.to_string()),
            ExprNode::Expr { dtype, .. } => dtype.map(|item| item.to_string()),
            ExprNode::Literal { dtype, .. } => Some(dtype.to_string()),
            _ => None,
        }
    }

    /// 信号单位，非信号节点为 `None`。
    #[getter]
    pub fn unit(&self) -> Option<String> {
        match &self.inner {
            ExprNode::Signal { unit, .. } => Some(unit.clone()),
            _ => None,
        }
    }

    /// 信号说明文本，非信号节点为 `None`。
    #[getter]
    pub fn description(&self) -> Option<String> {
        match &self.inner {
            ExprNode::Signal { description, .. } => Some(description.clone()),
            _ => None,
        }
    }

    /// 信号绑定的表达式，无绑定或非信号节点时为 `None`。
    #[getter]
    pub fn expr(&self) -> Option<PyExprNode> {
        match &self.inner {
            ExprNode::Signal { expr, .. } => {
                expr.as_ref().map(|item| PyExprNode::new((**item).clone()))
            }
            _ => None,
        }
    }

    /// 表达式标识，信号与表达式节点可能带有。
    #[getter]
    pub fn expr_id(&self) -> Option<String> {
        match &self.inner {
            ExprNode::Signal { expr_id, .. } => expr_id.clone(),
            ExprNode::Expr { expr_id, .. } => expr_id.clone(),
            _ => None,
        }
    }

    /// 算子名，仅表达式节点有。
    #[getter]
    pub fn op(&self) -> Option<String> {
        match &self.inner {
            ExprNode::Expr { op, .. } => Some(op.clone()),
            _ => None,
        }
    }

    /// 算子的位置参数，仅表达式节点有。
    #[getter]
    pub fn args(&self) -> Option<Vec<PyExprNode>> {
        match &self.inner {
            ExprNode::Expr { args, .. } => {
                Some(args.iter().cloned().map(PyExprNode::new).collect())
            }
            _ => None,
        }
    }

    /// 算子的关键字参数，仅表达式节点有。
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

    /// 表达式或字面量的形状，其它节点为 `None`。
    #[getter]
    pub fn shape(&self) -> Option<Vec<usize>> {
        match &self.inner {
            ExprNode::Expr { shape, .. } => shape.map(|item| item.to_vec()),
            ExprNode::Literal { shape, .. } => Some(shape.to_vec()),
            _ => None,
        }
    }

    /// 字面量的值（已转成 Python 对象），非字面量为 `None`。
    #[getter]
    pub fn value(&self, py: Python<'_>) -> PyResult<Option<Py<PyAny>>> {
        match &self.inner {
            ExprNode::Literal { value, .. } => serde_json_to_py(value, py).map(Some),
            _ => Ok(None),
        }
    }

    /// 列表节点的元素，非列表节点为 `None`。
    #[getter]
    pub fn items(&self) -> Option<Vec<PyExprNode>> {
        match &self.inner {
            ExprNode::List { items } => Some(items.iter().cloned().map(PyExprNode::new).collect()),
            _ => None,
        }
    }

    /// 索引节点的选择器列表，非索引节点为 `None`。
    #[getter]
    pub fn index_items(&self) -> Option<Vec<PyIndexItem>> {
        match &self.inner {
            ExprNode::Index { items } => Some(items.iter().map(PyIndexItem::from).collect()),
            _ => None,
        }
    }

    /// 资源种类，仅资源节点有。
    #[getter]
    pub fn resource_kind(&self) -> Option<String> {
        match &self.inner {
            ExprNode::Resource { resource_kind, .. } => Some(resource_kind.to_string()),
            _ => None,
        }
    }

    /// 字面量的值，或资源节点的空字典；其它节点为 `None`。
    #[getter]
    pub fn data(&self, py: Python<'_>) -> PyResult<Option<Py<PyAny>>> {
        match &self.inner {
            ExprNode::Resource { .. } => Ok(Some(pyo3::types::PyDict::new(py).into())),
            ExprNode::Literal { value, .. } => serde_json_to_py(value, py).map(Some),
            _ => Ok(None),
        }
    }

    /// 把节点递归转成 Python dict。
    pub fn to_dict(&self, py: Python<'_>) -> PyResult<Py<PyAny>> {
        expr_node_to_py(&self.inner, py)
    }
}

impl PyExprNode {
    fn new(inner: crate::ir::ExprNode) -> Self {
        Self { inner }
    }
}

/// 块程序里的一条路径化表达式条目。
#[pyclass]
#[derive(Clone)]
pub struct PyBlockProgramEntry {
    /// 表达式的完整路径。
    #[pyo3(get)]
    pub path: String,
    /// 路径的末段名字。
    #[pyo3(get)]
    pub name: String,
    /// 该路径上的表达式。
    #[pyo3(get)]
    pub expr: PyExprNode,
}

/// 单个块的编译产物视图，按用途分组暴露表达式。
#[pyclass]
#[derive(Clone)]
pub struct PyBlockProgram {
    /// 块路径。
    #[pyo3(get)]
    pub path: String,
    /// 状态输出名到表达式的映射。
    #[pyo3(get)]
    pub state_outputs: HashMap<String, PyExprNode>,
    /// 输入输出名到表达式的映射。
    #[pyo3(get)]
    pub input_outputs: HashMap<String, PyExprNode>,
    /// 连续状态导数条目。
    #[pyo3(get)]
    pub dynamics_entries: Vec<PyBlockProgramEntry>,
    /// 离散状态递推条目。
    #[pyo3(get)]
    pub next_step_entries: Vec<PyBlockProgramEntry>,
    /// 约束表达式条目。
    #[pyo3(get)]
    pub constraint_entries: Vec<PyBlockProgramEntry>,
    /// 作用量名到表达式的映射。
    #[pyo3(get)]
    pub effects: HashMap<String, PyExprNode>,
    /// 作用量名到其输出路径的映射。
    #[pyo3(get)]
    pub effect_output_paths: HashMap<String, String>,
}

/// Python 侧的导数查询计划，供后端代码生成消费。
#[pyclass]
#[derive(Clone)]
pub struct PyJacobianPlan {
    /// 导数查询名。
    #[pyo3(get)]
    pub name: String,
    /// 所属块路径。
    #[pyo3(get)]
    pub block_path: String,
    /// 结果路径。
    #[pyo3(get)]
    pub result_path: String,
    /// 被求导的输出路径。
    #[pyo3(get)]
    pub output_path: String,
    /// 求导变量路径。
    #[pyo3(get)]
    pub wrt_path: String,
    /// 输出形状。
    #[pyo3(get)]
    pub output_shape: Vec<usize>,
    /// 求导变量形状。
    #[pyo3(get)]
    pub wrt_shape: Vec<usize>,
    /// 输出的流形名。
    #[pyo3(get)]
    pub output_manifold: String,
    /// 求导变量的流形名。
    #[pyo3(get)]
    pub wrt_manifold: String,
    /// 输出的流形表示，无则为 `None`。
    #[pyo3(get)]
    pub output_representation: Option<String>,
    /// 求导变量的流形表示，无则为 `None`。
    #[pyo3(get)]
    pub wrt_representation: Option<String>,
    /// 导数表达式。
    #[pyo3(get)]
    pub expression: PyExprNode,
    /// 叶子输入列表，元素为 `(路径, 名字)` 对。
    #[pyo3(get)]
    pub leaf_inputs: Vec<(String, String)>,
}

impl From<&JacobianPlan> for PyJacobianPlan {
    fn from(plan: &JacobianPlan) -> Self {
        let request = &plan.request;
        Self {
            name: request.name.clone(),
            block_path: request.block_path.clone(),
            result_path: request.result_path.clone(),
            output_path: request.output_path.clone(),
            wrt_path: request.wrt_path.clone(),
            output_shape: request.output_dim.to_vec(),
            wrt_shape: request.wrt_dim.to_vec(),
            output_manifold: request.output_manifold.to_string(),
            wrt_manifold: request.wrt_manifold.to_string(),
            output_representation: request.output_representation.map(|value| value.to_string()),
            wrt_representation: request.wrt_representation.map(|value| value.to_string()),
            expression: PyExprNode::new(plan.expression.clone()),
            leaf_inputs: plan.leaf_inputs.clone(),
        }
    }
}

/// 一个块在一次生成内核里保留的路径化表达式根。
#[pyclass]
#[derive(Clone)]
pub struct PyBlockExecutionSlice {
    /// 块路径。
    #[pyo3(get)]
    pub block_path: String,
    /// 表达式依赖的块输入端口名。
    #[pyo3(get)]
    pub input_routes: Vec<String>,
    /// 状态输出路径列表。
    #[pyo3(get)]
    pub state_outputs: Vec<String>,
    /// 输入输出路径列表。
    #[pyo3(get)]
    pub input_outputs: Vec<String>,
    /// 导数路径列表。
    #[pyo3(get)]
    pub dynamics: Vec<String>,
    /// 递推路径列表。
    #[pyo3(get)]
    pub next_step: Vec<String>,
    /// 约束路径列表。
    #[pyo3(get)]
    pub constraints: Vec<String>,
    /// 作用量路径列表。
    #[pyo3(get)]
    pub effects: Vec<String>,
}

impl From<&BlockExecutionSlice> for PyBlockExecutionSlice {
    fn from(slice: &BlockExecutionSlice) -> Self {
        Self {
            block_path: slice.block_path.clone(),
            input_routes: slice.input_routes.iter().cloned().collect(),
            state_outputs: slice.state_outputs.iter().cloned().collect(),
            input_outputs: slice.input_outputs.iter().cloned().collect(),
            dynamics: slice.dynamics.iter().cloned().collect(),
            next_step: slice.next_step.iter().cloned().collect(),
            constraints: slice.constraints.iter().cloned().collect(),
            effects: slice.effects.iter().cloned().collect(),
        }
    }
}

/// 某个生成执行内核里按调度排序的块根集合。
#[pyclass]
#[derive(Clone)]
pub struct PyExecutionSlice {
    /// 该切面包含的块，按执行顺序排列。
    #[pyo3(get)]
    pub blocks: Vec<PyBlockExecutionSlice>,
}

impl From<&ExecutionSlice> for PyExecutionSlice {
    fn from(slice: &ExecutionSlice) -> Self {
        Self {
            blocks: slice
                .blocks
                .iter()
                .map(PyBlockExecutionSlice::from)
                .collect(),
        }
    }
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
            effect_output_paths: program.effect_output_paths.clone(),
        }
    }
}

fn has_error_diagnostic(diagnostics: &[Diagnostic]) -> bool {
    diagnostics
        .iter()
        .any(|diag| diag.level == DiagnosticLevel::Error)
}

fn compile_system_ir_inner(mut system_ir: SystemIr) -> PyResult<PyCompiledPlan> {
    let jacobian_plans = prepare_jacobian_queries(&mut system_ir)?;
    let diagnostics = validate(&system_ir, &OP_REGISTRY);

    if has_error_diagnostic(&diagnostics) {
        return Ok(PyCompiledPlan::new(CompiledPlan {
            diagnostics,
            ..CompiledPlan::default()
        }));
    }

    let mat = materialize(&system_ir)?;

    let topology = mat.topology;
    let routing = RoutingTable::from_topology(&topology)?;
    let layout = VectorLayout::from_topology(&topology)?;
    let schedule = ExecutionSchedule::from_topology(&topology, &routing)?;
    let execution_plan = ExecutionPlan::from_analysis(
        &topology,
        &routing,
        &schedule,
        &layout,
        Some(&mat.block_interfaces),
    )?;
    let execution_order = schedule.order().to_vec();

    let block_programs = build_block_programs(&system_ir);
    let execution_slices = build_execution_slices(&topology, &execution_plan, &block_programs)?;
    let effect_layout = build_effect_layout(&system_ir)?;

    Ok(PyCompiledPlan::new(CompiledPlan {
        routing: Some(routing),
        schedule: Some(schedule),
        layout: Some(layout),
        execution_plan: Some(execution_plan),
        execution_order,
        execution_slices,
        jacobian_plans,
        signal_to_port: mat.signal_to_port,
        port_metadata: mat.port_metadata,
        param_defaults: mat.param_defaults,
        state_defaults: mat.state_defaults,
        discrete_state_defaults: mat.discrete_state_defaults,
        block_interfaces: mat.block_interfaces,
        block_programs,
        resources: system_ir.all_resources(),
        effect_layout,
        diagnostics,
    }))
}

/// Python 侧的编译器入口。
#[pyclass]
pub struct PyCompiler;

#[pymethods]
impl PyCompiler {
    /// 创建无状态的编译器实例。
    #[new]
    fn new() -> Self {
        Self
    }

    /// 从封口声明编译；不访问 builder、Python 回调或数值注册表。
    #[staticmethod]
    pub fn compile_from_ir(
        ir: PyRef<'_, crate::ffi::authoring::PySystemIr>,
    ) -> PyResult<PyCompiledPlan> {
        compile_system_ir_inner(ir.ir.clone())
    }

    /// 显示编译器名。
    fn __repr__(&self) -> String {
        "PyCompiler".to_string()
    }
}

/// Python 侧的编译结果，包装 Rust `CompiledPlan` 并提供只读访问。
#[pyclass]
pub struct PyCompiledPlan {
    inner: CompiledPlan,
}

const COMPILED_PLAN_SCHEMA_VERSION: u32 = 12;
const COMPILED_PLAN_RECURSION_LIMIT: usize = 2048;

#[derive(Serialize, Deserialize)]
struct CompiledPlanEnvelope {
    schema_version: u32,
    plan: CompiledPlan,
}

fn decode_compiled_plan(data: &[u8]) -> Result<CompiledPlan, String> {
    let encoded = zstd::stream::decode_all(data).map_err(|error| error.to_string())?;
    let envelope: CompiledPlanEnvelope = ciborium::de::from_reader_with_recursion_limit(
        encoded.as_slice(),
        COMPILED_PLAN_RECURSION_LIMIT,
    )
    .map_err(|error| error.to_string())?;
    if !matches!(envelope.schema_version, 11 | COMPILED_PLAN_SCHEMA_VERSION) {
        return Err(format!(
            "unsupported compiled plan schema version {}; expected {}",
            envelope.schema_version, COMPILED_PLAN_SCHEMA_VERSION
        ));
    }
    let mut plan = envelope.plan;
    if envelope.schema_version == 11 {
        // v11 没有诊断注释，但原始表达式保留类型；解码时恢复事实，不按浮点缓冲猜类型。
        for (block_path, block) in &plan.block_programs {
            for (name, node) in &block.effects {
                let metadata = crate::ir::metadata::infer_expr_meta(node)
                    .map_err(|error| error.reason)?
                    .ok_or_else(|| {
                        format!("effect {block_path}::{name}: missing expression type")
                    })?;
                let path = block
                    .effect_output_paths
                    .get(name)
                    .cloned()
                    .unwrap_or_else(|| crate::model::path::make_port_path(block_path, name));
                plan.effect_layout.set_metadata(
                    path,
                    crate::ir::system::EffectMetadata {
                        dtype: metadata.dtype,
                        ..Default::default()
                    },
                );
            }
        }
    }
    Ok(plan)
}

impl PyCompiledPlan {
    /// 用已编译的 `CompiledPlan` 构造包装对象。
    pub fn new(inner: CompiledPlan) -> Self {
        Self { inner }
    }

    /// 构建 signal_to_port → port_to_path 反向映射（Arc 共享）。
    fn port_to_path(&self) -> crate::ffi::runtime::PortPathMap {
        build_port_to_path(&self.inner.signal_to_port)
    }

    /// 构建共享的 Arc<path → PortId> 正向映射，用于反向查找。
    fn path_to_port_arc(&self) -> Arc<HashMap<String, PortId>> {
        Arc::new(self.inner.signal_to_port.clone())
    }

    /// 由执行计划构建 block_id → block_path 映射。
    fn block_path_map(&self) -> crate::ffi::runtime::BlockPathMap {
        Arc::new(
            self.inner
                .execution_plan
                .as_ref()
                .map(|plan| {
                    plan.contexts
                        .iter()
                        .map(|ctx| (ctx.block_id, ctx.block_path.clone()))
                        .collect::<HashMap<_, _>>()
                })
                .unwrap_or_default(),
        )
    }

    /// 构建 block_path → block_id 反向映射。
    fn path_to_block_arc(&self) -> Arc<HashMap<String, crate::ids::BlockId>> {
        Arc::new(
            self.inner
                .execution_plan
                .as_ref()
                .map(|plan| {
                    plan.contexts
                        .iter()
                        .map(|ctx| (ctx.block_path.clone(), ctx.block_id))
                        .collect::<HashMap<_, _>>()
                })
                .unwrap_or_default(),
        )
    }
}

#[cfg(test)]
mod compiled_plan_schema_tests {
    use super::{COMPILED_PLAN_SCHEMA_VERSION, CompiledPlanEnvelope, decode_compiled_plan};
    use crate::compiler::artifact::CompiledPlan;

    #[test]
    fn schema_11_restores_boolean_effect_type_from_its_expression() {
        let mut plan = CompiledPlan::default();
        let mut block = crate::compiler::artifact::BlockProgram::default();
        block.effects.insert(
            "flag".into(),
            crate::ir::ExprNode::Literal {
                dtype: crate::model::DType::Bool,
                shape: crate::model::Dimension::Scalar(),
                value: serde_json::json!(true),
            },
        );
        plan.block_programs.insert("Root.probe".into(), block);
        plan.effect_layout
            .add("Root.probe::flag", crate::model::Dimension::Scalar());
        let mut encoded = Vec::new();
        ciborium::into_writer(
            &CompiledPlanEnvelope {
                schema_version: 11,
                plan,
            },
            &mut encoded,
        )
        .unwrap();
        let bytes = zstd::stream::encode_all(encoded.as_slice(), 3).unwrap();
        let restored = decode_compiled_plan(&bytes).unwrap();
        let metadata = restored.effect_layout.metadata("Root.probe::flag").unwrap();
        assert_eq!(metadata.dtype, crate::model::DType::Bool);
        assert!(metadata.unit.is_empty());
    }

    #[test]
    fn unsupported_compiled_plan_schema_is_rejected_explicitly() {
        let envelope = CompiledPlanEnvelope {
            schema_version: COMPILED_PLAN_SCHEMA_VERSION - 2,
            plan: CompiledPlan::default(),
        };
        let mut encoded = Vec::new();
        ciborium::into_writer(&envelope, &mut encoded).expect("encode old envelope");
        let compressed =
            zstd::stream::encode_all(encoded.as_slice(), 3).expect("compress old envelope");

        let error = decode_compiled_plan(&compressed)
            .expect_err("previous compiled-plan schema unexpectedly loaded");
        assert!(error.contains("unsupported compiled plan schema version"));
    }
}

#[pymethods]
impl PyCompiledPlan {
    /// 按当前切片返回保留的用户算子调用，供后端绑定和产物身份使用。
    #[pyo3(signature = (*, prune_unused=true))]
    fn _operator_calls_json(&self, prune_unused: bool) -> PyResult<String> {
        let result = self.inner.operator_calls(prune_unused);
        serde_json::to_string(&result)
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))
    }

    /// 把完整编译产物序列化为带版本号的 zstd 载荷。
    pub fn to_artifact_bytes<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyBytes>> {
        let envelope = CompiledPlanEnvelope {
            schema_version: COMPILED_PLAN_SCHEMA_VERSION,
            plan: self.inner.clone(),
        };
        let mut encoded = Vec::new();
        ciborium::into_writer(&envelope, &mut encoded)
            .map_err(|error| PyValueError::new_err(error.to_string()))?;
        let compressed = zstd::stream::encode_all(encoded.as_slice(), 3)
            .map_err(|error| PyValueError::new_err(error.to_string()))?;
        Ok(PyBytes::new(py, &compressed))
    }

    /// 从 `to_artifact_bytes` 产生的字节恢复编译产物，版本不符时报错。
    #[staticmethod]
    pub fn from_artifact_bytes(data: &[u8]) -> PyResult<Self> {
        decode_compiled_plan(data)
            .map(Self::new)
            .map_err(PyValueError::new_err)
    }

    // --- Analysis getters (path-keyed) ---

    /// 路径化的路由表，无路由信息时为 `None`。
    #[getter]
    pub fn routing(&self) -> Option<PyRouting> {
        self.inner
            .routing
            .as_ref()
            .map(|r| PyRouting::new(r.clone(), self.port_to_path(), self.path_to_port_arc()))
    }

    /// 路径化的向量布局，无布局信息时为 `None`。
    #[getter]
    pub fn layout(&self) -> Option<PyVectorLayout> {
        self.inner
            .layout
            .as_ref()
            .map(|l| PyVectorLayout::new(l.clone(), self.port_to_path()))
    }

    /// 执行计划里的块上下文列表，已展开路径化端口映射。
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
                    .map(|ctx| PyBlockContext::new(ctx, port_to_path.clone()))
                    .collect()
            })
            .unwrap_or_default()
    }

    /// 连续状态导数内核的块切面。
    #[getter]
    pub fn full_slice(&self) -> PyExecutionSlice {
        PyExecutionSlice::from(&self.inner.execution_slices.full)
    }

    /// 连续状态导数内核的块切面。
    #[getter]
    pub fn continuous_slice(&self) -> PyExecutionSlice {
        PyExecutionSlice::from(&self.inner.execution_slices.continuous)
    }

    /// 连续状态导数内核的块切面。
    #[getter]
    pub fn dynamics_slice(&self) -> PyExecutionSlice {
        PyExecutionSlice::from(&self.inner.execution_slices.dynamics)
    }

    /// 离散状态递推内核的块切面。
    #[getter]
    pub fn transition_slice(&self) -> PyExecutionSlice {
        PyExecutionSlice::from(&self.inner.execution_slices.transition)
    }

    /// 步初候选依赖闭包。
    #[getter]
    pub fn start_transition_slice(&self) -> PyExecutionSlice {
        PyExecutionSlice::from(&self.inner.execution_slices.start_transition)
    }

    /// 步末候选依赖闭包。
    #[getter]
    pub fn end_transition_slice(&self) -> PyExecutionSlice {
        PyExecutionSlice::from(&self.inner.execution_slices.end_transition)
    }

    /// 约束内核的块切面。
    #[getter]
    pub fn constraint_slice(&self) -> PyExecutionSlice {
        PyExecutionSlice::from(&self.inner.execution_slices.constraint)
    }

    /// 产物是否具有独立纯输出切片，旧归档不隐式提供此能力。
    #[getter]
    pub fn has_output_slice(&self) -> bool {
        self.inner.execution_slices.output.is_some()
    }

    /// 纯输出依赖闭包，不包含独立效应根。
    #[getter]
    pub fn output_slice(&self) -> PyExecutionSlice {
        PyExecutionSlice::from(
            self.inner
                .execution_slices
                .output
                .as_ref()
                .unwrap_or(&crate::compiler::execution_slice::ExecutionSlice::default()),
        )
    }

    /// 输出观测内核的块切面。
    #[getter]
    pub fn observation_slice(&self) -> PyExecutionSlice {
        PyExecutionSlice::from(&self.inner.execution_slices.observation)
    }

    /// 连续状态变量切片计划。
    #[getter]
    pub fn continuous_states_plan(&self) -> Option<PySlicePlan> {
        self.inner
            .execution_plan
            .as_ref()
            .map(|plan| PySlicePlan::new(plan.continuous_states_plan.clone()))
    }

    /// 连续状态导数变量切片计划。
    #[getter]
    pub fn continuous_tangents_plan(&self) -> Option<PySlicePlan> {
        self.inner
            .execution_plan
            .as_ref()
            .map(|plan| PySlicePlan::new(plan.continuous_tangents_plan.clone()))
    }

    /// 离散状态变量切片计划。
    #[getter]
    pub fn discrete_states_plan(&self) -> Option<PySlicePlan> {
        self.inner
            .execution_plan
            .as_ref()
            .map(|plan| PySlicePlan::new(plan.discrete_states_plan.clone()))
    }

    /// 参数变量切片计划。
    #[getter]
    pub fn parameters_plan(&self) -> Option<PySlicePlan> {
        self.inner
            .execution_plan
            .as_ref()
            .map(|plan| PySlicePlan::new(plan.parameters_plan.clone()))
    }

    /// 输入变量切片计划。
    #[getter]
    pub fn inputs_plan(&self) -> Option<PySlicePlan> {
        self.inner
            .execution_plan
            .as_ref()
            .map(|plan| PySlicePlan::new(plan.inputs_plan.clone()))
    }

    /// 输出变量切片计划。
    #[getter]
    pub fn outputs_plan(&self) -> Option<PySlicePlan> {
        self.inner
            .execution_plan
            .as_ref()
            .map(|plan| PySlicePlan::new(plan.outputs_plan.clone()))
    }

    /// 按稳定块路径给出的执行顺序。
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

    /// 完整的 `ExecutionSchedule`（路径化），是 `execution_order` 的超集，另含依赖查询与位置查询。
    #[getter]
    pub fn execution_schedule(&self) -> Option<PyExecutionSchedule> {
        self.inner.schedule.as_ref().map(|schedule| {
            PyExecutionSchedule::new(
                schedule.clone(),
                self.block_path_map(),
                self.path_to_block_arc(),
            )
        })
    }

    /// 连续状态 `x` 的变量空间计划，无执行计划时为 `None`。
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

    /// 连续状态导数 `xdot` 的变量空间计划。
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

    /// 离散状态 `xd` 的变量空间计划。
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

    /// 输入 `u` 的变量空间计划。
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

    /// 参数 `p` 的变量空间计划。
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

    /// 输出 `y` 的变量空间计划。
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

    /// 作用量变量空间计划。
    #[getter]
    pub fn effect_plan(&self) -> PyVariableSpacePlan {
        build_effect_space_plan("effects", &self.inner.effect_layout)
    }

    // --- Materialization getters (path-keyed) ---

    /// 诊断信息列表，元素为类型化的 `PyDiagnostic`。
    #[getter]
    pub fn diagnostics_list(&self) -> Vec<PyDiagnostic> {
        self.inner
            .diagnostics
            .iter()
            .map(PyDiagnostic::from)
            .collect()
    }

    /// 块路径到 `PyBlockProgram` 的字典。
    #[getter]
    pub fn block_programs(&self) -> HashMap<String, PyBlockProgram> {
        let mut result = HashMap::new();
        for (path, program) in &self.inner.block_programs {
            result.insert(path.clone(), PyBlockProgram::from_program(program));
        }
        result
    }

    /// 导数查询计划列表。
    #[getter]
    pub fn jacobian_plans(&self) -> Vec<PyJacobianPlan> {
        self.inner
            .jacobian_plans
            .iter()
            .map(PyJacobianPlan::from)
            .collect()
    }

    /// 按块路径取单个块程序，不存在时为 `None`。
    pub fn block_program(&self, block_path: &str) -> Option<PyBlockProgram> {
        self.inner
            .block_programs
            .get(block_path)
            .map(PyBlockProgram::from_program)
    }

    /// 按块路径取单个块接口，不存在时为 `None`；返回对象用块程序路径填充 `type_id`。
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

    /// 按端口路径取类型化端口元数据，不存在时为 `None`；SO3 流形会补出表示名。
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
                representation: match (port_ir.manifold, port_ir.dim) {
                    (Some(Manifold::SO3), Dimension::Vector(4)) => {
                        Some(SO3Representation::Quaternion.to_string())
                    }
                    (Some(Manifold::SO3), Dimension::Matrix(3, 3)) => {
                        Some(SO3Representation::RotationMatrix.to_string())
                    }
                    _ => None,
                },
            })
    }

    /// 按端口路径取参数默认值，不存在时为 `None`。
    pub fn param_default(&self, py: Python<'_>, port_path: &str) -> Option<Py<PyAny>> {
        self.inner
            .param_defaults
            .get(port_path)
            .and_then(|v| serde_json_to_py(v, py).ok())
    }

    /// 全部参数默认值的路径到值字典。
    #[getter]
    pub fn param_defaults(&self, py: Python<'_>) -> PyResult<Py<PyAny>> {
        let dict = PyDict::new(py);
        for (path, value) in &self.inner.param_defaults {
            dict.set_item(path, serde_json_to_py(value, py)?)?;
        }
        Ok(dict.into())
    }

    /// 全部连续状态默认值的完整路径到值字典；未声明初值的状态不出现。
    #[getter]
    pub fn state_defaults(&self, py: Python<'_>) -> PyResult<Py<PyAny>> {
        let dict = PyDict::new(py);
        for (path, value) in &self.inner.state_defaults {
            dict.set_item(path, serde_json_to_py(value, py)?)?;
        }
        Ok(dict.into())
    }

    /// 全部离散状态默认值的完整路径到值字典；未声明初值的状态不出现。
    #[getter]
    pub fn discrete_state_defaults(&self, py: Python<'_>) -> PyResult<Py<PyAny>> {
        let dict = PyDict::new(py);
        for (path, value) in &self.inner.discrete_state_defaults {
            dict.set_item(path, serde_json_to_py(value, py)?)?;
        }
        Ok(dict.into())
    }

    /// 全部资源载荷的路径到数据字典，含 kind、path、name、data、grid_points、values、method、n_out、output_shape。
    #[getter]
    pub fn resources(&self, py: Python<'_>) -> PyResult<Py<PyAny>> {
        let dict = PyDict::new(py);
        for (path, resource) in &self.inner.resources {
            let item = PyDict::new(py);
            item.set_item("kind", resource.kind.to_string().to_lowercase())?;
            item.set_item("path", &resource.path)?;
            item.set_item("name", &resource.name)?;
            item.set_item("data", serde_json_to_py(&resource.data, py)?)?;
            item.set_item(
                "grid_points",
                serde_json_to_py(&resource.data["grid_points"], py)?,
            )?;
            item.set_item("values", serde_json_to_py(&resource.data["values"], py)?)?;
            item.set_item("method", resource.method.as_deref().unwrap_or("linear"))?;
            item.set_item("n_out", resource.n_out)?;
            if let Some(shape) = resource.output_shape {
                item.set_item("output_shape", shape.to_vec())?;
            } else {
                item.set_item("output_shape", py.None())?;
            }
            dict.set_item(path, item)?;
        }
        Ok(dict.into())
    }

    /// 按块路径给出输出来源分类，值为 `"state"` 或 `"input"`；块不存在时为 `None`。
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

    /// 静态作用量布局，由 IR 直接算出，无需执行哑数据。
    #[getter]
    pub fn effect_layout(&self) -> PyEffectLayout {
        PyEffectLayout::new(self.inner.effect_layout.clone())
    }

    /// 编译产物是否包含错误级诊断。
    #[getter]
    pub fn has_errors(&self) -> bool {
        self.inner.has_errors()
    }

    /// 显示块数、x/z/p/u/y 各维长度以及诊断数。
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
