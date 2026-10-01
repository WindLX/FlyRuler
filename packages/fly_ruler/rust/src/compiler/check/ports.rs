use crate::compiler::diagnostics::DiagnosticCollector;
use crate::ir::IrSignalIndex;

pub(super) fn check_duplicate_signal_paths(
    signals: &IrSignalIndex,
    diags: &mut DiagnosticCollector,
) {
    for path in signals.duplicate_paths() {
        diags.error_at(
            "flyruler::check::duplicate_signal_path",
            format!("Signal path '{path}' is declared more than once"),
            path.to_string(),
        );
    }
}
