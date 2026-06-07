//! Static checker — validates SystemIR before materialization.

use std::collections::HashMap;

mod connections;
mod expr_helpers;
mod expr_refs;
mod facts;
mod ops;
mod op_dims;
mod outputs;
mod ports;
mod state_updates;

#[cfg(test)]
mod tests;
#[cfg(test)]
mod expr_helpers_tests;

use crate::compiler::diagnostics::{Diagnostic, DiagnosticCollector};
use crate::ir::SystemIr;
use crate::ir::ops::OpRegistry;

pub(crate) fn validate(ir: &SystemIr, ops: &OpRegistry) -> Vec<Diagnostic> {
    let mut diags = DiagnosticCollector::new();

    // If the IR is recursive (has subsystems), flatten into a temporary flat
    // view so all existing check passes work without modification.
    let flat_blocks = ir.flatten_blocks();
    // Build a temporary flat SystemIr for the check passes.
    // We reuse the existing fields from the root IR, but replace blocks with
    // the fully-flattened map.
    let flat_ir = SystemIr {
        schema_: ir.schema_.clone(),
        name: ir.name.clone(),
        blocks: flat_blocks,
        subsystems: HashMap::new(), // already flattened
        connections: ir.all_connections().into_iter().cloned().collect(),
        system_inputs: ir.all_system_inputs().into_iter().cloned().collect(),
        system_outputs: ir.all_system_outputs().into_iter().cloned().collect(),
        resources: ir.resources.clone(),
    };

    let known = facts::known_signal_paths(&flat_ir);
    let resources = facts::known_resource_paths(&flat_ir);
    let resource_kinds = facts::known_resource_kinds(&flat_ir);
    connections::check_connection_paths(&flat_ir, &known, &mut diags);
    connections::check_connection_compat(&flat_ir, &mut diags);
    ops::check_ops_exist(&flat_ir, ops, &mut diags);
    op_dims::check_op_arg_dims(&flat_ir, &mut diags);
    expr_refs::check_expr_refs_and_resources(
        &flat_ir,
        &known,
        &resources,
        &resource_kinds,
        &mut diags,
    );
    outputs::check_output_targets(&flat_ir, &mut diags);
    outputs::check_output_dims(&flat_ir, &mut diags);
    state_updates::check_dynamics_dims(&flat_ir, &mut diags);
    state_updates::check_constraint_dims(&flat_ir, &mut diags);
    state_updates::check_next_step_dims(&flat_ir, &mut diags);
    state_updates::check_state_update_targets(&flat_ir, &mut diags);

    diags.into_sorted()
}
