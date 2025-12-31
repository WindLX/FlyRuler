use pyo3::prelude::*;

use crate::core::ids::{BlockId, PortId, SystemId};
use crate::core::topology::Topology;
use crate::core::types::{DType, Dimension, Manifold};
use crate::error::IntoPyResult;

#[pyclass]
pub struct PyTopology {
    pub inner: Topology,
}

#[pymethods]
impl PyTopology {
    #[new]
    pub fn new() -> Self {
        PyTopology {
            inner: Topology::new(),
        }
    }

    pub fn get_root_id(&self) -> SystemId {
        self.inner.get_root_id()
    }

    pub fn add_subsystem(&mut self, parent_id: Option<SystemId>, name: &str) -> PyResult<SystemId> {
        self.inner.add_subsystem(parent_id, name).into_py()
    }

    pub fn add_block(
        &mut self,
        system_id: SystemId,
        type_name: &str,
        name: &str,
        is_direct_feedthrough: bool,
    ) -> PyResult<BlockId> {
        self.inner
            .add_block(system_id, type_name, name, is_direct_feedthrough)
            .into_py()
    }

    pub fn add_input_port(
        &mut self,
        block_id: BlockId,
        name: &str,
        dim: Vec<usize>,
        optional: bool,
        dtype: &str,
        description: &str,
        unit: &str,
    ) -> PyResult<PortId> {
        self.inner
            .add_input_port_to_block(
                block_id,
                name,
                Dimension::from_vec(&dim)?,
                optional,
                DType::from(dtype),
                description,
                unit,
            )
            .into_py()
    }

    pub fn add_output_port(
        &mut self,
        block_id: BlockId,
        name: &str,
        dim: Vec<usize>,
        dtype: &str,
        description: &str,
        unit: &str,
    ) -> PyResult<PortId> {
        self.inner
            .add_output_port_to_block(
                block_id,
                name,
                Dimension::from_vec(&dim)?,
                DType::from(dtype),
                description,
                unit,
            )
            .into_py()
    }

    pub fn add_state_port(
        &mut self,
        block_id: BlockId,
        name: &str,
        dim: Vec<usize>,
        manifold: &str,
        dtype: &str,
        description: &str,
        unit: &str,
    ) -> PyResult<PortId> {
        self.inner
            .add_state_port_to_block(
                block_id,
                name,
                Dimension::from_vec(&dim)?,
                Manifold::from(manifold),
                DType::from(dtype),
                description,
                unit,
            )
            .into_py()
    }

    pub fn add_discrete_state_port(
        &mut self,
        block_id: BlockId,
        name: &str,
        dim: Vec<usize>,
        manifold: &str,
        dtype: &str,
        description: &str,
        unit: &str,
    ) -> PyResult<PortId> {
        self.inner
            .add_discrete_state_port_to_block(
                block_id,
                name,
                Dimension::from_vec(&dim)?,
                Manifold::from(manifold),
                DType::from(dtype),
                description,
                unit,
            )
            .into_py()
    }

    pub fn add_param_port(
        &mut self,
        block_id: BlockId,
        name: &str,
        dim: Vec<usize>,
        default_value: Option<Vec<f64>>,
        dtype: &str,
        description: &str,
        unit: &str,
    ) -> PyResult<PortId> {
        self.inner
            .add_param_port_to_block(
                block_id,
                name,
                Dimension::from_vec(&dim)?,
                default_value,
                DType::from(dtype),
                description,
                unit,
            )
            .into_py()
    }

    pub fn expose_input(
        &mut self,
        system_id: SystemId,
        name: &str,
        target_port_id: PortId,
    ) -> PyResult<PortId> {
        self.inner
            .expose_input_port_for_system(system_id, name, target_port_id)
            .into_py()
    }

    pub fn expose_output(
        &mut self,
        system_id: SystemId,
        name: &str,
        target_port_id: PortId,
    ) -> PyResult<PortId> {
        self.inner
            .expose_output_port_for_system(system_id, name, target_port_id)
            .into_py()
    }

    pub fn connect(&mut self, source_port_id: PortId, target_port_id: PortId) -> PyResult<()> {
        self.inner.connect(source_port_id, target_port_id).into_py()
    }

    pub fn get_child_system(&self, parent_id: SystemId, name: &str) -> PyResult<SystemId> {
        self.inner.get_child_system(parent_id, name).into_py()
    }

    pub fn get_child_block(&self, system_id: SystemId, name: &str) -> PyResult<BlockId> {
        self.inner.get_child_block(system_id, name).into_py()
    }

    pub fn get_block_port(&self, block_id: BlockId, name: &str) -> PyResult<PortId> {
        self.inner.get_block_port(block_id, name).into_py()
    }

    pub fn get_system_port(&self, system_id: SystemId, name: &str) -> PyResult<PortId> {
        self.inner.get_system_port(system_id, name).into_py()
    }

    pub fn to_json(&self) -> PyResult<String> {
        self.inner.to_json().into_py()
    }

    pub fn get_system_path(&self, id: SystemId) -> String {
        self.inner.get_system_path(id)
    }

    pub fn get_block_path(&self, id: BlockId) -> String {
        self.inner.get_block_path(id)
    }

    pub fn get_port_path(&self, id: PortId) -> String {
        self.inner.get_port_path(id)
    }
}

impl Default for PyTopology {
    fn default() -> Self {
        Self::new()
    }
}
