use crate::compiler::diagnostics::DiagnosticCollector;
use crate::ir::SystemIr;

use super::facts::known_set;
use super::ports::port_info_map;

pub(super) fn check_connection_paths(
    ir: &SystemIr,
    known: &[String],
    diags: &mut DiagnosticCollector,
) {
    let known_set = known_set(known);
    for conn in &ir.connections {
        if !known_set.contains(conn.src.as_str()) {
            diags.error_at(
                "flyruler::check::unknown_signal",
                format!("Connection src '{}' not a known signal", conn.src),
                conn.src.clone(),
            );
        }
        if !known_set.contains(conn.dst.as_str()) {
            diags.error_at(
                "flyruler::check::unknown_signal",
                format!("Connection dst '{}' not a known signal", conn.dst),
                conn.dst.clone(),
            );
        }
    }
}

pub(super) fn check_connection_compat(ir: &SystemIr, diags: &mut DiagnosticCollector) {
    let pinfo = port_info_map(ir);
    for conn in &ir.connections {
        let src = pinfo.get(&conn.src);
        let dst = pinfo.get(&conn.dst);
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
