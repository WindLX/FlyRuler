//! Python FFI for error types.
//!
//! Provides functions for Python to raise FlyRuler-specific errors.

use pyo3::prelude::*;

use crate::error::FlyRulerError;

/// Raise a MissingOutputError from Python.
///
/// Use this when a block's compute_outputs() doesn't return a required output.
#[pyfunction]
pub fn raise_missing_output_error(block_path: String, port_name: String) -> PyResult<()> {
    Err(FlyRulerError::MissingOutputError {
        block_path,
        port_name,
    }
    .into())
}

/// Raise a MissingDerivativeError from Python.
///
/// Use this when a block's compute_derivatives() doesn't return a required derivative.
#[pyfunction]
pub fn raise_missing_derivative_error(block_path: String, state_name: String) -> PyResult<()> {
    Err(FlyRulerError::MissingDerivativeError {
        block_path,
        state_name,
    }
    .into())
}

/// Raise a MissingNextStateError from Python.
///
/// Use this when a block's compute_next_state() doesn't return a required next state.
#[pyfunction]
pub fn raise_missing_next_state_error(block_path: String, state_name: String) -> PyResult<()> {
    Err(FlyRulerError::MissingNextStateError {
        block_path,
        state_name,
    }
    .into())
}
