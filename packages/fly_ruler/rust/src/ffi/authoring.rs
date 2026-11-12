//! Python 声明期句柄与表达式的 PyO3 包装。
//!
//! PySignal / PyResource / PyBlockHandle / PySubsystemHandle / PySystemIr 只负责把
//! Python 侧的声明转换成 Rust 的 `ExprNode` 与 `SystemIr`，不执行任何后端数值
//! 计算；具体 lowering 由 Python 运行时交给 NumPy/CasADi/JAX 完成。

use std::collections::{HashMap, hash_map::DefaultHasher};
use std::hash::{Hash, Hasher};
use std::sync::Arc;
use std::sync::atomic::{AtomicU64, Ordering};

use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList, PySlice, PyTuple};
use serde_json::{Map, Value, json};

use super::budget;
use crate::error::FlyRulerError;
use crate::ir::budget::ExpressionSize;
use crate::ir::kind::{ResourceKind, SignalKind};
use crate::ir::metadata::infer_operation_meta;
use crate::ir::ops::OP_REGISTRY;
use crate::ir::{ExprNode, IndexItem, SystemIr};
use crate::model::{DType, Dimension, Manifold};

static NEXT_EXPR_ID: AtomicU64 = AtomicU64::new(1);

fn next_expr_id() -> String {
    format!("e{}", NEXT_EXPR_ID.fetch_add(1, Ordering::Relaxed))
}

fn json_to_expr_node(value: Value) -> ExprNode {
    let payload = matches!(
        value.get("__flyruler_payload__").and_then(Value::as_str),
        Some("external_array" | "inline_array")
    );
    let shape = if payload {
        value["shape"]
            .as_array()
            .map(|items| {
                items
                    .iter()
                    .filter_map(Value::as_u64)
                    .map(|n| n as usize)
                    .collect()
            })
            .unwrap_or_default()
    } else {
        infer_json_shape(&value)
    };
    let dtype = if payload && value["dtype"].as_str() == Some("bool") {
        DType::Bool
    } else {
        infer_json_dtype(&value)
    };
    ExprNode::Literal {
        dtype,
        shape: Dimension::try_from_vec(&shape).unwrap_or(Dimension::Scalar()),
        value,
    }
}

fn infer_json_shape(value: &Value) -> Vec<usize> {
    match value {
        Value::Array(items) => {
            if items.is_empty() {
                return vec![0];
            }
            let mut shape = vec![items.len()];
            let child = infer_json_shape(&items[0]);
            shape.extend(child);
            shape
        }
        _ => vec![],
    }
}

fn infer_json_dtype(value: &Value) -> DType {
    match value {
        Value::Bool(_) => DType::Bool,
        Value::Array(items) => items.first().map(infer_json_dtype).unwrap_or(DType::Float),
        _ => DType::Float,
    }
}

/// 把 Python 对象递归转换成 `serde_json::Value`：None→null，bool/int/float/str 直转，list/tuple→数组，dict→对象；slice 保留原始 start/stop/step 并加 `_type: "slice"` 标记；其余对象先调用其 `tolist()`。
pub fn py_to_json_value(_py: Python<'_>, obj: &Bound<'_, PyAny>) -> PyResult<Value> {
    if obj.is_none() {
        return Ok(Value::Null);
    }
    if let Ok(value) = obj.extract::<bool>() {
        return Ok(Value::Bool(value));
    }
    if let Ok(value) = obj.extract::<i64>() {
        return Ok(json!(value));
    }
    if let Ok(value) = obj.extract::<f64>() {
        return Ok(json!(value));
    }
    if let Ok(value) = obj.extract::<String>() {
        return Ok(Value::String(value));
    }
    if let Ok(list) = obj.cast::<PyList>() {
        return list
            .iter()
            .map(|item| py_to_json_value(_py, &item))
            .collect::<PyResult<Vec<_>>>()
            .map(Value::Array);
    }
    if let Ok(tuple) = obj.cast::<PyTuple>() {
        return tuple
            .iter()
            .map(|item| py_to_json_value(_py, &item))
            .collect::<PyResult<Vec<_>>>()
            .map(Value::Array);
    }
    if let Ok(dict) = obj.cast::<PyDict>() {
        let mut out = Map::new();
        for (key, value) in dict.iter() {
            out.insert(key.extract::<String>()?, py_to_json_value(_py, &value)?);
        }
        return Ok(Value::Object(out));
    }
    if let Ok(slice) = obj.cast::<PySlice>() {
        // Preserve raw start/stop/step (including None and negative values)
        // so the evaluator can reconstruct the slice at runtime with the
        // actual array length.
        let start = slice.getattr("start")?.extract::<Option<isize>>()?;
        let stop = slice.getattr("stop")?.extract::<Option<isize>>()?;
        let step = slice.getattr("step")?.extract::<Option<isize>>()?;
        let mut out = Map::new();
        out.insert(
            "start".to_string(),
            match start {
                Some(v) => json!(v),
                None => Value::Null,
            },
        );
        out.insert(
            "stop".to_string(),
            match stop {
                Some(v) => json!(v),
                None => Value::Null,
            },
        );
        out.insert(
            "step".to_string(),
            match step {
                Some(v) => json!(v),
                None => Value::Null,
            },
        );
        out.insert("_type".to_string(), Value::String("slice".to_string()));
        return Ok(Value::Object(out));
    }
    if obj.hasattr("tolist")? {
        let value = obj.call_method0("tolist")?;
        return py_to_json_value(_py, &value);
    }
    Err(FlyRulerError::TypeConversionError {
        message: format!(
            "Cannot convert object of type {} to a FlyRuler literal.",
            obj.get_type().name()?
        ),
    }
    .into())
}

/// 把 Python 对象转换成 `ExprNode`：PySignal/PyResource 取符号节点，含符号元素的 list/tuple 生成 `ExprNode::List`，其余按字面量处理。
pub fn py_to_expr_node(py: Python<'_>, obj: &Bound<'_, PyAny>) -> PyResult<ExprNode> {
    budget::check_depth("convert", py_expression_depth(obj)?)?;
    convert_to_expr_node(py, obj, true)
}

fn convert_to_expr_node(
    py: Python<'_>,
    obj: &Bound<'_, PyAny>,
    managed: bool,
) -> PyResult<ExprNode> {
    if let Ok(signal) = obj.extract::<PyRef<'_, PySignal>>() {
        return signal.to_expr_node();
    }
    if let Ok(resource) = obj.extract::<PyRef<'_, PyResource>>() {
        return resource.to_expr_node();
    }

    if let Ok(list) = obj.cast::<PyList>()
        && py_expression_depth(obj)? > 1
    {
        let mut has_symbolic = false;
        let mut items = Vec::new();
        for item in list.iter() {
            let node = convert_to_expr_node(py, &item, managed)?;
            has_symbolic |= !matches!(node, ExprNode::Literal { .. });
            items.push(node);
        }
        if has_symbolic {
            budget::allocate("list", 1, py_expression_depth(obj)?)?;
            return Ok(ExprNode::List { items });
        }
    }
    if let Ok(tuple) = obj.cast::<PyTuple>()
        && py_expression_depth(obj)? > 1
    {
        let mut has_symbolic = false;
        let mut items = Vec::new();
        for item in tuple.iter() {
            let node = convert_to_expr_node(py, &item, managed)?;
            has_symbolic |= !matches!(node, ExprNode::Literal { .. });
            items.push(node);
        }
        if has_symbolic {
            budget::allocate("list", 1, py_expression_depth(obj)?)?;
            return Ok(ExprNode::List { items });
        }
    }

    budget::allocate("literal", 1, 1)?;
    let value = if managed {
        // The Python intake owns numeric storage; FFI retains only typed metadata.
        // It never borrows CURRENT_BUILDER, including inside equation registration.
        let payloads = py.import("fly_ruler_core.api._assets")?;
        let normalized = payloads.getattr("_literal_payload")?.call1((obj,))?;
        py_to_json_value(py, &normalized)?
    } else {
        py_to_json_value(py, obj)?
    };
    Ok(json_to_expr_node(value))
}

/// Python 容器只检查依赖深度；Signal 子图直接复用缓存，不扫描共享体。
fn py_expression_depth(obj: &Bound<'_, PyAny>) -> PyResult<usize> {
    fn visit(obj: &Bound<'_, PyAny>, nesting: usize) -> PyResult<(usize, bool)> {
        if nesting > budget::depth_limit() {
            budget::check_depth("container", nesting)?;
        }
        if let Ok(signal) = obj.extract::<PyRef<'_, PySignal>>() {
            return Ok((signal.expression_depth, true));
        }
        if obj.is_instance_of::<PyResource>() {
            return Ok((1, true));
        }
        let mut depth = 1;
        let mut symbolic = false;
        let children = if let Ok(list) = obj.cast::<PyList>() {
            list.iter().collect::<Vec<_>>()
        } else if let Ok(tuple) = obj.cast::<PyTuple>() {
            tuple.iter().collect::<Vec<_>>()
        } else {
            return Ok((1, false));
        };
        for item in children {
            let (child_depth, flag) = visit(&item, nesting + 1)?;
            depth = depth.max(child_depth.saturating_add(1));
            symbolic |= flag;
        }
        Ok((if symbolic { depth } else { 1 }, symbolic))
    }
    Ok(visit(obj, 1)?.0)
}

fn operation_depth(op: &str, children: impl IntoIterator<Item = usize>) -> PyResult<usize> {
    let depth = children.into_iter().max().unwrap_or(0).saturating_add(2);
    budget::check_depth(op, depth)?;
    Ok(depth)
}

/// 在端口或方程登记边界检查单根实际 DAG，而非每次使用操作数都重扫。
pub fn py_to_root_expr_node(py: Python<'_>, obj: &Bound<'_, PyAny>) -> PyResult<ExprNode> {
    let node = py_to_expr_node(py, obj)?;
    budget::check_expression("root", &node)?;
    Ok(node)
}

fn py_to_index_node(index: &Bound<'_, PyAny>) -> PyResult<ExprNode> {
    let selectors = if let Ok(tuple) = index.cast::<PyTuple>() {
        tuple.iter().collect::<Vec<_>>()
    } else {
        vec![index.clone()]
    };
    if selectors.is_empty() || selectors.len() > 2 {
        return Err(FlyRulerError::TypeConversionError {
            message: "Normal indexing requires one or two integer/slice selectors.".into(),
        }
        .into());
    }

    let mut items = Vec::with_capacity(selectors.len());
    for selector in selectors {
        if let Ok(value) = selector.extract::<isize>() {
            items.push(IndexItem::Integer { value });
        } else if let Ok(slice) = selector.cast::<PySlice>() {
            items.push(IndexItem::Slice {
                start: slice.getattr("start")?.extract::<Option<isize>>()?,
                stop: slice.getattr("stop")?.extract::<Option<isize>>()?,
                step: slice.getattr("step")?.extract::<Option<isize>>()?,
            });
        } else {
            return Err(FlyRulerError::TypeConversionError {
                message: "Normal indexing accepts only integer and slice selectors; use fr.math.get_at() for symbolic gather indices.".into(),
            }
            .into());
        }
    }
    budget::allocate("index", 1, 1)?;
    Ok(ExprNode::Index { items })
}
fn make_expr_signal(
    op: &str,
    args: Vec<ExprNode>,
    kwargs: HashMap<String, ExprNode>,
    shape: Option<Dimension>,
    dtype: Option<DType>,
    expression_depth: usize,
) -> PyResult<PySignal> {
    let registry = &*OP_REGISTRY;
    if !registry.contains(op) {
        return Err(FlyRulerError::InvalidOperation {
            operation: op.to_string(),
        }
        .into());
    }
    let expr_id = next_expr_id();
    let inferred = infer_operation_meta(op, &args, &kwargs).map_err(|error| {
        FlyRulerError::InvalidExpressionMetadata {
            operation: error.operation,
            message: error.reason,
        }
    })?;
    let inferred_shape = inferred.map(|meta| meta.dim);
    let inferred_dtype = inferred.map(|meta| meta.dtype);
    if let (Some(explicit), Some(inferred)) = (shape, inferred_shape)
        && explicit != inferred
    {
        return Err(FlyRulerError::InvalidExpressionMetadata {
            operation: op.into(),
            message: format!(
                "explicit shape {explicit:?} conflicts with inferred shape {inferred:?}"
            ),
        }
        .into());
    }
    if let (Some(explicit), Some(inferred)) = (dtype, inferred_dtype)
        && explicit != inferred
    {
        return Err(FlyRulerError::InvalidExpressionMetadata {
            operation: op.into(),
            message: format!(
                "explicit dtype {explicit:?} conflicts with inferred dtype {inferred:?}"
            ),
        }
        .into());
    }
    let resolved_shape = shape.or(inferred_shape);
    let resolved_dtype = dtype.or(inferred_dtype);
    let (resolved_shape, resolved_dtype) = match (resolved_shape, resolved_dtype) {
        (Some(shape), Some(dtype)) => (shape, dtype),
        _ => {
            return Err(FlyRulerError::InvalidExpressionMetadata {
                operation: op.into(),
                message: "output shape and dtype cannot be inferred".into(),
            }
            .into());
        }
    };
    budget::allocate(op, 1, expression_depth.saturating_sub(1))?;
    let expr = ExprNode::Expr {
        call: None,
        op: op.to_string(),
        args,
        kwargs,
        shape: Some(resolved_shape),
        dtype: Some(resolved_dtype),
        expr_id: Some(expr_id.clone()),
    };
    Ok(PySignal {
        name: op.to_string(),
        path: String::new(),
        kind: SignalKind::Expr,
        dim: resolved_shape,
        dtype: resolved_dtype,
        unit: String::new(),
        description: String::new(),
        expr: Some(Arc::new(expr)),
        expression_depth,
        expr_id: Some(expr_id),
        default_value: None,
        manifold: None,
    })
}

/// Python 侧的信号句柄，承载名称、路径、信号种类、维度、dtype、单位、描述与可选的符号表达式。
#[pyclass(name = "PySignal")]
#[derive(Clone)]
pub struct PySignal {
    name: String,
    path: String,
    kind: SignalKind,
    dim: Dimension,
    dtype: DType,
    unit: String,
    description: String,
    expr: Option<Arc<ExprNode>>,
    expression_depth: usize,
    expr_id: Option<String>,
    default_value: Option<Value>,
    manifold: Option<Manifold>,
}

#[pymethods]
impl PySignal {
    /// 信号名，表达式信号为算子名。
    #[getter]
    fn name(&self) -> &str {
        &self.name
    }

    /// 信号在系统 IR 中的完整路径；表达式信号为空字符串。
    #[getter]
    pub fn path(&self) -> &str {
        &self.path
    }

    /// 信号种类的字符串标识：input/state/dstate/param/output/system_input/system_output/expr/const。
    #[getter]
    pub fn kind(&self) -> &'static str {
        match self.kind {
            SignalKind::Input => "input",
            SignalKind::State => "state",
            SignalKind::DiscreteState => "dstate",
            SignalKind::Param => "param",
            SignalKind::Output => "output",
            SignalKind::SystemInput => "system_input",
            SignalKind::SystemOutput => "system_output",
            SignalKind::Expr => "expr",
            SignalKind::Const => "const",
        }
    }

    /// 信号维度，以 `Vec<usize>` 返回。
    #[getter]
    fn dim(&self) -> Vec<usize> {
        self.dim.to_vec()
    }

    /// 信号 dtype 的字符串名。
    #[getter]
    fn dtype(&self) -> String {
        self.dtype.to_string()
    }

    /// 信号单位。
    #[getter]
    fn unit(&self) -> &str {
        &self.unit
    }

    /// 信号描述。
    #[getter]
    fn description(&self) -> &str {
        &self.description
    }

    /// 默认值的 JSON 字符串；未设置时为 None。
    #[getter]
    fn default_value(&self) -> Option<String> {
        self.default_value.as_ref().map(Value::to_string)
    }

    /// 流形约束的字符串名；未设置时为 None。
    #[getter]
    fn manifold(&self) -> Option<String> {
        self.manifold.map(|m| m.to_string())
    }

    /// 矩阵转置运算符，返回 `transpose` 表达式信号。
    #[getter]
    #[allow(non_snake_case)]
    fn T(&self) -> PyResult<Self> {
        let size = operation_depth("transpose", [self.expression_depth])?;
        make_expr_signal(
            "transpose",
            vec![self.to_expr_node()?],
            HashMap::new(),
            None,
            None,
            size,
        )
    }

    /// 把该信号序列化为 `ExprNode` 的 JSON 字符串。
    fn to_expr_json(&self) -> PyResult<String> {
        serde_json::to_string(&self.to_expr_node()?).map_err(|err| {
            PyErr::from(FlyRulerError::SerializationError {
                message: err.to_string(),
            })
        })
    }

    /// 把该信号序列化为 `ExprNode` 的 Python dict（经 JSON 往返）。
    fn to_expr_dict<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        let value = serde_json::to_string(&self.to_expr_node()?).map_err(|err| {
            PyErr::from(FlyRulerError::SerializationError {
                message: err.to_string(),
            })
        })?;
        let json_mod = py.import("json")?;
        json_mod.call_method1("loads", (value,))
    }

    /// 表达式信号显示为 `Signal(<expr 名>)`，其余信号显示完整路径。
    fn __repr__(&self) -> String {
        if self.path.is_empty() {
            format!("Signal(<expr {}>)", self.name)
        } else {
            format!("Signal({})", self.path)
        }
    }

    /// 按路径取哈希（表达式信号按 expr_id），使信号可作字典键。
    fn __hash__(&self) -> u64 {
        let mut hasher = DefaultHasher::new();
        if self.path.is_empty() {
            self.expr_id.hash(&mut hasher);
        } else {
            self.path.hash(&mut hasher);
        }
        hasher.finish()
    }

    /// 始终抛错：信号不能参与 Python 真值判断，请改用 `fr.math.where` 或 `fr.math.if_else`。
    fn __bool__(&self) -> PyResult<bool> {
        Err(FlyRulerError::TypeConversionError {
            message:
                "Signal cannot be used as a Python boolean. Use fr.math.where or fr.math.if_else."
                    .into(),
        }
        .into())
    }

    /// 加法运算符，生成 `add` 表达式。
    fn __add__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        self.binary(py, "add", other, false)
    }

    /// 反向加法（其他对象 + 信号），生成 `add` 表达式且参数顺序对调。
    fn __radd__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        self.binary(py, "add", other, true)
    }

    /// 减法运算符，生成 `sub` 表达式。
    fn __sub__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        self.binary(py, "sub", other, false)
    }

    /// 反向减法（其他对象 - 信号）。
    fn __rsub__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        self.binary(py, "sub", other, true)
    }

    /// 乘法运算符，生成 `mul` 表达式。
    fn __mul__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        self.binary(py, "mul", other, false)
    }

    /// 反向乘法（其他对象 * 信号）。
    fn __rmul__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        self.binary(py, "mul", other, true)
    }

    /// 真除法运算符，生成 `truediv` 表达式。
    fn __truediv__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        self.binary(py, "truediv", other, false)
    }

    /// 反向真除法（其他对象 / 信号）。
    fn __rtruediv__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        self.binary(py, "truediv", other, true)
    }

    /// 矩阵乘法运算符，生成 `matmul` 表达式。
    fn __matmul__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        self.binary(py, "matmul", other, false)
    }

    /// 反向矩阵乘法（其他对象 @ 信号）。
    fn __rmatmul__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        self.binary(py, "matmul", other, true)
    }

    /// 幂运算符，生成 `pow` 表达式；忽略 Python 传入的取模参数。
    fn __pow__(
        &self,
        py: Python<'_>,
        other: Py<PyAny>,
        _modulo: Option<Py<PyAny>>,
    ) -> PyResult<Self> {
        self.binary(py, "pow", other, false)
    }

    /// 反向幂（其他对象 ** 信号）；忽略取模参数。
    fn __rpow__(
        &self,
        py: Python<'_>,
        other: Py<PyAny>,
        _modulo: Option<Py<PyAny>>,
    ) -> PyResult<Self> {
        self.binary(py, "pow", other, true)
    }

    /// 取负运算符，生成 `neg` 表达式。
    fn __neg__(&self) -> PyResult<Self> {
        let size = operation_depth("neg", [self.expression_depth])?;
        make_expr_signal(
            "neg",
            vec![self.to_expr_node()?],
            HashMap::new(),
            None,
            None,
            size,
        )
    }

    /// 下标运算符，生成带整数/切片索引的 `getitem` 表达式；符号 gather 索引请用 `fr.math.get_at()`。
    fn __getitem__(&self, py: Python<'_>, index: Py<PyAny>) -> PyResult<Self> {
        let size = operation_depth("getitem", [self.expression_depth, 1])?;
        make_expr_signal(
            "getitem",
            vec![self.to_expr_node()?, py_to_index_node(index.bind(py))?],
            HashMap::new(),
            None,
            None,
            size,
        )
    }

    // ---- Comparison operators ----
    /// 大于比较，生成 `greater_than` 表达式。
    fn __gt__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        self.binary(py, "greater_than", other, false)
    }
    /// 小于比较，生成 `less_than` 表达式。
    fn __lt__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        self.binary(py, "less_than", other, false)
    }
    /// 大于等于比较，生成 `greater_equal` 表达式。
    fn __ge__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        self.binary(py, "greater_equal", other, false)
    }
    /// 小于等于比较，生成 `less_equal` 表达式。
    fn __le__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        self.binary(py, "less_equal", other, false)
    }

    /// `src >> dst` 是 `fr.connect(src, dst)` 的语法糖，并返回 `dst` 本身以便链式书写（`a >> b.u >> c.u`）。
    fn __rshift__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        use crate::ffi::builder::connect_signals;
        let dst = other.bind(py).extract::<PyRef<'_, PySignal>>()?;
        connect_signals(py, self, &dst)?;
        budget::check_depth("connection_result", dst.expression_depth)?;
        Ok((*dst).clone())
    }
}

impl PySignal {
    /// 把信号转换为 IR 的 `ExprNode`。
    pub(crate) fn to_expr_node(&self) -> PyResult<ExprNode> {
        budget::allocate("signal", 1, self.expression_depth)?;
        Ok(ExprNode::Signal {
            name: self.name.clone(),
            path: self.path.clone(),
            signal_kind: self.kind,
            dim: self.dim,
            dtype: self.dtype,
            unit: self.unit.clone(),
            description: self.description.clone(),
            expr: self.expr.clone(),
            expr_id: self.expr_id.clone(),
        })
    }

    /// 返回信号的 IR 维度。
    pub(crate) fn dimension(&self) -> Dimension {
        self.dim
    }

    /// 返回信号的 IR dtype。
    pub(crate) fn dtype_value(&self) -> DType {
        self.dtype
    }

    /// 返回信号的流形约束（若有）。
    pub(crate) fn manifold_value(&self) -> Option<Manifold> {
        self.manifold
    }

    /// 由各组成部分构造 PySignal，供 `PyIrBuilder` 内部使用。
    #[allow(clippy::too_many_arguments)]
    pub(crate) fn from_parts(
        name: String,
        path: String,
        kind: SignalKind,
        dim: Dimension,
        dtype: DType,
        unit: String,
        description: String,
        expr: Option<Arc<ExprNode>>,
        expr_id: Option<String>,
        manifold: Option<Manifold>,
        default_value: Option<Value>,
    ) -> Self {
        Self {
            name,
            path,
            kind,
            dim,
            dtype,
            unit,
            description,
            expression_depth: expr.as_deref().map_or(1, |node| {
                ExpressionSize::from_node(node).depth.saturating_add(1)
            }),
            expr,
            expr_id,
            manifold,
            default_value,
        }
    }

    fn binary(&self, py: Python<'_>, op: &str, other: Py<PyAny>, reversed: bool) -> PyResult<Self> {
        let size = operation_depth(
            op,
            [self.expression_depth, py_expression_depth(other.bind(py))?],
        )?;
        let rhs = py_to_expr_node(py, other.bind(py))?;
        let mut args = vec![self.to_expr_node()?, rhs];
        if reversed {
            args.swap(0, 1);
        }
        make_expr_signal(op, args, HashMap::new(), None, None, size)
    }
}

/// Python 侧的资源句柄，表示按坐标取值的资源（如气动插值表）。
#[pyclass(name = "PyResource")]
#[derive(Clone)]
pub struct PyResource {
    path: String,
    name: String,
    resource_kind: ResourceKind,
    output_dim: Option<Dimension>,
    input_count: usize,
}

#[pymethods]
impl PyResource {
    /// 资源在系统 IR 中的完整路径。
    #[getter]
    fn path(&self) -> &str {
        &self.path
    }

    /// 资源名。
    #[getter]
    fn name(&self) -> &str {
        &self.name
    }

    /// 资源种类的字符串名。
    #[getter]
    fn kind(&self) -> String {
        self.resource_kind.to_string()
    }

    /// 把该资源序列化为 `ExprNode` 的 JSON 字符串。
    fn to_expr_json(&self) -> PyResult<String> {
        serde_json::to_string(&self.to_expr_node()?).map_err(|err| {
            FlyRulerError::SerializationError {
                message: err.to_string(),
            }
            .into()
        })
    }

    /// 按位置坐标调用资源，生成 `resource_call` 表达式；不接受关键字参数，出现 kwarg 即报错。
    #[pyo3(signature = (*coords, **kwargs))]
    fn __call__(
        &self,
        py: Python<'_>,
        coords: &Bound<'_, PyTuple>,
        kwargs: Option<&Bound<'_, PyDict>>,
    ) -> PyResult<PySignal> {
        if kwargs.is_some_and(|kw| !kw.is_empty()) {
            return Err(FlyRulerError::TypeConversionError {
                message: "Resource calls only accept positional coordinates.".into(),
            }
            .into());
        }
        if coords.len() != self.input_count {
            return Err(pyo3::exceptions::PyTypeError::new_err(format!(
                "Resource {} requires {} coordinates, got {}",
                self.path,
                self.input_count,
                coords.len()
            )));
        }
        let mut sizes = vec![1];
        sizes.extend(
            coords
                .iter()
                .map(|item| py_expression_depth(&item))
                .collect::<PyResult<Vec<_>>>()?,
        );
        let size = operation_depth("resource_call", sizes)?;
        let mut args = Vec::new();
        for coord in coords.iter() {
            args.push(py_to_expr_node(py, &coord)?);
        }
        let mut kw = HashMap::new();
        kw.insert("resource".to_string(), self.to_expr_node()?);
        make_expr_signal("resource_call", args, kw, None, None, size)
    }

    /// 显示为 `Resource(路径)`。
    fn __repr__(&self) -> String {
        format!("Resource({})", self.path)
    }
}

impl PyResource {
    /// 把资源转换为 IR 的 `ExprNode`。
    pub(crate) fn to_expr_node(&self) -> PyResult<ExprNode> {
        budget::allocate("resource", 1, 1)?;
        Ok(ExprNode::Resource {
            path: self.path.clone(),
            name: self.name.clone(),
            resource_kind: self.resource_kind,
            output_dim: self.output_dim,
        })
    }

    /// 由各组成部分构造 PyResource，供 `PyIrBuilder` 内部使用。
    pub(crate) fn from_parts(
        path: String,
        name: String,
        resource_kind: ResourceKind,
        output_dim: Option<Dimension>,
        input_count: usize,
    ) -> Self {
        Self {
            path,
            name,
            resource_kind,
            output_dim,
            input_count,
        }
    }
}

/// Python 侧的块句柄，按名字持有该块内已声明的信号。
#[pyclass(name = "PyBlockHandle")]
#[derive(Clone)]
pub struct PyBlockHandle {
    path: String,
    signals: HashMap<String, PySignal>,
}

impl PyBlockHandle {
    /// 用预填充的信号表构造块句柄，供 `PyIrBuilder` 内部使用。
    pub fn with_signals(path: String, signals: HashMap<String, PySignal>) -> Self {
        Self { path, signals }
    }
}

#[pymethods]
impl PyBlockHandle {
    /// 块的完整路径。
    #[getter]
    fn path(&self) -> &str {
        &self.path
    }

    /// 按名字取块内信号；不存在时报 `SignalNotFound`。
    fn __getitem__(&self, name: &str) -> PyResult<PySignal> {
        self.signals.get(name).cloned().ok_or_else(|| {
            FlyRulerError::SignalNotFound {
                name: name.to_string(),
                location: format!("block '{}'", self.path),
            }
            .into()
        })
    }

    /// 让 `block.signal_name` 等价于 `block['signal_name']`。
    fn __getattr__(&self, name: &str) -> PyResult<PySignal> {
        self.__getitem__(name)
    }

    /// 显示为 `BlockHandle(路径)`。
    fn __repr__(&self) -> String {
        format!("BlockHandle({})", self.path)
    }
}

/// `PyIrBuilder.end_subsystem()` 返回的子系统句柄。
///
/// 通过属性或下标访问子系统对外暴露的端口（由 `fr.export()` /
/// `builder.add_system_output()` 声明）；端口在 `end_subsystem` 调用时从完成的
/// 子系统 IR 的 `system_outputs` 填充，因此始终可访问。
#[pyclass]
#[derive(Clone)]
pub struct PySubsystemHandle {
    path: String,
    name: String,
    ports: HashMap<String, PySignal>,
}

impl PySubsystemHandle {
    /// 用路径、名字与端口表构造子系统句柄。
    pub fn new(path: String, name: String, ports: HashMap<String, PySignal>) -> Self {
        Self { path, name, ports }
    }
}

#[pymethods]
impl PySubsystemHandle {
    /// 子系统的完整路径。
    #[getter]
    fn path(&self) -> &str {
        &self.path
    }

    /// 子系统名。
    #[getter]
    fn name(&self) -> &str {
        &self.name
    }

    /// 按名字取子系统的导出端口；不存在时报 `SignalNotFound`。
    fn __getitem__(&self, port_name: &str) -> PyResult<PySignal> {
        self.ports.get(port_name).cloned().ok_or_else(|| {
            FlyRulerError::SignalNotFound {
                name: port_name.to_string(),
                location: format!("subsystem '{}' ({})", self.name, self.path),
            }
            .into()
        })
    }

    /// 让 `subsystem.port_name` 等价于 `subsystem['port_name']`。
    fn __getattr__(&self, port_name: &str) -> PyResult<PySignal> {
        self.__getitem__(port_name)
    }

    /// 显示为 `SubsystemHandle(path='…', ports=[…])`。
    fn __repr__(&self) -> String {
        format!(
            "SubsystemHandle(path='{}', ports={:?})",
            self.path,
            self.ports.keys().collect::<Vec<_>>()
        )
    }
}

/// Python 持有的系统 IR 包装，保存 `SystemIr` 与可选的原始 JSON 文本。
#[pyclass(name = "PySystemIr")]
#[derive(Clone)]
pub struct PySystemIr {
    pub(crate) ir: SystemIr,
    original_json: Option<String>,
}

#[pymethods]
impl PySystemIr {
    /// 从 SystemIR JSON 字符串反序列化构造；JSON 非法时报 `SerializationError`。
    #[staticmethod]
    fn from_json(ir_json: &str) -> PyResult<Self> {
        let ir: SystemIr = serde_json::from_str(ir_json).map_err(|err| {
            PyErr::from(FlyRulerError::SerializationError {
                message: format!("Invalid SystemIR JSON: {err}"),
            })
        })?;
        Ok(Self {
            ir,
            original_json: Some(ir_json.to_string()),
        })
    }

    /// 系统名。
    #[getter]
    fn name(&self) -> &str {
        &self.ir.name
    }

    /// 系统内块的数量。
    #[getter]
    fn block_count(&self) -> usize {
        self.ir.blocks.len()
    }

    /// 按完整路径排序返回已封口声明的资源路径。
    #[getter]
    fn resource_paths(&self) -> Vec<String> {
        let mut paths: Vec<String> = self.ir.all_resources().into_keys().collect();
        paths.sort();
        paths
    }

    /// 返回 IR 的 JSON 字符串；若由 `from_json` 构造则直接返回原始文本。
    fn to_json(&self) -> PyResult<String> {
        match &self.original_json {
            Some(json) => Ok(json.clone()),
            None => serde_json::to_string(&self.ir).map_err(|e| {
                FlyRulerError::SerializationError {
                    message: format!("Serialization failed: {e}"),
                }
                .into()
            }),
        }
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

    /// 显示为 `SystemIR(name='…', blocks=N)`。
    fn __repr__(&self) -> String {
        format!(
            "SystemIR(name='{}', blocks={})",
            self.ir.name,
            self.ir.blocks.len()
        )
    }
}

impl PySystemIr {
    /// 由已构建的 `SystemIr` 构造 PySystemIr，供 `PyIrBuilder` 内部使用。
    pub(crate) fn from_ir(ir: SystemIr) -> Self {
        Self {
            ir,
            original_json: None,
        }
    }
}

/// `fr.expr(op, *args, **kwargs)` 的实现：把算子名与参数组装成表达式信号，`shape`/`dtype` 关键字用于显式覆盖推断结果，其余关键字进入表达式参数。
#[pyfunction(name = "expr")]
#[pyo3(signature = (op, *args, **kwargs))]
pub fn expr_py(
    py: Python<'_>,
    op: &str,
    args: &Bound<'_, PyTuple>,
    kwargs: Option<&Bound<'_, PyDict>>,
) -> PyResult<PySignal> {
    let mut sizes = args
        .iter()
        .map(|item| py_expression_depth(&item))
        .collect::<PyResult<Vec<_>>>()?;
    if let Some(kwargs) = kwargs {
        for (key, value) in kwargs.iter() {
            if !matches!(key.extract::<String>()?.as_str(), "shape" | "dtype") {
                sizes.push(py_expression_depth(&value)?);
            }
        }
    }
    let size = operation_depth(op, sizes)?;
    let mut shape = None;
    let mut dtype = None;
    let mut expr_kwargs = HashMap::new();
    if let Some(kwargs) = kwargs {
        for (key, value) in kwargs.iter() {
            let key = key.extract::<String>()?;
            if key == "shape" {
                let dims = if let Ok(dims) = value.extract::<Vec<usize>>() {
                    dims
                } else {
                    vec![value.extract::<usize>()?]
                };
                shape = Some(Dimension::try_from_vec(&dims)?);
            } else if key == "dtype" {
                dtype = Some(DType::try_from_str(value.extract::<String>()?.as_str())?);
            } else {
                expr_kwargs.insert(key, convert_to_expr_node(py, &value, false)?);
            }
        }
    }
    let mut expr_args = Vec::new();
    for (index, arg) in args.iter().enumerate() {
        let static_argument = matches!(op, "zeros" | "ones") || (op == "reshape" && index == 1);
        expr_args.push(convert_to_expr_node(py, &arg, !static_argument)?);
    }
    make_expr_signal(op, expr_args, expr_kwargs, shape, dtype, size)
}

/// 返回全部已注册算子名的 JSON 数组（按字典序排序）。
#[pyfunction]
pub fn registered_ops_json() -> PyResult<String> {
    let mut names: Vec<String> = OP_REGISTRY
        .names()
        .into_iter()
        .map(str::to_string)
        .collect();
    names.sort();
    serde_json::to_string(&names).map_err(|err| {
        FlyRulerError::SerializationError {
            message: err.to_string(),
        }
        .into()
    })
}

/// Python 可见的算子规格。
#[pyclass]
#[derive(Clone)]
pub struct PyOpSpec {
    /// 算子名。
    #[pyo3(get)]
    pub name: String,
    /// lowering 方式：builtin / backend / alias。
    #[pyo3(get)]
    pub lowering: String,
    /// 后端算子名；builtin 与 alias 时为 None。
    #[pyo3(get)]
    pub backend_name: Option<String>,
}

#[pymethods]
impl PyOpSpec {
    /// 显示算子名、lowering 与 backend_name。
    fn __repr__(&self) -> String {
        format!(
            "PyOpSpec(name='{}', lowering='{}', backend_name={:?})",
            self.name, self.lowering, self.backend_name
        )
    }
}

/// 按名字查询算子规格；未注册时报 `InvalidOperation`。
#[pyfunction]
pub fn get_op_spec(name: &str) -> PyResult<PyOpSpec> {
    let registry = &*OP_REGISTRY;
    let spec = registry.get(name).ok_or_else(|| {
        PyErr::from(FlyRulerError::InvalidOperation {
            operation: name.to_string(),
        })
    })?;
    Ok(PyOpSpec {
        name: spec.name.to_string(),
        lowering: match spec.lowering {
            crate::ir::LoweringKind::Builtin => "builtin".to_string(),
            crate::ir::LoweringKind::Backend => "backend".to_string(),
            crate::ir::LoweringKind::Alias => "alias".to_string(),
        },
        backend_name: spec.backend_name.map(str::to_string),
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn managed_literal_metadata_does_not_depend_on_inline_values() {
        for marker in ["inline_array", "external_array"] {
            let node = json_to_expr_node(json!({
                "__flyruler_payload__": marker,
                "shape": [2, 1], "dtype": "bool", "asset_key": "constant"
            }));
            let ExprNode::Literal { shape, dtype, .. } = node else {
                panic!("expected literal");
            };
            assert_eq!(shape, Dimension::Matrix(2, 1));
            assert_eq!(dtype, DType::Bool);
        }
    }

    #[test]
    fn literal_shape_inference() {
        let node = json_to_expr_node(json!([[1.0, 2.0], [3.0, 4.0]]));
        match node {
            ExprNode::Literal { shape, dtype, .. } => {
                assert_eq!(shape, Dimension::Matrix(2, 2));
                assert_eq!(dtype, DType::Float);
            }
            _ => panic!("expected literal"),
        }
    }
}

/// 从结构化数学定义生成纯函数调用；不接收 Python callback。
#[pyfunction]
#[pyo3(signature = (call_json, *args))]
pub fn operator_call(
    py: Python<'_>,
    call_json: &str,
    args: &Bound<'_, PyTuple>,
) -> PyResult<PySignal> {
    let call: crate::ir::call::OperatorCall = serde_json::from_str(call_json)
        .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
    let size = operation_depth(
        &call.definition.id,
        args.iter()
            .map(|item| py_expression_depth(&item))
            .collect::<PyResult<Vec<_>>>()?,
    )?;
    let args = args
        .iter()
        .map(|arg| py_to_expr_node(py, &arg))
        .collect::<PyResult<Vec<_>>>()?;
    let meta = crate::ir::metadata::infer_call_meta(&call, &args).map_err(|error| {
        FlyRulerError::InvalidExpressionMetadata {
            operation: error.operation,
            message: error.reason,
        }
    })?;
    let id = next_expr_id();
    budget::allocate("call", 1, size.saturating_sub(1))?;
    Ok(PySignal {
        expression_depth: size,
        name: call.definition.id.clone(),
        path: String::new(),
        kind: SignalKind::Expr,
        dim: meta.dim,
        dtype: meta.dtype,
        unit: String::new(),
        description: String::new(),
        expr: Some(Arc::new(ExprNode::Expr {
            op: "call".into(),
            args,
            kwargs: HashMap::new(),
            shape: Some(meta.dim),
            dtype: Some(meta.dtype),
            expr_id: Some(id.clone()),
            call: Some(Box::new(call)),
        })),
        expr_id: Some(id),
        default_value: None,
        manifold: None,
    })
}
