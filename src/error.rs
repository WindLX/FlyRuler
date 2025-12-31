//! FlyRuler error handling module
//!
//! Defines all error types used throughout the FlyRuler system with rich diagnostic information
//! powered by the `miette` crate. Each error variant includes an error code, helpful messages,
//! and contextual information to aid debugging.

use miette::Diagnostic;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use thiserror::Error;

use crate::core::ids::{BlockId, PortId, SystemId};
use crate::core::types::Dimension;

/// All FlyRuler system error types.
#[derive(Error, Debug, Diagnostic)]
pub enum FlyRulerError {
    // System-related errors
    #[error("System '{system_name}' (ID: {system_id:?}) already exists")]
    #[diagnostic(
        code(flyruler::topology::system_already_exists),
        help(
            "Create a system with a different name, or use get_child_system to retrieve an existing system"
        )
    )]
    SystemAlreadyExists {
        system_name: String,
        system_id: SystemId,
    },

    #[error("System (ID: {system_id:?}) not found")]
    #[diagnostic(
        code(flyruler::topology::system_not_found),
        help(
            "Ensure the system ID is correct. Valid SystemId can be obtained via get_root_id() or add_subsystem()"
        )
    )]
    SystemNotFound { system_id: SystemId },

    #[error("Subsystem '{subsystem_name}' not found in system '{system_name}' (ID: {system_id:?})")]
    #[diagnostic(
        code(flyruler::topology::subsystem_not_in_system),
        help("First create the subsystem using add_subsystem()")
    )]
    SubsystemNotInSystem {
        subsystem_name: String,
        system_name: String,
        system_id: SystemId,
    },

    // Block-related errors
    #[error("Block '{block_name}' already exists in system '{system_name}' (ID: {system_id:?})")]
    #[diagnostic(
        code(flyruler::topology::block_already_exists),
        help("Block names must be unique within each system. Use a different name")
    )]
    BlockAlreadyExists {
        block_name: String,
        system_name: String,
        system_id: SystemId,
    },

    #[error("Block (ID: {block_id:?}) not found")]
    #[diagnostic(
        code(flyruler::topology::block_not_found),
        help("Ensure the block ID is correct. Valid BlockId can be obtained via add_block()")
    )]
    BlockNotFound { block_id: BlockId },

    #[error("Block '{block_name}' not found in system '{system_name}' (ID: {system_id:?})")]
    #[diagnostic(
        code(flyruler::topology::block_not_in_system),
        help("First create the block in this system using add_block()")
    )]
    BlockNotInSystem {
        block_name: String,
        system_name: String,
        system_id: SystemId,
    },

    // Port-related errors
    #[error("Port '{port_name}' already exists on block '{block_name}' (ID: {block_id:?})")]
    #[diagnostic(
        code(flyruler::topology::port_already_exists),
        help("Port names must be unique within each block. Use a different name")
    )]
    PortAlreadyExists {
        port_name: String,
        block_name: String,
        block_id: BlockId,
    },

    #[error("Port '{port_name}' is already exposed on system '{system_name}' (ID: {system_id:?})")]
    #[diagnostic(
        code(flyruler::topology::port_already_exposed),
        help("System proxy port names must be unique")
    )]
    PortAlreadyExposed {
        port_name: String,
        system_name: String,
        system_id: SystemId,
    },

    #[error("Port (ID: {port_id:?}) not found")]
    #[diagnostic(
        code(flyruler::topology::port_not_found),
        help(
            "Ensure the port ID is correct. Valid PortId can be obtained via add_*_port() methods"
        )
    )]
    PortNotFound { port_id: PortId },

    #[error("Port '{port_name}' not found on block '{block_name}' (ID: {block_id:?})")]
    #[diagnostic(
        code(flyruler::topology::port_not_in_block),
        help("First add the port using add_input_port/add_output_port or similar methods")
    )]
    PortNotInBlock {
        port_name: String,
        block_name: String,
        block_id: BlockId,
    },

    #[error("Port '{port_name}' not found on system '{system_name}' (ID: {system_id:?})")]
    #[diagnostic(
        code(flyruler::topology::port_not_in_system),
        help("First expose the port using expose_input/expose_output methods")
    )]
    PortNotInSystem {
        port_name: String,
        system_name: String,
        system_id: SystemId,
    },

    // Connection-related errors
    #[error(
        "Connection error: Port '{src_port_name}' (ID: {src_port_id:?}) cannot connect to port '{tgt_port_name}' (ID: {tgt_port_id:?})"
    )]
    #[diagnostic(code(flyruler::topology::connection_error), help("{reason}"))]
    ConnectionError {
        src_port_name: String,
        src_port_id: PortId,
        tgt_port_name: String,
        tgt_port_id: PortId,
        reason: String,
    },

    // Dimension-related errors
    #[error("Invalid dimension: {message}")]
    #[diagnostic(
        code(flyruler::types::invalid_dimension),
        help(
            "Dimensions must be positive integers. Use [] for scalars, [n] for vectors, [m, n] for matrices"
        )
    )]
    InvalidDimension { message: String },

    #[error("Dimension mismatch: expected {expected:?}, got {actual:?}")]
    #[diagnostic(code(flyruler::types::dimension_mismatch), help("Context: {context}"))]
    DimensionMismatch {
        expected: Dimension,
        actual: Dimension,
        context: String,
    },

    // Topology analysis errors
    #[error("Topology error: {message}")]
    #[diagnostic(code(flyruler::topology::error))]
    TopologyError { message: String },

    // IR generation errors
    #[error("IR generation error: {message}")]
    #[diagnostic(
        code(flyruler::ir::generation_error),
        help("Ensure that symbolic operations are performed within a tracing context")
    )]
    IrGenerationError { message: String },

    // Compilation errors
    #[error("Algebraic loop detected: {message}")]
    #[diagnostic(
        code(flyruler::compiler::algebraic_loop),
        help(
            "Algebraic loops are typically caused by circular dependencies between direct feedthrough blocks.\nCheck the is_direct_feedthrough flag or add delay blocks to break the loop."
        )
    )]
    AlgebraicLoop { message: String },

    #[error("Compilation error: {0}")]
    #[diagnostic(code(flyruler::compiler::error))]
    CompilationError(String),

    // Serialization errors
    #[error("Serialization error: {0}")]
    #[diagnostic(code(flyruler::serialization::error))]
    SerializationError(#[from] serde_json::Error),
}

impl From<FlyRulerError> for PyErr {
    fn from(err: FlyRulerError) -> PyErr {
        // 使用 miette 的 Report 格式化错误消息
        let report = miette::Report::new(err);
        PyValueError::new_err(format!("{:?}", report))
    }
}

pub type FlyRulerResult<T> = Result<T, FlyRulerError>;

pub trait IntoPyResult<T> {
    fn into_py(self) -> PyResult<T>;
}

impl<T> IntoPyResult<T> for FlyRulerResult<T> {
    fn into_py(self) -> PyResult<T> {
        self.map_err(PyErr::from)
    }
}
