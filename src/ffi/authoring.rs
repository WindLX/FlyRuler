//! Python authoring handles backed by Rust semantic IR.
//!
//! These classes are the first Rust-owned building blocks for declaration-time
//! IR. They intentionally do not execute backend math; they only construct
//! `ExprNode` trees that the Python runtime can later lower to NumPy/CasADi/JAX.

use std::collections::{HashMap, hash_map::DefaultHasher};
use std::hash::{Hash, Hasher};
use std::sync::atomic::{AtomicU64, Ordering};

use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList, PySlice, PyTuple};
use serde_json::{Map, Value, json};

use crate::error::FlyRulerError;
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
    let shape = infer_json_shape(&value);
    let dtype = infer_json_dtype(&value);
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

pub fn py_to_expr_node(py: Python<'_>, obj: &Bound<'_, PyAny>) -> PyResult<ExprNode> {
    if let Ok(signal) = obj.extract::<PyRef<'_, PySignal>>() {
        return Ok(signal.to_expr_node());
    }
    if let Ok(resource) = obj.extract::<PyRef<'_, PyResource>>() {
        return Ok(resource.to_expr_node());
    }

    if let Ok(list) = obj.cast::<PyList>() {
        let mut has_symbolic = false;
        let mut items = Vec::new();
        for item in list.iter() {
            let node = py_to_expr_node(py, &item)?;
            has_symbolic |= !matches!(node, ExprNode::Literal { .. });
            items.push(node);
        }
        if has_symbolic {
            return Ok(ExprNode::List { items });
        }
    }
    if let Ok(tuple) = obj.cast::<PyTuple>() {
        let mut has_symbolic = false;
        let mut items = Vec::new();
        for item in tuple.iter() {
            let node = py_to_expr_node(py, &item)?;
            has_symbolic |= !matches!(node, ExprNode::Literal { .. });
            items.push(node);
        }
        if has_symbolic {
            return Ok(ExprNode::List { items });
        }
    }

    Ok(json_to_expr_node(py_to_json_value(py, obj)?))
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
    Ok(ExprNode::Index { items })
}
fn make_expr_signal(
    op: &str,
    args: Vec<ExprNode>,
    kwargs: HashMap<String, ExprNode>,
    shape: Option<Dimension>,
    dtype: Option<DType>,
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
    let expr = ExprNode::Expr {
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
        expr: Some(Box::new(expr)),
        expr_id: Some(expr_id),
        default_value: None,
        manifold: None,
    })
}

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
    expr: Option<Box<ExprNode>>,
    expr_id: Option<String>,
    default_value: Option<Value>,
    manifold: Option<Manifold>,
}

#[pymethods]
impl PySignal {
    #[getter]
    fn name(&self) -> &str {
        &self.name
    }

    #[getter]
    pub fn path(&self) -> &str {
        &self.path
    }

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

    #[getter]
    fn dim(&self) -> Vec<usize> {
        self.dim.to_vec()
    }

    #[getter]
    fn dtype(&self) -> String {
        self.dtype.to_string()
    }

    #[getter]
    fn unit(&self) -> &str {
        &self.unit
    }

    #[getter]
    fn description(&self) -> &str {
        &self.description
    }

    #[getter]
    fn default_value(&self) -> Option<String> {
        self.default_value.as_ref().map(Value::to_string)
    }

    #[getter]
    fn manifold(&self) -> Option<String> {
        self.manifold.map(|m| m.to_string())
    }

    #[getter]
    #[allow(non_snake_case)]
    fn T(&self) -> PyResult<Self> {
        make_expr_signal(
            "transpose",
            vec![self.to_expr_node()],
            HashMap::new(),
            None,
            None,
        )
    }

    fn to_expr_json(&self) -> PyResult<String> {
        serde_json::to_string(&self.to_expr_node()).map_err(|err| {
            PyErr::from(FlyRulerError::SerializationError {
                message: err.to_string(),
            })
        })
    }

    fn to_expr_dict<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        let value = serde_json::to_string(&self.to_expr_node()).map_err(|err| {
            PyErr::from(FlyRulerError::SerializationError {
                message: err.to_string(),
            })
        })?;
        let json_mod = py.import("json")?;
        json_mod.call_method1("loads", (value,))
    }

    fn __repr__(&self) -> String {
        if self.path.is_empty() {
            format!("Signal(<expr {}>)", self.name)
        } else {
            format!("Signal({})", self.path)
        }
    }

    fn __hash__(&self) -> u64 {
        let mut hasher = DefaultHasher::new();
        if self.path.is_empty() {
            self.expr_id.hash(&mut hasher);
        } else {
            self.path.hash(&mut hasher);
        }
        hasher.finish()
    }

    fn __bool__(&self) -> PyResult<bool> {
        Err(FlyRulerError::TypeConversionError {
            message:
                "Signal cannot be used as a Python boolean. Use fr.math.where or fr.math.if_else."
                    .into(),
        }
        .into())
    }

    fn __add__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        self.binary(py, "add", other, false)
    }

    fn __radd__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        self.binary(py, "add", other, true)
    }

    fn __sub__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        self.binary(py, "sub", other, false)
    }

    fn __rsub__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        self.binary(py, "sub", other, true)
    }

    fn __mul__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        self.binary(py, "mul", other, false)
    }

    fn __rmul__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        self.binary(py, "mul", other, true)
    }

    fn __truediv__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        self.binary(py, "truediv", other, false)
    }

    fn __rtruediv__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        self.binary(py, "truediv", other, true)
    }

    fn __matmul__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        self.binary(py, "matmul", other, false)
    }

    fn __rmatmul__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        self.binary(py, "matmul", other, true)
    }

    fn __pow__(
        &self,
        py: Python<'_>,
        other: Py<PyAny>,
        _modulo: Option<Py<PyAny>>,
    ) -> PyResult<Self> {
        self.binary(py, "pow", other, false)
    }

    fn __rpow__(
        &self,
        py: Python<'_>,
        other: Py<PyAny>,
        _modulo: Option<Py<PyAny>>,
    ) -> PyResult<Self> {
        self.binary(py, "pow", other, true)
    }

    fn __neg__(&self) -> PyResult<Self> {
        make_expr_signal("neg", vec![self.to_expr_node()], HashMap::new(), None, None)
    }

    fn __getitem__(&self, py: Python<'_>, index: Py<PyAny>) -> PyResult<Self> {
        make_expr_signal(
            "getitem",
            vec![self.to_expr_node(), py_to_index_node(index.bind(py))?],
            HashMap::new(),
            None,
            None,
        )
    }

    // ---- Comparison operators ----
    fn __gt__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        self.binary(py, "greater_than", other, false)
    }
    fn __lt__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        self.binary(py, "less_than", other, false)
    }
    fn __ge__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        self.binary(py, "greater_equal", other, false)
    }
    fn __le__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        self.binary(py, "less_equal", other, false)
    }

    /// `src >> dst` — sugar for `fr.connect(src, dst)`.
    /// Returns `dst` itself so chaining is possible:
    /// `a >> b.u >> c.u` means connect(a, b.u) then connect(b.u, c.u).
    fn __rshift__(&self, py: Python<'_>, other: Py<PyAny>) -> PyResult<Self> {
        use crate::ffi::builder::fr_connect;
        let dst = other.bind(py).extract::<PySignal>()?;
        fr_connect(py, self.clone(), dst.clone())?;
        Ok(dst)
    }
}

impl PySignal {
    pub(crate) fn to_expr_node(&self) -> ExprNode {
        ExprNode::Signal {
            name: self.name.clone(),
            path: self.path.clone(),
            signal_kind: self.kind,
            dim: self.dim,
            dtype: self.dtype,
            unit: self.unit.clone(),
            description: self.description.clone(),
            expr: self.expr.clone(),
            expr_id: self.expr_id.clone(),
        }
    }

    pub(crate) fn dimension(&self) -> Dimension {
        self.dim
    }

    pub(crate) fn dtype_value(&self) -> DType {
        self.dtype
    }

    pub(crate) fn manifold_value(&self) -> Option<Manifold> {
        self.manifold
    }

    /// Construct a PySignal from its constituent parts (used by PyIrBuilder).
    #[allow(clippy::too_many_arguments)]
    pub(crate) fn from_parts(
        name: String,
        path: String,
        kind: SignalKind,
        dim: Dimension,
        dtype: DType,
        unit: String,
        description: String,
        expr: Option<Box<ExprNode>>,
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
            expr,
            expr_id,
            manifold,
            default_value,
        }
    }

    fn binary(&self, py: Python<'_>, op: &str, other: Py<PyAny>, reversed: bool) -> PyResult<Self> {
        let rhs = py_to_expr_node(py, other.bind(py))?;
        let mut args = vec![self.to_expr_node(), rhs];
        if reversed {
            args.swap(0, 1);
        }
        make_expr_signal(op, args, HashMap::new(), None, None)
    }
}

#[pyclass(name = "PyResource")]
#[derive(Clone)]
pub struct PyResource {
    path: String,
    name: String,
    resource_kind: ResourceKind,
    output_dim: Option<Dimension>,
}

#[pymethods]
impl PyResource {
    #[getter]
    fn path(&self) -> &str {
        &self.path
    }

    #[getter]
    fn name(&self) -> &str {
        &self.name
    }

    #[getter]
    fn kind(&self) -> String {
        self.resource_kind.to_string()
    }

    fn to_expr_json(&self) -> PyResult<String> {
        serde_json::to_string(&self.to_expr_node()).map_err(|err| {
            FlyRulerError::SerializationError {
                message: err.to_string(),
            }
            .into()
        })
    }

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
        let mut args = Vec::new();
        for coord in coords.iter() {
            args.push(py_to_expr_node(py, &coord)?);
        }
        let mut kw = HashMap::new();
        kw.insert("resource".to_string(), self.to_expr_node());
        make_expr_signal("resource_call", args, kw, None, None)
    }

    fn __repr__(&self) -> String {
        format!("Resource({})", self.path)
    }
}

impl PyResource {
    pub(crate) fn to_expr_node(&self) -> ExprNode {
        ExprNode::Resource {
            path: self.path.clone(),
            name: self.name.clone(),
            resource_kind: self.resource_kind,
            output_dim: self.output_dim,
        }
    }

    /// Construct a PyResource from parts (used by PyIrBuilder).
    pub(crate) fn from_parts(
        path: String,
        name: String,
        resource_kind: ResourceKind,
        output_dim: Option<Dimension>,
    ) -> Self {
        Self {
            path,
            name,
            resource_kind,
            output_dim,
        }
    }
}

#[pyclass(name = "PyBlockHandle")]
#[derive(Clone)]
pub struct PyBlockHandle {
    path: String,
    signals: HashMap<String, PySignal>,
}

impl PyBlockHandle {
    /// Create a handle with pre-populated signals (used by PyIrBuilder).
    pub fn with_signals(path: String, signals: HashMap<String, PySignal>) -> Self {
        Self { path, signals }
    }
}

#[pymethods]
impl PyBlockHandle {
    #[getter]
    fn path(&self) -> &str {
        &self.path
    }

    fn __getitem__(&self, name: &str) -> PyResult<PySignal> {
        self.signals.get(name).cloned().ok_or_else(|| {
            FlyRulerError::SignalNotFound {
                name: name.to_string(),
                location: format!("block '{}'", self.path),
            }
            .into()
        })
    }

    fn __getattr__(&self, name: &str) -> PyResult<PySignal> {
        self.__getitem__(name)
    }

    fn __repr__(&self) -> String {
        format!("BlockHandle({})", self.path)
    }
}

/// Handle returned by ``PyIrBuilder.end_subsystem()``.
///
/// Provides attribute access to the subsystem's exposed ports (those declared
/// via ``fr.export()`` / ``builder.add_system_output()``).  Internally the
/// ports are populated from the completed subsystem IR's ``system_outputs``
/// list at the time ``end_subsystem`` is called, so they are always available.
#[pyclass]
#[derive(Clone)]
pub struct PySubsystemHandle {
    path: String,
    name: String,
    ports: HashMap<String, PySignal>,
}

impl PySubsystemHandle {
    pub fn new(path: String, name: String, ports: HashMap<String, PySignal>) -> Self {
        Self { path, name, ports }
    }
}

#[pymethods]
impl PySubsystemHandle {
    #[getter]
    fn path(&self) -> &str {
        &self.path
    }

    #[getter]
    fn name(&self) -> &str {
        &self.name
    }

    fn __getitem__(&self, port_name: &str) -> PyResult<PySignal> {
        self.ports.get(port_name).cloned().ok_or_else(|| {
            FlyRulerError::SignalNotFound {
                name: port_name.to_string(),
                location: format!("subsystem '{}' ({})", self.name, self.path),
            }
            .into()
        })
    }

    fn __getattr__(&self, port_name: &str) -> PyResult<PySignal> {
        self.__getitem__(port_name)
    }

    fn __repr__(&self) -> String {
        format!(
            "SubsystemHandle(path='{}', ports={:?})",
            self.path,
            self.ports.keys().collect::<Vec<_>>()
        )
    }
}

#[pyclass(name = "PySystemIr")]
#[derive(Clone)]
pub struct PySystemIr {
    ir: SystemIr,
    original_json: Option<String>,
}

#[pymethods]
impl PySystemIr {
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

    #[getter]
    fn name(&self) -> &str {
        &self.ir.name
    }

    #[getter]
    fn block_count(&self) -> usize {
        self.ir.blocks.len()
    }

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

    /// Build a normalized schema dict directly (bypassing JSON round-trip).
    #[pyo3(signature = (*, include_exprs=true))]
    fn _artifact_schema<'py>(
        &self,
        py: Python<'py>,
        include_exprs: bool,
    ) -> PyResult<Bound<'py, PyDict>> {
        crate::ffi::utils::system_ir_to_artifact_schema(&self.ir, py, include_exprs)
    }

    fn __repr__(&self) -> String {
        format!(
            "SystemIR(name='{}', blocks={})",
            self.ir.name,
            self.ir.blocks.len()
        )
    }
}

impl PySystemIr {
    /// Construct a PySystemIr from a built SystemIr (used by PyIrBuilder).
    pub(crate) fn from_ir(ir: SystemIr) -> Self {
        Self {
            ir,
            original_json: None,
        }
    }
}

#[pyfunction(name = "expr")]
#[pyo3(signature = (op, *args, **kwargs))]
pub fn expr_py(
    py: Python<'_>,
    op: &str,
    args: &Bound<'_, PyTuple>,
    kwargs: Option<&Bound<'_, PyDict>>,
) -> PyResult<PySignal> {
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
                expr_kwargs.insert(key, py_to_expr_node(py, &value)?);
            }
        }
    }
    let mut expr_args = Vec::new();
    for arg in args.iter() {
        expr_args.push(py_to_expr_node(py, &arg)?);
    }
    make_expr_signal(op, expr_args, expr_kwargs, shape, dtype)
}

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

/// Python-facing operation specification.
#[pyclass]
#[derive(Clone)]
pub struct PyOpSpec {
    #[pyo3(get)]
    pub name: String,
    #[pyo3(get)]
    pub lowering: String,
    #[pyo3(get)]
    pub backend_name: Option<String>,
}

#[pymethods]
impl PyOpSpec {
    fn __repr__(&self) -> String {
        format!(
            "PyOpSpec(name='{}', lowering='{}', backend_name={:?})",
            self.name, self.lowering, self.backend_name
        )
    }
}

/// Look up an op spec by name.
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
