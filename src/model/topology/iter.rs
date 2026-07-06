//! Iteration helpers for Topology.

#[cfg(test)]
use crate::ids::SystemId;
use crate::ids::{BlockId, PortId};
use crate::model::entity::PortData;
#[cfg(test)]
use crate::model::entity::{BlockData, SystemData};
use crate::model::topology::builder::Topology;

impl Topology {
    /// 获取排序后的块 ID 列表
    pub(crate) fn sorted_block_ids(&self) -> Vec<BlockId> {
        let mut ids: Vec<BlockId> = self.blocks.keys().collect();
        ids.sort();
        ids
    }

    /// 迭代拓扑中的所有系统
    #[cfg(test)]
    pub(crate) fn iter_systems(&self) -> impl Iterator<Item = (SystemId, &SystemData)> {
        self.systems.iter()
    }

    /// 迭代拓扑中的所有块
    #[cfg(test)]
    pub(crate) fn iter_blocks(&self) -> impl Iterator<Item = (BlockId, &BlockData)> {
        self.blocks.iter()
    }

    /// 迭代拓扑中的所有端口
    pub(crate) fn iter_ports(&self) -> impl Iterator<Item = (PortId, &PortData)> {
        self.ports.iter()
    }
}
