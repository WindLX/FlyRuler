pub mod analysis;
pub mod error;
pub mod ffi;
pub mod model;
pub mod semantic;

use pyo3::prelude::*;

/// A Python module implemented in Rust. The name of this module must match
/// the `lib.name` setting in the `Cargo.toml`, else Python will not be able to
/// import the module.
#[pymodule]
mod _core {
    use pyo3::prelude::*;

    #[pymodule_export]
    use crate::ffi::authoring::{PyBlockHandle, PyOpSpec, PyResource, PySignal, PySystemIr, expr_py, registered_ops_json, get_op_spec};

    #[pymodule_export]
    use crate::ffi::block_interface::{PyBlockInterface, PyPortSpec};

    #[pymodule_export]
    use crate::ffi::builder::PyIrBuilder;

    #[pymodule_export]
    use crate::ffi::compiler::PyCompiler;

    #[pymodule_export]
    use crate::ffi::diagnostic::PyDiagnostic;

    #[pymodule_export]
    use crate::ffi::semantic::{PyCompiledPlan, PyPortMetadata};

    #[pymodule_export]
    use crate::ffi::errors::{
        raise_missing_derivative_error, raise_missing_next_state_error, raise_missing_output_error,
    };

    #[pymodule_init]
    fn init(_m: &Bound<'_, PyModule>) -> PyResult<()> {
        pyo3_log::init();
        Ok(())
    }
}
