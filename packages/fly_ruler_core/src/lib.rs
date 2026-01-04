pub mod analysis;
pub mod error;
pub mod ffi;
pub mod ir;
pub mod model;

use pyo3::prelude::*;

/// A Python module implemented in Rust. The name of this module must match
/// the `lib.name` setting in the `Cargo.toml`, else Python will not be able to
/// import the module.
#[pymodule]
mod _core {
    use pyo3::prelude::*;

    #[pymodule_export]
    use crate::model::{BlockId, PortId, SymbolId, SystemId};

    #[pymodule_export]
    use crate::ffi::topology::PyTopology;

    #[pymodule_export]
    use crate::ffi::symbol::{PySymbol, PySymbolGroup};

    #[pymodule_export]
    use crate::ffi::compiler::PyCompiler;

    #[pymodule_init]
    fn init(_m: &Bound<'_, PyModule>) -> PyResult<()> {
        pyo3_log::init();
        Ok(())
    }
}
