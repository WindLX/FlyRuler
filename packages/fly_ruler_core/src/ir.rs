//! Semantic IR — deserialized from Python SystemSchema JSON.
//!
//! Strong-typed Rust mirrors of the Python IR data structures.
//! Uses model enums (`DType`, `Dimension`, `Manifold`, `OutputSource`) and IR-layer
//! enums (`SignalKind`, `ResourceKind`) via custom serde deserializers.

pub mod analysis;
pub mod expr;
pub mod interface;
pub mod kind;
pub mod metadata;
pub mod ops;
pub mod port;
pub mod query;
pub mod serde_helpers;
pub mod system;

pub use expr::{ExprNode, IndexItem};
pub use interface::{BlockInterface, InputSpec, OutputSpec, StateSpec};
pub use kind::{ResourceKind, SignalKind};
pub use ops::{LoweringKind, OpRegistry, OpSpec};
pub use port::{PortDecl, PortIr};
pub use query::{IrSignalIndex, SignalMetadata};
pub use system::{BlockIr, ConnectionIr, JacobianRequestIr, ResourceIr, SystemIr};

// Backward-compatible re-export — OutputSource now lives in the model layer.
pub use crate::model::OutputSource;
