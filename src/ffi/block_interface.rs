//! Python FFI for block interface metadata.
//!
//! Replaces the Python-side Pydantic `BlockInterface` with typed PyO3 wrappers.

use std::collections::HashMap;

use pyo3::prelude::*;

use crate::ir::interface::{
    BlockInterface, DiscreteStateSpec, InputSpec, OutputSpec, ParamSpec, StateSpec,
};
use crate::model::OutputSource;

/// Python-facing port specification.
#[pyclass]
#[derive(Clone)]
pub struct PyPortSpec {
    #[pyo3(get)]
    pub name: String,
    #[pyo3(get)]
    pub dim: Vec<usize>,
    #[pyo3(get)]
    pub dtype: String,
    #[pyo3(get)]
    pub unit: String,
    #[pyo3(get)]
    pub description: String,
    #[pyo3(get)]
    pub manifold: Option<String>,
    #[pyo3(get)]
    pub source: Option<String>,
}

#[pymethods]
impl PyPortSpec {
    fn __repr__(&self) -> String {
        format!("PyPortSpec(name='{}', dim={:?})", self.name, self.dim)
    }
}

impl PyPortSpec {
    pub fn from_input_spec(spec: &InputSpec) -> Self {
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

    pub fn from_output_spec(spec: &OutputSpec) -> Self {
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

    pub fn from_state_spec(spec: &StateSpec) -> Self {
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

    pub fn from_discrete_state_spec(spec: &DiscreteStateSpec) -> Self {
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

    pub fn from_param_spec(spec: &ParamSpec) -> Self {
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

/// Python-facing block interface metadata.
#[pyclass]
pub struct PyBlockInterface {
    #[pyo3(get)]
    pub type_id: String,
    inner_inputs: HashMap<String, PyPortSpec>,
    inner_outputs: HashMap<String, PyPortSpec>,
    inner_states: HashMap<String, PyPortSpec>,
    inner_discrete_states: HashMap<String, PyPortSpec>,
    inner_params: HashMap<String, PyPortSpec>,
}

#[pymethods]
impl PyBlockInterface {
    /// Returns a clone of the inputs map. Callers that access this
    /// repeatedly should cache the result at the Python level.
    #[getter]
    fn inputs(&self) -> HashMap<String, PyPortSpec> {
        self.inner_inputs.clone()
    }

    /// Returns a clone of the outputs map. Callers that access this
    /// repeatedly should cache the result at the Python level.
    #[getter]
    fn outputs(&self) -> HashMap<String, PyPortSpec> {
        self.inner_outputs.clone()
    }

    /// Returns a clone of the states map. Callers that access this
    /// repeatedly should cache the result at the Python level.
    #[getter]
    fn states(&self) -> HashMap<String, PyPortSpec> {
        self.inner_states.clone()
    }

    /// Returns a clone of the discrete states map. Callers that access this
    /// repeatedly should cache the result at the Python level.
    #[getter]
    fn discrete_states(&self) -> HashMap<String, PyPortSpec> {
        self.inner_discrete_states.clone()
    }

    /// Returns a clone of the params map. Callers that access this
    /// repeatedly should cache the result at the Python level.
    #[getter]
    fn params(&self) -> HashMap<String, PyPortSpec> {
        self.inner_params.clone()
    }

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
    pub fn from_block_interface(iface: &BlockInterface) -> Self {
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

    pub fn with_type_id(mut self, type_id: String) -> Self {
        self.type_id = type_id;
        self
    }
}
