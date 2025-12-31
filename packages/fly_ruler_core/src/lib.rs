pub mod compiler;
pub mod core;
pub mod error;
pub mod ffi;

use pyo3::prelude::*;

/// A Python module implemented in Rust. The name of this module must match
/// the `lib.name` setting in the `Cargo.toml`, else Python will not be able to
/// import the module.
#[pymodule]
mod _core {
    use pyo3::prelude::*;

    #[pymodule_export]
    use crate::core::ids::{BlockId, PortId, SignalId, SystemId};

    #[pymodule_export]
    use crate::ffi::topology::PyTopology;

    #[pymodule_export]
    use crate::ffi::symbol::PySymbol;

    #[pymodule_export]
    use crate::ffi::compiler::PyCompiler;

    #[pymodule_export]
    use crate::ffi::types::{PyPortProxy, PySignalGroup};

    #[pymodule_init]
    fn init(_m: &Bound<'_, PyModule>) -> PyResult<()> {
        pyo3_log::init();
        Ok(())
    }
}
