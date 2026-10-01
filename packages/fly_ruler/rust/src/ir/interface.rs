//! 块接口元数据类型。
//!
//! 描述块的端口 —— 其名称、维度、dtype、
//! 流形与输出依赖来源。

use crate::ir::analysis::output_source;
use crate::ir::{BlockIr, PortDecl};
use crate::model::OutputSource;
use crate::model::types::{DType, Dimension, Manifold};
use serde::{Deserialize, Serialize};
use std::collections::{HashMap, HashSet};

/// 块输入端口规范。
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct InputSpec {
    pub name: String,
    pub dim: Dimension,
    pub dtype: DType,
    pub unit: String,
    pub description: String,
}

/// 块输出端口规范。
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct OutputSpec {
    pub name: String,
    pub dim: Dimension,
    pub dtype: DType,
    pub unit: String,
    pub description: String,
    pub source: OutputSource,
}

/// 连续状态端口规范。
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct StateSpec {
    pub name: String,
    pub dim: Dimension,
    pub dtype: DType,
    pub unit: String,
    pub description: String,
    pub manifold: Manifold,
}

/// 离散状态端口规范。
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DiscreteStateSpec {
    pub name: String,
    pub dim: Dimension,
    pub dtype: DType,
    pub unit: String,
    pub description: String,
}

/// 参数端口规范。
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ParamSpec {
    pub name: String,
    pub dim: Dimension,
    pub dtype: DType,
    pub unit: String,
    pub description: String,
    pub default: Option<serde_json::Value>,
}

/// 完整的块接口元数据。
///
/// 包含块各类端口的结构化规范。
/// 在物化期间由 `BlockIr` 构建。
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct BlockInterface {
    pub inputs: HashMap<String, InputSpec>,
    pub outputs: HashMap<String, OutputSpec>,
    pub states: HashMap<String, StateSpec>,
    pub discrete_states: HashMap<String, DiscreteStateSpec>,
    pub params: HashMap<String, ParamSpec>,
}

impl BlockInterface {
    /// 由语义声明与输出表达式推导块接口。
    ///
    /// Python 不再把 `interface` 作为权威来源；Rust 负责来源
    /// 分类与元数据构建。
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
