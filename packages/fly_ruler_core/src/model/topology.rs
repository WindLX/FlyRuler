//! System topology data structures and operations.
//!
//! Re-exports from the sub-modules in `topology/`.

mod builder;
mod connect;
mod iter;
mod path;
mod query;
#[cfg(test)]
mod tests;

pub use builder::Topology;
