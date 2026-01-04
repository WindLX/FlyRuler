use pyo3::prelude::*;

use crate::analysis::{ExecutionSchedule, RoutingTable, VectorLayout};
use crate::ffi::topology::PyTopology;
use crate::model::{BlockId, PortId};

#[pyclass]
#[derive(Default)]
pub struct PyRoutingTable {
    inner: RoutingTable,
}

#[pymethods]
impl PyRoutingTable {
    #[new]
    pub fn from_topology(topo: &PyTopology) -> PyResult<Self> {
        Ok(Self {
            inner: RoutingTable::from_topology(topo.inner())?,
        })
    }

    pub fn get_source(&self, sink: PortId) -> Option<PortId> {
        self.inner.get_source(sink)
    }

    pub fn has_source(&self, sink: PortId) -> bool {
        self.inner.has_source(sink)
    }

    pub fn iter(&self) -> Vec<(PortId, PortId)> {
        self.inner.iter().collect()
    }

    pub fn len(&self) -> usize {
        self.inner.len()
    }

    pub fn is_empty(&self) -> bool {
        self.inner.is_empty()
    }
}

impl PyRoutingTable {
    pub(crate) fn inner(&self) -> &RoutingTable {
        &self.inner
    }
}

#[pyclass]
#[derive(Default)]
pub struct PyExecutionSchedule {
    inner: ExecutionSchedule,
}

#[pymethods]
impl PyExecutionSchedule {
    #[new]
    pub fn from_topology(topo: &PyTopology, routing: &PyRoutingTable) -> PyResult<Self> {
        Ok(Self {
            inner: ExecutionSchedule::from_topology(topo.inner(), routing.inner())?,
        })
    }

    pub fn order(&self) -> Vec<BlockId> {
        self.inner.order().to_vec()
    }

    pub fn position(&self, block: BlockId) -> Option<usize> {
        self.inner.position(block)
    }

    pub fn iter(&self) -> Vec<BlockId> {
        self.inner.iter().collect()
    }

    pub fn len(&self) -> usize {
        self.inner.len()
    }

    pub fn is_empty(&self) -> bool {
        self.inner.is_empty()
    }

    pub fn dependencies_of(&self, block: BlockId) -> Vec<BlockId> {
        self.inner.dependencies_of(block).collect()
    }

    pub fn dependents_of(&self, block: BlockId) -> Vec<BlockId> {
        self.inner.dependents_of(block).collect()
    }
}

impl PyExecutionSchedule {
    pub(crate) fn inner(&self) -> &ExecutionSchedule {
        &self.inner
    }
}

#[pyclass]
#[derive(Default)]
pub struct PyVectorLayout {
    inner: VectorLayout,
}

#[pymethods]
impl PyVectorLayout {
    #[new]
    pub fn from_topology(topo: &PyTopology) -> PyResult<Self> {
        Ok(Self {
            inner: VectorLayout::from_topology(topo.inner())?,
        })
    }

    pub fn has_continuous_dynamics(&self) -> bool {
        self.inner.has_continuous_dynamics()
    }

    pub fn has_discrete_dynamics(&self) -> bool {
        self.inner.has_discrete_dynamics()
    }
}

impl PyVectorLayout {
    pub(crate) fn inner(&self) -> &VectorLayout {
        &self.inner
    }
}
