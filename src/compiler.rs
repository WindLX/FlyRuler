//! Compiler module for analyzing topology and generating execution schedules.
//!
//! This module provides:
//! - `RoutingTable`: Maps input ports to their resolved source ports
//! - `ExecutionSchedule`: Topologically sorted list of blocks for execution
//! - `VectorLayout`: Manages signal vector layouts
//! - `CompilerAnalysis`: Main entry point for analyzing a topology

pub mod analysis;
pub mod layout;
pub mod routing;
pub mod schedule;

#[cfg(test)]
mod tests;

// Re-export main types
pub use analysis::{BlockDependencyInfo, CompilerAnalysis};
pub use layout::{ModelDimensions, SignalMapping, VectorLayout};
pub use routing::RoutingTable;
pub use schedule::ExecutionSchedule;
