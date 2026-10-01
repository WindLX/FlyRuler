//! Static analysis on deserialized SystemIR.
//!
//! Works on `ExprNode` trees using stable path strings
//! and strongly-typed `SignalKind` enum.

use std::collections::HashSet;

use super::kind::SignalKind;
use crate::ir::ExprNode;
use crate::model::OutputSource;

/// Collect all physical signal paths referenced by an expression tree.
///
/// When `expand_outputs` is true, output signals are transparently
/// unwrapped to look through their expression trees.
pub(crate) fn signal_ref_paths(node: &ExprNode, expand_outputs: bool) -> HashSet<String> {
    let mut refs = HashSet::new();
    match node {
        ExprNode::Signal {
            signal_kind,
            path,
            expr,
            ..
        } => {
            if *signal_kind == SignalKind::Output && expand_outputs {
                if let Some(inner) = expr {
                    refs.extend(signal_ref_paths(inner, expand_outputs));
                }
                return refs;
            }
            if signal_kind.is_physical() {
                refs.insert(path.clone());
            } else if let Some(inner) = expr {
                refs.extend(signal_ref_paths(inner, expand_outputs));
            }
        }
        ExprNode::Expr { args, kwargs, .. } => {
            for arg in args {
                refs.extend(signal_ref_paths(arg, expand_outputs));
            }
            for arg in kwargs.values() {
                refs.extend(signal_ref_paths(arg, expand_outputs));
            }
        }
        ExprNode::List { items } => {
            for item in items {
                refs.extend(signal_ref_paths(item, expand_outputs));
            }
        }
        _ => {}
    }
    refs
}

/// Classify an output signal as "state"-based or "input"-based.
pub(crate) fn output_source(node: &ExprNode, block_input_paths: &HashSet<String>) -> OutputSource {
    let refs = signal_ref_paths(node, true);
    if refs.iter().any(|p| block_input_paths.contains(p)) {
        OutputSource::Input
    } else {
        OutputSource::State
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::ir::ExprNode;
    use crate::model::{DType, Dimension};

    fn make_signal(path: &str, kind: SignalKind) -> ExprNode {
        let name = path.rsplit("::").next().unwrap_or(path).to_string();
        ExprNode::Signal {
            name,
            path: path.to_string(),
            signal_kind: kind,
            dim: Dimension::Scalar(),
            dtype: DType::Float,
            unit: String::new(),
            description: String::new(),
            expr: None,
            expr_id: None,
        }
    }

    fn make_expr(op: &str, args: Vec<ExprNode>) -> ExprNode {
        ExprNode::Expr {
            op: op.to_string(),
            args,
            kwargs: Default::default(),
            shape: None,
            dtype: None,
            expr_id: None,
        }
    }

    #[test]
    fn test_signal_ref_paths_collects_physical_signals() {
        let node = make_expr(
            "add",
            vec![
                make_signal("Root.a::x", SignalKind::State),
                make_signal("Root.a::u", SignalKind::Input),
            ],
        );
        let refs = signal_ref_paths(&node, false);
        assert_eq!(refs.len(), 2);
        assert!(refs.contains("Root.a::x"));
        assert!(refs.contains("Root.a::u"));
    }

    #[test]
    fn test_signal_ref_paths_filters_expr_and_const() {
        let node = make_signal("Root.a::y", SignalKind::Expr);
        let refs = signal_ref_paths(&node, false);
        assert!(refs.is_empty());
    }

    #[test]
    fn test_signal_ref_paths_includes_system_output() {
        let node = make_signal("Root.out", SignalKind::SystemOutput);
        let refs = signal_ref_paths(&node, false);
        // SystemOutput is now physical, so its path is collected as a ref.
        assert!(refs.contains("Root.out"));
    }

    #[test]
    fn test_output_source_explicit_input() {
        // Use a direct Signal node (Input kind) — no identity wrapper needed.
        let node = ExprNode::Signal {
            name: "u".into(),
            path: "Root.a::u".into(),
            signal_kind: SignalKind::Input,
            dim: Dimension::Scalar(),
            dtype: DType::Float,
            unit: "".into(),
            description: "".into(),
            expr: None,
            expr_id: None,
        };
        let input_paths: HashSet<String> = ["Root.a::u".into()].into();
        let source = output_source(&node, &input_paths);
        assert_eq!(source, OutputSource::Input);
    }
}
