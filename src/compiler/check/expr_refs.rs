use std::collections::{HashMap, HashSet};

use crate::compiler::diagnostics::DiagnosticCollector;
use crate::ir::kind::ResourceKind;
use crate::ir::{ExprNode, SystemIr};

use super::expr_helpers::for_each_expr_node;
use super::facts::known_set;

pub(super) fn check_expr_refs_and_resources(
    ir: &SystemIr,
    known: &[String],
    resources: &HashSet<String>,
    resource_kinds: &HashMap<String, ResourceKind>,
    diags: &mut DiagnosticCollector,
) {
    let known_signals = known_set(known);
    for_each_expr_node(ir, |location, node| {
        check_expr_refs(
            node,
            &known_signals,
            resources,
            resource_kinds,
            diags,
            location,
        )
    });
}

fn check_expr_refs(
    node: &ExprNode,
    known_signals: &HashSet<&str>,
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
            if signal_kind.is_physical()
                && !path.is_empty()
                && !known_signals.contains(path.as_str())
            {
                diags.error_at(
                    "flyruler::check::unknown_signal_ref",
                    format!("Expression references unknown signal '{}'", path),
                    location.to_string(),
                );
            }
            if let Some(inner) = expr {
                check_expr_refs(
                    inner,
                    known_signals,
                    resources,
                    resource_kinds,
                    diags,
                    location,
                );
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
                check_expr_refs(
                    arg,
                    known_signals,
                    resources,
                    resource_kinds,
                    diags,
                    location,
                );
            }
            for arg in kwargs.values() {
                check_expr_refs(
                    arg,
                    known_signals,
                    resources,
                    resource_kinds,
                    diags,
                    location,
                );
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
                check_expr_refs(
                    item,
                    known_signals,
                    resources,
                    resource_kinds,
                    diags,
                    location,
                );
            }
        }
        ExprNode::Literal { .. } => {}
    }
}
