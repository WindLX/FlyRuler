//! 系统拓扑数据结构与操作。
//!
//! 重导出 `topology/` 下子模块的内容。

mod builder;
mod connect;
mod iter;
mod path;
mod query;
#[cfg(test)]
mod tests;

/// 重导出拓扑结构。
pub use builder::Topology;
