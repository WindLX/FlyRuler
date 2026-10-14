//! Rust 类型到 Python 对象的转换工具。
//!
//! 集中处理跨 Rust/Python 边界的 serde_json→PyObject、ExprNode→PyDict 以及
//! 维度/类型转换，供 `compiled.rs`、`builder.rs` 等需要向 Python 暴露 schema
//! 或调试数据的 FFI 模块复用。

use std::collections::HashMap;

use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList};

use crate::{
    compiler::{layout::EffectLayout, plan::SlicePlan},
    ffi::runtime::{PyVariableRefPlan, PyVariableSpacePlan},
    ir::{ExprNode, IndexItem, PortDecl, PortIr, SystemIr},
    model::path::{BLOCK_SEPARATOR, port_name, qualified_name, split_port_path},
};

// ---------------------------------------------------------------------------
// String helpers (used by build_variable_space_plan)
// ---------------------------------------------------------------------------

/// 取变量路径的最后一段作为短名，优先按端口路径解析。
pub fn short_variable_name(path: &str) -> String {
    if let Some((_, name)) = split_port_path(path) {
        name.to_string()
    } else {
        path.rsplit_once(BLOCK_SEPARATOR)
            .map(|(_, n)| n)
            .unwrap_or(path)
            .to_string()
    }
}

/// 返回带块限定的变量全名。
pub fn qualified_variable_name(path: &str) -> String {
    qualified_name(path)
}

/// 从端口路径取出端口在块内的局部名。
pub fn local_name_from_path(path: &str) -> String {
    port_name(path).to_string()
}

// ---------------------------------------------------------------------------
// serde_json::Value → PyObject
// ---------------------------------------------------------------------------

/// 把 `serde_json::Value` 递归转换为 Python 对象。
pub fn serde_json_to_py(value: &serde_json::Value, py: Python<'_>) -> PyResult<Py<PyAny>> {
    match value {
        serde_json::Value::Null => Ok(py.None()),
        serde_json::Value::Bool(b) => Ok(pyo3::types::PyBool::new(py, *b)
            .to_owned()
            .into_any()
            .unbind()),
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

// ---------------------------------------------------------------------------
// ExprNode → Python dict (bypassing JSON)
// ---------------------------------------------------------------------------

/// 把 `ExprNode` 表达式树递归转换为带 `kind` 标记的 Python 字典。
pub fn expr_node_to_py(node: &ExprNode, py: Python<'_>) -> PyResult<Py<PyAny>> {
    let dict = PyDict::new(py);
    match node {
        ExprNode::List { items } => {
            dict.set_item("kind", "list")?;
            let py_items_vals: Vec<Py<PyAny>> = items
                .iter()
                .map(|item| expr_node_to_py(item, py))
                .collect::<Result<_, _>>()?;
            let py_items = pyo3::types::PyList::new(py, &py_items_vals)?;
            dict.set_item("items", py_items)?;
        }
        ExprNode::Index { items } => {
            dict.set_item("kind", "index")?;
            let py_items = pyo3::types::PyList::empty(py);
            for item in items {
                let selector = PyDict::new(py);
                match item {
                    IndexItem::Integer { value } => {
                        selector.set_item("kind", "integer")?;
                        selector.set_item("value", value)?;
                    }
                    IndexItem::Slice { start, stop, step } => {
                        selector.set_item("kind", "slice")?;
                        selector.set_item("start", start)?;
                        selector.set_item("stop", stop)?;
                        selector.set_item("step", step)?;
                    }
                }
                py_items.append(selector)?;
            }
            dict.set_item("items", py_items)?;
        }
        ExprNode::Expr {
            call,
            op,
            args,
            kwargs,
            shape,
            dtype,
            expr_id,
        } => {
            dict.set_item("kind", "expr")?;
            dict.set_item("op", op)?;
            if let Some(call) = call {
                dict.set_item(
                    "call",
                    serde_json_to_py(
                        &serde_json::to_value(call).map_err(|error| {
                            pyo3::exceptions::PyValueError::new_err(error.to_string())
                        })?,
                        py,
                    )?,
                )?;
            }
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
                dict.set_item("dtype", dt.to_string())?;
            }
            if let Some(id) = expr_id {
                dict.set_item("expr_id", id)?;
            }
        }
        ExprNode::Signal {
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
            dict.set_item("signal_kind", signal_kind.to_string())?;
            dict.set_item("dim", dim.to_vec())?;
            dict.set_item("dtype", dtype.to_string())?;
            dict.set_item("unit", unit)?;
            dict.set_item("description", description)?;
            if let Some(e) = expr {
                dict.set_item("expr", expr_node_to_py(e, py)?)?;
            }
            if let Some(id) = expr_id {
                dict.set_item("expr_id", id)?;
            }
        }
        ExprNode::Literal {
            dtype,
            shape,
            value,
        } => {
            dict.set_item("kind", "literal")?;
            dict.set_item("dtype", dtype.to_string())?;
            dict.set_item("shape", shape.to_vec())?;
            dict.set_item("value", serde_json_to_py(value, py)?)?;
        }
        ExprNode::Resource {
            path,
            name,
            resource_kind,
            output_dim,
        } => {
            dict.set_item("kind", "resource")?;
            dict.set_item("path", path)?;
            dict.set_item("name", name)?;
            dict.set_item("resource_kind", resource_kind.to_string())?;
            if let Some(dim) = output_dim {
                dict.set_item("output_dim", dim.to_vec())?;
            }
        }
    }
    Ok(dict.into())
}

// ---------------------------------------------------------------------------
// PortDecl / PortIr → Python dict
// ---------------------------------------------------------------------------

/// 把 `PortDecl` 声明转成 Python 字典，SO(3) 流形额外给出表示形式。
pub fn port_decl_to_py_dict<'a>(port: &PortDecl, py: Python<'a>) -> PyResult<Bound<'a, PyDict>> {
    let dict = PyDict::new(py);
    dict.set_item("name", &port.name)?;
    dict.set_item("path", &port.path)?;
    dict.set_item("dim", port.dim.to_vec())?;
    dict.set_item("dtype", port.dtype.to_string())?;
    dict.set_item("kind", port.kind.to_string())?;
    dict.set_item("description", &port.description)?;
    dict.set_item("unit", &port.unit)?;
    if let Some(ref val) = port.default_value {
        dict.set_item("default_value", serde_json_to_py(val, py)?)?;
    }
    if let Some(man) = port.manifold {
        dict.set_item("manifold", man.to_string())?;
        if man == crate::model::types::Manifold::SO3 {
            dict.set_item(
                "representation",
                man.try_get_so3_representation(port.dim)?.to_string(),
            )?;
        }
    }
    Ok(dict)
}

/// 把 `PortIr` 转成 Python 字典，SO(3) 流形额外给出表示形式。
pub fn port_ir_to_py_dict<'a>(port: &PortIr, py: Python<'a>) -> PyResult<Bound<'a, PyDict>> {
    let dict = PyDict::new(py);
    dict.set_item("name", &port.name)?;
    dict.set_item("path", &port.path)?;
    dict.set_item("dim", port.dim.to_vec())?;
    dict.set_item("dtype", port.dtype.to_string())?;
    dict.set_item("description", &port.description)?;
    dict.set_item("unit", &port.unit)?;
    if let Some(ref kind) = port.signal_kind {
        dict.set_item("signal_kind", kind.to_string())?;
    }
    if let Some(ref val) = port.default_value {
        dict.set_item("default_value", serde_json_to_py(val, py)?)?;
    }
    if let Some(man) = port.manifold {
        dict.set_item("manifold", man.to_string())?;
        if man == crate::model::types::Manifold::SO3 {
            dict.set_item(
                "representation",
                man.try_get_so3_representation(port.dim)?.to_string(),
            )?;
        }
    }
    Ok(dict)
}

/// 把端口名到 `PortDecl` 的映射整体转成 Python 字典。
pub fn port_decls_to_py_dict<'a>(
    ports: &HashMap<String, PortDecl>,
    py: Python<'a>,
) -> PyResult<Bound<'a, PyDict>> {
    let dict = PyDict::new(py);
    for (name, port) in ports {
        dict.set_item(name, port_decl_to_py_dict(port, py)?)?;
    }
    Ok(dict)
}

/// 把表达式名到 `ExprNode` 的映射整体转成 Python 字典。
pub fn expr_nodes_to_py_dict<'a>(
    nodes: &HashMap<String, ExprNode>,
    py: Python<'a>,
) -> PyResult<Bound<'a, PyDict>> {
    let dict = PyDict::new(py);
    for (name, node) in nodes {
        dict.set_item(name, expr_node_to_py(node, py)?)?;
    }
    Ok(dict)
}

// ---------------------------------------------------------------------------
// SystemIr → schema dict (for Python serializers, bypassing JSON)
// ---------------------------------------------------------------------------

/// 由切片计划与端口元数据构造 `PyVariableSpacePlan`；短名冲突时改用限定名，
/// 并附带默认值、单位与 SO(3) 表示形式。
pub fn build_variable_space_plan(
    _py: Python<'_>,
    kind: &str,
    plan: &SlicePlan,
    port_metadata: &HashMap<String, PortIr>,
    param_defaults: &HashMap<String, serde_json::Value>,
) -> PyResult<PyVariableSpacePlan> {
    let paths: Vec<String> = plan.keys().into_iter().map(str::to_string).collect();
    let auto_names: HashMap<String, String> = paths
        .iter()
        .map(|path| (path.clone(), short_variable_name(path)))
        .collect();

    let mut counts: HashMap<String, usize> = HashMap::new();
    for name in auto_names.values() {
        *counts.entry(name.clone()).or_insert(0) += 1;
    }

    let refs = plan
        .iter()
        .map(|(start, dim, path)| {
            let short = auto_names
                .get(path)
                .cloned()
                .unwrap_or_else(|| short_variable_name(path));
            let name = if counts.get(&short).copied().unwrap_or(0) > 1 {
                qualified_variable_name(path)
            } else {
                short
            };
            let meta = port_metadata.get(path);
            let default_value = param_defaults
                .get(path)
                .or_else(|| meta.and_then(|item| item.default_value.as_ref()))
                .map(serde_json::Value::to_string);
            let representation = match meta.and_then(|item| item.manifold.map(|m| (item, m))) {
                Some((item, crate::model::types::Manifold::SO3)) => Some(
                    crate::model::types::Manifold::SO3
                        .try_get_so3_representation(item.dim)?
                        .to_string(),
                ),
                _ => None,
            };
            Ok(PyVariableRefPlan {
                name,
                path: path.to_string(),
                kind: kind.to_string(),
                dim: dim.to_vec(),
                unit: meta.map(|item| item.unit.clone()).unwrap_or_default(),
                description: meta
                    .map(|item| item.description.clone())
                    .unwrap_or_default(),
                start,
                size: dim.num_elements(),
                default_value,
                manifold: meta
                    .and_then(|item| item.manifold)
                    .map(|manifold| manifold.to_string()),
                representation,
            })
        })
        .collect::<PyResult<Vec<_>>>()?;

    Ok(PyVariableSpacePlan::new(kind, refs, plan.total_size()))
}

/// 由效果布局构造 `PyVariableSpacePlan`，变量名按与状态空间相同的重名规则处理。
pub fn build_effect_space_plan(kind: &str, effect_layout: &EffectLayout) -> PyVariableSpacePlan {
    let paths: Vec<String> = effect_layout
        .iter()
        .map(|(path, _, _)| path.to_string())
        .collect();
    let auto_names: HashMap<String, String> = paths
        .iter()
        .map(|path| (path.clone(), short_variable_name(path)))
        .collect();
    let mut counts: HashMap<String, usize> = HashMap::new();
    for name in auto_names.values() {
        *counts.entry(name.clone()).or_insert(0) += 1;
    }

    let refs = effect_layout
        .iter()
        .map(|(path, start, dim)| {
            let short = auto_names
                .get(path)
                .cloned()
                .unwrap_or_else(|| short_variable_name(path));
            let name = if counts.get(&short).copied().unwrap_or(0) > 1 {
                qualified_variable_name(path)
            } else {
                short
            };
            PyVariableRefPlan {
                name,
                path: path.to_string(),
                kind: kind.to_string(),
                dim: dim.to_vec(),
                unit: String::new(),
                description: String::new(),
                start,
                size: dim.num_elements(),
                default_value: None,
                manifold: None,
                representation: None,
            }
        })
        .collect();

    PyVariableSpacePlan::new(kind, refs, effect_layout.total_size())
}

/// 把 `SystemIr` 递归转成 artifact schema 字典；`include_exprs` 控制是否内联表达式，
/// 子系统按稳定名字排序以保证跨进程的 content-addressed key 一致。
pub fn system_ir_to_artifact_schema<'a>(
    ir: &SystemIr,
    py: Python<'a>,
    include_exprs: bool,
) -> PyResult<Bound<'a, PyDict>> {
    let dict = PyDict::new(py);
    dict.set_item("schema", &ir.schema_)?;
    dict.set_item("name", &ir.name)?;
    dict.set_item("description", &ir.description)?;

    let blocks = PyDict::new(py);
    for (path, blk) in &ir.blocks {
        let b = PyDict::new(py);
        b.set_item("key", &blk.name)?;
        b.set_item("type_id", &blk.type_id)?;
        b.set_item("description", &blk.description)?;
        let cfg = if blk.config.is_null()
            || blk.config == serde_json::Value::Object(serde_json::Map::new())
        {
            PyDict::new(py).into_any().unbind()
        } else {
            serde_json_to_py(&blk.config, py)?
        };
        b.set_item("config", cfg)?;
        b.set_item("inputs", port_decls_to_py_dict(&blk.inputs, py)?)?;
        b.set_item("outputs", port_decls_to_py_dict(&blk.outputs, py)?)?;
        b.set_item("states", port_decls_to_py_dict(&blk.states, py)?)?;
        b.set_item(
            "discrete_states",
            port_decls_to_py_dict(&blk.discrete_states, py)?,
        )?;
        b.set_item("params", port_decls_to_py_dict(&blk.params, py)?)?;
        b.set_item(
            "effect_output_paths",
            serde_json_to_py(
                &serde_json::to_value(&blk.effect_output_paths).map_err(|error| {
                    PyErr::from(crate::error::FlyRulerError::SerializationError {
                        message: error.to_string(),
                    })
                })?,
                py,
            )?,
        )?;
        if include_exprs {
            b.set_item(
                "output_exprs",
                expr_nodes_to_py_dict(&blk.output_exprs, py)?,
            )?;
            b.set_item("dynamics", expr_nodes_to_py_dict(&blk.dynamics, py)?)?;
            b.set_item("next_step", expr_nodes_to_py_dict(&blk.next_step, py)?)?;
            b.set_item("constraints", expr_nodes_to_py_dict(&blk.constraints, py)?)?;
            b.set_item("effects", expr_nodes_to_py_dict(&blk.effects, py)?)?;
        } else {
            b.set_item("output_exprs", PyDict::new(py))?;
            b.set_item("dynamics", PyDict::new(py))?;
            b.set_item("next_step", PyDict::new(py))?;
            b.set_item("constraints", PyDict::new(py))?;
            b.set_item("effects", PyDict::new(py))?;
        }
        if let Some(request) = &blk.jacobian {
            let value = serde_json::to_value(request).map_err(|error| {
                PyErr::from(crate::error::FlyRulerError::SerializationError {
                    message: error.to_string(),
                })
            })?;
            b.set_item("jacobian", serde_json_to_py(&value, py)?)?;
        }
        blocks.set_item(path, b)?;
    }
    dict.set_item("blocks", blocks)?;

    let connections = pyo3::types::PyList::empty(py);
    for conn in &ir.connections {
        let c = PyDict::new(py);
        c.set_item("src", &conn.src)?;
        c.set_item("dst", &conn.dst)?;
        connections.append(c)?;
    }
    dict.set_item("connections", connections)?;

    let sys_inputs = pyo3::types::PyList::empty(py);
    for p in &ir.system_inputs {
        sys_inputs.append(port_ir_to_py_dict(p, py)?)?;
    }
    dict.set_item("system_inputs", sys_inputs)?;

    let sys_outputs = pyo3::types::PyList::empty(py);
    for p in &ir.system_outputs {
        sys_outputs.append(port_ir_to_py_dict(p, py)?)?;
    }
    dict.set_item("system_outputs", sys_outputs)?;

    let resources = PyDict::new(py);
    for (path, res) in &ir.resources {
        let r = PyDict::new(py);
        r.set_item("path", &res.path)?;
        r.set_item("name", &res.name)?;
        r.set_item("kind", res.kind.to_string().to_lowercase())?;
        r.set_item("data", serde_json_to_py(&res.data, py)?)?;
        let input_dims = pyo3::types::PyList::empty(py);
        for dim in &res.input_dims {
            input_dims.append(dim.to_vec().into_pyobject(py)?.into_any().unbind())?;
        }
        r.set_item("input_dims", input_dims)?;
        if let Some(od) = res.output_dim {
            r.set_item(
                "output_dim",
                od.to_vec().into_pyobject(py)?.into_any().unbind(),
            )?;
        } else {
            r.set_item("output_dim", py.None())?;
        }
        if let Some(vs) = res.value_shape {
            r.set_item(
                "value_shape",
                vs.to_vec().into_pyobject(py)?.into_any().unbind(),
            )?;
        } else {
            r.set_item("value_shape", py.None())?;
        }
        if let Some(gs) = res.grid_shape {
            r.set_item(
                "grid_shape",
                gs.to_vec().into_pyobject(py)?.into_any().unbind(),
            )?;
        } else {
            r.set_item("grid_shape", py.None())?;
        }
        if let Some(ref method) = res.method {
            r.set_item("method", method)?;
        } else {
            r.set_item("method", "linear")?;
        }
        if let Some(n_out) = res.n_out {
            r.set_item("n_out", n_out)?;
        } else {
            r.set_item("n_out", py.None())?;
        }
        if let Some(os) = res.output_shape {
            r.set_item(
                "output_shape",
                os.to_vec().into_pyobject(py)?.into_any().unbind(),
            )?;
        } else {
            r.set_item("output_shape", py.None())?;
        }
        resources.set_item(path, r)?;
    }
    dict.set_item("resources", resources)?;

    // ``subsystems`` is part of the content-addressed SystemIR schema, but the
    // Rust owner is a HashMap with a process-random iteration seed.  Unlike
    // blocks/resources, subsystems are represented as a JSON list for Graph
    // compatibility, so JSON ``sort_keys`` cannot canonicalize their order.
    // Sort by the stable subsystem name before producing that list; otherwise
    // an identical model can receive a different system key in a new process.
    let subsystems = pyo3::types::PyList::empty(py);
    let mut subsystem_names: Vec<&String> = ir.subsystems.keys().collect();
    subsystem_names.sort();
    for name in subsystem_names {
        let sub_ir = &ir.subsystems[name];
        subsystems.append(
            system_ir_to_artifact_schema(sub_ir, py, include_exprs)?
                .into_any()
                .unbind(),
        )?;
    }
    dict.set_item("subsystems", subsystems)?;

    Ok(dict)
}

/// 原位规范化新导出的 artifact schema，不更改 IR 或调试 schema。
/// 移除会话 ID 并保持 Python payload 摘要的精确拼写；标量无需跨边界重建。
/// 输入由本模块导出，只包含 dict/list/JSON 标量。
pub fn canonicalize_artifact_schema(value: &Bound<'_, PyAny>) -> PyResult<()> {
    if let Ok(dict) = value.cast::<PyDict>() {
        if dict.contains("expr_id")? {
            dict.del_item("expr_id")?;
        }
        if let Some(marker) = dict.get_item("__flyruler_payload__")?
            && marker.eq("external_array")?
        {
            let dtype = dict
                .get_item("dtype")?
                .ok_or_else(|| pyo3::exceptions::PyKeyError::new_err("dtype"))?;
            let shape = dict
                .get_item("shape")?
                .ok_or_else(|| pyo3::exceptions::PyKeyError::new_err("shape"))?;
            let asset_key = dict
                .get_item("asset_key")?
                .ok_or_else(|| pyo3::exceptions::PyKeyError::new_err("asset_key"))?;
            dict.set_item(
                "summary",
                format!(
                    "external array {}{} -> assets:{}",
                    dtype.str()?,
                    shape.str()?,
                    asset_key.str()?
                ),
            )?;
        }
        for (_, item) in dict.iter() {
            canonicalize_artifact_schema(&item)?;
        }
    } else if let Ok(list) = value.cast::<PyList>() {
        for item in list.iter() {
            canonicalize_artifact_schema(&item)?;
        }
    }
    Ok(())
}
