use serde::Serialize;
use slotmap::{SecondaryMap, SlotMap};

use crate::error::{FlyRulerError, FlyRulerResult};

use super::entity::{BlockData, PortData, PortKind, PortOwner, SystemData};
use super::ids::{BlockId, PortId, SystemId};
use super::types::{DType, Dimension, Manifold};

/// System 拓扑结构，管理所有 Block、Port 和它们的连接
///
/// `Topology` 是 FlyRuler 的核心数据结构，用于表示和管理复杂系统的结构。
/// 它维护了系统中的所有实体（System、Block、Port）以及它们之间的连接关系。
///
/// # 结构概述
///
/// - **Systems（系统）**: 分层的系统容器，支持嵌套结构。一个系统可以包含子系统和多个块。
/// - **Blocks（块）**: 系统的基本计算单元，代表一个功能模块。
/// - **Ports（端口）**: 块或系统的输入/输出接口，用于数据交互。
/// - **Connections（连接）**: 端口之间的有向连接，用于数据流。
///
/// # 端口类型
///
/// - **Input**: 块的输入端口，接收来自其他块的数据
/// - **Output**: 块的输出端口，向其他块提供数据
/// - **State**: 连续状态端口，伴随有导数端口
/// - **DiscreteState**: 离散状态端口，伴随有更新端口
/// - **Parameter**: 参数端口，具有默认值
/// - **SystemProxy**: 系统代理端口，指向块的实际端口
///
/// # 连接规则
///
/// 1. 一个输入端口只能连接一个输出端口（多对一关系）
/// 2. 连接的两端数据类型必须相同
/// 3. 连接的两端维度必须兼容
/// 4. 输出端口不能连接到其他输出端口
/// 5. 输入端口不能连接到其他输入端口
///
/// # 例子
///
/// ```rust
/// use fly_ruler_core::core::topology::Topology;
/// use fly_ruler_core::core::types::{Dimension, DType};
///
/// let mut topology = Topology::new();
/// let root = topology.get_root_id();
///
/// // 添加子系统
/// let subsys_id = topology.add_subsystem(Some(root), "MySubsystem").unwrap();
///
/// // 添加块
/// let block_id = topology.add_block(subsys_id, "MyBlock").unwrap();
///
/// // 添加输入和输出端口
/// let input_port = topology.add_input_port_to_block(
///     block_id, "input", Dimension::scalar(), false, DType::F64, "Input data", "unit"
/// ).unwrap();
///
/// let output_port = topology.add_output_port_to_block(
///     block_id, "output", Dimension::scalar(), DType::F64, "Output data", "unit"
/// ).unwrap();
/// ```
#[derive(Debug, Default, Serialize)]
pub struct Topology {
    /// 实体存储 Aernas
    systems: SlotMap<SystemId, SystemData>,
    blocks: SlotMap<BlockId, BlockData>,
    ports: SlotMap<PortId, PortData>,

    /// 图关系 Connectivity
    #[serde(serialize_with = "serialize_connections")]
    connections: SecondaryMap<PortId, PortId>,

    /// 反向索引: target_port_id -> input_proxy_port_id
    /// 用于快速查询某个端口是否被 InputProxy 代理
    #[serde(serialize_with = "serialize_connections")]
    input_proxy_targets: SecondaryMap<PortId, PortId>,

    root_id: SystemId,
}

fn serialize_connections<S>(
    connections: &SecondaryMap<PortId, PortId>,
    serializer: S,
) -> Result<S::Ok, S::Error>
where
    S: serde::Serializer,
{
    use serde::ser::SerializeMap;
    let mut map = serializer.serialize_map(Some(connections.len()))?;
    for (k, v) in connections {
        map.serialize_entry(&format!("{:?}", k), v)?;
    }
    map.end()
}

impl Topology {
    /// 创建一个新的空拓扑结构
    ///
    /// 初始化时会自动创建一个根系统，所有的子系统都可以直接或间接地附加到这个根系统。
    ///
    /// # 返回值
    ///
    /// 返回一个新的 `Topology` 实例，包含一个初始化的根系统。
    ///
    /// # 例子
    ///
    /// ```rust
    /// use fly_ruler_core::core::topology::Topology;
    ///
    /// let topology = Topology::new();
    /// let root_id = topology.get_root_id();
    /// ```
    pub fn new() -> Self {
        let mut systems: SlotMap<SystemId, SystemData> = SlotMap::with_key();
        let root_id = systems.insert(SystemData::root());

        Topology {
            blocks: SlotMap::with_key(),
            ports: SlotMap::with_key(),
            systems,
            connections: SecondaryMap::new(),
            input_proxy_targets: SecondaryMap::new(),
            root_id,
        }
    }

    /// 获取根系统的 ID
    ///
    /// # 返回值
    ///
    /// 返回根系统的 ID，这个 ID 总是存在的，且不会改变。
    ///
    /// # 例子
    ///
    /// ```rust
    /// use fly_ruler_core::core::topology::Topology;
    ///
    /// let topology = Topology::new();
    /// let root_id = topology.get_root_id();
    /// assert!(topology.get_root_id() == root_id);
    /// ```
    pub fn get_root_id(&self) -> SystemId {
        self.root_id
    }

    pub fn get_root_system(&self) -> FlyRulerResult<&SystemData> {
        self.systems
            .get(self.root_id)
            .ok_or(FlyRulerError::SystemNotFound {
                system_id: self.root_id,
            })
    }

    /// 添加一个子系统
    ///
    /// 在指定的父系统下创建一个新的子系统。在同一个父系统中，系统名称必须唯一。
    ///
    /// # 参数
    ///
    /// - `parent_id`: 父系统的 ID。如果为 `None`，则使用根系统作为父系统。
    /// - `name`: 子系统的名称，在父系统中必须唯一。
    ///
    /// # 返回值
    ///
    /// 成功时返回新创建的子系统的 ID，失败时返回错误。
    ///
    /// # 错误
    ///
    /// - `SystemAlreadyExists`: 父系统中已存在同名的子系统
    /// - `SystemNotFound`: 指定的父系统不存在
    ///
    /// # 例子
    ///
    /// ```rust
    /// use fly_ruler_core::core::topology::Topology;
    ///
    /// let mut topology = Topology::new();
    /// let root = topology.get_root_id();
    ///
    /// let subsys = topology.add_subsystem(Some(root), "ControlSystem").unwrap();
    /// assert!(subsys != root);
    /// ```
    pub fn add_subsystem(
        &mut self,
        parent_id: Option<SystemId>,
        name: &str,
    ) -> FlyRulerResult<SystemId> {
        let parent = parent_id.unwrap_or(self.root_id);

        // 1. 检查父系统中是否已存在同名子系统
        if let Some(parent_data) = self.systems.get(parent) {
            if parent_data.contains_subsystem(name) {
                let system_name = self.get_system_path(parent);
                return Err(FlyRulerError::SystemAlreadyExists {
                    system_name,
                    system_id: parent,
                });
            }
        } else {
            return Err(FlyRulerError::SystemNotFound { system_id: parent });
        }

        // 2. 创建 SystemData
        let system_data = SystemData::new(name.to_string(), Some(parent));

        // 3. 插入 SlotMap
        let system_id = self.systems.insert(system_data);

        // 4. 更新 Parent 的 children_systems
        if let Some(parent_data) = self.systems.get_mut(parent) {
            parent_data.add_subsystem(name.to_string(), system_id);
        }

        Ok(system_id)
    }

    /// 在系统中添加一个块（Block）
    ///
    /// 块是系统的基本计算单元。在同一个系统中，块的名称必须唯一。
    ///
    /// # 参数
    ///
    /// - `system_id`: 块所属的系统 ID
    /// - `name`: 块的名称，在所属系统中必须唯一
    ///
    /// # 返回值
    ///
    /// 成功时返回新创建的块的 ID，失败时返回错误。
    ///
    /// # 错误
    ///
    /// - `BlockAlreadyExists`: 所属系统中已存在同名的块
    /// - `SystemNotFound`: 指定的系统不存在
    ///
    /// # 例子
    ///
    /// ```rust
    /// use fly_ruler_core::core::topology::Topology;
    ///
    /// let mut topology = Topology::new();
    /// let root = topology.get_root_id();
    ///
    /// let block_id = topology.add_block(root, "MyGain").unwrap();
    /// ```
    pub fn add_block(&mut self, system_id: SystemId, name: &str) -> FlyRulerResult<BlockId> {
        // 1. 检查系统中是否已存在同名块
        if let Some(system_data) = self.systems.get(system_id) {
            if system_data.contains_block(name) {
                let system_name = self.get_system_path(system_id);
                return Err(FlyRulerError::BlockAlreadyExists {
                    block_name: name.to_string(),
                    system_name,
                    system_id,
                });
            }
        } else {
            return Err(FlyRulerError::SystemNotFound { system_id });
        }

        // 2. 创建 BlockData
        let block_data = BlockData::new(name, system_id);

        // 3. 插入 SlotMap
        let block_id = self.blocks.insert(block_data);

        // 4. 更新系统的 children_blocks
        if let Some(system_data) = self.systems.get_mut(system_id) {
            system_data.add_block(name.to_string(), block_id);
        }

        Ok(block_id)
    }

    /// 为块添加输入端口
    ///
    /// # 参数
    ///
    /// - `block_id`: 块的 ID
    /// - `name`: 端口名称，在块中必须唯一
    /// - `dimension`: 端口的维度信息
    /// - `dtype`: 端口的数据类型
    /// - `description`: 端口的描述文本
    /// - `unit`: 端口数据的单位
    ///
    /// # 返回值
    ///
    /// 成功时返回端口的 ID，失败时返回错误。
    ///
    /// # 错误
    ///
    /// - `PortAlreadyExists`: 块中已存在同名端口
    /// - `BlockNotFound`: 指定的块不存在
    pub fn add_input_to_block(
        &mut self,
        block_id: BlockId,
        name: &str,
        dimension: Dimension,
        dtype: DType,
        description: &str,
        unit: &str,
    ) -> FlyRulerResult<PortId> {
        self.add_port_to_block(
            block_id,
            name,
            PortKind::input(),
            dimension,
            dtype,
            description,
            unit,
        )
    }

    /// 为块添加输出端口
    ///
    /// # 参数
    ///
    /// - `block_id`: 块的 ID
    /// - `name`: 端口名称，在块中必须唯一
    /// - `dimension`: 端口的维度
    /// - `dtype`: 端口的数据类型
    /// - `description`: 端口的描述文本
    /// - `unit`: 端口数据的单位
    /// - `is_input_dependent`: 该输出是否依赖于当前输入
    ///
    /// # 返回值
    ///
    /// 成功时返回端口的 ID，失败时返回错误。
    ///
    /// # 错误
    ///
    /// - `PortAlreadyExists`: 块中已存在同名端口
    /// - `BlockNotFound`: 指定的块不存在
    pub fn add_output_to_block(
        &mut self,
        block_id: BlockId,
        name: &str,
        dimension: Dimension,
        dtype: DType,
        description: &str,
        unit: &str,
        is_input_dependent: bool,
    ) -> FlyRulerResult<PortId> {
        self.add_port_to_block(
            block_id,
            name,
            PortKind::output(is_input_dependent),
            dimension,
            dtype,
            description,
            unit,
        )
    }

    /// 为块添加连续状态端口
    ///
    /// 连续状态端口会自动创建一个对应的导数端口（derivative port），
    /// 用于表示该状态的时间导数。
    ///
    /// # 参数
    ///
    /// - `block_id`: 块的 ID
    /// - `name`: 状态端口名称
    /// - `dimension`: 端口的维度
    /// - `manifold`: 状态所在的流形信息
    /// - `dtype`: 数据类型
    /// - `description`: 描述文本
    /// - `unit`: 单位
    ///
    /// # 返回值
    ///
    /// 成功时返回状态端口的 ID，失败时返回错误。
    ///
    /// # 错误
    ///
    /// 可能返回与 `add_port_to_block` 相同的错误，或端口创建失败的错误。
    pub fn add_state_to_block(
        &mut self,
        block_id: BlockId,
        name: &str,
        dimension: Dimension,
        manifold: Manifold,
        dtype: DType,
        description: &str,
        unit: &str,
    ) -> FlyRulerResult<PortId> {
        self.add_port_to_block(
            block_id,
            name,
            PortKind::state(manifold),
            dimension,
            dtype,
            description,
            unit,
        )
    }

    /// 为块添加离散状态端口
    ///
    /// 离散状态端口会自动创建一个对应的更新端口（update port），
    /// 用于表示该离散状态的更新。
    ///
    /// # 参数
    ///
    /// - `block_id`: 块的 ID
    /// - `name`: 离散状态端口名称
    /// - `dimension`: 端口的维度
    /// - `dtype`: 数据类型
    /// - `description`: 描述文本
    /// - `unit`: 单位
    ///
    /// # 返回值
    ///
    /// 成功时返回离散状态端口的 ID，失败时返回错误。
    pub fn add_discrete_state_to_block(
        &mut self,
        block_id: BlockId,
        name: &str,
        dimension: Dimension,
        dtype: DType,
        description: &str,
        unit: &str,
    ) -> FlyRulerResult<PortId> {
        self.add_port_to_block(
            block_id,
            name,
            PortKind::discrete_state(),
            dimension,
            dtype,
            description,
            unit,
        )
    }

    /// 为块添加参数端口
    ///
    /// 参数端口用于存储块的参数值，可以具有默认值。
    ///
    /// # 参数
    ///
    /// - `block_id`: 块的 ID
    /// - `name`: 参数端口名称
    /// - `dimension`: 端口的维度
    /// - `dtype`: 数据类型
    /// - `description`: 描述文本
    /// - `unit`: 单位
    ///
    /// # 返回值
    ///
    /// 成功时返回参数端口的 ID，失败时返回错误。
    pub fn add_param_to_block(
        &mut self,
        block_id: BlockId,
        name: &str,
        dimension: Dimension,
        dtype: DType,
        description: &str,
        unit: &str,
    ) -> FlyRulerResult<PortId> {
        self.add_port_to_block(
            block_id,
            name,
            PortKind::parameter(),
            dimension,
            dtype,
            description,
            unit,
        )
    }

    /// 向系统暴露一个输入端口
    ///
    /// 这允许外部系统通过暴露的端口连接到内部块的端口。
    ///
    /// # 参数
    ///
    /// - `system_id`: 系统的 ID
    /// - `name`: 暴露的端口名称，在系统中必须唯一
    /// - `target_port_id`: 被暴露的块内端口的 ID
    ///
    /// # 返回值
    ///
    /// 成功时返回暴露的端口的 ID，失败时返回错误。
    ///
    /// # 错误
    ///
    /// - `InvalidPortExpose`: 端口暴露无效
    ///     - 目标端口必须是 Input 或 InputProxy 端口
    ///     - 目标端口必须属于其子系统/块
    ///     - 不能重复暴露同名端口
    ///     - 不能重复暴露同一目标端口
    /// - `SystemNotFound`: 指定的系统不存在
    /// - `PortNotFound`: 指定的目标端口不存在
    pub fn expose_input_for_system(
        &mut self,
        system_id: SystemId,
        name: &str,
        target_port_id: PortId,
    ) -> FlyRulerResult<PortId> {
        // 2. 创建 PortData
        let port = match self.ports.get(target_port_id) {
            Some(port) => {
                // Port 必须是 Input 或 InputProxy
                if !matches!(port.kind(), PortKind::Input | PortKind::InputProxy(_)) {
                    let port_name = self.get_port_path(target_port_id);
                    let system_name = self.get_system_path(system_id);
                    return Err(FlyRulerError::InvalidPortExpose {
                        port_name,
                        port_id: target_port_id,
                        system_name,
                        system_id,
                        reason: "Target port must be an Input or InputProxy port.".to_string(),
                    });
                }
                // Port 必须属于子系统或者子 Block
                if !self.is_port_in_system(target_port_id, system_id) {
                    let port_name = self.get_port_path(target_port_id);
                    let system_name = self.get_system_path(system_id);
                    return Err(FlyRulerError::InvalidPortExpose {
                        port_name,
                        port_id: target_port_id,
                        system_name,
                        system_id,
                        reason: "Target port does not belong to the specified system.".to_string(),
                    });
                }
                // Port 不能已经被暴露
                if let Some(system_data) = self.systems.get(system_id) {
                    // 1. 检查系统中是否已存在同名端口
                    if system_data.contains_exposed_input_name(name) {
                        let system_name = self.get_system_path(system_id);
                        return Err(FlyRulerError::InvalidPortExpose {
                            port_name: name.to_string(),
                            port_id: target_port_id,
                            system_name,
                            system_id,
                            reason: "An exposed input port with the same name already exists in the system."
                                .to_string(),
                        });
                    }
                } else {
                    return Err(FlyRulerError::SystemNotFound { system_id });
                }
                // 2. 检查目标端口是否已经被任意 InputProxy 代理（使用反向索引）
                if self.input_proxy_targets.contains_key(target_port_id) {
                    let port_name = self.get_port_path(target_port_id);
                    let system_name = self.get_system_path(system_id);
                    return Err(FlyRulerError::InvalidPortExpose {
                        port_name,
                        port_id: target_port_id,
                        system_name,
                        system_id,
                        reason: "The target port is already exposed as an input.".to_string(),
                    });
                }
                // 检查目标端口是否已经有连接
                if self.connections.contains_key(target_port_id) {
                    let port_name = self.get_port_path(target_port_id);
                    let system_name = self.get_system_path(system_id);
                    return Err(FlyRulerError::InvalidPortExpose {
                        port_name,
                        port_id: target_port_id,
                        system_name,
                        system_id,
                        reason: "Target port already has an incoming connection.".to_string(),
                    });
                }
                port
            }
            None => {
                return Err(FlyRulerError::PortNotFound {
                    port_id: target_port_id,
                });
            }
        };
        let port_data = PortData::system_input_proxy(
            name,
            target_port_id,
            port.dim(),
            port.dtype(),
            port.description(),
            port.unit(),
            system_id,
        );

        // 3. 插入 SlotMap
        let port_id = self.ports.insert(port_data);

        // 4. 更新系统的 ports
        if let Some(system_data) = self.systems.get_mut(system_id) {
            system_data.add_exposed_input(name.to_string(), port_id);
        }

        // 5. 更新反向索引
        self.input_proxy_targets.insert(target_port_id, port_id);

        Ok(port_id)
    }

    /// 向系统暴露一个输出端口
    ///
    /// 这允许外部系统通过暴露的端口连接到内部块的端口。
    ///
    /// # 参数
    ///
    /// - `system_id`: 系统的 ID
    /// - `name`: 暴露的端口名称，在系统中必须唯一
    /// - `target_port_id`: 被暴露的块内端口的 ID
    ///
    /// # 返回值
    ///
    /// 成功时返回暴露的端口的 ID，失败时返回错误。
    ///
    /// # 错误
    ///
    /// - `InvalidPortExpose`: 端口暴露无效
    ///     - 目标端口必须是 Output 或 OutputProxy 端口
    ///     - 目标端口必须属于其子系统/块
    ///     - 不能重复暴露同名端口
    ///     - 不能重复暴露同一目标端口
    /// - `SystemNotFound`: 指定的系统不存在
    /// - `PortNotFound`: 指定的目标端口不存在
    pub fn expose_output_for_system(
        &mut self,
        system_id: SystemId,
        name: &str,
        target_port_id: PortId,
    ) -> FlyRulerResult<PortId> {
        // 2. 创建 PortData
        let port = match self.ports.get(target_port_id) {
            Some(port) => {
                // Port 必须是 Output 或 OutputProxy
                if !matches!(port.kind(), PortKind::Output(_) | PortKind::OutputProxy(_)) {
                    let port_name = self.get_port_path(target_port_id);
                    let system_name = self.get_system_path(system_id);
                    return Err(FlyRulerError::InvalidPortExpose {
                        port_name,
                        port_id: target_port_id,
                        system_name,
                        system_id,
                        reason: "Target port must be an Output or OutputProxy port.".to_string(),
                    });
                }
                // Port 必须属于子系统或者子 Block
                if !self.is_port_in_system(target_port_id, system_id) {
                    let port_name = self.get_port_path(target_port_id);
                    let system_name = self.get_system_path(system_id);
                    return Err(FlyRulerError::InvalidPortExpose {
                        port_name,
                        port_id: target_port_id,
                        system_name,
                        system_id,
                        reason: "Target port does not belong to the specified system.".to_string(),
                    });
                }
                // Port 不能已经被暴露
                if let Some(system_data) = self.systems.get(system_id) {
                    // 1. 检查系统中是否已存在同名端口
                    if system_data.contains_exposed_output_name(name) {
                        let system_name = self.get_system_path(system_id);
                        return Err(FlyRulerError::InvalidPortExpose {
                            port_name: name.to_string(),
                            port_id: target_port_id,
                            system_name,
                            system_id,
                            reason: "An exposed output port with the same name already exists in the system."
                                .to_string(),
                        });
                    }
                    // 2. 检查目标端口是否已经被暴露为输出端口
                    if system_data.contains_exposed_output(&target_port_id) {
                        let port_name = self.get_port_path(target_port_id);
                        let system_name = self.get_system_path(system_id);
                        return Err(FlyRulerError::InvalidPortExpose {
                            port_name,
                            port_id: target_port_id,
                            system_name,
                            system_id,
                            reason:
                                "The target port is already exposed as an output in the system."
                                    .to_string(),
                        });
                    }
                } else {
                    return Err(FlyRulerError::SystemNotFound { system_id });
                }
                port
            }
            None => {
                return Err(FlyRulerError::PortNotFound {
                    port_id: target_port_id,
                });
            }
        };
        let port_data = PortData::system_output_proxy(
            name,
            target_port_id,
            port.dim(),
            port.dtype(),
            port.description(),
            port.unit(),
            system_id,
        );

        // 3. 插入 SlotMap
        let port_id = self.ports.insert(port_data);

        // 4. 更新系统的 ports
        if let Some(system_data) = self.systems.get_mut(system_id) {
            system_data.add_exposed_output(name.to_string(), port_id);
        }

        Ok(port_id)
    }

    /// 连接两个端口
    ///
    /// 建立从源端口到目标端口的连接。此操作会验证：
    /// 1. 两个端口都存在
    /// 2. 源端口是有效的输出端口
    /// 3. 目标端口是有效的输入端口
    /// 4. 源端口未被连接到根系统的输出端口
    /// 5. 目标端口未被连接到根系统的输入端口
    /// 6. 目标和源端口属于同一个系统层级
    /// 7. 目标端口未被连接
    /// 8. 目标端口未被 InputProxy 代理
    /// 9. 两个端口的数据类型相同
    /// 10. 两个端口的维度兼容
    ///
    /// # 参数
    ///
    /// - `src_port_id`: 源端口（输出端口）的 ID
    /// - `dst_port_id`: 目标端口（输入端口）的 ID
    ///
    /// # 返回值
    ///
    /// 连接成功时返回 `Ok(())`，失败时返回错误。
    ///
    /// # 错误
    ///
    /// - `PortNotFound`: 源或目标端口不存在
    /// - `ConnectionError`: 连接无效，原因可能包括：
    ///   - 源端口不是有效的输出端口
    ///   - 目标端口不是有效的输入端口
    ///   - 源端口是根系统的输出端口
    ///   - 目标端口是根系统的输入端口
    ///   - 源和目标端口不在同一系统层级下
    ///   - 目标端口已被连接
    ///   - 目标端口已被 InputProxy 代理
    ///   - 数据类型不匹配
    ///   - 维度不兼容
    ///
    /// # 例子
    ///
    /// ```rust
    /// use fly_ruler_core::core::topology::Topology;
    /// use fly_ruler_core::core::types::{Dimension, DType};
    ///
    /// let mut topology = Topology::new();
    /// let root = topology.get_root_id();
    ///
    /// let block1 = topology.add_block(root, "Block1").unwrap();
    /// let block2 = topology.add_block(root, "Block2").unwrap();
    ///
    /// let output = topology.add_output_port_to_block(
    ///     block1, "out", Dimension::scalar(), DType::F64, "", ""
    /// ).unwrap();
    ///
    /// let input = topology.add_input_port_to_block(
    ///     block2, "in", Dimension::scalar(), false, DType::F64, "", ""
    /// ).unwrap();
    ///
    /// topology.connect(output, input).unwrap();
    /// ```
    pub fn connect(&mut self, src_port_id: PortId, dst_port_id: PortId) -> FlyRulerResult<()> {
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
        // Src 必须是 Output 或 OutputProxy（子系统的输出）
        // Dst 必须是 Input 或 InputProxy（子系统的输入）
        let is_src_valid = matches!(
            src_port.kind(),
            PortKind::Output(_) | PortKind::OutputProxy(_)
        );
        let is_dst_valid = matches!(dst_port.kind(), PortKind::Input | PortKind::InputProxy(_));

        if !is_src_valid {
            return Err(FlyRulerError::ConnectionError {
                src_port_name: self.get_port_path(src_port_id),
                src_port_id,
                tgt_port_name: self.get_port_path(dst_port_id),
                tgt_port_id: dst_port_id,
                reason: "Source port must be an Output or OutputProxy port.".to_string(),
            });
        }

        if !is_dst_valid {
            return Err(FlyRulerError::ConnectionError {
                src_port_name: self.get_port_path(src_port_id),
                src_port_id,
                tgt_port_name: self.get_port_path(dst_port_id),
                tgt_port_id: dst_port_id,
                reason: "Target port must be an Input or InputProxy port.".to_string(),
            });
        }

        // 校验源端口不能是根系统的输出端口
        if let PortOwner::System(sys_id) = src_port.owner()
            && *sys_id == self.root_id
        {
            return Err(FlyRulerError::ConnectionError {
                src_port_name: self.get_port_path(src_port_id),
                src_port_id,
                tgt_port_name: self.get_port_path(dst_port_id),
                tgt_port_id: dst_port_id,
                reason: "Source port cannot be a root system output port.".to_string(),
            });
        }

        // 校验目标端口不能是根系统的输入端口
        if let PortOwner::System(sys_id) = dst_port.owner()
            && *sys_id == self.root_id
        {
            return Err(FlyRulerError::ConnectionError {
                src_port_name: self.get_port_path(src_port_id),
                src_port_id,
                tgt_port_name: self.get_port_path(dst_port_id),
                tgt_port_id: dst_port_id,
                reason: "Target port cannot be a root system input port.".to_string(),
            });
        }

        // 检查源端口的Owner和目标端口的Owner是否在同一系统层级下
        let src_owner_system = match src_port.owner() {
            PortOwner::Block(bid) => {
                let block = self
                    .blocks
                    .get(*bid)
                    .ok_or(FlyRulerError::BlockNotFound { block_id: *bid })?;
                block.parent()
            }
            PortOwner::System(sid) => {
                let system = self
                    .systems
                    .get(*sid)
                    .ok_or(FlyRulerError::SystemNotFound { system_id: *sid })?;
                system.parent().unwrap()
            }
        };
        let dst_owner_system = match dst_port.owner() {
            PortOwner::Block(bid) => {
                let block = self
                    .blocks
                    .get(*bid)
                    .ok_or(FlyRulerError::BlockNotFound { block_id: *bid })?;
                block.parent()
            }
            PortOwner::System(sid) => {
                let system = self
                    .systems
                    .get(*sid)
                    .ok_or(FlyRulerError::SystemNotFound { system_id: *sid })?;
                system.parent().unwrap()
            }
        };
        if src_owner_system != dst_owner_system {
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

        // 检查目标端口是否已被 InputProxy 代理
        if self.is_proxied_as_input(dst_port_id)? {
            return Err(FlyRulerError::ConnectionError {
                src_port_name: self.get_port_path(src_port_id),
                src_port_id,
                tgt_port_name: self.get_port_path(dst_port_id),
                tgt_port_id: dst_port_id,
                reason: "Target port is already proxied by an InputProxy.".to_string(),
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

    pub fn get_system_path(&self, id: SystemId) -> String {
        let mut parts = Vec::new();
        let mut curr = id;

        // 1. 获取 System 名字
        while let Some(sys) = self.systems.get(curr) {
            parts.push(sys.name().to_string());
            if let Some(parent_id) = sys.parent() {
                curr = parent_id;
            } else {
                break;
            }
        }
        parts.reverse();
        parts.join(".")
    }

    pub fn get_block_path(&self, id: BlockId) -> String {
        let mut parts = Vec::new();
        let curr = id;

        // 1. 获取 Block 名字
        if let Some(blk) = self.blocks.get(curr) {
            parts.push(blk.name().to_string());
            let mut parent_sys = blk.parent();

            // 2. 向上回溯 System 直到 Root
            while let Some(sys) = self.systems.get(parent_sys) {
                // if sys.parent().is_none() {
                //     break;
                // } // Root 通常不显示，或者显示为 root
                parts.push(sys.name().to_string());

                if let Some(p) = sys.parent() {
                    parent_sys = p;
                } else {
                    break;
                }
            }
        }
        parts.reverse();
        parts.join(".")
    }

    pub fn get_port_path(&self, id: PortId) -> String {
        // 1. 获取 Port 名字
        if let Some(port) = self.ports.get(id) {
            let port_name = port.name();
            let owner = port.owner();

            // 2. 获取 Block/System 路径
            let parent_path = match owner {
                PortOwner::Block(bid) => self.get_block_path(*bid),
                PortOwner::System(sid) => self.get_system_path(*sid),
            };

            if parent_path.is_empty() {
                port_name.to_string()
            } else {
                format!("{}::{}", parent_path, port_name)
            }
        } else {
            String::new()
        }
    }
}

// Crate 级辅助方法
#[allow(dead_code)]
impl Topology {
    /// 获取系统的数据
    ///
    /// # 参数
    ///
    /// - `system_id`: 系统的 ID
    ///
    /// # 返回值
    ///
    /// 成功时返回系统的数据引用，失败时返回错误。
    ///
    /// # 错误
    ///
    /// - `SystemNotFound`: 系统不存在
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
    pub(crate) fn get_system_port(
        &self,
        system_id: SystemId,
        name: &str,
    ) -> FlyRulerResult<PortId> {
        if let Some(system_data) = self.systems.get(system_id) {
            if let Some(port_id) = system_data.get_exposed_input(name) {
                Ok(port_id)
            } else if let Some(port_id) = system_data.get_exposed_output(name) {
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

    /// Resolve a source port through proxy chains.
    ///
    /// Stops when reaching:
    /// - A non-proxy port (Output, Input, State, etc.)
    /// - An InputProxy that has no incoming connection (system-level input)
    ///
    /// # Errors
    ///
    /// Returns `UnconnectedSystemProxy` if a non-root InputProxy has no incoming connection.
    pub(crate) fn resolve_source(&self, port_id: PortId) -> FlyRulerResult<PortId> {
        let mut current_id = port_id;
        loop {
            let port = self.get_port_data(current_id)?;

            match port.kind() {
                PortKind::OutputProxy(spec) => {
                    // Output proxy: resolve to the target port (Block Output)
                    current_id = spec.target_port_id();
                }
                PortKind::InputProxy(_) => {
                    // Input proxy: check if it has an incoming connection
                    if let Some(source) = self.get_incoming_connection(current_id)? {
                        current_id = source;
                    } else {
                        // No incoming connection
                        if self.is_root_system_port(current_id)? {
                            // Root system input proxy, stop here
                            return Ok(current_id);
                        } else {
                            // Unconnected internal proxy - error
                            return Err(FlyRulerError::UnconnectedSystemProxy {
                                port_id: current_id,
                                port_name: self.get_port_path(current_id),
                            });
                        }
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

    /// 获取排序后的块 ID 列表
    ///
    /// 用于确保块的处理顺序一致，便于调试和测试。
    ///
    /// # 返回值
    ///
    /// 返回一个包含所有块 ID 的向量，按 ID 排序。
    pub(crate) fn sorted_block_ids(&self) -> Vec<BlockId> {
        let mut ids: Vec<BlockId> = self.blocks.keys().collect();
        ids.sort();
        ids
    }

    /// 迭代拓扑中的所有系统
    ///
    /// # 返回值
    ///
    /// 返回一个迭代器，遍历拓扑中的所有系统。
    pub(crate) fn iter_systems(&self) -> impl Iterator<Item = (SystemId, &SystemData)> {
        self.systems.iter()
    }

    /// 迭代拓扑中的所有块
    ///
    /// # 返回值
    ///
    /// 返回一个迭代器，遍历拓扑中的所有块。
    pub(crate) fn iter_blocks(&self) -> impl Iterator<Item = (BlockId, &BlockData)> {
        self.blocks.iter()
    }

    /// 迭代拓扑中的所有端口
    ///
    /// # 返回值
    ///
    /// 返回一个迭代器，遍历拓扑中的所有端口及其数据。
    ///
    /// # 例子
    //// ```rust
    /// for (port_id, port_data) in topology.iter_ports() {
    ///     println!("Port: {:?}, Name: {}", port_id, port_data.name);
    /// }
    /// ```
    pub(crate) fn iter_ports(&self) -> impl Iterator<Item = (PortId, &PortData)> {
        self.ports.iter()
    }
}

// 内部辅助方法

impl Topology {
    fn add_port_to_block(
        &mut self,
        block_id: BlockId,
        name: &str,
        kind: PortKind,
        dim: Dimension,
        dtype: DType,
        description: &str,
        unit: &str,
    ) -> FlyRulerResult<PortId> {
        // 1. 检查块中是否已存在同名端口
        if let Some(block_data) = self.blocks.get(block_id) {
            if block_data.contains_port(name) {
                let block_name = self.get_block_path(block_id);
                return Err(FlyRulerError::PortAlreadyExists {
                    port_name: name.to_string(),
                    block_name,
                    block_id,
                });
            }
        } else {
            return Err(FlyRulerError::BlockNotFound { block_id });
        }

        // 2. 创建 PortData
        let port_data = PortData::new(
            name.to_string(),
            kind.clone(),
            dim,
            dtype,
            description,
            unit,
            PortOwner::Block(block_id),
        );

        // 3. 插入 SlotMap
        let port_id = self.ports.insert(port_data);

        // 4. 更新块的 ports 和对应的端口列表
        if let Some(block_data) = self.blocks.get_mut(block_id) {
            block_data.add_port(name, port_id, &kind);
        }

        Ok(port_id)
    }

    fn is_port_in_system(&self, port_id: PortId, system_id: SystemId) -> bool {
        // 获取端口数据
        if let Some(port) = self.ports.get(port_id) {
            match port.owner() {
                PortOwner::Block(block_id) => {
                    // 获取块数据
                    if let Some(block) = self.blocks.get(*block_id) {
                        // 检查块所属的系统是否是指定的系统
                        return block.parent() == system_id;
                    }
                }
                PortOwner::System(owner_system_id) => {
                    // 获取系统数据
                    if let Some(system) = self.systems.get(*owner_system_id) {
                        // 检查子系统所属的系统是否是指定的系统
                        return system.parent() == Some(system_id);
                    }
                }
            }
        }
        false
    }

    /// 检查端口是否已被某个 InputProxy 代理
    /// 使用反向索引 input_proxy_targets 实现 O(1) 查询
    fn is_proxied_as_input(&self, port_id: PortId) -> FlyRulerResult<bool> {
        Ok(self.input_proxy_targets.contains_key(port_id))
    }
}

#[cfg(test)]
impl Topology {
    pub fn get_block_data_mut(&mut self, block_id: BlockId) -> FlyRulerResult<&mut BlockData> {
        self.blocks
            .get_mut(block_id)
            .ok_or(FlyRulerError::BlockNotFound { block_id })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// 创建一个基础的拓扑用于测试
    fn setup_basic_topology() -> Topology {
        Topology::new()
    }

    /// 创建一个带有块和端口的拓扑用于测试
    fn setup_topology_with_blocks() -> (Topology, SystemId, BlockId, BlockId, PortId, PortId) {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        let block1 = topology.add_block(root, "Block1").unwrap();
        let block2 = topology.add_block(root, "Block2").unwrap();

        let out_port = topology
            .add_output_to_block(
                block1,
                "output",
                Dimension::Scalar(),
                DType::Float,
                "Output port",
                "unit",
                false,
            )
            .unwrap();

        let in_port = topology
            .add_input_to_block(
                block2,
                "input",
                Dimension::Scalar(),
                DType::Float,
                "Input port",
                "unit",
            )
            .unwrap();

        (topology, root, block1, block2, out_port, in_port)
    }

    // ===================== 系统相关测试 =====================

    #[test]
    fn test_topology_new() {
        let topology = setup_basic_topology();
        let root_id = topology.get_root_id();
        assert!(topology.systems.contains_key(root_id));
    }

    #[test]
    fn test_get_root_id() {
        let topology = setup_basic_topology();
        let root = topology.get_root_id();
        assert_eq!(root, topology.root_id);
    }

    #[test]
    fn test_add_subsystem() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        let subsys = topology.add_subsystem(Some(root), "SubSystem1").unwrap();
        assert!(subsys != root);
        assert!(topology.systems.contains_key(subsys));
    }

    #[test]
    fn test_add_subsystem_with_none_parent() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        let subsys = topology.add_subsystem(None, "SubSystem1").unwrap();
        assert!(subsys != root);
    }

    #[test]
    fn test_add_duplicate_subsystem_fails() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        topology.add_subsystem(Some(root), "SubSystem1").unwrap();
        let result = topology.add_subsystem(Some(root), "SubSystem1");

        assert!(result.is_err());
    }

    #[test]
    fn test_add_subsystem_to_nonexistent_parent_fails() {
        let mut topology = setup_basic_topology();
        let fake_id = SystemId::default();

        let result = topology.add_subsystem(Some(fake_id), "SubSystem1");
        assert!(result.is_err());
    }

    #[test]
    fn test_get_child_system() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        let subsys = topology.add_subsystem(Some(root), "SubSystem1").unwrap();
        let retrieved = topology.get_child_system(root, "SubSystem1").unwrap();
        assert_eq!(subsys, retrieved);
    }

    #[test]
    fn test_get_nonexistent_child_system_fails() {
        let topology = setup_basic_topology();
        let root = topology.get_root_id();

        let result = topology.get_child_system(root, "NonExistent");
        assert!(result.is_err());
    }

    // ===================== 块相关测试 =====================

    #[test]
    fn test_add_block() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        let block = topology.add_block(root, "Block1").unwrap();
        assert!(topology.blocks.contains_key(block));
    }

    #[test]
    fn test_add_block_no_feedthrough() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        let block = topology.add_block(root, "Block1").unwrap();
        let block_data = topology.blocks.get(block).unwrap();
        // No more is_direct_feedthrough; blocks have no output-dependent flag.
        assert_eq!(block_data.has_input_dependent_outputs(&topology), false);
    }

    #[test]
    fn test_add_duplicate_block_fails() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        topology.add_block(root, "Block1").unwrap();
        let result = topology.add_block(root, "Block1");

        assert!(result.is_err());
    }

    #[test]
    fn test_add_block_to_nonexistent_system_fails() {
        let mut topology = setup_basic_topology();
        let fake_id = SystemId::default();

        let result = topology.add_block(fake_id, "Block1");
        assert!(result.is_err());
    }

    #[test]
    fn test_get_child_block() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        let block = topology.add_block(root, "Block1").unwrap();
        let retrieved = topology.get_child_block(root, "Block1").unwrap();
        assert_eq!(block, retrieved);
    }

    #[test]
    fn test_get_nonexistent_child_block_fails() {
        let topology = setup_basic_topology();
        let root = topology.get_root_id();

        let result = topology.get_child_block(root, "NonExistent");
        assert!(result.is_err());
    }

    #[test]
    fn test_iter_blocks() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        topology.add_block(root, "Block1").unwrap();
        topology.add_block(root, "Block2").unwrap();

        let count = topology.iter_blocks().count();
        assert_eq!(count, 2);
    }

    // ===================== 端口相关测试 =====================

    #[test]
    fn test_add_input_port() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let port = topology
            .add_input_to_block(
                block,
                "input",
                Dimension::Scalar(),
                DType::Float,
                "description",
                "unit",
            )
            .unwrap();

        assert!(topology.ports.contains_key(port));
    }

    #[test]
    fn test_add_output_port() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let port = topology
            .add_output_to_block(
                block,
                "output",
                Dimension::Scalar(),
                DType::Float,
                "description",
                "unit",
                false,
            )
            .unwrap();

        assert!(topology.ports.contains_key(port));
    }

    #[test]
    fn test_add_optional_input_port() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let port = topology
            .add_input_to_block(
                block,
                "input",
                Dimension::Scalar(),
                DType::Float,
                "description",
                "unit",
            )
            .unwrap();

        let port_data = topology.ports.get(port).unwrap();
        if let PortKind::Input = port_data.kind() {
        } else {
            panic!("Expected Input port");
        }
    }

    #[test]
    fn test_add_parameter_port() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let port = topology
            .add_param_to_block(
                block,
                "param",
                Dimension::Vector(3),
                DType::Float,
                "description",
                "unit",
            )
            .unwrap();

        assert!(topology.ports.contains_key(port));
    }

    #[test]
    fn test_add_state_port() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let port = topology
            .add_state_to_block(
                block,
                "state",
                Dimension::Scalar(),
                Manifold::Euclidean,
                DType::Float,
                "description",
                "unit",
            )
            .unwrap();

        assert!(topology.ports.contains_key(port));
        // 状态端口应该自动创建导数端口
        assert_eq!(topology.ports.len(), 1); // state port + derivative port
    }

    #[test]
    fn test_add_discrete_state_port() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let port = topology
            .add_discrete_state_to_block(
                block,
                "dstate",
                Dimension::Scalar(),
                DType::Float,
                "description",
                "unit",
            )
            .unwrap();

        assert!(topology.ports.contains_key(port));
        // 离散状态端口应该自动创建更新端口
        assert_eq!(topology.ports.len(), 1); // dstate port + update port
    }

    #[test]
    fn test_add_duplicate_port_fails() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        topology
            .add_input_to_block(block, "port", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();

        let result =
            topology.add_input_to_block(block, "port", Dimension::Scalar(), DType::Float, "", "");
        assert!(result.is_err());
    }

    #[test]
    fn test_get_block_port() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let port = topology
            .add_output_to_block(
                block,
                "output",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
                false,
            )
            .unwrap();

        let retrieved = topology.get_block_port(block, "output").unwrap();
        assert_eq!(port, retrieved);
    }

    #[test]
    fn test_get_nonexistent_port_fails() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let result = topology.get_block_port(block, "NonExistent");
        assert!(result.is_err());
    }

    // ===================== 端口暴露相关测试 =====================

    #[test]
    fn test_expose_input_port_to_system() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let block_port = topology
            .add_input_to_block(block, "input", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();

        let exposed_port = topology
            .expose_input_for_system(root, "exposed_input", block_port)
            .unwrap();

        assert!(topology.ports.contains_key(exposed_port));
    }

    #[test]
    fn test_expose_output_port_to_system() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let block_port = topology
            .add_output_to_block(
                block,
                "output",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
                false,
            )
            .unwrap();

        let exposed_port = topology
            .expose_output_for_system(root, "exposed_output", block_port)
            .unwrap();

        assert!(topology.ports.contains_key(exposed_port));
    }

    #[test]
    fn test_expose_duplicate_port_fails() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let block_port = topology
            .add_input_to_block(block, "input", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();

        topology
            .expose_input_for_system(root, "exposed", block_port)
            .unwrap();

        // 尝试暴露另一个端口但使用相同的暴露名称
        let block_port2 = topology
            .add_input_to_block(block, "input2", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();

        let result = topology.expose_input_for_system(root, "exposed", block_port2);
        assert!(result.is_err());
    }

    #[test]
    fn test_get_system_port() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let block_port = topology
            .add_input_to_block(block, "input", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();

        let exposed_port = topology
            .expose_input_for_system(root, "exposed", block_port)
            .unwrap();

        let retrieved = topology.get_system_port(root, "exposed").unwrap();
        assert_eq!(exposed_port, retrieved);
    }

    // ===================== 连接相关测试 =====================

    #[test]
    fn test_connect_ports() {
        let (mut topology, _, _, _, out_port, in_port) = setup_topology_with_blocks();

        topology.connect(out_port, in_port).unwrap();
        let connection = topology.get_incoming_connection(in_port).unwrap();
        assert_eq!(connection, Some(out_port));
    }

    #[test]
    fn test_connect_nonexistent_source_port_fails() {
        let (mut topology, _, _, _, _, in_port) = setup_topology_with_blocks();
        let fake_port = PortId::default();

        let result = topology.connect(fake_port, in_port);
        assert!(result.is_err());
    }

    #[test]
    fn test_connect_nonexistent_target_port_fails() {
        let (mut topology, _, _, _, out_port, _) = setup_topology_with_blocks();
        let fake_port = PortId::default();

        let result = topology.connect(out_port, fake_port);
        assert!(result.is_err());
    }

    #[test]
    fn test_connect_incompatible_dtype_fails() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        let block1 = topology.add_block(root, "Block1").unwrap();
        let block2 = topology.add_block(root, "Block2").unwrap();

        let out_port = topology
            .add_output_to_block(
                block1,
                "output",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
                false,
            )
            .unwrap();

        let in_port = topology
            .add_input_to_block(block2, "input", Dimension::Scalar(), DType::Bool, "", "")
            .unwrap();

        let result = topology.connect(out_port, in_port);
        assert!(result.is_err());
    }

    #[test]
    fn test_connect_two_output_ports_fails() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        let block1 = topology.add_block(root, "Block1").unwrap();
        let block2 = topology.add_block(root, "Block2").unwrap();

        let out_port1 = topology
            .add_output_to_block(
                block1,
                "output",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
                false,
            )
            .unwrap();

        let out_port2 = topology
            .add_output_to_block(
                block2,
                "output",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
                false,
            )
            .unwrap();

        let result = topology.connect(out_port1, out_port2);
        assert!(result.is_err());
    }

    #[test]
    fn test_connect_two_input_ports_fails() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        let block1 = topology.add_block(root, "Block1").unwrap();
        let block2 = topology.add_block(root, "Block2").unwrap();

        let in_port1 = topology
            .add_input_to_block(block1, "input", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();

        let in_port2 = topology
            .add_input_to_block(block2, "input", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();

        let result = topology.connect(in_port1, in_port2);
        assert!(result.is_err());
    }

    #[test]
    fn test_get_incoming_connection() {
        let (mut topology, _, _, _, out_port, in_port) = setup_topology_with_blocks();

        topology.connect(out_port, in_port).unwrap();

        let connection = topology.get_incoming_connection(in_port).unwrap();
        assert_eq!(connection, Some(out_port));
    }

    #[test]
    fn test_get_incoming_connection_without_connection() {
        let (topology, _, _, _, _, in_port) = setup_topology_with_blocks();

        let connection = topology.get_incoming_connection(in_port).unwrap();
        assert_eq!(connection, None);
    }

    // ===================== 代理相关测试 =====================

    #[test]
    fn test_resolve_source_returns_physical_output() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let block_port = topology
            .add_output_to_block(
                block,
                "output",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
                false,
            )
            .unwrap();

        let resolved = topology.resolve_source(block_port).unwrap();
        assert_eq!(resolved, block_port);
    }

    #[test]
    fn test_resolve_source_through_output_proxy() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let block_output = topology
            .add_output_to_block(
                block,
                "output",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
                false,
            )
            .unwrap();

        let proxy_output = topology
            .expose_output_for_system(root, "exposed_output", block_output)
            .unwrap();

        let resolved = topology.resolve_source(proxy_output).unwrap();
        assert_eq!(resolved, block_output);
    }

    #[test]
    fn test_resolve_source_root_system_input_proxy() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let block_input = topology
            .add_input_to_block(block, "input", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();

        let proxy_input = topology
            .expose_input_for_system(root, "exposed_input", block_input)
            .unwrap();

        // Root system input proxy with no incoming connection should return itself
        let resolved = topology.resolve_source(proxy_input).unwrap();
        assert_eq!(resolved, proxy_input);
    }

    #[test]
    fn test_resolve_source_unconnected_non_root_input_proxy_fails() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        let subsystem = topology.add_subsystem(Some(root), "SubSystem").unwrap();
        let block = topology.add_block(subsystem, "Block1").unwrap();

        let block_input = topology
            .add_input_to_block(block, "input", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();

        let proxy_input = topology
            .expose_input_for_system(subsystem, "exposed_input", block_input)
            .unwrap();

        // Non-root system input proxy with no incoming connection should error
        let result = topology.resolve_source(proxy_input);
        assert!(result.is_err());
    }

    // ===================== 集成测试 =====================

    #[test]
    fn test_create_complex_topology() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        // 创建子系统
        let control_sys = topology.add_subsystem(Some(root), "ControlSystem").unwrap();

        // 在子系统中创建块
        let controller = topology.add_block(control_sys, "Controller").unwrap();
        let filter = topology.add_block(control_sys, "Filter").unwrap();

        // 为块添加端口
        let error_input = topology
            .add_input_to_block(
                controller,
                "error",
                Dimension::Scalar(),
                DType::Float,
                "Error signal",
                "",
            )
            .unwrap();

        let control_output = topology
            .add_output_to_block(
                controller,
                "output",
                Dimension::Scalar(),
                DType::Float,
                "Control output",
                "",
                false,
            )
            .unwrap();

        let filter_input = topology
            .add_input_to_block(
                filter,
                "input",
                Dimension::Scalar(),
                DType::Float,
                "Filter input",
                "",
            )
            .unwrap();

        let filter_output = topology
            .add_output_to_block(
                filter,
                "output",
                Dimension::Scalar(),
                DType::Float,
                "Filter output",
                "",
                false,
            )
            .unwrap();

        // 连接端口
        topology.connect(control_output, filter_input).unwrap();

        // 暴露系统接口
        let _sys_input = topology
            .expose_input_for_system(control_sys, "error_in", error_input)
            .unwrap();

        let _sys_output = topology
            .expose_output_for_system(control_sys, "output_out", filter_output)
            .unwrap();

        // 验证结构
        assert_eq!(topology.iter_blocks().count(), 2);
        assert!(topology.get_incoming_connection(filter_input).unwrap() == Some(control_output));
    }

    #[test]
    fn test_multiple_connections_to_output() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        let source_block = topology.add_block(root, "Source").unwrap();
        let target1 = topology.add_block(root, "Target1").unwrap();
        let target2 = topology.add_block(root, "Target2").unwrap();

        let output = topology
            .add_output_to_block(
                source_block,
                "out",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
                true,
            )
            .unwrap();

        let input1 = topology
            .add_input_to_block(target1, "in", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();

        let input2 = topology
            .add_input_to_block(target2, "in", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();

        // 同一个输出可以连接到多个输入
        topology.connect(output, input1).unwrap();
        topology.connect(output, input2).unwrap();

        assert_eq!(
            topology.get_incoming_connection(input1).unwrap(),
            Some(output)
        );
        assert_eq!(
            topology.get_incoming_connection(input2).unwrap(),
            Some(output)
        );
    }

    #[test]
    fn test_hierarchical_systems() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        let level1 = topology.add_subsystem(Some(root), "Level1").unwrap();
        let level2 = topology.add_subsystem(Some(level1), "Level2").unwrap();
        let _level3 = topology.add_subsystem(Some(level2), "Level3").unwrap();

        assert!(topology.get_child_system(root, "Level1").is_ok());
        assert!(topology.get_child_system(level1, "Level2").is_ok());
        assert!(topology.get_child_system(level2, "Level3").is_ok());
    }

    // ===================== 反向索引测试 =====================

    #[test]
    fn test_input_proxy_targets_index_is_maintained() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let block_input = topology
            .add_input_to_block(block, "input", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();

        // 暴露前，反向索引应为空
        assert!(!topology.input_proxy_targets.contains_key(block_input));

        let _proxy = topology
            .expose_input_for_system(root, "exposed", block_input)
            .unwrap();

        // 暴露后，反向索引应包含该端口
        assert!(topology.input_proxy_targets.contains_key(block_input));
    }

    #[test]
    fn test_is_proxied_as_input_uses_index() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let input1 = topology
            .add_input_to_block(block, "input1", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();
        let input2 = topology
            .add_input_to_block(block, "input2", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();

        // 只暴露 input1
        topology
            .expose_input_for_system(root, "exposed", input1)
            .unwrap();

        assert!(topology.is_proxied_as_input(input1).unwrap());
        assert!(!topology.is_proxied_as_input(input2).unwrap());
    }

    // ===================== 连接验证测试 =====================

    #[test]
    fn test_connect_to_already_proxied_input_fails() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        let block1 = topology.add_block(root, "Block1").unwrap();
        let block2 = topology.add_block(root, "Block2").unwrap();

        let output = topology
            .add_output_to_block(
                block1,
                "output",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
                false,
            )
            .unwrap();
        let input = topology
            .add_input_to_block(block2, "input", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();

        // 先将 input 暴露为系统输入
        topology
            .expose_input_for_system(root, "exposed", input)
            .unwrap();

        // 再尝试连接到已代理的端口应失败
        let result = topology.connect(output, input);
        assert!(result.is_err());
        assert!(format!("{:?}", result).contains("proxied"));
    }

    #[test]
    fn test_connect_to_already_connected_port_fails() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        let block1 = topology.add_block(root, "Block1").unwrap();
        let block2 = topology.add_block(root, "Block2").unwrap();
        let block3 = topology.add_block(root, "Block3").unwrap();

        let out1 = topology
            .add_output_to_block(
                block1,
                "output",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
                false,
            )
            .unwrap();
        let out2 = topology
            .add_output_to_block(
                block2,
                "output",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
                false,
            )
            .unwrap();
        let input = topology
            .add_input_to_block(block3, "input", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();

        // 第一次连接成功
        topology.connect(out1, input).unwrap();

        // 第二次连接到同一端口应失败
        let result = topology.connect(out2, input);
        assert!(result.is_err());
        assert!(format!("{:?}", result).contains("already connected"));
    }

    #[test]
    fn test_connect_root_system_output_as_source_fails() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        let block1 = topology.add_block(root, "Block1").unwrap();
        let block2 = topology.add_block(root, "Block2").unwrap();

        let block_output = topology
            .add_output_to_block(
                block1,
                "output",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
                false,
            )
            .unwrap();
        let block_input = topology
            .add_input_to_block(block2, "input", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();

        // 暴露为根系统的输出
        let root_output = topology
            .expose_output_for_system(root, "sys_out", block_output)
            .unwrap();

        // 尝试用根系统输出作为连接源应失败
        let result = topology.connect(root_output, block_input);
        assert!(result.is_err());
        assert!(format!("{:?}", result).contains("root system"));
    }

    #[test]
    fn test_connect_root_system_input_as_target_fails() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        let block1 = topology.add_block(root, "Block1").unwrap();
        let block2 = topology.add_block(root, "Block2").unwrap();

        let block_output = topology
            .add_output_to_block(
                block1,
                "output",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
                false,
            )
            .unwrap();
        let block_input = topology
            .add_input_to_block(block2, "input", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();

        // 暴露为根系统的输入
        let root_input = topology
            .expose_input_for_system(root, "sys_in", block_input)
            .unwrap();

        // 尝试连接到根系统输入应失败
        let result = topology.connect(block_output, root_input);
        assert!(result.is_err());
        assert!(format!("{:?}", result).contains("root system"));
    }

    #[test]
    fn test_connect_incompatible_dimensions_fails() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        let block1 = topology.add_block(root, "Block1").unwrap();
        let block2 = topology.add_block(root, "Block2").unwrap();

        let output = topology
            .add_output_to_block(
                block1,
                "output",
                Dimension::Vector(3),
                DType::Float,
                "",
                "",
                false,
            )
            .unwrap();
        let input = topology
            .add_input_to_block(block2, "input", Dimension::Vector(5), DType::Float, "", "")
            .unwrap();

        let result = topology.connect(output, input);
        assert!(result.is_err());
        assert!(format!("{:?}", result).contains("Dimension"));
    }

    #[test]
    fn test_connect_cross_system_boundary_fails() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        let subsys1 = topology.add_subsystem(Some(root), "SubSys1").unwrap();
        let subsys2 = topology.add_subsystem(Some(root), "SubSys2").unwrap();

        let block1 = topology.add_block(subsys1, "Block1").unwrap();
        let block2 = topology.add_block(subsys2, "Block2").unwrap();

        let output = topology
            .add_output_to_block(
                block1,
                "output",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
                false,
            )
            .unwrap();
        let input = topology
            .add_input_to_block(block2, "input", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();

        // 跨子系统直接连接应失败
        let result = topology.connect(output, input);
        assert!(result.is_err());
        assert!(format!("{:?}", result).contains("same parent"));
    }

    // ===================== 暴露端口验证测试 =====================

    #[test]
    fn test_expose_output_as_input_fails() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let output = topology
            .add_output_to_block(
                block,
                "output",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
                false,
            )
            .unwrap();

        // 尝试将 Output 暴露为系统输入应失败
        let result = topology.expose_input_for_system(root, "exposed", output);
        assert!(result.is_err());
    }

    #[test]
    fn test_expose_input_as_output_fails() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let input = topology
            .add_input_to_block(block, "input", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();

        // 尝试将 Input 暴露为系统输出应失败
        let result = topology.expose_output_for_system(root, "exposed", input);
        assert!(result.is_err());
    }

    #[test]
    fn test_expose_already_connected_input_fails() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        let block1 = topology.add_block(root, "Block1").unwrap();
        let block2 = topology.add_block(root, "Block2").unwrap();

        let output = topology
            .add_output_to_block(
                block1,
                "output",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
                false,
            )
            .unwrap();
        let input = topology
            .add_input_to_block(block2, "input", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();

        // 先建立连接
        topology.connect(output, input).unwrap();

        // 再尝试暴露已连接的端口应失败
        let result = topology.expose_input_for_system(root, "exposed", input);
        assert!(result.is_err());
        assert!(format!("{:?}", result).contains("incoming connection"));
    }

    #[test]
    fn test_expose_same_port_twice_fails() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let input = topology
            .add_input_to_block(block, "input", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();

        topology
            .expose_input_for_system(root, "exposed1", input)
            .unwrap();

        // 尝试再次暴露同一端口（不同名称）应失败
        let result = topology.expose_input_for_system(root, "exposed2", input);
        assert!(result.is_err());
        assert!(format!("{:?}", result).contains("already exposed"));
    }

    #[test]
    fn test_expose_port_from_different_system_fails() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        let subsys1 = topology.add_subsystem(Some(root), "SubSys1").unwrap();
        let subsys2 = topology.add_subsystem(Some(root), "SubSys2").unwrap();

        let block = topology.add_block(subsys1, "Block1").unwrap();
        let input = topology
            .add_input_to_block(block, "input", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();

        // 尝试在 subsys2 上暴露 subsys1 的端口应失败
        let result = topology.expose_input_for_system(subsys2, "exposed", input);
        assert!(result.is_err());
        assert!(format!("{:?}", result).contains("does not belong"));
    }

    // ===================== 嵌套子系统连接测试 =====================

    #[test]
    fn test_connect_block_to_subsystem_input_proxy() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        // 创建子系统和内部块
        let subsys = topology.add_subsystem(Some(root), "SubSys").unwrap();
        let inner_block = topology.add_block(subsys, "InnerBlock").unwrap();
        let inner_input = topology
            .add_input_to_block(
                inner_block,
                "input",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
            )
            .unwrap();

        // 暴露子系统输入
        let subsys_input = topology
            .expose_input_for_system(subsys, "sys_input", inner_input)
            .unwrap();

        // 在根系统创建源块
        let outer_block = topology.add_block(root, "OuterBlock").unwrap();
        let outer_output = topology
            .add_output_to_block(
                outer_block,
                "output",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
                false,
            )
            .unwrap();

        // 连接外部块到子系统输入
        topology.connect(outer_output, subsys_input).unwrap();

        assert_eq!(
            topology.get_incoming_connection(subsys_input).unwrap(),
            Some(outer_output)
        );
    }

    #[test]
    fn test_connect_subsystem_output_proxy_to_block() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        // 创建子系统和内部块
        let subsys = topology.add_subsystem(Some(root), "SubSys").unwrap();
        let inner_block = topology.add_block(subsys, "InnerBlock").unwrap();
        let inner_output = topology
            .add_output_to_block(
                inner_block,
                "output",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
                false,
            )
            .unwrap();

        // 暴露子系统输出
        let subsys_output = topology
            .expose_output_for_system(subsys, "sys_output", inner_output)
            .unwrap();

        // 在根系统创建目标块
        let outer_block = topology.add_block(root, "OuterBlock").unwrap();
        let outer_input = topology
            .add_input_to_block(
                outer_block,
                "input",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
            )
            .unwrap();

        // 连接子系统输出到外部块
        topology.connect(subsys_output, outer_input).unwrap();

        assert_eq!(
            topology.get_incoming_connection(outer_input).unwrap(),
            Some(subsys_output)
        );
    }

    #[test]
    fn test_connect_two_subsystems() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        // 创建两个子系统
        let subsys1 = topology.add_subsystem(Some(root), "SubSys1").unwrap();
        let subsys2 = topology.add_subsystem(Some(root), "SubSys2").unwrap();

        // SubSys1 内部
        let block1 = topology.add_block(subsys1, "Block1").unwrap();
        let out1 = topology
            .add_output_to_block(
                block1,
                "output",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
                false,
            )
            .unwrap();
        let subsys1_out = topology
            .expose_output_for_system(subsys1, "out", out1)
            .unwrap();

        // SubSys2 内部
        let block2 = topology.add_block(subsys2, "Block2").unwrap();
        let in2 = topology
            .add_input_to_block(block2, "input", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();
        let subsys2_in = topology
            .expose_input_for_system(subsys2, "in", in2)
            .unwrap();

        // 在根系统层级连接两个子系统
        topology.connect(subsys1_out, subsys2_in).unwrap();

        assert_eq!(
            topology.get_incoming_connection(subsys2_in).unwrap(),
            Some(subsys1_out)
        );
    }

    // ===================== 嵌套代理测试 =====================

    #[test]
    fn test_nested_input_proxy_chain() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        // 创建嵌套子系统: Root -> Level1 -> Level2
        let level1 = topology.add_subsystem(Some(root), "Level1").unwrap();
        let level2 = topology.add_subsystem(Some(level1), "Level2").unwrap();

        // 在最内层创建块
        let block = topology.add_block(level2, "DeepBlock").unwrap();
        let block_input = topology
            .add_input_to_block(block, "input", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();

        // 逐层暴露: Block -> Level2 -> Level1 -> Root
        let level2_input = topology
            .expose_input_for_system(level2, "in", block_input)
            .unwrap();
        let level1_input = topology
            .expose_input_for_system(level1, "in", level2_input)
            .unwrap();
        let root_input = topology
            .expose_input_for_system(root, "in", level1_input)
            .unwrap();

        // 验证代理链
        assert!(topology.ports.contains_key(root_input));
        assert!(topology.ports.contains_key(level1_input));
        assert!(topology.ports.contains_key(level2_input));
    }

    #[test]
    fn test_nested_output_proxy_chain() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        // 创建嵌套子系统: Root -> Level1 -> Level2
        let level1 = topology.add_subsystem(Some(root), "Level1").unwrap();
        let level2 = topology.add_subsystem(Some(level1), "Level2").unwrap();

        // 在最内层创建块
        let block = topology.add_block(level2, "DeepBlock").unwrap();
        let block_output = topology
            .add_output_to_block(
                block,
                "output",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
                false,
            )
            .unwrap();

        // 逐层暴露
        let level2_output = topology
            .expose_output_for_system(level2, "out", block_output)
            .unwrap();
        let level1_output = topology
            .expose_output_for_system(level1, "out", level2_output)
            .unwrap();
        let root_output = topology
            .expose_output_for_system(root, "out", level1_output)
            .unwrap();

        // 通过 resolve_source 应该能解析到最终的块输出
        let resolved = topology.resolve_source(root_output).unwrap();
        assert_eq!(resolved, block_output);
    }

    // ===================== resolve_source 测试 =====================

    #[test]
    fn test_resolve_source_through_connected_subsystem() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        // 创建子系统
        let subsys = topology.add_subsystem(Some(root), "SubSys").unwrap();
        let inner_block = topology.add_block(subsys, "InnerBlock").unwrap();
        let inner_input = topology
            .add_input_to_block(
                inner_block,
                "input",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
            )
            .unwrap();
        let subsys_input = topology
            .expose_input_for_system(subsys, "in", inner_input)
            .unwrap();

        // 创建外部源块并连接
        let source_block = topology.add_block(root, "SourceBlock").unwrap();
        let source_output = topology
            .add_output_to_block(
                source_block,
                "output",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
                true,
            )
            .unwrap();
        topology.connect(source_output, subsys_input).unwrap();

        // resolve_source 应通过连接解析到实际源
        let resolved = topology.resolve_source(subsys_input).unwrap();
        assert_eq!(resolved, source_output);
    }

    // ===================== 路径测试 =====================

    #[test]
    fn test_get_system_path() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        let level1 = topology.add_subsystem(Some(root), "Level1").unwrap();
        let level2 = topology.add_subsystem(Some(level1), "Level2").unwrap();

        let path = topology.get_system_path(level2);
        assert!(path.contains("Level1"));
        assert!(path.contains("Level2"));
    }

    #[test]
    fn test_get_block_path() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        let subsys = topology.add_subsystem(Some(root), "SubSys").unwrap();
        let block = topology.add_block(subsys, "MyBlock").unwrap();

        let path = topology.get_block_path(block);
        assert!(path.contains("SubSys"));
        assert!(path.contains("MyBlock"));
    }

    #[test]
    fn test_get_port_path() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        let subsys = topology.add_subsystem(Some(root), "SubSys").unwrap();
        let block = topology.add_block(subsys, "MyBlock").unwrap();
        let port = topology
            .add_input_to_block(block, "my_input", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();

        let path = topology.get_port_path(port);
        assert!(path.contains("SubSys"));
        assert!(path.contains("MyBlock"));
        assert!(path.contains("my_input"));
    }

    // ===================== 状态端口测试 =====================

    #[test]
    fn test_state_port_with_different_manifolds() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let euclidean = topology
            .add_state_to_block(
                block,
                "state_e",
                Dimension::Vector(3),
                Manifold::Euclidean,
                DType::Float,
                "Euclidean state",
                "",
            )
            .unwrap();

        let quaternion = topology
            .add_state_to_block(
                block,
                "state_q",
                Dimension::Vector(4),
                Manifold::Quaternion,
                DType::Float,
                "Quaternion state",
                "",
            )
            .unwrap();

        assert!(topology.ports.contains_key(euclidean));
        assert!(topology.ports.contains_key(quaternion));
    }

    // ===================== 参数端口测试 =====================

    #[test]
    fn test_parameter_port() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1").unwrap();

        let param = topology
            .add_param_to_block(
                block,
                "gains",
                Dimension::Vector(3),
                DType::Float,
                "PID gains",
                "",
            )
            .unwrap();

        let port_data = topology.ports.get(param).unwrap();
        if let PortKind::Parameter = port_data.kind() {
        } else {
            panic!("Expected Parameter port");
        }
    }

    // ===================== 复杂集成测试 =====================

    #[test]
    fn test_pid_controller_topology() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        // 创建 PID 控制器子系统
        let pid_sys = topology.add_subsystem(Some(root), "PIDController").unwrap();

        // 创建误差计算块
        let error_block = topology.add_block(pid_sys, "ErrorCalc").unwrap();
        let setpoint = topology
            .add_input_to_block(
                error_block,
                "setpoint",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
            )
            .unwrap();
        let feedback = topology
            .add_input_to_block(
                error_block,
                "feedback",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
            )
            .unwrap();
        let error_out = topology
            .add_output_to_block(
                error_block,
                "error",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
                true,
            )
            .unwrap();

        // 创建 P 块
        let p_block = topology.add_block(pid_sys, "PGain").unwrap();
        let p_in = topology
            .add_input_to_block(p_block, "in", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();
        let _kp = topology
            .add_param_to_block(p_block, "Kp", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();
        let p_out = topology
            .add_output_to_block(
                p_block,
                "out",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
                false,
            )
            .unwrap();

        // 创建 I 块（带状态）
        let i_block = topology.add_block(pid_sys, "Integrator").unwrap();
        let i_in = topology
            .add_input_to_block(i_block, "in", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();
        let _i_state = topology
            .add_state_to_block(
                i_block,
                "integral",
                Dimension::Scalar(),
                Manifold::Euclidean,
                DType::Float,
                "",
                "",
            )
            .unwrap();
        let i_out = topology
            .add_output_to_block(
                i_block,
                "out",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
                false,
            )
            .unwrap();

        // 创建求和块
        let sum_block = topology.add_block(pid_sys, "Sum").unwrap();
        let sum_p = topology
            .add_input_to_block(sum_block, "p", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();
        let sum_i = topology
            .add_input_to_block(sum_block, "i", Dimension::Scalar(), DType::Float, "", "")
            .unwrap();
        let sum_out = topology
            .add_output_to_block(
                sum_block,
                "out",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
                false,
            )
            .unwrap();

        // 内部连接
        topology.connect(error_out, p_in).unwrap();
        topology.connect(error_out, i_in).unwrap();
        topology.connect(p_out, sum_p).unwrap();
        topology.connect(i_out, sum_i).unwrap();

        // 暴露系统接口
        let _sys_setpoint = topology
            .expose_input_for_system(pid_sys, "setpoint", setpoint)
            .unwrap();
        let _sys_feedback = topology
            .expose_input_for_system(pid_sys, "feedback", feedback)
            .unwrap();
        let _sys_output = topology
            .expose_output_for_system(pid_sys, "control", sum_out)
            .unwrap();

        // 验证
        assert_eq!(topology.iter_blocks().count(), 4);
        assert!(topology.get_system_port(pid_sys, "setpoint").is_ok());
        assert!(topology.get_system_port(pid_sys, "feedback").is_ok());
        assert!(topology.get_system_port(pid_sys, "control").is_ok());
    }

    #[test]
    fn test_cascade_control_topology() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        // 外环控制器
        let outer_sys = topology
            .add_subsystem(Some(root), "OuterController")
            .unwrap();
        let outer_block = topology.add_block(outer_sys, "Controller").unwrap();
        let outer_in = topology
            .add_input_to_block(
                outer_block,
                "error",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
            )
            .unwrap();
        let outer_out = topology
            .add_output_to_block(
                outer_block,
                "output",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
                false,
            )
            .unwrap();
        let outer_sys_in = topology
            .expose_input_for_system(outer_sys, "in", outer_in)
            .unwrap();
        let outer_sys_out = topology
            .expose_output_for_system(outer_sys, "out", outer_out)
            .unwrap();

        // 内环控制器
        let inner_sys = topology
            .add_subsystem(Some(root), "InnerController")
            .unwrap();
        let inner_block = topology.add_block(inner_sys, "Controller").unwrap();
        let inner_in = topology
            .add_input_to_block(
                inner_block,
                "setpoint",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
            )
            .unwrap();
        let inner_out = topology
            .add_output_to_block(
                inner_block,
                "output",
                Dimension::Scalar(),
                DType::Float,
                "",
                "",
                false,
            )
            .unwrap();
        let inner_sys_in = topology
            .expose_input_for_system(inner_sys, "in", inner_in)
            .unwrap();
        let _inner_sys_out = topology
            .expose_output_for_system(inner_sys, "out", inner_out)
            .unwrap();

        // 级联连接: outer -> inner
        topology.connect(outer_sys_out, inner_sys_in).unwrap();

        // 暴露外环输入到根系统
        let _root_in = topology
            .expose_input_for_system(root, "reference", outer_sys_in)
            .unwrap();

        // 验证级联连接
        assert_eq!(
            topology.get_incoming_connection(inner_sys_in).unwrap(),
            Some(outer_sys_out)
        );
    }

    #[test]
    fn test_feedthrough_block_marking() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        let direct_block = topology.add_block(root, "DirectBlock").unwrap();
        let normal_block = topology.add_block(root, "NormalBlock").unwrap();

        let direct_data = topology.blocks.get(direct_block).unwrap();
        let normal_data = topology.blocks.get(normal_block).unwrap();

        // No more is_direct_feedthrough on BlockData; instead check output ports.
        assert_eq!(direct_data.has_input_dependent_outputs(&topology), false);
        assert_eq!(normal_data.has_input_dependent_outputs(&topology), false);
    }

    #[test]
    fn test_complex_multi_dimensional_connections() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        let block1 = topology.add_block(root, "MatrixSource").unwrap();
        let block2 = topology.add_block(root, "MatrixSink").unwrap();

        // 矩阵输出
        let matrix_out = topology
            .add_output_to_block(
                block1,
                "matrix",
                Dimension::Matrix(3, 3),
                DType::Float,
                "3x3 Matrix",
                "",
                true,
            )
            .unwrap();

        // 兼容的矩阵输入
        let matrix_in = topology
            .add_input_to_block(
                block2,
                "matrix",
                Dimension::Matrix(3, 3),
                DType::Float,
                "3x3 Matrix",
                "",
            )
            .unwrap();

        topology.connect(matrix_out, matrix_in).unwrap();
        assert_eq!(
            topology.get_incoming_connection(matrix_in).unwrap(),
            Some(matrix_out)
        );
    }
}
