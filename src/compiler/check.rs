//! Static checker — validates SystemIR before materialization.

mod connections;
mod expr_helpers;
mod expr_refs;
mod facts;
mod ops;
mod outputs;
mod ports;
mod state_updates;

#[cfg(test)]
mod tests;

use crate::compiler::diagnostics::{Diagnostic, DiagnosticCollector};
use crate::ir::SystemIr;
use crate::ir::ops::OpRegistry;

pub(crate) fn validate(ir: &SystemIr, ops: &OpRegistry) -> Vec<Diagnostic> {
    let mut diags = DiagnosticCollector::new();

    let known = facts::known_signal_paths(ir);
    let resources = facts::known_resource_paths(ir);
    let resource_kinds = facts::known_resource_kinds(ir);
    connections::check_connection_paths(ir, &known, &mut diags);
    connections::check_connection_compat(ir, &mut diags);
    ops::check_ops_exist(ir, ops, &mut diags);
    expr_refs::check_expr_refs_and_resources(ir, &known, &resources, &resource_kinds, &mut diags);
    outputs::check_output_targets(ir, &mut diags);
    outputs::check_output_dims(ir, &mut diags);
    state_updates::check_dynamics_dims(ir, &mut diags);
    state_updates::check_constraint_dims(ir, &mut diags);
    state_updates::check_next_step_dims(ir, &mut diags);
    state_updates::check_state_update_targets(ir, &mut diags);

    diags.into_sorted()
}
