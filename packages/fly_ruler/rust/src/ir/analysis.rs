//! 对反序列化后的 SystemIR 做静态分析。
//!
//! 基于稳定的路径字符串与强类型 `SignalKind` 枚举
//! 在 `ExprNode` 树上工作。

use std::collections::HashSet;

use super::kind::SignalKind;
use crate::ir::ExprNode;
use crate::model::OutputSource;

/// 收集表达式树引用的所有物理信号路径。
///
/// 当 `expand_outputs` 为 true 时，输出信号会被透明地
/// 展开以查看其表达式树。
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

/// 将输出信号分类为「状态」相关或「输入」相关。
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
            call: None,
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
