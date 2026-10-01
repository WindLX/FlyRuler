//! Block interface metadata types.
//!
//! Describes the ports of a block — their names, dimensions, dtypes,
//! manifolds, and output dependency sources.

use crate::ir::analysis::output_source;
use crate::ir::{BlockIr, PortDecl};
use crate::model::OutputSource;
use crate::model::types::{DType, Dimension, Manifold};
use serde::{Deserialize, Serialize};
use std::collections::{HashMap, HashSet};

/// Specification for a block input port.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct InputSpec {
    pub name: String,
    pub dim: Dimension,
    pub dtype: DType,
    pub unit: String,
    pub description: String,
}

/// Specification for a block output port.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct OutputSpec {
    pub name: String,
    pub dim: Dimension,
    pub dtype: DType,
    pub unit: String,
    pub description: String,
    pub source: OutputSource,
}

/// Specification for a continuous state port.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct StateSpec {
    pub name: String,
    pub dim: Dimension,
    pub dtype: DType,
    pub unit: String,
    pub description: String,
    pub manifold: Manifold,
}

/// Specification for a discrete state port.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DiscreteStateSpec {
    pub name: String,
    pub dim: Dimension,
    pub dtype: DType,
    pub unit: String,
    pub description: String,
}

/// Specification for a parameter port.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ParamSpec {
    pub name: String,
    pub dim: Dimension,
    pub dtype: DType,
    pub unit: String,
    pub description: String,
    pub default: Option<serde_json::Value>,
}

/// Complete block interface metadata.
///
/// Contains structured specs for all port kinds of a block.
/// Built from `BlockIr` during materialization.
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct BlockInterface {
    pub inputs: HashMap<String, InputSpec>,
    pub outputs: HashMap<String, OutputSpec>,
    pub states: HashMap<String, StateSpec>,
    pub discrete_states: HashMap<String, DiscreteStateSpec>,
    pub params: HashMap<String, ParamSpec>,
}

impl BlockInterface {
    /// Derive a block interface from semantic declarations and output expressions.
    ///
    /// Python no longer sends `interface` as an authority; Rust owns source
    /// classification and metadata construction.
    pub(crate) fn from_block_ir(block: &BlockIr) -> Self {
        let input_paths: HashSet<String> = block.inputs.values().map(|p| p.path.clone()).collect();

        Self {
            inputs: block
                .inputs
                .iter()
                .map(|(name, port)| (name.clone(), InputSpec::from(port)))
                .collect(),
            outputs: block
                .outputs
                .iter()
                .map(|(name, port)| {
                    let source = if block.jacobian.is_some() {
                        // A derivative query depends on its operating-point
                        // inputs even though its expression is compiled by the
                        // dedicated Jacobian kernel rather than output_exprs.
                        OutputSource::Input
                    } else {
                        block
                            .output_exprs
                            .get(name)
                            .map(|expr| output_source(expr, &input_paths))
                            .unwrap_or(OutputSource::State)
                    };
                    (
                        name.clone(),
                        OutputSpec {
                            name: port.name.clone(),
                            dim: port.dim,
                            dtype: port.dtype,
                            unit: port.unit.clone(),
                            description: port.description.clone(),
                            source,
                        },
                    )
                })
                .collect(),
            states: block
                .states
                .iter()
                .map(|(name, port)| (name.clone(), StateSpec::from(port)))
                .collect(),
            discrete_states: block
                .discrete_states
                .iter()
                .map(|(name, port)| (name.clone(), DiscreteStateSpec::from(port)))
                .collect(),
            params: block
                .params
                .iter()
                .map(|(name, port)| (name.clone(), ParamSpec::from(port)))
                .collect(),
        }
    }
}

impl From<&PortDecl> for InputSpec {
    fn from(port: &PortDecl) -> Self {
        Self {
            name: port.name.clone(),
            dim: port.dim,
            dtype: port.dtype,
            unit: port.unit.clone(),
            description: port.description.clone(),
        }
    }
}

impl From<&PortDecl> for StateSpec {
    fn from(port: &PortDecl) -> Self {
        Self {
            name: port.name.clone(),
            dim: port.dim,
            dtype: port.dtype,
            unit: port.unit.clone(),
            description: port.description.clone(),
            manifold: port.manifold.unwrap_or(Manifold::Euclidean),
        }
    }
}

impl From<&PortDecl> for DiscreteStateSpec {
    fn from(port: &PortDecl) -> Self {
        Self {
            name: port.name.clone(),
            dim: port.dim,
            dtype: port.dtype,
            unit: port.unit.clone(),
            description: port.description.clone(),
        }
    }
}

impl From<&PortDecl> for ParamSpec {
    fn from(port: &PortDecl) -> Self {
        Self {
            name: port.name.clone(),
            dim: port.dim,
            dtype: port.dtype,
            unit: port.unit.clone(),
            description: port.description.clone(),
            default: port.default_value.clone(),
        }
    }
}
