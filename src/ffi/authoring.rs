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
use crate::ir::ops::OP_REGISTRY;
use crate::ir::{ExprNode, SystemIr};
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

fn infer_op_meta(
    op: &str,
    args: &[ExprNode],
    kwargs: &HashMap<String, ExprNode>,
) -> (Option<Dimension>, Option<DType>) {
    match op {
        "const" | "scalar" | "vector" | "matrix" => args
            .first()
            .and_then(expr_node_meta)
            .map_or((None, None), |(shape, dtype)| (Some(shape), Some(dtype))),
        "add" | "sub" | "mul" | "truediv" | "pow" | "max" | "min" | "clip" | "smooth_abs"
        | "smooth_positive" | "smooth_clip" | "regularized_divide" | "smooth_sqrt" | "where"
        | "if_else" | "greater_than" | "less_than" | "greater_equal" | "less_equal" => {
            infer_first_nonscalar_meta(args)
        }
        "neg" | "sin" | "cos" | "tan" | "asin" | "acos" | "atan" | "sinh" | "cosh" | "tanh"
        | "asinh" | "acosh" | "atanh" | "exp" | "log" | "log10" | "sqrt" | "abs" | "sign"
        | "ceil" | "floor" | "round" | "stop_gradient" | "ste" | "radians" | "degrees" => args
            .first()
            .and_then(expr_node_meta)
            .map_or((None, None), |(shape, dtype)| (Some(shape), Some(dtype))),
        "zeros" | "ones" => kwargs
            .get("shape")
            .or_else(|| args.first())
            .and_then(expr_node_literal_usize_vec)
            .and_then(|dims| Dimension::try_from_vec(&dims).ok())
            .map_or((None, Some(DType::Float)), |shape| {
                (Some(shape), Some(DType::Float))
            }),
        "zeros_like" | "ones_like" => args
            .first()
            .and_then(expr_node_meta)
            .map_or((None, Some(DType::Float)), |(shape, _)| {
                (Some(shape), Some(DType::Float))
            }),
        "eye" => args
            .first()
            .and_then(expr_node_literal_usize)
            .map_or((None, Some(DType::Float)), |n| {
                (Some(Dimension::Matrix(n, n)), Some(DType::Float))
            }),
        "reshape" => args
            .get(1)
            .and_then(expr_node_literal_usize_vec)
            .and_then(|dims| {
                Dimension::try_from_vec(&dims)
                    .ok()
                    .map(|shape| (Some(shape), args.first().and_then(expr_node_dtype)))
            })
            .unwrap_or((None, None)),
        "flatten" => args
            .first()
            .and_then(expr_node_meta)
            .map_or((None, None), |(shape, dtype)| {
                (Some(Dimension::Vector(shape.num_elements())), Some(dtype))
            }),
        "transpose" => {
            args.first()
                .and_then(expr_node_meta)
                .map_or((None, None), |(shape, dtype)| {
                    let shape = match shape {
                        Dimension::Matrix(rows, cols) => Dimension::Matrix(cols, rows),
                        other => other,
                    };
                    (Some(shape), Some(dtype))
                })
        }
        "matmul" => infer_matmul_meta(args),
        "dot" | "norm" | "smooth_norm" | "det" | "sum" | "mean" | "prod" | "max_reduce"
        | "min_reduce" => (Some(Dimension::Scalar()), Some(DType::Float)),
        "logic_and" | "logic_or" | "logic_not" => {
            let (shape, _) = infer_first_nonscalar_meta(args);
            (shape.or(Some(Dimension::Scalar())), Some(DType::Bool))
        }
        "argmax" | "argmin" => (Some(Dimension::Scalar()), Some(DType::Float)),
        "getitem" => {
            args.first()
                .and_then(expr_node_meta)
                .map(|(shape, dtype)| {
                    let index = args.get(1);
                    let slice_info = index.and_then(|idx| match idx {
                        ExprNode::Literal { value, .. } => value.as_object().and_then(|o| {
                            o.get("_type").and_then(|t| {
                                if t == "slice" {
                                    let start = o.get("start").and_then(|v| v.as_i64());
                                    let stop = o.get("stop").and_then(|v| v.as_i64());
                                    let step = o.get("step").and_then(|v| v.as_i64());
                                    Some((start, stop, step))
                                } else {
                                    None
                                }
                            })
                        }),
                        _ => None,
                    });
                    if let Some((start_opt, stop_opt, step_opt)) = slice_info {
                        // Approximate slice dimension: Matrix(r,c)[start:stop] → Matrix(r',c),
                        // Vector(n)[start:stop] → Vector(n').  For full precision we'd need
                        // the actual dimension value at authoring time, but when it's known
                        // as a constant we can compute it.
                        let step = step_opt.unwrap_or(1);
                        if step < 0 {
                            // Negative step — fall back, too complex
                            (Some(shape), Some(dtype))
                        } else {
                            // Positive step only
                            let new_shape = match shape {
                                Dimension::Matrix(rows, cols) => {
                                    let r_start = start_opt.unwrap_or(0) as usize;
                                    let r_stop = stop_opt.unwrap_or(rows as i64);
                                    let r_stop = if r_stop < 0 {
                                        rows as i64 + r_stop
                                    } else {
                                        r_stop
                                    };
                                    let new_rows = ((r_stop as isize - r_start as isize).max(0)
                                        as usize)
                                        .div_ceil(step as usize);
                                    if new_rows <= 1 {
                                        Dimension::Vector(cols)
                                    } else {
                                        Dimension::Matrix(new_rows, cols)
                                    }
                                }
                                Dimension::Vector(n) => {
                                    let n_start = start_opt.unwrap_or(0) as usize;
                                    let n_stop = stop_opt.unwrap_or(n as i64);
                                    let n_stop = if n_stop < 0 {
                                        n as i64 + n_stop
                                    } else {
                                        n_stop
                                    };
                                    let new_n = ((n_stop as isize - n_start as isize).max(0)
                                        as usize)
                                        .div_ceil(step as usize);
                                    if new_n <= 1 {
                                        Dimension::Scalar()
                                    } else {
                                        Dimension::Vector(new_n)
                                    }
                                }
                                Dimension::Scalar() => Dimension::Scalar(),
                            };
                            (Some(new_shape), Some(dtype))
                        }
                    } else {
                        // Integer index → dimension drops rank
                        let new_shape = match shape {
                            Dimension::Matrix(_, cols) => Dimension::Vector(cols),
                            Dimension::Vector(_) | Dimension::Scalar() => Dimension::Scalar(),
                        };
                        (Some(new_shape), Some(dtype))
                    }
                })
                .unwrap_or((None, None))
        }
        "concatenate" => {
            // args[0] is a List node.
            // Determine output: if all items share a consistent "column width",
            // promote to Matrix(total_rows, width).  A Vector(n) is treated as
            // Matrix(1, n) when mixed with Matrix items.
            // Otherwise fall back to Vector(total_elements).
            args.first()
                .and_then(|list_node| {
                    if let ExprNode::List { items } = list_node {
                        if items.is_empty() {
                            return Some((None, None));
                        }
                        // For each item, get (rows, cols) with Vector(N)→(1, N), Scalar→(1, 1)
                        let shapes: Vec<Option<(usize, usize)>> = items
                            .iter()
                            .map(|item| {
                                expr_node_meta(item).map(|(d, _)| match d {
                                    Dimension::Matrix(r, c) => (r, c),
                                    Dimension::Vector(n) => (1, n),
                                    Dimension::Scalar() => (1, 1),
                                })
                            })
                            .collect();
                        let first = shapes.first().and_then(|s| *s)?;
                        let (_, first_cols) = first;
                        // Check all items have the same cols
                        let all_same_cols = shapes
                            .iter()
                            .all(|s| s.map(|(_, c)| c == first_cols).unwrap_or(false));
                        if all_same_cols {
                            let total_rows: usize =
                                shapes.iter().filter_map(|s| s.map(|(r, _)| r)).sum();
                            if total_rows == 1 {
                                // Single row → Vector(first_cols)
                                let out = if first_cols == 1 {
                                    Dimension::Scalar()
                                } else {
                                    Dimension::Vector(first_cols)
                                };
                                Some((Some(out), args.first().and_then(expr_node_dtype)))
                            } else {
                                Some((
                                    Some(Dimension::Matrix(total_rows, first_cols)),
                                    args.first().and_then(expr_node_dtype),
                                ))
                            }
                        } else {
                            // Mismatched columns → flat Vector
                            let total: usize =
                                shapes.iter().filter_map(|s| s.map(|(r, c)| r * c)).sum();
                            Some((
                                Some(Dimension::Vector(total)),
                                args.first().and_then(expr_node_dtype),
                            ))
                        }
                    } else {
                        None
                    }
                })
                .unwrap_or((None, None))
        }
        "stack" => args
            .first()
            .and_then(|list_node| {
                if let ExprNode::List { items } = list_node {
                    let count = items.len();
                    let dim = items
                        .first()
                        .and_then(expr_node_meta)
                        .map(|(d, _)| d.num_elements())
                        .unwrap_or(0);
                    Some((
                        Some(Dimension::Matrix(count, dim)),
                        args.first().and_then(expr_node_dtype),
                    ))
                } else {
                    None
                }
            })
            .unwrap_or((None, None)),
        // shape ops: propagate first arg's shape/dtype
        "split" | "squeeze" | "unsqueeze" | "expand_dims" => {
            match args.first().and_then(expr_node_meta) {
                Some((shape, dtype)) => (Some(shape), Some(dtype)),
                None => (None, None),
            }
        }
        // indexing ops
        "get_at" => {
            // shape = shape of indices (2nd arg), dtype from x (1st arg)
            let dim = args.get(1).and_then(expr_node_meta).map(|(d, _)| d);
            let dtype = args
                .first()
                .and_then(expr_node_dtype)
                .unwrap_or(DType::Float);
            (dim, Some(dtype))
        }
        "update_at" | "add_at" => match args.first().and_then(expr_node_meta) {
            Some((shape, dtype)) => (Some(shape), Some(dtype)),
            None => (None, None),
        },
        _ => (None, None),
    }
}

fn expr_node_meta(node: &ExprNode) -> Option<(Dimension, DType)> {
    match node {
        ExprNode::Signal {
            dim,
            dtype,
            expr,
            signal_kind,
            ..
        } => {
            if signal_kind.is_physical() {
                Some((*dim, *dtype))
            } else {
                expr.as_deref()
                    .and_then(expr_node_meta)
                    .or(Some((*dim, *dtype)))
            }
        }
        ExprNode::Expr {
            op,
            args,
            kwargs,
            shape,
            dtype,
            ..
        } => {
            let (inferred_shape, inferred_dtype) = infer_op_meta(op, args, kwargs);
            Some((shape.or(inferred_shape)?, dtype.or(inferred_dtype)?))
        }
        ExprNode::Literal { shape, dtype, .. } => Some((*shape, *dtype)),
        ExprNode::List { items } => infer_list_meta(items),
        ExprNode::Resource { .. } => None,
    }
}

fn expr_node_dtype(node: &ExprNode) -> Option<DType> {
    expr_node_meta(node).map(|(_, dtype)| dtype)
}

fn infer_list_meta(items: &[ExprNode]) -> Option<(Dimension, DType)> {
    let len = items.len();
    let first = items.first()?;
    let (first_shape, first_dtype) = expr_node_meta(first)?;
    if items
        .iter()
        .skip(1)
        .any(|item| expr_node_meta(item).is_some_and(|(shape, _)| shape != first_shape))
    {
        return None;
    }
    let shape = match first_shape {
        Dimension::Scalar() => Dimension::try_from_vec(&[len]).ok()?,
        Dimension::Vector(cols) => Dimension::Matrix(len, cols),
        Dimension::Matrix(_, _) => return None,
    };
    let dtype = if items
        .iter()
        .all(|item| expr_node_dtype(item) == Some(DType::Bool))
    {
        DType::Bool
    } else {
        first_dtype
    };
    Some((shape, dtype))
}

fn infer_first_nonscalar_meta(args: &[ExprNode]) -> (Option<Dimension>, Option<DType>) {
    let mut first_meta = None;
    for arg in args {
        if let Some((shape, dtype)) = expr_node_meta(arg) {
            first_meta.get_or_insert((shape, dtype));
            if shape != Dimension::Scalar() {
                return (Some(shape), Some(dtype));
            }
        }
    }
    first_meta.map_or((None, None), |(shape, dtype)| (Some(shape), Some(dtype)))
}

fn infer_matmul_meta(args: &[ExprNode]) -> (Option<Dimension>, Option<DType>) {
    let lhs = args.first().and_then(expr_node_meta);
    let rhs = args.get(1).and_then(expr_node_meta);
    match (lhs, rhs) {
        (Some((Dimension::Matrix(rows, _), dtype)), Some((Dimension::Matrix(_, cols), _))) => {
            (Some(Dimension::Matrix(rows, cols)), Some(dtype))
        }
        (Some((Dimension::Matrix(rows, _), dtype)), Some((Dimension::Vector(_), _))) => {
            (Some(Dimension::Vector(rows)), Some(dtype))
        }
        (Some((Dimension::Vector(_), dtype)), Some((Dimension::Matrix(_, cols), _))) => {
            (Some(Dimension::Vector(cols)), Some(dtype))
        }
        (Some((Dimension::Vector(_), dtype)), Some((Dimension::Vector(_), _))) => {
            (Some(Dimension::Scalar()), Some(dtype))
        }
        (Some((shape, dtype)), None) | (None, Some((shape, dtype))) => (Some(shape), Some(dtype)),
        _ => (None, None),
    }
}

fn expr_node_literal_usize(node: &ExprNode) -> Option<usize> {
    match node {
        ExprNode::Literal { value, .. } => value.as_u64().map(|value| value as usize),
        ExprNode::Signal {
            expr: Some(inner), ..
        } => expr_node_literal_usize(inner),
        ExprNode::Expr { op, args, .. } if op == "const" => {
            args.first().and_then(expr_node_literal_usize)
        }
        _ => None,
    }
}

fn expr_node_literal_usize_vec(node: &ExprNode) -> Option<Vec<usize>> {
    match node {
        ExprNode::Literal { value, .. } => match value {
            Value::Array(items) => items
                .iter()
                .map(|item| item.as_u64().map(|value| value as usize))
                .collect(),
            _ => value.as_u64().map(|value| vec![value as usize]),
        },
        ExprNode::List { items } => items.iter().map(expr_node_literal_usize).collect(),
        ExprNode::Signal {
            expr: Some(inner), ..
        } => expr_node_literal_usize_vec(inner),
        ExprNode::Expr { op, args, .. } if op == "const" => {
            args.first().and_then(expr_node_literal_usize_vec)
        }
        _ => None,
    }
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
    let (inferred_shape, inferred_dtype) = infer_op_meta(op, &args, &kwargs);
    let resolved_shape = shape.or(inferred_shape);
    let resolved_dtype = dtype.or(inferred_dtype);
    let expr = ExprNode::Expr {
        op: op.to_string(),
        args,
        kwargs,
        shape: resolved_shape,
        dtype: resolved_dtype,
        expr_id: Some(expr_id.clone()),
    };
    Ok(PySignal {
        name: op.to_string(),
        path: String::new(),
        kind: SignalKind::Expr,
        dim: resolved_shape.unwrap_or_else(Dimension::Scalar),
        dtype: resolved_dtype.unwrap_or(DType::Float),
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
            vec![self.to_expr_node(), py_to_expr_node(py, index.bind(py))?],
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
        }
    }

    /// Construct a PyResource from parts (used by PyIrBuilder).
    pub(crate) fn from_parts(path: String, name: String, resource_kind: ResourceKind) -> Self {
        Self {
            path,
            name,
            resource_kind,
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
