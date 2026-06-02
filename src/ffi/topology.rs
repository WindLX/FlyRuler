use pyo3::prelude::*;

use crate::error::FlyRulerError;
use crate::error::IntoPyResult;
use crate::model::types::{DType, Dimension, Manifold};
use crate::model::{BlockId, PortId, SystemId, Topology};

/// Python-facing topology builder.
///
/// This is the main interface for building system models from Python.
/// A topology represents the structure of a dynamic system, including:
/// - Systems (hierarchical containers)
/// - Blocks (computational units)
/// - Ports (inputs, outputs, states, parameters)
/// - Connections (data flow between ports)
///
/// # Example
///
/// ```python
/// from fly_ruler_core import PyTopology
///
/// topo = PyTopology.new()
/// root = topo.get_root()
///
/// # Add blocks
/// gain = topo.add_block(root, "Gain")
/// integrator = topo.add_block(root, "Integrator")
///
/// # Add ports
/// input_port = topo.add_input(gain, "in", [1], "Float", "Input", "m")
/// output_port = topo.add_output(integrator, "out", [1], "Float", "Output", "m")
///
/// # Connect blocks
/// topo.connect(output_port, input_port)
/// ```
#[pyclass]
#[derive(Default)]
pub struct PyTopology {
    inner: Topology,
}

#[pymethods]
impl PyTopology {
    #[new]
    pub fn new() -> Self {
        PyTopology {
            inner: Topology::new(),
        }
    }

    #[getter]
    pub fn get_root(&self) -> SystemId {
        self.inner.get_root_id()
    }

    pub fn add_subsystem(&mut self, parent_id: Option<SystemId>, name: &str) -> PyResult<SystemId> {
        self.inner.add_subsystem(parent_id, name).into_py()
    }

    pub fn add_block(&mut self, system_id: SystemId, name: &str) -> PyResult<BlockId> {
        self.inner.add_block(system_id, name).into_py()
    }

    pub fn add_input(
        &mut self,
        block_id: BlockId,
        name: &str,
        dim: Vec<usize>,
        dtype: &str,
        description: &str,
        unit: &str,
    ) -> PyResult<PortId> {
        self.inner
            .add_input_to_block(
                block_id,
                name,
                Dimension::from_vec(&dim)?,
                DType::from(dtype),
                description,
                unit,
            )
            .into_py()
    }

    pub fn add_output(
        &mut self,
        block_id: BlockId,
        name: &str,
        dim: Vec<usize>,
        dtype: &str,
        description: &str,
        unit: &str,
        is_input_dependent: bool,
    ) -> PyResult<PortId> {
        self.inner
            .add_output_to_block(
                block_id,
                name,
                Dimension::from_vec(&dim)?,
                DType::from(dtype),
                description,
                unit,
                is_input_dependent,
            )
            .into_py()
    }

    pub fn add_state(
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
            .add_state_to_block(
                block_id,
                name,
                Dimension::from_vec(&dim)?,
                Manifold::try_from_str(manifold)
                    .map_err(|message| FlyRulerError::InvalidManifold { message })?,
                DType::from(dtype),
                description,
                unit,
            )
            .into_py()
    }

    pub fn add_discrete_state(
        &mut self,
        block_id: BlockId,
        name: &str,
        dim: Vec<usize>,
        dtype: &str,
        description: &str,
        unit: &str,
    ) -> PyResult<PortId> {
        self.inner
            .add_discrete_state_to_block(
                block_id,
                name,
                Dimension::from_vec(&dim)?,
                DType::from(dtype),
                description,
                unit,
            )
            .into_py()
    }

    pub fn add_param(
        &mut self,
        block_id: BlockId,
        name: &str,
        dim: Vec<usize>,
        dtype: &str,
        description: &str,
        unit: &str,
    ) -> PyResult<PortId> {
        self.inner
            .add_param_to_block(
                block_id,
                name,
                Dimension::from_vec(&dim)?,
                DType::from(dtype),
                description,
                unit,
            )
            .into_py()
    }

    pub fn add_input_to_system(
        &mut self,
        system_id: SystemId,
        name: &str,
        dim: Vec<usize>,
        dtype: &str,
        description: &str,
        unit: &str,
    ) -> PyResult<PortId> {
        self.inner
            .add_input_to_system(
                system_id,
                name,
                Dimension::from_vec(&dim)?,
                DType::from(dtype),
                description,
                unit,
            )
            .into_py()
    }

    pub fn add_output_to_system(
        &mut self,
        system_id: SystemId,
        name: &str,
        dim: Vec<usize>,
        dtype: &str,
        description: &str,
        unit: &str,
    ) -> PyResult<PortId> {
        self.inner
            .add_output_to_system(
                system_id,
                name,
                Dimension::from_vec(&dim)?,
                DType::from(dtype),
                description,
                unit,
            )
            .into_py()
    }

    pub fn connect(&mut self, source_port_id: PortId, target_port_id: PortId) -> PyResult<()> {
        self.inner.connect(source_port_id, target_port_id).into_py()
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

impl PyTopology {
    pub(crate) fn inner(&self) -> &Topology {
        &self.inner
    }

    pub(crate) fn from_inner(inner: Topology) -> Self {
        Self { inner }
    }
}
