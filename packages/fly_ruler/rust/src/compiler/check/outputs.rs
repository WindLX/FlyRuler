use crate::compiler::diagnostics::DiagnosticCollector;
use crate::ir::SystemIr;
use crate::ir::interface::BlockInterface;
use crate::model::path::make_port_path;

use super::expr_helpers::infer_expr_dim_strict;

pub(super) fn check_output_targets(ir: &SystemIr, diags: &mut DiagnosticCollector) {
    for (block_path, block_ir) in &ir.blocks {
        let iface = BlockInterface::from_block_ir(block_ir);
        for name in block_ir.output_exprs.keys() {
            if !iface.outputs.contains_key(name) {
                diags.error_at(
                    "flyruler::check::unknown_output_target",
                    format!(
                        "Block '{}' defines output expression for undeclared output '{}'",
                        block_path, name
                    ),
                    make_port_path(block_path, name),
                );
            }
        }
    }
}

pub(super) fn check_output_dims(ir: &SystemIr, diags: &mut DiagnosticCollector) {
    for (block_path, block_ir) in &ir.blocks {
        let iface = BlockInterface::from_block_ir(block_ir);
        for (name, expr) in &block_ir.output_exprs {
            if let Some(spec) = iface.outputs.get(name)
                && let Some(rhs_dim) = infer_expr_dim_strict(expr, diags)
                && !rhs_dim.is_compatible(&spec.dim)
            {
                diags.error_at(
                    "flyruler::check::output_dim",
                    format!(
                        "Output '{}::{}': RHS {:?} != declared {:?}",
                        block_path, name, rhs_dim, spec.dim
                    ),
                    make_port_path(block_path, name),
                );
            }
        }
    }

    for port_ir in &ir.system_outputs {
        if let Some(expr) = &port_ir.expr
            && let Some(rhs_dim) = infer_expr_dim_strict(expr, diags)
            && !rhs_dim.is_compatible(&port_ir.dim)
        {
            diags.error_at(
                "flyruler::check::system_output_dim",
                format!(
                    "System output '{}': RHS {:?} != declared {:?}",
                    port_ir.path, rhs_dim, port_ir.dim
                ),
                port_ir.path.clone(),
            );
        }
    }
}
