pub mod compiler;
pub mod error;
pub mod ffi;
pub mod ids;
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
    use crate::ffi::authoring::{
        PyBlockHandle, PyOpSpec, PyResource, PySignal, PySubsystemHandle, PySystemIr, expr_py,
        get_op_spec, registered_ops_json,
    };

    #[pymodule_export]
    use crate::ffi::block_interface::{PyBlockInterface, PyPortSpec};

    #[pymodule_export]
    use crate::ffi::builder::{
        PyIrBuilder, fr_connect, fr_constrain, fr_dstate, fr_dynamics, fr_effects, fr_input,
        fr_jacobian, fr_next_step, fr_output, fr_param, fr_resource, fr_state, fr_system_output,
        get_current_builder,
    };

    #[pymodule_export]
    use crate::ffi::compiled::PyCompiler;

    #[pymodule_export]
    use crate::ffi::diagnostic::PyDiagnostic;

    #[pymodule_export]
    use crate::ffi::compiled::{
        PyBlockExecutionSlice, PyBlockProgram, PyBlockProgramEntry, PyCompiledPlan,
        PyExecutionSlice, PyExprNode, PyIndexItem, PyJacobianPlan, PyPortMetadata,
    };

    #[pymodule_export]
    use crate::ffi::runtime::{
        PyBlockContext, PyEffectLayout, PyExecutionSchedule, PyManifoldSegment, PyModelDimensions,
        PyRouting, PySignalMapping, PySlicePlan, PyVariableRefPlan, PyVariableSpacePlan,
        PyVectorLayout,
    };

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
