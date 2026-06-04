use std::collections::{HashMap, HashSet};

use crate::ir::SystemIr;
use crate::ir::interface::BlockInterface;
use crate::ir::kind::ResourceKind;

pub(super) fn known_signal_paths(ir: &SystemIr) -> Vec<String> {
    let mut paths = Vec::new();
    for p in &ir.system_inputs {
        paths.push(p.path.clone());
    }
    for p in &ir.system_outputs {
        paths.push(p.path.clone());
    }
    for (block_path, block_ir) in &ir.blocks {
        let iface = BlockInterface::from_block_ir(block_ir);
        for name in iface.inputs.keys() {
            paths.push(format!("{block_path}::{name}"));
        }
        for name in iface.outputs.keys() {
            paths.push(format!("{block_path}::{name}"));
        }
        for name in iface.states.keys() {
            paths.push(format!("{block_path}::{name}"));
        }
        for name in iface.discrete_states.keys() {
            paths.push(format!("{block_path}::{name}"));
        }
        for name in iface.params.keys() {
            paths.push(format!("{block_path}::{name}"));
        }
    }
    paths
}

pub(super) fn known_set(paths: &[String]) -> HashSet<&str> {
    paths.iter().map(|s| s.as_str()).collect()
}

pub(super) fn known_resource_paths(ir: &SystemIr) -> HashSet<String> {
    ir.resources.keys().cloned().collect()
}

pub(super) fn known_resource_kinds(ir: &SystemIr) -> HashMap<String, ResourceKind> {
    ir.resources
        .iter()
        .map(|(path, resource)| (path.clone(), resource.kind))
        .collect()
}

pub(super) fn local_signal_name(path: &str) -> &str {
    path.rsplit("::").next().unwrap_or(path)
}

pub(super) fn signal_owner_path(path: &str) -> Option<&str> {
    path.rsplit_once("::").map(|(owner, _)| owner)
}
