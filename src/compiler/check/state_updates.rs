use crate::compiler::diagnostics::DiagnosticCollector;
use crate::ir::SystemIr;
use crate::ir::interface::BlockInterface;

use super::expr_helpers::infer_expr_dim_strict;
use super::facts::{local_signal_name, signal_owner_path};

pub(super) fn check_dynamics_dims(ir: &SystemIr, diags: &mut DiagnosticCollector) {
    for (block_path, block_ir) in &ir.blocks {
        let iface = BlockInterface::from_block_ir(block_ir);
        for (state_path, rhs) in &block_ir.dynamics {
            let state_name = local_signal_name(state_path);
            if let Some(state_spec) = iface.states.get(state_name) {
                let tangent = match state_spec
                    .manifold
                    .try_get_tangent_dim(state_spec.dim)
                {
                    Ok(t) => t,
                    Err(_) => {
                        diags.error_at(
                            "flyruler::check::invalid_tangent",
                            format!(
                                "State '{}' manifold {:?} incompatible with dimension {:?}",
                                state_path, state_spec.manifold, state_spec.dim
                            ),
                            state_path.clone(),
                        );
                        continue;
                    }
                };
                if let Some(rhs_dim) = infer_expr_dim_strict(rhs, diags)
                    && !rhs_dim.is_compatible(&tangent)
                {
                    diags.error_at(
                        "flyruler::check::dynamics_dim",
                        format!(
                            "Dynamics for '{}': RHS {:?} != tangent {:?}",
                            state_path, rhs_dim, tangent
                        ),
                        state_path.clone(),
                    );
                }
            } else {
                diags.error_at(
                    "flyruler::check::unknown_dynamics_target",
                    format!(
                        "Block '{}' defines dynamics for undeclared state '{}'",
                        block_path, state_path
                    ),
                    state_path.clone(),
                );
            }
        }
    }
}

pub(super) fn check_next_step_dims(ir: &SystemIr, diags: &mut DiagnosticCollector) {
    for (block_path, block_ir) in &ir.blocks {
        let iface = BlockInterface::from_block_ir(block_ir);
        for (dstate_path, rhs) in &block_ir.next_step {
            let name = local_signal_name(dstate_path);
            if let Some(spec) = iface.discrete_states.get(name)
                && let Some(rhs_dim) = infer_expr_dim_strict(rhs, diags)
                && !rhs_dim.is_compatible(&spec.dim)
            {
                diags.error_at(
                    "flyruler::check::next_step_dim",
                    format!(
                        "next_step for '{}': RHS {:?} != dstate {:?}",
                        dstate_path, rhs_dim, spec.dim
                    ),
                    dstate_path.clone(),
                );
            } else if !iface.discrete_states.contains_key(name) {
                diags.error_at(
                    "flyruler::check::unknown_next_step_target",
                    format!(
                        "Block '{}' defines next_step for undeclared discrete state '{}'",
                        block_path, dstate_path
                    ),
                    dstate_path.clone(),
                );
            }
        }
    }
}

pub(super) fn check_constraint_dims(ir: &SystemIr, diags: &mut DiagnosticCollector) {
    for (block_path, block_ir) in &ir.blocks {
        let iface = BlockInterface::from_block_ir(block_ir);
        for (state_path, rhs) in &block_ir.constraints {
            let state_name = local_signal_name(state_path);
            if let Some(state_spec) = iface.states.get(state_name) {
                if let Some(rhs_dim) = infer_expr_dim_strict(rhs, diags)
                    && rhs_dim != state_spec.dim
                {
                    diags.error_at(
                        "flyruler::check::constraint_dim",
                        format!(
                            "Constraint for '{}': RHS {:?} != state {:?}",
                            state_path, rhs_dim, state_spec.dim
                        ),
                        state_path.clone(),
                    );
                }
            } else {
                diags.error_at(
                    "flyruler::check::unknown_constraint_target",
                    format!(
                        "Block '{}' defines constraint for undeclared state '{}'",
                        block_path, state_path
                    ),
                    state_path.clone(),
                );
            }
        }
    }
}

pub(super) fn check_state_update_targets(ir: &SystemIr, diags: &mut DiagnosticCollector) {
    for (block_path, block_ir) in &ir.blocks {
        for state_path in block_ir.dynamics.keys().chain(block_ir.constraints.keys()) {
            if signal_owner_path(state_path) != Some(block_path.as_str()) {
                diags.error_at(
                    "flyruler::check::foreign_state_target",
                    format!(
                        "State update target '{}' does not belong to block '{}'",
                        state_path, block_path
                    ),
                    state_path.clone(),
                );
            }
        }
        for dstate_path in block_ir.next_step.keys() {
            if signal_owner_path(dstate_path) != Some(block_path.as_str()) {
                diags.error_at(
                    "flyruler::check::foreign_dstate_target",
                    format!(
                        "Discrete state update target '{}' does not belong to block '{}'",
                        dstate_path, block_path
                    ),
                    dstate_path.clone(),
                );
            }
        }
    }
}
