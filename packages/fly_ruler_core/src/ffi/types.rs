//! Python FFI 类型定义
//!
//! 这个模块包含从 Python 的 base.py 移植到 Rust 的核心类型，
//! 以便更好地与编译器集成并提高性能。

use pyo3::prelude::*;
use pyo3::types::PyDict;
use std::collections::HashMap;

use super::symbol::PySymbol;
use super::topology::PyTopology;
use crate::core::ids::PortId;

// ==========================================
// PyPortProxy - 端口代理
// ==========================================

/// 端口代理，用于在连接时传递端口引用。
///
/// 这是一个轻量级包装器，包含对拓扑的引用和端口ID。
/// 用于简化 `system.connect(block1.output, block2.input)` 语法。
#[pyclass(name = "PortProxy")]
pub struct PyPortProxy {
    /// 拓扑引用
    pub topology: Py<PyTopology>,
    /// 端口ID
    #[pyo3(get)]
    pub port_id: PortId,
}

#[pymethods]
impl PyPortProxy {
    /// 创建新的端口代理
    #[new]
    pub fn new(topology: Py<PyTopology>, port_id: PortId) -> Self {
        Self { topology, port_id }
    }

    /// 获取端口ID（别名，兼容原有代码）
    #[getter]
    pub fn id(&self) -> PortId {
        self.port_id
    }

    /// 获取端口的完整路径
    pub fn get_path(&self, py: Python) -> PyResult<String> {
        let topo = self.topology.borrow(py);
        Ok(topo.get_port_path(self.port_id))
    }

    fn __repr__(&self, py: Python) -> PyResult<String> {
        let path = self.get_path(py)?;
        Ok(format!("<PortProxy id={:?} path={}>", self.port_id, path))
    }

    fn __str__(&self, py: Python) -> PyResult<String> {
        let path = self.get_path(py)?;
        Ok(format!("PortProxy(id={:?}, path={})", self.port_id, path))
    }

    fn __hash__(&self) -> u64 {
        use std::hash::{Hash, Hasher};
        let mut hasher = std::collections::hash_map::DefaultHasher::new();
        self.port_id.hash(&mut hasher);
        hasher.finish()
    }

    fn __eq__(&self, other: &PyPortProxy) -> bool {
        self.port_id == other.port_id
    }
}

// ==========================================
// PySignalGroup - 信号组
// ==========================================

/// 信号组，用于在 compute_* 函数中访问输入/状态/参数。
///
/// 表现为只读字典，支持属性访问和字典索引。
/// 例如：`x.position` 或 `x["position"]`
#[pyclass(name = "SignalGroup", mapping)]
#[derive(Clone, Default)]
pub struct PySignalGroup {
    /// 信号名称到 PySymbol 的映射
    signals: HashMap<String, PySymbol>,
}

#[pymethods]
impl PySignalGroup {
    /// 从字典创建新的信号组
    #[new]
    pub fn new(signals: &Bound<'_, PyDict>) -> PyResult<Self> {
        let mut map = HashMap::new();
        for (key, value) in signals.iter() {
            let name: String = key.extract()?;
            let symbol: PySymbol = value.extract()?;
            map.insert(name, symbol);
        }
        Ok(Self { signals: map })
    }

    #[staticmethod]
    pub fn empty() -> Self {
        Self::default()
    }

    /// 从 HashMap 创建信号组（内部使用）
    #[staticmethod]
    pub fn from_map(signals: HashMap<String, PySymbol>) -> Self {
        Self { signals }
    }

    /// 获取信号的键列表
    pub fn keys(&self) -> Vec<String> {
        self.signals.keys().cloned().collect()
    }

    /// 获取信号的值列表
    pub fn values(&self) -> Vec<PySymbol> {
        self.signals.values().cloned().collect()
    }

    /// 获取信号数量
    pub fn __len__(&self) -> usize {
        self.signals.len()
    }

    /// 检查是否包含指定的信号
    pub fn __contains__(&self, key: &str) -> bool {
        self.signals.contains_key(key)
    }

    /// 通过键访问信号
    pub fn __getitem__(&self, key: &str) -> PyResult<PySymbol> {
        self.signals
            .get(key)
            .cloned()
            .ok_or(pyo3::exceptions::PyKeyError::new_err(format!(
                "Signal '{}' not found in this group. Available: {:?}",
                key,
                self.signals.keys().collect::<Vec<_>>()
            )))
    }

    /// 支持属性访问 (x.name)
    fn __getattr__(&self, name: &str) -> PyResult<PySymbol> {
        self.__getitem__(name)
    }

    /// 迭代所有键
    pub fn __iter__(slf: PyRef<'_, Self>) -> PySignalGroupIter {
        PySignalGroupIter {
            keys: slf.signals.keys().cloned().collect(),
            index: 0,
        }
    }

    fn __repr__(&self) -> String {
        format!(
            "<SignalGroup keys={:?}>",
            self.signals.keys().collect::<Vec<_>>()
        )
    }

    /// 将信号组转换为字典（用于调试）
    pub fn to_dict(&self, py: Python) -> PyResult<Py<PyDict>> {
        let dict = PyDict::new(py);
        for (key, symbol) in &self.signals {
            dict.set_item(key, symbol.clone().into_pyobject(py)?)?;
        }
        Ok(dict.into())
    }

    /// 检查是否为空
    pub fn is_empty(&self) -> bool {
        self.signals.is_empty()
    }

    /// 获取信号，如果不存在返回 None
    pub fn get(&self, key: &str) -> Option<PySymbol> {
        self.signals.get(key).cloned()
    }
}

impl PySignalGroup {
    /// 内部方法：直接从 HashMap 创建（供 compiler 使用）
    pub fn from_hashmap(signals: HashMap<String, PySymbol>) -> Self {
        Self { signals }
    }

    /// 内部方法：获取内部 HashMap 引用
    pub fn inner(&self) -> &HashMap<String, PySymbol> {
        &self.signals
    }
}

/// SignalGroup 的迭代器
#[pyclass]
pub struct PySignalGroupIter {
    keys: Vec<String>,
    index: usize,
}

#[pymethods]
impl PySignalGroupIter {
    fn __iter__(slf: PyRef<'_, Self>) -> PyRef<'_, Self> {
        slf
    }

    fn __next__(mut slf: PyRefMut<'_, Self>) -> Option<String> {
        if slf.index < slf.keys.len() {
            let key = slf.keys[slf.index].clone();
            slf.index += 1;
            Some(key)
        } else {
            None
        }
    }
}
