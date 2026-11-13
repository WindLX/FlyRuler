//! 运行期执行元数据的 Python FFI。
//!
//! 这些包装类把编译器预先算好的分析结果暴露给 Python 仿真运行时，用于组装后端闭包；
//! 它们是只读视图，Rust 负责分析，Python 只做遍历。所有面向运行时的类型都按稳定字符串
//! 路径（如 `"Root.block::port"`）作键，内部 `BlockId`/`PortId` 只在取值时即时转换。
use std::collections::HashMap;
use std::sync::Arc;

use pyo3::prelude::*;
use pyo3::types::PyDict;

use crate::compiler::layout::{EffectLayout, ModelDimensions, SignalMapping, VectorLayout};
use crate::compiler::plan::{BlockContext, SlicePlan};
use crate::compiler::route::RoutingTable;
use crate::compiler::schedule::ExecutionSchedule;
use crate::ids::{BlockId, PortId};

// =============================================================================
// Shared mapping types
// =============================================================================

/// 反向查找表：把 `PortId` 映射回稳定字符串路径。
pub(crate) type PortPathMap = Arc<HashMap<PortId, String>>;

/// 反向查找表：把 `BlockId` 映射回稳定字符串路径。
pub(crate) type BlockPathMap = Arc<HashMap<BlockId, String>>;

/// 由 `signal_to_port` 正向映射构造 `PortPathMap`。
pub(crate) fn build_port_to_path(signal_to_port: &HashMap<String, PortId>) -> PortPathMap {
    Arc::new(
        signal_to_port
            .iter()
            .map(|(path, port_id)| (*port_id, path.clone()))
            .collect(),
    )
}

/// 使用反向映射把 `PortId` 转换为字符串路径。
fn port_to_path_str(port_id: PortId, port_to_path: &HashMap<PortId, String>) -> String {
    port_to_path
        .get(&port_id)
        .cloned()
        .unwrap_or_else(|| format!("{:?}", port_id))
}

// =============================================================================
// Variable plans
// =============================================================================

/// 编译后向量空间里的单个用户可见变量条目。
#[pyclass]
#[derive(Clone)]
pub struct PyVariableRefPlan {
    /// 变量名。
    #[pyo3(get)]
    pub name: String,
    /// 变量完整路径。
    #[pyo3(get)]
    pub path: String,
    /// 变量种类。
    #[pyo3(get)]
    pub kind: String,
    /// 变量形状。
    #[pyo3(get)]
    pub dim: Vec<usize>,
    /// 声明或表达式的逻辑类型，不等同于打包缓冲区的浮点存储类型。
    #[pyo3(get)]
    pub dtype: String,
    /// 量纲单位。
    #[pyo3(get)]
    pub unit: String,
    /// 变量说明文本。
    #[pyo3(get)]
    pub description: String,
    /// 在扁平向量中的起始下标。
    #[pyo3(get)]
    pub start: usize,
    /// 占用的扁平元素个数。
    #[pyo3(get)]
    pub size: usize,
    /// 参数默认值或状态初值的字符串形式，无默认值为 `None`。
    #[pyo3(get)]
    pub default_value: Option<String>,
    /// 流形名，无流形为 `None`。
    #[pyo3(get)]
    pub manifold: Option<String>,
    /// 流形表示名，无表示为 `None`。
    #[pyo3(get)]
    pub representation: Option<String>,
}

#[pymethods]
impl PyVariableRefPlan {
    /// 显示变量名、路径、种类与切片范围。
    fn __repr__(&self) -> String {
        format!(
            "VariableRefPlan(name='{}', path='{}', kind='{}', start={}, size={})",
            self.name, self.path, self.kind, self.start, self.size
        )
    }
}

/// 一个扁平向量空间（如 `x`、`u`、`p`、`y`）的完整布局计划。
#[pyclass]
#[derive(Clone)]
pub struct PyVariableSpacePlan {
    /// 空间种类标识。
    #[pyo3(get)]
    pub kind: String,
    refs: Vec<PyVariableRefPlan>,
    /// 该空间的扁平总长度。
    #[pyo3(get)]
    pub total_size: usize,
}

#[pymethods]
impl PyVariableSpacePlan {
    /// 空间内的变量条目列表。
    #[getter]
    pub fn refs(&self) -> Vec<PyVariableRefPlan> {
        self.refs.clone()
    }

    /// 变量名列表。
    #[getter]
    pub fn names(&self) -> Vec<String> {
        self.refs.iter().map(|item| item.name.clone()).collect()
    }

    /// 变量条目个数。
    fn __len__(&self) -> usize {
        self.refs.len()
    }

    /// 显示空间种类、条目数与总长度。
    fn __repr__(&self) -> String {
        format!(
            "VariableSpacePlan(kind='{}', refs={}, total_size={})",
            self.kind,
            self.refs.len(),
            self.total_size
        )
    }
}

impl PyVariableSpacePlan {
    /// 按种类、变量条目与总长度构造计划。
    pub(crate) fn new(
        kind: impl Into<String>,
        refs: Vec<PyVariableRefPlan>,
        total_size: usize,
    ) -> Self {
        Self {
            kind: kind.into(),
            refs,
            total_size,
        }
    }
}

// =============================================================================
// PyBlockContext — path-keyed block execution context
// =============================================================================

/// 单个块预先算好的执行元数据。
#[pyclass]
#[derive(Clone)]
pub struct PyBlockContext {
    inner: BlockContext,
    port_to_path: PortPathMap,
}

#[pymethods]
impl PyBlockContext {
    /// 块路径。
    #[getter]
    pub fn block_path(&self) -> String {
        self.inner.block_path.clone()
    }

    /// 输入名到来源信号路径的映射。
    #[getter]
    pub fn input_routes(&self) -> Vec<(String, String)> {
        self.inner
            .input_routes
            .iter()
            .map(|(name, port_id)| (name.clone(), port_to_path_str(*port_id, &self.port_to_path)))
            .collect()
    }

    /// 输出名到输出信号路径的映射。
    #[getter]
    pub fn output_ports(&self) -> Vec<(String, String)> {
        self.inner
            .output_ports
            .iter()
            .map(|(name, port_id)| (name.clone(), port_to_path_str(*port_id, &self.port_to_path)))
            .collect()
    }

    /// 状态名到 `(起始, 大小, 形状)` 的映射。
    #[getter]
    pub fn state_slices(&self) -> Vec<(String, usize, usize, Vec<usize>)> {
        self.inner
            .state_slices
            .iter()
            .map(|(name, start, dim)| (name.clone(), *start, dim.num_elements(), dim.to_vec()))
            .collect()
    }

    /// 状态信号路径到 `(起始, 大小, 形状)` 的映射。
    #[getter]
    pub fn state_slice_paths(&self) -> Vec<(String, usize, usize, Vec<usize>)> {
        self.inner
            .state_port_ids
            .iter()
            .filter_map(|(_name, port_id)| {
                self.inner
                    .state_slices
                    .iter()
                    .find(|(slice_name, _, _)| {
                        let path = port_to_path_str(*port_id, &self.port_to_path);
                        path.ends_with(&format!("::{slice_name}"))
                    })
                    .map(|(_name, start, dim)| {
                        (
                            port_to_path_str(*port_id, &self.port_to_path),
                            *start,
                            dim.num_elements(),
                            dim.to_vec(),
                        )
                    })
            })
            .collect()
    }

    /// 离散状态名到 `(起始, 大小, 形状)` 的映射。
    #[getter]
    pub fn discrete_state_slices(&self) -> Vec<(String, usize, usize, Vec<usize>)> {
        self.inner
            .discrete_state_slices
            .iter()
            .map(|(name, start, dim)| (name.clone(), *start, dim.num_elements(), dim.to_vec()))
            .collect()
    }

    /// 离散状态信号路径到 `(起始, 大小, 形状)` 的映射。
    #[getter]
    pub fn discrete_state_slice_paths(&self) -> Vec<(String, usize, usize, Vec<usize>)> {
        self.inner
            .dstate_port_ids
            .iter()
            .filter_map(|(_name, port_id)| {
                self.inner
                    .discrete_state_slices
                    .iter()
                    .find(|(slice_name, _, _)| {
                        let path = port_to_path_str(*port_id, &self.port_to_path);
                        path.ends_with(&format!("::{slice_name}"))
                    })
                    .map(|(_name, start, dim)| {
                        (
                            port_to_path_str(*port_id, &self.port_to_path),
                            *start,
                            dim.num_elements(),
                            dim.to_vec(),
                        )
                    })
            })
            .collect()
    }

    /// 参数名到 `(起始, 大小, 形状)` 的映射。
    #[getter]
    pub fn param_slices(&self) -> Vec<(String, usize, usize, Vec<usize>)> {
        self.inner
            .param_slices
            .iter()
            .map(|(name, start, dim)| (name.clone(), *start, dim.num_elements(), dim.to_vec()))
            .collect()
    }

    /// 参数路径到 `(起始, 大小, 形状)` 的映射。
    #[getter]
    pub fn param_slice_paths(&self) -> Vec<(String, usize, usize, Vec<usize>)> {
        self.inner
            .param_slices
            .iter()
            .map(|(name, start, dim)| {
                (
                    format!("{}::{}", self.inner.block_path, name),
                    *start,
                    dim.num_elements(),
                    dim.to_vec(),
                )
            })
            .collect()
    }

    /// 状态名到状态信号路径的映射。
    #[getter]
    pub fn state_port_paths(&self) -> Vec<(String, String)> {
        self.inner
            .state_port_ids
            .iter()
            .map(|(name, port_id)| (name.clone(), port_to_path_str(*port_id, &self.port_to_path)))
            .collect()
    }

    /// 离散状态名到其信号路径的映射。
    #[getter]
    pub fn dstate_port_paths(&self) -> Vec<(String, String)> {
        self.inner
            .dstate_port_ids
            .iter()
            .map(|(name, port_id)| (name.clone(), port_to_path_str(*port_id, &self.port_to_path)))
            .collect()
    }

    /// 输出名到来源分类 `"state"` 或 `"input"` 的映射。
    #[getter]
    pub fn output_sources(&self) -> HashMap<String, String> {
        self.inner.output_sources.clone()
    }
}

impl PyBlockContext {
    /// 用块上下文与端口反向映射构造包装对象。
    pub(crate) fn new(inner: BlockContext, port_to_path: PortPathMap) -> Self {
        Self {
            inner,
            port_to_path,
        }
    }
}

// =============================================================================
// PySignalMapping — path-keyed memory layout
// =============================================================================

/// 一个扁平信号向量的内存布局；迭代时产出 `(信号路径, 起始, 大小, 形状)`。
#[pyclass]
#[derive(Clone)]
pub struct PySignalMapping {
    inner: SignalMapping,
    port_to_path: PortPathMap,
}

#[pymethods]
impl PySignalMapping {
    /// 按路径序返回布局迭代器。
    fn __iter__(slf: PyRef<'_, Self>) -> PySignalMappingIterator {
        let items: Vec<_> = slf
            .inner
            .iter()
            .map(|(port_id, start, dim)| {
                let path = port_to_path_str(port_id, &slf.port_to_path);
                (path, start, dim.num_elements(), dim.to_vec())
            })
            .collect();
        PySignalMappingIterator {
            inner: items.into_iter(),
        }
    }

    /// 全部信号路径。
    #[getter]
    fn keys(&self) -> Vec<String> {
        self.inner
            .iter()
            .map(|(port_id, _, _)| port_to_path_str(port_id, &self.port_to_path))
            .collect()
    }

    /// 扁平总长度。
    #[getter]
    fn total_size(&self) -> usize {
        self.inner.total_size()
    }

    /// 按信号路径取 `(起始, 大小, 形状)`，不存在时为 `None`。
    pub fn get_layout(&self, path: &str) -> Option<(usize, usize, Vec<usize>)> {
        // Linear scan — acceptable for the small number of signals per category.
        self.inner
            .iter()
            .find(|(port_id, _, _)| port_to_path_str(*port_id, &self.port_to_path) == path)
            .map(|(_, start, dim)| (start, dim.num_elements(), dim.to_vec()))
    }

    /// 按信号路径取起始下标。
    pub fn get_start(&self, path: &str) -> Option<usize> {
        self.get_layout(path).map(|(start, _, _)| start)
    }

    /// 按信号路径取扁平元素个数。
    pub fn get_size(&self, path: &str) -> Option<usize> {
        self.get_layout(path).map(|(_, size, _)| size)
    }

    /// 按信号路径取原始形状。
    pub fn get_shape(&self, path: &str) -> Option<Vec<usize>> {
        self.get_layout(path).map(|(_, _, shape)| shape)
    }

    /// 把全部布局导出为路径到 `(起始, 大小, 形状)` 的字典。
    pub fn dump(&self, py: Python<'_>) -> PyResult<Py<PyDict>> {
        let dict = PyDict::new(py);
        for (port_id, start, dim) in self.inner.iter() {
            let path = port_to_path_str(port_id, &self.port_to_path);
            dict.set_item(path, (start, dim.num_elements(), dim.to_vec()))?;
        }
        Ok(dict.into())
    }

    /// 信号个数。
    fn __len__(&self) -> usize {
        self.inner.iter().count()
    }

    /// 显示信号个数与总长度。
    fn __repr__(&self) -> String {
        format!(
            "SignalMapping(items={}, total_size={})",
            self.inner.iter().count(),
            self.inner.total_size()
        )
    }
}

impl PySignalMapping {
    /// 用 Rust 布局与端口反向映射构造包装对象。
    pub(crate) fn new(inner: SignalMapping, port_to_path: PortPathMap) -> Self {
        Self {
            inner,
            port_to_path,
        }
    }
}

/// `PySignalMapping` 的迭代器。
#[pyclass]
pub struct PySignalMappingIterator {
    inner: std::vec::IntoIter<(String, usize, usize, Vec<usize>)>,
}

#[pymethods]
impl PySignalMappingIterator {
    /// 返回自身。
    fn __iter__(slf: PyRef<'_, Self>) -> PyRef<'_, Self> {
        slf
    }
    /// 产出下一个 `(路径, 起始, 大小, 形状)`。
    fn __next__(&mut self) -> Option<(String, usize, usize, Vec<usize>)> {
        self.inner.next()
    }
}

// =============================================================================
// PyRouting — path-keyed routing table (was: PyConnectionPlan)
// =============================================================================

/// 已解析的连接表：汇路径 → 源路径；跨子系统边界的代理链已经压平。
#[pyclass]
#[derive(Clone)]
pub struct PyRouting {
    inner: RoutingTable,
    port_to_path: PortPathMap,
    /// 正向查找：path → PortId（供 getter 方法做反向查找）
    path_to_port: Arc<HashMap<String, PortId>>,
}

#[pymethods]
impl PyRouting {
    /// 返回汇信号路径的直接来源路径，无来源时为 `None`。
    pub fn get_source(&self, sink: &str) -> Option<String> {
        let sink_port = self.path_to_port.get(sink)?;
        let src_port = self.inner.get_source(*sink_port)?;
        Some(port_to_path_str(src_port, &self.port_to_path))
    }

    /// 沿代理链递归解析到最终的非代理来源路径。
    pub fn resolve_source(&self, sink: &str) -> Option<String> {
        let sink_port = self.path_to_port.get(sink)?;
        let src_port = self.inner.resolve_source(*sink_port)?;
        Some(port_to_path_str(src_port, &self.port_to_path))
    }

    /// 判断某个汇信号是否有来源。
    pub fn has_source(&self, sink: &str) -> bool {
        self.path_to_port
            .get(sink)
            .is_some_and(|sink_port| self.inner.has_source(*sink_port))
    }

    /// 把所有路由导出为汇路径到源路径的字典。
    pub fn dump(&self, py: Python<'_>) -> PyResult<Py<PyDict>> {
        let dict = PyDict::new(py);
        for (sink_port, src_port) in self.inner.iter() {
            let sink_path = port_to_path_str(sink_port, &self.port_to_path);
            let src_path = port_to_path_str(src_port, &self.port_to_path);
            dict.set_item(sink_path, src_path)?;
        }
        Ok(dict.into())
    }

    /// 路由条数。
    fn __len__(&self) -> usize {
        self.inner.len()
    }

    /// 路由表是否非空。
    fn __bool__(&self) -> bool {
        !self.inner.is_empty()
    }

    /// 显示路由条数。
    fn __repr__(&self) -> String {
        format!("Routing(routes={})", self.inner.len())
    }
}

impl PyRouting {
    /// 用路由表与双向端口映射构造包装对象。
    pub(crate) fn new(
        inner: RoutingTable,
        port_to_path: PortPathMap,
        path_to_port: Arc<HashMap<String, PortId>>,
    ) -> Self {
        Self {
            inner,
            port_to_path,
            path_to_port,
        }
    }
}

// =============================================================================
// PyEffectLayout
// =============================================================================

/// 作用量信号的内存布局；`EffectLayout` 本身按字符串路径作键，无需 PortId 转换。
#[pyclass]
#[derive(Clone)]
pub struct PyEffectLayout {
    inner: EffectLayout,
}

#[pymethods]
impl PyEffectLayout {
    /// 全部作用量路径。
    #[getter]
    fn paths(&self) -> Vec<String> {
        self.inner.paths().to_vec()
    }

    /// 扁平总长度。
    #[getter]
    fn total_size(&self) -> usize {
        self.inner.total_size()
    }

    /// 返回布局迭代器。
    fn __iter__(slf: PyRef<'_, Self>) -> PyEffectLayoutIterator {
        let items: Vec<_> = slf
            .inner
            .iter()
            .map(|(path, start, dim)| (path.to_string(), start, dim.num_elements(), dim.to_vec()))
            .collect();
        PyEffectLayoutIterator {
            inner: items.into_iter(),
        }
    }

    /// 按路径取 `(起始, 大小, 形状)`。
    pub fn get_layout(&self, path: &str) -> Option<(usize, usize, Vec<usize>)> {
        self.inner
            .get_layout(path)
            .map(|(start, dim)| (start, dim.num_elements(), dim.to_vec()))
    }

    /// 按路径取起始下标。
    pub fn get_start(&self, path: &str) -> Option<usize> {
        self.inner.get_start(path)
    }

    /// 按路径取扁平元素个数。
    pub fn get_size(&self, path: &str) -> Option<usize> {
        self.inner.get_size(path)
    }

    /// 该路径是否在布局中。
    pub fn contains(&self, path: &str) -> bool {
        self.inner.contains(path)
    }

    /// 导出为路径到 `(起始, 大小, 形状)` 的字典。
    pub fn dump(&self, py: Python<'_>) -> PyResult<Py<PyDict>> {
        let dict = PyDict::new(py);
        for (path, start, dim) in self.inner.iter() {
            dict.set_item(path, (start, dim.num_elements(), dim.to_vec()))?;
        }
        Ok(dict.into())
    }

    /// 作用量个数。
    fn __len__(&self) -> usize {
        self.inner.len()
    }

    /// 显示作用量个数与总长度。
    fn __repr__(&self) -> String {
        format!(
            "EffectLayout(effects={}, total_size={})",
            self.inner.len(),
            self.inner.total_size()
        )
    }
}

impl PyEffectLayout {
    /// 用 Rust 的作用量布局构造包装对象。
    pub(crate) fn new(inner: EffectLayout) -> Self {
        Self { inner }
    }
}

/// `PyEffectLayout` 的迭代器。
#[pyclass]
pub struct PyEffectLayoutIterator {
    inner: std::vec::IntoIter<(String, usize, usize, Vec<usize>)>,
}

#[pymethods]
impl PyEffectLayoutIterator {
    /// 返回自身。
    fn __iter__(slf: PyRef<'_, Self>) -> PyRef<'_, Self> {
        slf
    }
    /// 产出下一个 `(路径, 起始, 大小, 形状)`。
    fn __next__(&mut self) -> Option<(String, usize, usize, Vec<usize>)> {
        self.inner.next()
    }
}

// =============================================================================
// PyModelDimensions
// =============================================================================

/// 模型各向量维度的汇总。
#[pyclass]
#[derive(Clone)]
pub struct PyModelDimensions {
    inner: ModelDimensions,
}

#[pymethods]
impl PyModelDimensions {
    /// 连续状态个数。
    #[getter]
    pub fn n_continuous_states(&self) -> usize {
        self.inner.n_continuous_states
    }

    /// 离散状态个数。
    #[getter]
    pub fn n_discrete_states(&self) -> usize {
        self.inner.n_discrete_states
    }

    /// 参数个数。
    #[getter]
    pub fn n_parameters(&self) -> usize {
        self.inner.n_parameters
    }

    /// 输入个数。
    #[getter]
    pub fn n_inputs(&self) -> usize {
        self.inner.n_inputs
    }

    /// 输出个数。
    #[getter]
    pub fn n_outputs(&self) -> usize {
        self.inner.n_outputs
    }

    /// 把各维度导出为字典。
    pub fn dump(&self, py: Python<'_>) -> PyResult<Py<PyDict>> {
        let dict = PyDict::new(py);
        dict.set_item("n_continuous_states", self.inner.n_continuous_states)?;
        dict.set_item("n_discrete_states", self.inner.n_discrete_states)?;
        dict.set_item("n_parameters", self.inner.n_parameters)?;
        dict.set_item("n_inputs", self.inner.n_inputs)?;
        dict.set_item("n_outputs", self.inner.n_outputs)?;
        Ok(dict.into())
    }

    /// 显示各向量维度。
    fn __repr__(&self) -> String {
        format!(
            "ModelDimensions(x={}, z={}, p={}, u={}, y={})",
            self.inner.n_continuous_states,
            self.inner.n_discrete_states,
            self.inner.n_parameters,
            self.inner.n_inputs,
            self.inner.n_outputs,
        )
    }
}

impl PyModelDimensions {
    /// 用 Rust 的模型维度构造包装对象。
    pub(crate) fn new(inner: ModelDimensions) -> Self {
        Self { inner }
    }
}

// =============================================================================
// PyVectorLayout
// =============================================================================

/// 一个流形段在存储向量与切空间之间的下标区间。
#[pyclass]
#[derive(Clone)]
pub struct PyManifoldSegment {
    /// 段对应的信号路径。
    #[pyo3(get)]
    pub path: String,
    /// 流形名。
    #[pyo3(get)]
    pub manifold: String,
    /// 流形表示名，无表示为 `None`。
    #[pyo3(get)]
    pub representation: Option<String>,
    /// 存储向量中的起始下标。
    #[pyo3(get)]
    pub storage_start: usize,
    /// 存储向量中的结束下标（不含）。
    #[pyo3(get)]
    pub storage_end: usize,
    /// 切空间中的起始下标。
    #[pyo3(get)]
    pub tangent_start: usize,
    /// 切空间中的结束下标（不含）。
    #[pyo3(get)]
    pub tangent_end: usize,
    /// 存储形状。
    #[pyo3(get)]
    pub storage_shape: Vec<usize>,
}

/// 模型里全部信号向量的内存布局，每个信号类别对应一个 `PySignalMapping`。
#[pyclass]
#[derive(Clone)]
pub struct PyVectorLayout {
    inner: VectorLayout,
    port_to_path: PortPathMap,
}

#[pymethods]
impl PyVectorLayout {
    /// 输入信号的布局。
    #[getter]
    pub fn inputs(&self) -> PySignalMapping {
        PySignalMapping::new(self.inner.inputs.clone(), self.port_to_path.clone())
    }

    /// 连续状态的布局。
    #[getter]
    pub fn continuous_states(&self) -> PySignalMapping {
        PySignalMapping::new(
            self.inner.continuous_states.clone(),
            self.port_to_path.clone(),
        )
    }

    /// 连续状态导数的布局。
    #[getter]
    pub fn continuous_tangents(&self) -> PySignalMapping {
        PySignalMapping::new(
            self.inner.continuous_tangents.clone(),
            self.port_to_path.clone(),
        )
    }

    /// 离散状态的布局。
    #[getter]
    pub fn discrete_states(&self) -> PySignalMapping {
        PySignalMapping::new(
            self.inner.discrete_states.clone(),
            self.port_to_path.clone(),
        )
    }

    /// 输出信号的布局。
    #[getter]
    pub fn outputs(&self) -> PySignalMapping {
        PySignalMapping::new(self.inner.outputs.clone(), self.port_to_path.clone())
    }

    /// 参数的布局。
    #[getter]
    pub fn parameters(&self) -> PySignalMapping {
        PySignalMapping::new(self.inner.parameters.clone(), self.port_to_path.clone())
    }

    /// 模型各向量维度的汇总。
    #[getter]
    pub fn dimensions(&self) -> PyModelDimensions {
        PyModelDimensions::new(self.inner.dimensions())
    }

    /// 按流形段计划返回分段列表；构建失败时抛出编译诊断错误。
    #[getter]
    pub fn manifold_segments_plan(&self) -> PyResult<Vec<PyManifoldSegment>> {
        self.inner
            .build_manifold_segments_plan()
            .map(|segments| {
                segments
                    .into_iter()
                    .map(|segment| PyManifoldSegment {
                        path: port_to_path_str(segment.port_id, &self.port_to_path),
                        manifold: segment.manifold.to_string(),
                        representation: segment
                            .representation
                            .map(|representation| representation.to_string()),
                        storage_start: segment.storage_start,
                        storage_end: segment.storage_end,
                        tangent_start: segment.tangent_start,
                        tangent_end: segment.tangent_end,
                        storage_shape: segment.storage_shape,
                    })
                    .collect()
            })
            .map_err(Into::into)
    }

    /// 是否存在连续动态。
    pub fn has_continuous_dynamics(&self) -> bool {
        self.inner.dimensions().n_continuous_states > 0
    }

    /// 是否存在离散动态。
    pub fn has_discrete_dynamics(&self) -> bool {
        self.inner.dimensions().n_discrete_states > 0
    }

    /// 显示各向量维度。
    fn __repr__(&self) -> String {
        let dims = self.inner.dimensions();
        format!(
            "VectorLayout(x={}, z={}, p={}, u={}, y={})",
            dims.n_continuous_states,
            dims.n_discrete_states,
            dims.n_parameters,
            dims.n_inputs,
            dims.n_outputs,
        )
    }
}

impl PyVectorLayout {
    /// 用 Rust 的向量布局与端口反向映射构造包装对象。
    pub(crate) fn new(inner: VectorLayout, port_to_path: PortPathMap) -> Self {
        Self {
            inner,
            port_to_path,
        }
    }
}

// =============================================================================
// PySlicePlan
// =============================================================================

/// 一个执行切面里的下标切片计划。
#[pyclass]
#[derive(Clone)]
pub struct PySlicePlan {
    inner: SlicePlan,
}

#[pymethods]
impl PySlicePlan {
    /// 各切片的 `(起始, 大小, 形状, 键)` 列表。
    #[getter]
    pub fn slices(&self) -> Vec<(usize, usize, Vec<usize>, String)> {
        self.inner
            .iter()
            .map(|(start, dim, key)| (start, dim.num_elements(), dim.to_vec(), key.to_string()))
            .collect()
    }

    /// 扁平总长度。
    #[getter]
    pub fn total_size(&self) -> usize {
        self.inner.total_size()
    }

    /// 切片键列表。
    #[getter]
    pub fn keys(&self) -> Vec<String> {
        self.inner
            .keys()
            .into_iter()
            .map(|s| s.to_string())
            .collect()
    }

    /// 切片个数。
    pub fn __len__(&self) -> usize {
        self.inner.len()
    }

    /// 是否有切片。
    pub fn __bool__(&self) -> bool {
        !self.inner.is_empty()
    }

    /// 按切片顺序返回迭代器。
    pub fn __iter__(&self) -> PySlicePlanIterator {
        PySlicePlanIterator {
            inner: self.slices().into_iter(),
        }
    }

    /// 显示切片数与总长度。
    pub fn __repr__(&self) -> String {
        format!(
            "SlicePlan(slices={}, total_size={})",
            self.inner.len(),
            self.inner.total_size()
        )
    }
}

impl PySlicePlan {
    /// 用 Rust 的切片计划构造包装对象。
    pub(crate) fn new(inner: SlicePlan) -> Self {
        Self { inner }
    }
}

/// `PySlicePlan` 的迭代器。
#[pyclass]
pub struct PySlicePlanIterator {
    inner: std::vec::IntoIter<(usize, usize, Vec<usize>, String)>,
}

#[pymethods]
impl PySlicePlanIterator {
    /// 返回自身。
    fn __iter__(slf: PyRef<'_, Self>) -> PyRef<'_, Self> {
        slf
    }
    /// 产出下一个 `(起始, 大小, 形状, 键)`。
    fn __next__(&mut self) -> Option<(usize, usize, Vec<usize>, String)> {
        self.inner.next()
    }
}

// =============================================================================
// PyExecutionSchedule — path-keyed execution schedule
// =============================================================================

/// 执行调度的迭代器，按执行顺序产出块路径。
#[pyclass]
pub struct PyExecutionScheduleIterator {
    inner: std::vec::IntoIter<String>,
}

#[pymethods]
impl PyExecutionScheduleIterator {
    /// 返回自身。
    fn __iter__(slf: PyRef<'_, Self>) -> PyRef<'_, Self> {
        slf
    }
    /// 产出下一个块路径。
    fn __next__(&mut self) -> Option<String> {
        self.inner.next()
    }
}

/// Python 侧的执行调度，给出块拓扑排序后的执行顺序；块身份都用路径字符串，依赖查询按需走 petgraph。
#[pyclass]
#[derive(Clone)]
pub struct PyExecutionSchedule {
    inner: ExecutionSchedule,
    block_to_path: BlockPathMap,
    path_to_block: Arc<HashMap<String, BlockId>>,
}

#[pymethods]
impl PyExecutionSchedule {
    /// 按执行顺序排列的块路径列表。
    #[getter]
    pub fn order(&self) -> Vec<String> {
        self.inner
            .order()
            .iter()
            .filter_map(|id| self.block_to_path.get(id).cloned())
            .collect()
    }

    /// 块在调度中的 0 起始位置，不存在时为 `None`。
    pub fn position(&self, block_path: &str) -> Option<usize> {
        let id = self.path_to_block.get(block_path)?;
        self.inner.position(*id)
    }

    /// 该块直接依赖的块路径列表。
    pub fn dependencies_of(&self, block_path: &str) -> Vec<String> {
        match self.path_to_block.get(block_path) {
            Some(id) => self
                .inner
                .dependencies_of(*id)
                .filter_map(|dep_id| self.block_to_path.get(&dep_id).cloned())
                .collect(),
            None => vec![],
        }
    }

    /// 直接依赖该块的块路径列表。
    pub fn dependents_of(&self, block_path: &str) -> Vec<String> {
        match self.path_to_block.get(block_path) {
            Some(id) => self
                .inner
                .dependents_of(*id)
                .filter_map(|dep_id| self.block_to_path.get(&dep_id).cloned())
                .collect(),
            None => vec![],
        }
    }

    /// 调度中的块数。
    pub fn __len__(&self) -> usize {
        self.inner.len()
    }

    /// 调度是否非空。
    pub fn __bool__(&self) -> bool {
        !self.inner.is_empty()
    }

    /// 按执行顺序返回迭代器。
    pub fn __iter__(&self) -> PyExecutionScheduleIterator {
        PyExecutionScheduleIterator {
            inner: self.order().into_iter(),
        }
    }

    /// 显示块数。
    pub fn __repr__(&self) -> String {
        format!("ExecutionSchedule(blocks={})", self.inner.len())
    }
}

impl PyExecutionSchedule {
    /// 用 Rust 调度与双向块映射构造包装对象。
    pub(crate) fn new(
        inner: ExecutionSchedule,
        block_to_path: BlockPathMap,
        path_to_block: Arc<HashMap<String, BlockId>>,
    ) -> Self {
        Self {
            inner,
            block_to_path,
            path_to_block,
        }
    }
}
