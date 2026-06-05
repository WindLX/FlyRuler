//! Path resolution methods for Topology.

use crate::ids::{BlockId, PortId, SystemId};
use crate::model::entity::PortOwner;
use crate::model::path::{make_block_path, make_port_path, BLOCK_SEPARATOR};
use crate::model::topology::builder::Topology;

impl Topology {
    pub(crate) fn get_system_path(&self, id: SystemId) -> String {
        let mut parts = Vec::new();
        let mut current = id;
        while let Some(s) = self.systems.get(current) {
            parts.push(s.name().to_string());
            match s.parent() {
                Some(parent) => current = parent,
                None => break,
            }
        }
        parts.reverse();
        parts.join(BLOCK_SEPARATOR)
    }

    pub(crate) fn get_block_path(&self, id: BlockId) -> String {
        let block = self.blocks.get(id).expect("Block not found");
        let system_path = self.get_system_path(block.parent());
        if system_path.is_empty() {
            block.name().to_string()
        } else {
            make_block_path(&system_path, block.name())
        }
    }

    pub(crate) fn get_port_path(&self, id: PortId) -> String {
        let port = self.ports.get(id).expect("Port not found");
        match port.owner() {
            PortOwner::Block(block_id) => {
                make_port_path(&self.get_block_path(*block_id), port.name())
            }
            PortOwner::System(system_id) => {
                make_port_path(&self.get_system_path(*system_id), port.name())
            }
        }
    }
}
