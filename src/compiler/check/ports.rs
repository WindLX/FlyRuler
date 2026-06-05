use std::collections::HashMap;

use crate::ir::SystemIr;
use crate::ir::interface::BlockInterface;
use crate::model::path::make_port_path;
use crate::model::{DType, Dimension};

pub(super) struct PortInfo {
    pub(super) dim: Dimension,
    pub(super) dtype: DType,
}

pub(super) fn port_info_map(ir: &SystemIr) -> HashMap<String, PortInfo> {
    let mut map = HashMap::new();
    for p in &ir.system_inputs {
        map.insert(
            p.path.clone(),
            PortInfo {
                dim: p.dim,
                dtype: p.dtype,
            },
        );
    }
    for p in &ir.system_outputs {
        map.insert(
            p.path.clone(),
            PortInfo {
                dim: p.dim,
                dtype: p.dtype,
            },
        );
    }
    for (block_path, block_ir) in &ir.blocks {
        let iface = BlockInterface::from_block_ir(block_ir);
        for (name, spec) in &iface.inputs {
            map.insert(
                make_port_path(block_path, name),
                PortInfo {
                    dim: spec.dim,
                    dtype: spec.dtype,
                },
            );
        }
        for (name, spec) in &iface.outputs {
            map.insert(
                make_port_path(block_path, name),
                PortInfo {
                    dim: spec.dim,
                    dtype: spec.dtype,
                },
            );
        }
        for (name, spec) in &iface.states {
            map.insert(
                make_port_path(block_path, name),
                PortInfo {
                    dim: spec.dim,
                    dtype: spec.dtype,
                },
            );
        }
        for (name, spec) in &iface.discrete_states {
            map.insert(
                make_port_path(block_path, name),
                PortInfo {
                    dim: spec.dim,
                    dtype: spec.dtype,
                },
            );
        }
        for (name, spec) in &iface.params {
            map.insert(
                make_port_path(block_path, name),
                PortInfo {
                    dim: spec.dim,
                    dtype: spec.dtype,
                },
            );
        }
    }
    map
}
