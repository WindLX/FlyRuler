//! 块接口元数据的 Python FFI 包装。
//!
//! 用类型化的 PyO3 包装类替代 Python 侧的 Pydantic `BlockInterface`：
//! `PyBlockInterface` 持有各端口的 `PyPortSpec`，把 `crate::ir::interface`
//! 中的规格展平成 Python 可读字段。

use std::collections::HashMap;

use pyo3::prelude::*;

use crate::ir::interface::{
    BlockInterface, DiscreteStateSpec, InputSpec, OutputSpec, ParamSpec, StateSpec,
};
use crate::model::OutputSource;

/// Python 可见的端口规格。
#[pyclass]
#[derive(Clone)]
pub struct PyPortSpec {
    /// 端口名（块内局部名）。
    #[pyo3(get)]
    pub name: String,
    /// 端口维度，如 `[3]` 表示长度为 3 的向量。
    #[pyo3(get)]
    pub dim: Vec<usize>,
    /// 端口数据类型名。
    #[pyo3(get)]
    pub dtype: String,
    /// 端口物理单位。
    #[pyo3(get)]
    pub unit: String,
    /// 端口用途说明。
    #[pyo3(get)]
    pub description: String,
    /// 状态端口所在流形名，非状态端口为 `None`。
    #[pyo3(get)]
    pub manifold: Option<String>,
    /// 输出端口的取值来源（`"state"` 或 `"input"`），其它端口为 `None`。
    #[pyo3(get)]
    pub source: Option<String>,
}

#[pymethods]
impl PyPortSpec {
    /// 返回端口规格的调试表示，包含端口名与维度。
    fn __repr__(&self) -> String {
        format!("PyPortSpec(name='{}', dim={:?})", self.name, self.dim)
    }
}

impl PyPortSpec {
    /// 由输入规格构造端口规格，`manifold` 与 `source` 留空。
    pub(crate) fn from_input_spec(spec: &InputSpec) -> Self {
        Self {
            name: spec.name.clone(),
            dim: spec.dim.to_vec(),
            dtype: spec.dtype.to_string(),
            unit: spec.unit.clone(),
            description: spec.description.clone(),
            manifold: None,
            source: None,
        }
    }

    /// 由输出规格构造端口规格，`source` 取 `"state"` 或 `"input"`。
    pub(crate) fn from_output_spec(spec: &OutputSpec) -> Self {
        Self {
            name: spec.name.clone(),
            dim: spec.dim.to_vec(),
            dtype: spec.dtype.to_string(),
            unit: spec.unit.clone(),
            description: spec.description.clone(),
            manifold: None,
            source: Some(match spec.source {
                OutputSource::State => "state".to_string(),
                OutputSource::Input => "input".to_string(),
            }),
        }
    }

    /// 由连续状态规格构造端口规格，写入流形名。
    pub(crate) fn from_state_spec(spec: &StateSpec) -> Self {
        Self {
            name: spec.name.clone(),
            dim: spec.dim.to_vec(),
            dtype: spec.dtype.to_string(),
            unit: spec.unit.clone(),
            description: spec.description.clone(),
            manifold: Some(spec.manifold.to_string()),
            source: None,
        }
    }

    /// 由离散状态规格构造端口规格。
    pub(crate) fn from_discrete_state_spec(spec: &DiscreteStateSpec) -> Self {
        Self {
            name: spec.name.clone(),
            dim: spec.dim.to_vec(),
            dtype: spec.dtype.to_string(),
            unit: spec.unit.clone(),
            description: spec.description.clone(),
            manifold: None,
            source: None,
        }
    }

    /// 由参数规格构造端口规格。
    pub(crate) fn from_param_spec(spec: &ParamSpec) -> Self {
        Self {
            name: spec.name.clone(),
            dim: spec.dim.to_vec(),
            dtype: spec.dtype.to_string(),
            unit: spec.unit.clone(),
            description: spec.description.clone(),
            manifold: None,
            source: None,
        }
    }
}

/// Python 可见的块接口元数据。
#[pyclass]
pub struct PyBlockInterface {
    /// 块类型标识，由调用方在构造后填入。
    #[pyo3(get)]
    pub type_id: String,
    /// 输入端口名到端口规格的映射。
    inner_inputs: HashMap<String, PyPortSpec>,
    /// 输出端口名到端口规格的映射。
    inner_outputs: HashMap<String, PyPortSpec>,
    /// 连续状态名到端口规格的映射。
    inner_states: HashMap<String, PyPortSpec>,
    /// 离散状态名到端口规格的映射。
    inner_discrete_states: HashMap<String, PyPortSpec>,
    /// 参数名到端口规格的映射。
    inner_params: HashMap<String, PyPortSpec>,
}

#[pymethods]
impl PyBlockInterface {
    /// 返回输入端口映射的副本；Python 侧若反复访问应自行缓存。
    #[getter]
    fn inputs(&self) -> HashMap<String, PyPortSpec> {
        self.inner_inputs.clone()
    }

    /// 返回输出端口映射的副本；Python 侧若反复访问应自行缓存。
    #[getter]
    fn outputs(&self) -> HashMap<String, PyPortSpec> {
        self.inner_outputs.clone()
    }

    /// 返回连续状态映射的副本；Python 侧若反复访问应自行缓存。
    #[getter]
    fn states(&self) -> HashMap<String, PyPortSpec> {
        self.inner_states.clone()
    }

    /// 返回离散状态映射的副本；Python 侧若反复访问应自行缓存。
    #[getter]
    fn discrete_states(&self) -> HashMap<String, PyPortSpec> {
        self.inner_discrete_states.clone()
    }

    /// 返回参数映射的副本；Python 侧若反复访问应自行缓存。
    #[getter]
    fn params(&self) -> HashMap<String, PyPortSpec> {
        self.inner_params.clone()
    }

    /// 返回接口的调试表示，包含类型标识与各类端口数量。
    fn __repr__(&self) -> String {
        format!(
            "PyBlockInterface(type_id='{}', inputs={}, outputs={}, states={}, dstates={}, params={})",
            self.type_id,
            self.inner_inputs.len(),
            self.inner_outputs.len(),
            self.inner_states.len(),
            self.inner_discrete_states.len(),
            self.inner_params.len(),
        )
    }
}

impl PyBlockInterface {
    /// 由 Rust 块接口逐类转换端口规格，`type_id` 留空待调用方填写。
    pub(crate) fn from_block_interface(iface: &BlockInterface) -> Self {
        Self {
            type_id: String::new(), // Filled by caller with actual type_id
            inner_inputs: iface
                .inputs
                .iter()
                .map(|(k, v)| (k.clone(), PyPortSpec::from_input_spec(v)))
                .collect(),
            inner_outputs: iface
                .outputs
                .iter()
                .map(|(k, v)| (k.clone(), PyPortSpec::from_output_spec(v)))
                .collect(),
            inner_states: iface
                .states
                .iter()
                .map(|(k, v)| (k.clone(), PyPortSpec::from_state_spec(v)))
                .collect(),
            inner_discrete_states: iface
                .discrete_states
                .iter()
                .map(|(k, v)| (k.clone(), PyPortSpec::from_discrete_state_spec(v)))
                .collect(),
            inner_params: iface
                .params
                .iter()
                .map(|(k, v)| (k.clone(), PyPortSpec::from_param_spec(v)))
                .collect(),
        }
    }
}
