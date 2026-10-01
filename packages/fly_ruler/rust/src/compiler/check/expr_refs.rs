use std::collections::{HashMap, HashSet};

use crate::compiler::diagnostics::DiagnosticCollector;
use crate::ir::kind::ResourceKind;
use crate::ir::{ExprNode, IrSignalIndex, SystemIr};

use super::expr_helpers::for_each_expr_node;

pub(super) fn check_expr_refs_and_resources(
    ir: &SystemIr,
    signals: &IrSignalIndex,
    resources: &HashSet<String>,
    resource_kinds: &HashMap<String, ResourceKind>,
    diags: &mut DiagnosticCollector,
) {
    for_each_expr_node(ir, |location, node| {
        check_expr_refs(node, signals, resources, resource_kinds, diags, location)
    });
}

fn check_expr_refs(
    node: &ExprNode,
    signals: &IrSignalIndex,
    resources: &HashSet<String>,
    resource_kinds: &HashMap<String, ResourceKind>,
    diags: &mut DiagnosticCollector,
    location: &str,
) {
    match node {
        ExprNode::Signal {
            path,
            signal_kind,
            expr,
            ..
        } => {
            if signal_kind.is_physical() && !path.is_empty() && !signals.contains(path) {
                diags.error_at(
                    "flyruler::check::unknown_signal_ref",
                    format!("Expression references unknown signal '{}'", path),
                    location.to_string(),
                );
            }
            if let Some(inner) = expr {
                check_expr_refs(inner, signals, resources, resource_kinds, diags, location);
            }
        }
        ExprNode::Expr {
            op, args, kwargs, ..
        } => {
            if op == "resource_call" {
                match kwargs.get("resource") {
                    Some(ExprNode::Resource {
                        path,
                        resource_kind,
                        ..
                    }) => {
                        if !resources.contains(path) {
                            diags.error_at(
                                "flyruler::check::unknown_resource",
                                format!("Expression references unknown resource '{}'", path),
                                location.to_string(),
                            );
                        } else if let Some(expected_kind) = resource_kinds.get(path)
                            && expected_kind != resource_kind
                        {
                            diags.error_at(
                                "flyruler::check::resource_kind_mismatch",
                                format!(
                                    "Resource '{}' kind mismatch: expression uses {:?}, declaration is {:?}",
                                    path, resource_kind, expected_kind
                                ),
                                location.to_string(),
                            );
                        }
                    }
                    _ => diags.error_at(
                        "flyruler::check::invalid_resource_call",
                        "resource_call requires a 'resource' kwarg referencing a declared resource."
                            .to_string(),
                        location.to_string(),
                    ),
                }
            }
            for arg in args {
                check_expr_refs(arg, signals, resources, resource_kinds, diags, location);
            }
            for arg in kwargs.values() {
                check_expr_refs(arg, signals, resources, resource_kinds, diags, location);
            }
        }
        ExprNode::Resource {
            path,
            resource_kind,
            ..
        } => {
            if !resources.contains(path) {
                diags.error_at(
                    "flyruler::check::unknown_resource",
                    format!("Expression references unknown resource '{}'", path),
                    location.to_string(),
                );
            } else if let Some(expected_kind) = resource_kinds.get(path)
                && expected_kind != resource_kind
            {
                diags.error_at(
                    "flyruler::check::resource_kind_mismatch",
                    format!(
                        "Resource '{}' kind mismatch: expression uses {:?}, declaration is {:?}",
                        path, resource_kind, expected_kind
                    ),
                    location.to_string(),
                );
            }
        }
        ExprNode::List { items } => {
            for item in items {
                check_expr_refs(item, signals, resources, resource_kinds, diags, location);
            }
        }
        ExprNode::Index { .. } | ExprNode::Literal { .. } => {}
    }
}
