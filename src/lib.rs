pub mod analysis;
pub mod error;
pub mod ffi;
pub mod model;

use pyo3::prelude::*;

/// A Python module implemented in Rust. The name of this module must match
/// the `lib.name` setting in the `Cargo.toml`, else Python will not be able to
/// import the module.
#[pymodule]
mod _core {
    use pyo3::prelude::*;

    #[pymodule_export]
    use crate::model::{BlockId, PortId, SystemId};

    #[pymodule_export]
    use crate::ffi::topology::PyTopology;

    #[pymodule_export]
    use crate::ffi::analysis::{
        PyExecutionSchedule, PyManifoldMapping, PyModelDimensions, PyProbeMapping, PyRoutingTable,
        PySignalMapping, PyVectorLayout,
    };

    #[pymodule_export]
    use crate::ffi::context::{PyBlockContext, PyExecutionPlan, PySlicePlan};

    #[pymodule_export]
    use crate::ffi::compiler::PyCompiler;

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
