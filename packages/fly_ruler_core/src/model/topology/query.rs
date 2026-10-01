//! Query and accessor methods for Topology.

use crate::error::{FlyRulerError, FlyRulerResult};

#[cfg(test)]
use crate::ids::SystemId;
use crate::ids::{BlockId, PortId};
#[cfg(test)]
use crate::model::entity::SystemData;
use crate::model::entity::{BlockData, PortData, PortKind, PortOwner};
use crate::model::topology::builder::Topology;

impl Topology {
    #[cfg(test)]
    pub(crate) fn get_system_data(&self, system_id: SystemId) -> FlyRulerResult<&SystemData> {
        self.systems
            .get(system_id)
            .ok_or(FlyRulerError::SystemNotFound { system_id })
    }

    /// 获取块的数据
    ///
    /// # 参数
    ///
    /// - `block_id`: 块的 ID
    ///
    /// # 返回值
    ///
    /// 成功时返回块的数据引用，失败时返回错误。
    ///
    /// # 错误
    ///
    /// - `BlockNotFound`: 块不存在
    pub(crate) fn get_block_data(&self, block_id: BlockId) -> FlyRulerResult<&BlockData> {
        self.blocks
            .get(block_id)
            .ok_or(FlyRulerError::BlockNotFound { block_id })
    }

    /// 获取端口的数据
    ///
    /// # 参数
    ///
    /// - `port_id`: 端口的 ID
    ///
    /// # 返回值
    ///
    /// 成功时返回端口的数据引用，失败时返回错误。
    ///
    /// # 错误
    ///
    /// - `PortNotFound`: 端口不存在
    pub(crate) fn get_port_data(&self, port_id: PortId) -> FlyRulerResult<&PortData> {
        self.ports
            .get(port_id)
            .ok_or(FlyRulerError::PortNotFound { port_id })
    }

    /// 获取父系统中的子系统
    ///
    /// # 参数
    ///
    /// - `parent_id`: 父系统的 ID
    /// - `name`: 子系统的名称
    ///
    /// # 返回值
    ///
    /// 成功时返回子系统的 ID，失败时返回错误。
    ///
    /// # 错误
    ///
    /// - `SystemNotFound`: 父系统不存在
    /// - `SubsystemNotInSystem`: 父系统中不存在指定名称的子系统
    #[cfg(test)]
    pub(crate) fn get_child_system(
        &self,
        parent_id: SystemId,
        name: &str,
    ) -> FlyRulerResult<SystemId> {
        if let Some(system_data) = self.systems.get(parent_id) {
            if let Some(child_id) = system_data.get_subsystem(name) {
                Ok(child_id)
            } else {
                Err(FlyRulerError::SubsystemNotInSystem {
                    subsystem_name: name.to_string(),
                    system_name: self.get_system_path(parent_id),
                    system_id: parent_id,
                })
            }
        } else {
            Err(FlyRulerError::SystemNotFound {
                system_id: parent_id,
            })
        }
    }

    /// 获取系统中的子块
    ///
    /// # 参数
    ///
    /// - `parent_id`: 系统的 ID
    /// - `name`: 块的名称
    ///
    /// # 返回值
    ///
    /// 成功时返回块的 ID，失败时返回错误。
    ///
    /// # 错误
    ///
    /// - `SystemNotFound`: 系统不存在
    /// - `BlockNotInSystem`: 系统中不存在指定名称的块
    #[cfg(test)]
    pub(crate) fn get_child_block(
        &self,
        parent_id: SystemId,
        name: &str,
    ) -> FlyRulerResult<BlockId> {
        if let Some(system_data) = self.systems.get(parent_id) {
            if let Some(child_id) = system_data.get_block(name) {
                Ok(child_id)
            } else {
                Err(FlyRulerError::BlockNotInSystem {
                    block_name: name.to_string(),
                    system_name: self.get_system_path(parent_id),
                    system_id: parent_id,
                })
            }
        } else {
            Err(FlyRulerError::SystemNotFound {
                system_id: parent_id,
            })
        }
    }

    /// 获取块中的端口
    ///
    /// # 参数
    ///
    /// - `block_id`: 块的 ID
    /// - `name`: 端口的名称
    ///
    /// # 返回值
    ///
    /// 成功时返回端口的 ID，失败时返回错误。
    ///
    /// # 错误
    ///
    /// - `BlockNotFound`: 块不存在
    /// - `PortNotInBlock`: 块中不存在指定名称的端口
    #[cfg(test)]
    pub(crate) fn get_block_port(&self, block_id: BlockId, name: &str) -> FlyRulerResult<PortId> {
        if let Some(block_data) = self.blocks.get(block_id) {
            if let Some(&port_id) = block_data.get_port(name) {
                Ok(port_id)
            } else {
                Err(FlyRulerError::PortNotInBlock {
                    port_name: name.to_string(),
                    block_name: self.get_block_path(block_id),
                    block_id,
                })
            }
        } else {
            Err(FlyRulerError::BlockNotFound { block_id })
        }
    }

    /// 获取系统中的端口
    ///
    /// 可以获取系统暴露的输入或输出端口。
    ///
    /// # 参数
    ///
    /// - `system_id`: 系统的 ID
    /// - `name`: 端口的名称
    ///
    /// # 返回值
    ///
    /// 成功时返回端口的 ID，失败时返回错误。
    ///
    /// # 错误
    ///
    /// - `SystemNotFound`: 系统不存在
    /// - `PortNotInSystem`: 系统中不存在指定名称的端口
    #[cfg(test)]
    pub(crate) fn get_system_port(
        &self,
        system_id: SystemId,
        name: &str,
    ) -> FlyRulerResult<PortId> {
        if let Some(system_data) = self.systems.get(system_id) {
            if let Some(port_id) = system_data.get_input(name) {
                Ok(port_id)
            } else if let Some(port_id) = system_data.get_output(name) {
                Ok(port_id)
            } else {
                Err(FlyRulerError::PortNotInSystem {
                    port_name: name.to_string(),
                    system_name: self.get_system_path(system_id),
                    system_id,
                })
            }
        } else {
            Err(FlyRulerError::SystemNotFound { system_id })
        }
    }

    /// 获取进入指定端口的连接（源端口）
    ///
    /// 获取连接到指定端口的源端口。由于一个输入端口最多只能有一个输入连接，
    /// 此方法返回 `Result`。
    ///
    /// # 参数
    ///
    /// - `port_id`: 目标端口（输入端口）的 ID
    ///
    /// # 返回值
    ///
    /// - 如果存在连接，返回 `Ok(src_port_id)`
    /// - 如果不存在连接，返回 `None`
    /// - 如果端口不存在，返回错误
    pub(crate) fn get_incoming_connection(
        &self,
        port_id: PortId,
    ) -> FlyRulerResult<Option<PortId>> {
        match self.connections.get(port_id) {
            Some(&src_port_id) => Ok(Some(src_port_id)),
            None => {
                if self.ports.get(port_id).is_none() {
                    return Err(FlyRulerError::PortNotFound { port_id });
                }
                Ok(None)
            }
        }
    }

    /// Resolve a source port through connection chains.
    ///
    /// Walks from a sink port (Input or SystemOutput) to its ultimate source
    /// (Output, SystemInput, or root-level SystemInput).
    ///
    /// # Errors
    ///
    /// Returns `UnconnectedSystemInput` if a non-root SystemInput has no incoming connection.
    /// Returns `UnconnectedSystemOutput` if a SystemOutput has no incoming connection.
    pub(crate) fn resolve_source(&self, port_id: PortId) -> FlyRulerResult<PortId> {
        let mut current_id = port_id;
        loop {
            let port = self.get_port_data(current_id)?;

            match port.kind() {
                PortKind::SystemInput => {
                    // SystemInput: check if it has an incoming connection
                    if let Some(source) = self.get_incoming_connection(current_id)? {
                        current_id = source;
                    } else {
                        // No incoming connection
                        if self.is_root_system_port(current_id)? {
                            // Root system input, stop here (external input)
                            return Ok(current_id);
                        } else {
                            // Unconnected internal system input - error
                            return Err(FlyRulerError::UnconnectedSystemInput {
                                port_id: current_id,
                                port_name: self.get_port_path(current_id),
                            });
                        }
                    }
                }
                PortKind::SystemOutput => {
                    // SystemOutput: must have an incoming connection
                    if let Some(source) = self.get_incoming_connection(current_id)? {
                        current_id = source;
                    } else {
                        return Err(FlyRulerError::UnconnectedSystemOutput {
                            port_id: current_id,
                            port_name: self.get_port_path(current_id),
                        });
                    }
                }
                _ => return Ok(current_id),
            }
        }
    }

    /// 检查端口是否属于根系统
    ///
    /// 根系统是没有父系统的顶级系统。
    ///
    /// # 参数
    ///
    /// - `port_id`: 端口的 ID
    ///
    /// # 返回值
    ///
    /// 成功时返回 `true` 如果端口属于根系统，否则返回 `false`。
    /// 失败时返回错误。
    ///
    /// # 错误
    ///
    /// - `PortNotFound`: 指定的端口不存在
    pub(crate) fn is_root_system_port(&self, port_id: PortId) -> FlyRulerResult<bool> {
        let port = self
            .ports
            .get(port_id)
            .ok_or(FlyRulerError::PortNotFound { port_id })?;

        match port.owner() {
            PortOwner::System(system_id) => {
                let system = self
                    .systems
                    .get(*system_id)
                    .ok_or(FlyRulerError::SystemNotFound {
                        system_id: *system_id,
                    })?;
                Ok(system.parent().is_none())
            }
            PortOwner::Block(_) => Ok(false),
        }
    }

    /// 获取端口所属的块 ID（如果有）
    ///
    /// # 参数
    ///
    /// - `port_id`: 端口的 ID
    ///
    /// # 返回值
    ///
    /// 成功时返回端口所属的块 ID（如果端口属于块），否则返回 `None`。
    /// 失败时返回错误。
    ///
    /// # 错误
    ///
    /// - `PortNotFound`: 指定的端口不存在
    pub(crate) fn get_port_owner_block(&self, port_id: PortId) -> FlyRulerResult<Option<BlockId>> {
        let port = self
            .ports
            .get(port_id)
            .ok_or(FlyRulerError::PortNotFound { port_id })?;

        match port.owner() {
            PortOwner::Block(block_id) => Ok(Some(*block_id)),
            PortOwner::System(_) => Ok(None),
        }
    }
}
