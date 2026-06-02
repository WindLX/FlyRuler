//! Semantic compiler — IR deserialization, validation, materialization.
//!
//! This module is the Rust side of the FlyRuler compiler. It:
//! 1. Deserializes the canonical `fly-ruler.system-ir` JSON schema
//! 2. Validates shape/types/connections/expressions
//! 3. Materializes the IR into a `Topology`
//! 4. Runs the existing analysis pipeline (routing/layout/schedule/plan)
//!
//! The unified entry point is `compile_system_ir()` on `PyCompiler`.

pub mod analysis;
pub mod checker;
pub mod diagnostics;
pub mod expr_blocks;
pub mod interface;
pub mod ir;
pub mod kind;
pub mod materializer;
pub mod ops;
pub mod planned;
