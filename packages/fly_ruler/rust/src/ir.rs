//! 语义 IR —— 从 Python SystemSchema JSON 反序列化而来。
//!
//! Python IR 数据结构的强类型 Rust 镜像。
//! 通过自定义 serde 反序列化器使用模型枚举（`DType`、`Dimension`、`Manifold`、`OutputSource`）
//! 与 IR 层枚举（`SignalKind`、`ResourceKind`）。

/// 对反序列化后的 `SystemIR` 做静态分析。
pub mod analysis;
/// Declaration expression size accounting.
pub mod budget;
/// 用户纯函数调用的数学契约。
pub mod call;
mod dag;
/// 表达式节点 `ExprNode` 与索引项。
pub mod expr;
/// 块接口元数据类型（端口、维度、dtype）。
pub mod interface;
/// IR 层的语义 kind 枚举。
pub mod kind;
/// 表达式元数据的规范推断。
pub mod metadata;
/// 规范操作注册表，镜像 Python 的 `ops.py`。
pub mod ops;
/// 端口声明与端口 IR 类型。
pub mod port;
/// 基于路径的 `SystemIr` 查询。
pub mod query;
/// 自定义 serde 辅助：将 JSON 字符串/数组反序列化为模型枚举。
pub mod serde_helpers;
/// 系统级 IR 类型（块、连接、资源、Jacobian 请求）。
pub mod system;

/// 重导出表达式节点与索引项。
pub use expr::{ExprNode, IndexItem};
/// 重导出块接口相关类型。
pub use interface::{BlockInterface, InputSpec, OutputSpec, StateSpec};
/// 重导出资源与信号 kind 枚举。
pub use kind::{ResourceKind, SignalKind};
/// 重导出操作注册表相关类型。
pub use ops::{LoweringKind, OpRegistry, OpSpec};
/// 重导出端口声明与端口 IR 类型。
pub use port::{PortDecl, PortIr};
/// 重导出信号索引与元数据类型。
pub use query::{IrSignalIndex, SignalMetadata};
/// 重导出系统级 IR 类型。
pub use system::{BlockIr, ConnectionIr, JacobianRequestIr, ResourceIr, SystemIr};

// Backward-compatible re-export — OutputSource now lives in the model layer.
/// 重导出模型层的输出来源枚举。
pub use crate::model::OutputSource;
