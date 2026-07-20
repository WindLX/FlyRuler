use std::collections::{HashMap, HashSet};

use crate::ir::SystemIr;
use crate::ir::kind::ResourceKind;
use crate::model::path::{owner_path, port_name};

pub(super) fn known_resource_paths(ir: &SystemIr) -> HashSet<String> {
    ir.all_resources().keys().cloned().collect()
}

pub(super) fn known_resource_kinds(ir: &SystemIr) -> HashMap<String, ResourceKind> {
    ir.all_resources()
        .iter()
        .map(|(path, resource)| (path.clone(), resource.kind))
        .collect()
}

pub(super) fn local_signal_name(path: &str) -> &str {
    port_name(path)
}

pub(super) fn signal_owner_path(path: &str) -> Option<&str> {
    owner_path(path)
}
