//! Connection management for Topology.

use crate::error::{FlyRulerError, FlyRulerResult};

use crate::ids::PortId;
use crate::model::entity::{PortKind, PortOwner};
use crate::model::topology::builder::Topology;

impl Topology {
    pub(crate) fn connect(
        &mut self,
        src_port_id: PortId,
        dst_port_id: PortId,
    ) -> FlyRulerResult<()> {
        // 获取 src 和 tgt 的 PortData
        let src_port = self
            .ports
            .get(src_port_id)
            .ok_or(FlyRulerError::PortNotFound {
                port_id: src_port_id,
            })?;
        let dst_port = self
            .ports
            .get(dst_port_id)
            .ok_or(FlyRulerError::PortNotFound {
                port_id: dst_port_id,
            })?;

        // 校验 PortKind
        // 有效的源：Output（块输出）、SystemInput（系统输入）、SystemOutput（系统输出）
        // 有效的目标：Input（块输入）、SystemInput（系统输入）、SystemOutput（系统输出）
        // 不允许：Input/State/DiscreteState/Parameter 作为源；Output/State/DiscreteState/Parameter 作为目标
        let is_src_valid = !matches!(
            src_port.kind(),
            PortKind::Input | PortKind::State(_) | PortKind::DiscreteState | PortKind::Parameter
        );
        let is_dst_valid = !matches!(
            dst_port.kind(),
            PortKind::Output(_)
                | PortKind::State(_)
                | PortKind::DiscreteState
                | PortKind::Parameter
        );

        if !is_src_valid {
            return Err(FlyRulerError::ConnectionError {
                src_port_name: self.get_port_path(src_port_id),
                src_port_id,
                tgt_port_name: self.get_port_path(dst_port_id),
                tgt_port_id: dst_port_id,
                reason: "Source port must be an Output, SystemInput or SystemOutput port."
                    .to_string(),
            });
        }

        if !is_dst_valid {
            return Err(FlyRulerError::ConnectionError {
                src_port_name: self.get_port_path(src_port_id),
                src_port_id,
                tgt_port_name: self.get_port_path(dst_port_id),
                tgt_port_id: dst_port_id,
                reason: "Target port must be an Input, SystemInput or SystemOutput port."
                    .to_string(),
            });
        }

        // 检查源端口和目标端口是否在同一连接作用域内
        // 块的连接作用域是其父系统
        // 系统端口的连接作用域是其所属系统本身，或其父系统（用于跨层级连接）
        let src_scope = match src_port.owner() {
            PortOwner::Block(bid) => {
                let block = self
                    .blocks
                    .get(*bid)
                    .ok_or(FlyRulerError::BlockNotFound { block_id: *bid })?;
                block.parent()
            }
            PortOwner::System(sid) => *sid,
        };
        let dst_scope = match dst_port.owner() {
            PortOwner::Block(bid) => {
                let block = self
                    .blocks
                    .get(*bid)
                    .ok_or(FlyRulerError::BlockNotFound { block_id: *bid })?;
                block.parent()
            }
            PortOwner::System(sid) => *sid,
        };

        let same_scope = src_scope == dst_scope;

        // 系统端口与块之间的跨层级连接：
        // 允许系统端口连接到其所在系统内的块，或其父系统内的块
        let sys_port_cross_scope = match (src_port.owner(), dst_port.owner()) {
            (PortOwner::System(sid), PortOwner::Block(bid)) => {
                let block_parent = self.blocks.get(*bid).map(|b| b.parent());
                let sys_parent = self.systems.get(*sid).and_then(|s| s.parent());
                block_parent == Some(*sid) || sys_parent == block_parent
            }
            (PortOwner::Block(bid), PortOwner::System(sid)) => {
                let block_parent = self.blocks.get(*bid).map(|b| b.parent());
                let sys_parent = self.systems.get(*sid).and_then(|s| s.parent());
                block_parent == Some(*sid) || sys_parent == block_parent
            }
            _ => false,
        };

        // 系统端口之间的连接：同级子系统（同一父系统）或祖孙关系
        let related_sys_ports = match (src_port.owner(), dst_port.owner()) {
            (PortOwner::System(s1), PortOwner::System(s2)) if s1 != s2 => {
                let p1 = self.systems.get(*s1).and_then(|s| s.parent());
                let p2 = self.systems.get(*s2).and_then(|s| s.parent());
                let siblings = p1.is_some() && p1 == p2;
                let ancestor = p1 == Some(*s2) || p2 == Some(*s1);
                siblings || ancestor
            }
            _ => false,
        };

        if !same_scope && !sys_port_cross_scope && !related_sys_ports {
            return Err(FlyRulerError::ConnectionError {
                src_port_name: self.get_port_path(src_port_id),
                src_port_id,
                tgt_port_name: self.get_port_path(dst_port_id),
                tgt_port_id: dst_port_id,
                reason: "Source and target ports must belong to blocks/systems within the same parent system."
                    .to_string(),
            });
        }

        // 检查目标端口是否已连接
        if self.connections.contains_key(dst_port_id) {
            return Err(FlyRulerError::ConnectionError {
                src_port_name: self.get_port_path(src_port_id),
                src_port_id,
                tgt_port_name: self.get_port_path(dst_port_id),
                tgt_port_id: dst_port_id,
                reason: "Target port is already connected.".to_string(),
            });
        }

        // 类型检查: src.dtype == tgt.dtype
        let src_port_dtype = src_port.dtype();
        let dst_port_dtype = dst_port.dtype();
        if src_port_dtype != dst_port_dtype {
            return Err(FlyRulerError::ConnectionError {
                src_port_name: self.get_port_path(src_port_id),
                src_port_id,
                tgt_port_name: self.get_port_path(dst_port_id),
                tgt_port_id: dst_port_id,
                reason: format!(
                    "DType mismatch: src {:?} ({:?}) != tgt {:?} ({:?})",
                    self.get_port_path(src_port_id),
                    src_port_dtype,
                    self.get_port_path(dst_port_id),
                    dst_port_dtype
                ),
            });
        }

        // 维度检查: src.dim == tgt.dim
        let src_dim = src_port.dim();
        let dst_dim = dst_port.dim();

        if !src_dim.is_compatible(&dst_dim) {
            return Err(FlyRulerError::ConnectionError {
                src_port_name: self.get_port_path(src_port_id),
                src_port_id,
                tgt_port_name: self.get_port_path(dst_port_id),
                tgt_port_id: dst_port_id,
                reason: format!(
                    "Dimension mismatch: src {:?} ({:?}) != tgt {:?} ({:?})",
                    self.get_port_path(src_port_id),
                    src_dim,
                    self.get_port_path(dst_port_id),
                    dst_dim
                ),
            });
        }

        // 更新 self.connections
        self.connections.insert(dst_port_id, src_port_id);

        Ok(())
    }
}
