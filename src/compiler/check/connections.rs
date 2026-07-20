use crate::compiler::diagnostics::DiagnosticCollector;
use crate::ir::{IrSignalIndex, SystemIr};

pub(super) fn check_connection_paths(
    ir: &SystemIr,
    signals: &IrSignalIndex,
    diags: &mut DiagnosticCollector,
) {
    for conn in &ir.connections {
        if !signals.contains(&conn.src) {
            diags.error_at(
                "flyruler::check::unknown_signal",
                format!("Connection src '{}' not a known signal", conn.src),
                conn.src.clone(),
            );
        }
        if !signals.contains(&conn.dst) {
            diags.error_at(
                "flyruler::check::unknown_signal",
                format!("Connection dst '{}' not a known signal", conn.dst),
                conn.dst.clone(),
            );
        }
    }
}

pub(super) fn check_connection_compat(
    ir: &SystemIr,
    signals: &IrSignalIndex,
    diags: &mut DiagnosticCollector,
) {
    for conn in &ir.connections {
        let src = signals.get(&conn.src);
        let dst = signals.get(&conn.dst);
        if let (Some(s), Some(d)) = (src, dst) {
            if !s.dim.is_compatible(&d.dim) {
                diags.error_at(
                    "flyruler::check::dim_mismatch",
                    format!(
                        "Dim mismatch: '{}' {:?} → '{}' {:?}",
                        conn.src, s.dim, conn.dst, d.dim
                    ),
                    conn.src.clone(),
                );
            }
            if s.dtype != d.dtype {
                diags.error_at(
                    "flyruler::check::dtype_mismatch",
                    format!(
                        "DType mismatch: '{}' {:?} → '{}' {:?}",
                        conn.src, s.dtype, conn.dst, d.dtype
                    ),
                    conn.dst.clone(),
                );
            }
        }
    }
}
