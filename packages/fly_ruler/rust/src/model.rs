/// 实体数据：块、端口与系统。
pub mod entity;
mod ids;
/// 路径格式工具。
pub mod path;
mod topology;
/// 核心数值类型（dtype、维度、流形、输出来源）。
pub mod types;

/// 重导出实体 ID 类型。
pub use ids::{BlockId, PortId, SystemId};
/// 重导出拓扑结构。
pub use topology::Topology;
/// 重导出核心数值类型。
pub use types::{DType, Dimension, Manifold, OutputSource};
