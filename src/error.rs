//! FlyRuler error handling module
//!
//! Defines all error types used throughout the FlyRuler system with rich diagnostic information
//! powered by the `miette` crate. Each error variant includes an error code, helpful messages,
//! and contextual information to aid debugging.

use miette::Diagnostic;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use thiserror::Error;

use crate::ids::{BlockId, PortId, SystemId};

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
        help("First add the port using add_system_input/add_system_output methods")
    )]
    PortNotInSystem {
        port_name: String,
        system_name: String,
        system_id: SystemId,
    },

    #[error(
        "Port '{port_name}' (ID: {port_id:?}) cannot be exposed for system '{system_name}' (ID: {system_id:?}): {reason}"
    )]
    #[diagnostic(
        code(flyruler::topology::invalid_port_expose),
        help("Check the reason")
    )]
    InvalidPortExpose {
        port_id: PortId,
        port_name: String,
        system_name: String,
        system_id: SystemId,
        reason: String,
    },

    // Connection-related errors
    #[error(
        "Connection error: Port '{src_port_name}' (ID: {src_port_id:?}) cannot connect to port '{tgt_port_name}' (ID: {tgt_port_id:?}): {reason}"
    )]
    #[diagnostic(code(flyruler::topology::connection_error), help("Check the reason"))]
    ConnectionError {
        src_port_name: String,
        src_port_id: PortId,
        tgt_port_name: String,
        tgt_port_id: PortId,
        reason: String,
    },

    #[error(
        "Unconnected system input: Port '{port_name}' (ID: {port_id:?}) has no incoming connection"
    )]
    #[diagnostic(
        code(flyruler::compiler::unconnected_system_input),
        help(
            "Non-root system inputs must have incoming connections.\nEither connect to this system input or remove it if unused."
        )
    )]
    UnconnectedSystemInput { port_id: PortId, port_name: String },

    #[error(
        "Unconnected system output: Port '{port_name}' (ID: {port_id:?}) has no incoming connection"
    )]
    #[diagnostic(
        code(flyruler::compiler::unconnected_system_output),
        help(
            "System outputs must have incoming connections.\nConnect a block output to this system output."
        )
    )]
    UnconnectedSystemOutput { port_id: PortId, port_name: String },

    #[error(
        "Unconnected block input: Port '{port_name}' (ID: {port_id:?}) has no source connection"
    )]
    #[diagnostic(
        code(flyruler::compiler::unconnected_block_input),
        help(
            "All block inputs must be connected to either:\n\
             - Another block's output\n\
             - A system input (via connect)"
        )
    )]
    UnconnectedBlockInput { port_id: PortId, port_name: String },

    // Dimension-related errors
    #[error("Invalid dimension: Only 0D, 1D, 2D dimensions are supported, got {dimension}D")]
    #[diagnostic(
        code(flyruler::types::invalid_dimension),
        help(
            "Dimensions must be positive integers. Use [] for scalars, [n] for vectors, [m, n] for matrices"
        )
    )]
    InvalidDimension { dimension: usize },

    #[error("Invalid manifold: {message}")]
    #[diagnostic(
        code(flyruler::types::invalid_manifold),
        help(
            "Supported continuous state manifolds are 'Euclidean' and 'SO3'. SO3 states must use dim=(4,) unit-quaternion storage."
        )
    )]
    InvalidManifold { message: String },

    #[error("Invalid data type: Unsupported data type '{data_type}'")]
    #[diagnostic(
        code(flyruler::types::invalid_data_type),
        help("Supported data types are 'Float' and 'Bool'")
    )]
    InvalidDataType { data_type: String },

    // Compilation-Schedule errors
    #[error("Algebraic loop detected: {message}")]
    #[diagnostic(
        code(flyruler::compiler::algebraic_loop),
        help(
            "Algebraic loops are typically caused by circular dependencies between input-dependent outputs.\nCheck the output 'source' field or add delay blocks to break the loop."
        )
    )]
    AlgebraicLoop { message: String },

    #[error("Missing output in block '{block_path}': output '{port_name}' was not computed")]
    #[diagnostic(
        code(flyruler::runtime::missing_output),
        help(
            "Ensure compute_input_dep_outputs() or compute_state_dep_outputs() returns a dict containing key '{port_name}'"
        )
    )]
    MissingOutputError {
        block_path: String,
        port_name: String,
    },

    #[error(
        "Missing derivative in block '{block_path}': derivative for state '{state_name}' was not computed"
    )]
    #[diagnostic(
        code(flyruler::runtime::missing_derivative),
        help("Ensure compute_derivatives() returns a dict containing key '{state_name}'")
    )]
    MissingDerivativeError {
        block_path: String,
        state_name: String,
    },

    #[error(
        "Missing next step in block '{block_path}': next step for discrete state '{state_name}' was not computed"
    )]
    #[diagnostic(
        code(flyruler::runtime::missing_next_step),
        help("Ensure compute_next_step() returns a dict containing key '{state_name}'")
    )]
    MissingNextStateError {
        block_path: String,
        state_name: String,
    },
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
