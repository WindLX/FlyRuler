use log::debug;
use serde::Serialize;
use slotmap::{SecondaryMap, SlotMap};

use super::entity::{BlockData, PortData, PortKind, PortOwner, SystemData};
use super::ids::{BlockId, PortId, SystemId};
use super::types::{DType, Dimension, Manifold};
use crate::error::{FlyRulerError, FlyRulerResult};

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
/// let block_id = topology.add_block(subsys_id, "MyBlock", "SomeType", false).unwrap();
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
#[derive(Debug, Serialize)]
pub struct Topology {
    /// 实体存储 Aernas
    pub systems: SlotMap<SystemId, SystemData>,
    pub blocks: SlotMap<BlockId, BlockData>,
    pub ports: SlotMap<PortId, PortData>,

    /// 图关系 Connectivity
    #[serde(serialize_with = "serialize_connections")]
    pub connections: SecondaryMap<PortId, PortId>,

    pub root_id: SystemId,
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
        debug!("Initializing FlyRuler PyTopology");

        let mut systems: SlotMap<SystemId, SystemData> = SlotMap::with_key();
        let root_id = systems.insert(SystemData::root());

        Topology {
            blocks: SlotMap::with_key(),
            ports: SlotMap::with_key(),
            systems,
            connections: SecondaryMap::new(),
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
            if parent_data.children_systems.contains_key(name) {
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
            parent_data
                .children_systems
                .insert(name.to_string(), system_id);
        }

        debug!("Added subsystem {:?} to parent {:?}", system_id, parent);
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
    /// - `type_name`: 块的类型名称（例如"Integrator"、"Gain"等）
    /// - `is_direct_feedthrough`: 标记该块是否存在直馈关系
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
    /// let block_id = topology.add_block(root, "MyGain", "Gain", false).unwrap();
    /// ```
    pub fn add_block(
        &mut self,
        system_id: SystemId,
        name: &str,
        type_name: &str,
        is_direct_feedthrough: bool,
    ) -> FlyRulerResult<BlockId> {
        // 1. 检查系统中是否已存在同名块
        if let Some(system_data) = self.systems.get(system_id) {
            if system_data.children_blocks.contains_key(name) {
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
        let block_data = BlockData::new(
            name.to_string(),
            system_id,
            type_name.to_string(),
            is_direct_feedthrough,
        );

        // 3. 插入 SlotMap
        let block_id = self.blocks.insert(block_data);

        // 4. 更新系统的 children_blocks
        if let Some(system_data) = self.systems.get_mut(system_id) {
            system_data
                .children_blocks
                .insert(name.to_string(), block_id);
        }

        debug!("Added block {:?} to system {:?}", block_id, system_id);
        Ok(block_id)
    }

    /// 为块添加输入端口
    ///
    /// # 参数
    ///
    /// - `block_id`: 块的 ID
    /// - `name`: 端口名称，在块中必须唯一
    /// - `dimension`: 端口的维度信息
    /// - `optional`: 是否为可选端口（可选端口可以没有输入连接）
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
    pub fn add_input_port_to_block(
        &mut self,
        block_id: BlockId,
        name: &str,
        dimension: Dimension,
        optional: bool,
        dtype: DType,
        description: &str,
        unit: &str,
    ) -> FlyRulerResult<PortId> {
        self.add_port_to_block(
            block_id,
            name,
            PortKind::input(optional),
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
    ///
    /// # 返回值
    ///
    /// 成功时返回端口的 ID，失败时返回错误。
    ///
    /// # 错误
    ///
    /// - `PortAlreadyExists`: 块中已存在同名端口
    /// - `BlockNotFound`: 指定的块不存在
    pub fn add_output_port_to_block(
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
            PortKind::output(),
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
    pub fn add_state_port_to_block(
        &mut self,
        block_id: BlockId,
        name: &str,
        dimension: Dimension,
        manifold: Manifold,
        dtype: DType,
        description: &str,
        unit: &str,
    ) -> FlyRulerResult<PortId> {
        let derivative_port = self.add_port_to_block(
            block_id,
            &format!("{}_derivative", name),
            PortKind::derivative(),
            dimension,
            dtype,
            &format!("Derivative of state port {}", name),
            unit,
        )?;

        self.add_port_to_block(
            block_id,
            name,
            PortKind::state(manifold, derivative_port),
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
    /// - `manifold`: 状态所在的流形信息
    /// - `dtype`: 数据类型
    /// - `description`: 描述文本
    /// - `unit`: 单位
    ///
    /// # 返回值
    ///
    /// 成功时返回离散状态端口的 ID，失败时返回错误。
    pub fn add_discrete_state_port_to_block(
        &mut self,
        block_id: BlockId,
        name: &str,
        dimension: Dimension,
        manifold: Manifold,
        dtype: DType,
        description: &str,
        unit: &str,
    ) -> FlyRulerResult<PortId> {
        let update_port = self.add_port_to_block(
            block_id,
            &format!("{}_update", name),
            PortKind::output(),
            dimension,
            dtype,
            &format!("Update port for discrete state {}", name),
            unit,
        )?;

        self.add_port_to_block(
            block_id,
            name,
            PortKind::discrete_state(manifold, update_port),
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
    /// - `default_value`: 参数的默认值，为 `None` 时表示无默认值
    /// - `dtype`: 数据类型
    /// - `description`: 描述文本
    /// - `unit`: 单位
    ///
    /// # 返回值
    ///
    /// 成功时返回参数端口的 ID，失败时返回错误。
    pub fn add_param_port_to_block(
        &mut self,
        block_id: BlockId,
        name: &str,
        dimension: Dimension,
        default_value: Option<Vec<f64>>,
        dtype: DType,
        description: &str,
        unit: &str,
    ) -> FlyRulerResult<PortId> {
        match default_value {
            None => {}
            Some(ref v) => {
                let expected_len = dimension.num_elements();
                let actual_len = v.len();
                if expected_len != actual_len {
                    return Err(FlyRulerError::DimensionMismatch {
                        expected: dimension,
                        actual: Dimension::vector(actual_len),
                        context: format!(
                            "Parameter default value length does not match dimension for port '{}'",
                            name
                        ),
                    });
                }
            }
        }

        self.add_port_to_block(
            block_id,
            name,
            PortKind::parameter(default_value),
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
    /// - `PortAlreadyExposed`: 系统中已存在同名的暴露端口
    /// - `SystemNotFound`: 指定的系统不存在
    /// - `PortNotFound`: 指定的目标端口不存在
    pub fn expose_input_port_for_system(
        &mut self,
        system_id: SystemId,
        name: &str,
        target_port_id: PortId,
    ) -> FlyRulerResult<PortId> {
        // 1. 检查系统中是否已存在同名端口
        if let Some(system_data) = self.systems.get(system_id) {
            if system_data.exposed_inputs.contains_key(name) {
                let system_name = self.get_system_path(system_id);
                return Err(FlyRulerError::PortAlreadyExposed {
                    port_name: name.to_string(),
                    system_name,
                    system_id,
                });
            }
        } else {
            return Err(FlyRulerError::SystemNotFound { system_id });
        }

        // 2. 检查目标端口是否存在
        if !self.ports.contains_key(target_port_id) {
            return Err(FlyRulerError::PortNotFound {
                port_id: target_port_id,
            });
        }

        // 3. 创建 PortData
        let port = match self.ports.get(target_port_id) {
            Some(port) => port,
            None => {
                return Err(FlyRulerError::PortNotFound {
                    port_id: target_port_id,
                });
            }
        };
        let port_data = PortData::new(
            name.to_string(),
            PortKind::system_proxy(target_port_id),
            PortOwner::System(system_id),
            port.dim,
            port.dtype,
            &port.description,
            &port.unit,
        );

        // 3. 插入 SlotMap
        let port_id = self.ports.insert(port_data);

        // 4. 更新系统的 ports
        if let Some(system_data) = self.systems.get_mut(system_id) {
            system_data.exposed_inputs.insert(name.to_string(), port_id);
        }

        debug!("Expose input port {:?} for system {:?}", port_id, system_id);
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
    /// - `PortAlreadyExposed`: 系统中已存在同名的暴露端口
    /// - `SystemNotFound`: 指定的系统不存在
    /// - `PortNotFound`: 指定的目标端口不存在
    pub fn expose_output_port_for_system(
        &mut self,
        system_id: SystemId,
        name: &str,
        target_port_id: PortId,
    ) -> FlyRulerResult<PortId> {
        // 1. 检查系统中是否已存在同名端口
        if let Some(system_data) = self.systems.get(system_id) {
            if system_data.exposed_outputs.contains_key(name) {
                let system_name = self.get_system_path(system_id);
                return Err(FlyRulerError::PortAlreadyExposed {
                    port_name: name.to_string(),
                    system_name,
                    system_id,
                });
            }
        } else {
            return Err(FlyRulerError::SystemNotFound { system_id });
        }

        // 2. 检查目标端口是否存在
        if !self.ports.contains_key(target_port_id) {
            return Err(FlyRulerError::PortNotFound {
                port_id: target_port_id,
            });
        }

        // 3. 创建 PortData
        let port = match self.ports.get(target_port_id) {
            Some(port) => port,
            None => {
                return Err(FlyRulerError::PortNotFound {
                    port_id: target_port_id,
                });
            }
        };
        let port_data = PortData::new(
            name.to_string(),
            PortKind::system_proxy(target_port_id),
            PortOwner::System(system_id),
            port.dim,
            port.dtype,
            &port.description,
            &port.unit,
        );

        // 3. 插入 SlotMap
        let port_id = self.ports.insert(port_data);

        // 4. 更新系统的 ports
        if let Some(system_data) = self.systems.get_mut(system_id) {
            system_data
                .exposed_outputs
                .insert(name.to_string(), port_id);
        }

        debug!(
            "Expose output port {:?} for system {:?}",
            port_id, system_id
        );
        Ok(port_id)
    }

    /// 连接两个端口
    ///
    /// 建立从源端口到目标端口的连接。此操作会验证：
    /// 1. 两个端口都存在
    /// 2. 源端口是有效的输出端口
    /// 3. 目标端口是有效的输入端口
    /// 4. 两个端口的数据类型相同
    /// 5. 两个端口的维度兼容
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
    /// let block1 = topology.add_block(root, "Block1", "Type1", false).unwrap();
    /// let block2 = topology.add_block(root, "Block2", "Type2", false).unwrap();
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
        // 1. 获取 src 和 tgt 的 PortData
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

        // 2. 校验 PortKind
        // Src 必须是 Output/Proxy(指向Src)
        let is_src_valid = matches!(
            src_port.kind,
            PortKind::Output(_) | PortKind::SystemProxy(_)
        );

        // Tgt 必须是 Input/Proxy(指向Tgt)
        let is_dst_valid = matches!(dst_port.kind, PortKind::Input(_) | PortKind::SystemProxy(_));

        if !is_src_valid {
            return Err(FlyRulerError::ConnectionError {
                src_port_name: self.get_port_path(src_port_id),
                src_port_id,
                tgt_port_name: self.get_port_path(dst_port_id),
                tgt_port_id: dst_port_id,
                reason: "Source port is not a valid source.".to_string(),
            });
        }

        if !is_dst_valid {
            return Err(FlyRulerError::ConnectionError {
                src_port_name: self.get_port_path(src_port_id),
                src_port_id,
                tgt_port_name: self.get_port_path(dst_port_id),
                tgt_port_id: dst_port_id,
                reason: "Target port is not a valid target.".to_string(),
            });
        }

        // 3. 类型检查: src.dtype == tgt.dtype
        if src_port.dtype != dst_port.dtype {
            return Err(FlyRulerError::ConnectionError {
                src_port_name: self.get_port_path(src_port_id),
                src_port_id,
                tgt_port_name: self.get_port_path(dst_port_id),
                tgt_port_id: dst_port_id,
                reason: format!(
                    "DType mismatch: src {:?} ({:?}) != tgt {:?} ({:?})",
                    self.get_port_path(src_port_id),
                    src_port.dtype,
                    self.get_port_path(dst_port_id),
                    dst_port.dtype
                ),
            });
        }

        // 4. 维度检查: src.dim == tgt.dim
        let src_dim = src_port.dim;
        let dst_dim = dst_port.dim;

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

        // 5. 更新 self.connections
        self.connections.insert(dst_port_id, src_port_id);
        debug!(
            "Connected source port {:?} to target port {:?}",
            src_port_id, dst_port_id
        );
        Ok(())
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
    pub fn get_child_system(&self, parent_id: SystemId, name: &str) -> FlyRulerResult<SystemId> {
        if let Some(system_data) = self.systems.get(parent_id) {
            if let Some(&child_id) = system_data.children_systems.get(name) {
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
    pub fn get_child_block(&self, parent_id: SystemId, name: &str) -> FlyRulerResult<BlockId> {
        if let Some(system_data) = self.systems.get(parent_id) {
            if let Some(&child_id) = system_data.children_blocks.get(name) {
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
    pub fn get_block_port(&self, block_id: BlockId, name: &str) -> FlyRulerResult<PortId> {
        if let Some(block_data) = self.blocks.get(block_id) {
            if let Some(&port_id) = block_data.ports.get(name) {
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
    pub fn get_system_port(&self, system_id: SystemId, name: &str) -> FlyRulerResult<PortId> {
        if let Some(system_data) = self.systems.get(system_id) {
            if let Some(&port_id) = system_data.exposed_inputs.get(name) {
                Ok(port_id)
            } else if let Some(&port_id) = system_data.exposed_outputs.get(name) {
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

    /// 递归解析 SystemProxy 端口
    ///
    /// 递归解析 SystemProxy 端口，直到找到实际的物理端口（即块的端口）。
    /// 如果传入的端口本身不是 Proxy，则直接返回该端口 ID。
    ///
    /// # 参数
    ///
    /// - `port_id`: 要解析的端口 ID，可以是 Proxy 端口或物理端口
    ///
    /// # 返回值
    ///
    /// 返回最终的物理端口 ID。
    ///
    /// # 错误
    ///
    /// - `PortNotFound`: 端口不存在或 Proxy 链中断
    ///
    /// # 例子
    ///
    /// ```rust
    /// // 假设有一个指向块端口的 Proxy 端口
    /// let physical_port_id = topology.resolve_proxy(proxy_port_id).unwrap();
    /// ```
    pub fn resolve_proxy(&self, port_id: PortId) -> FlyRulerResult<PortId> {
        let mut current_id = port_id;
        loop {
            let port = self
                .ports
                .get(current_id)
                .ok_or(FlyRulerError::PortNotFound {
                    port_id: current_id,
                })?;

            match &port.kind {
                PortKind::SystemProxy(spec) => {
                    current_id = spec.target_port_id;
                }
                _ => return Ok(current_id),
            }
        }
    }

    /// 获取进入指定端口的连接（源端口）
    ///
    /// 获取连接到指定端口的源端口。由于一个输入端口最多只能有一个输入连接，
    /// 此方法返回 `Option`。
    ///
    /// # 参数
    ///
    /// - `port_id`: 目标端口（输入端口）的 ID
    ///
    /// # 返回值
    ///
    /// - 如果存在连接，返回 `Ok(Some(src_port_id))`
    /// - 如果不存在连接，返回 `Ok(None)`
    /// - 如果端口不存在或发生其他错误，返回 `Err`
    pub fn get_incoming_connection(&self, port_id: PortId) -> FlyRulerResult<Option<PortId>> {
        match self.connections.get(port_id) {
            Some(&src_port_id) => Ok(Some(src_port_id)),
            None => Ok(None),
        }
    }

    /// 迭代拓扑中的所有块
    ///
    /// # 返回值
    ///
    /// 返回一个迭代器，遍历拓扑中的所有块及其数据。
    ///
    /// # 例子
    ///
    /// ```rust
    /// for (block_id, block_data) in topology.iter_blocks() {
    ///     println!("Block: {:?}, Name: {}", block_id, block_data.name);
    /// }
    /// ```
    pub fn iter_blocks(&self) -> impl Iterator<Item = (BlockId, &BlockData)> {
        self.blocks.iter()
    }

    /// 将拓扑结构序列化为 JSON 字符串
    ///
    /// 用于调试和检查拓扑的内容。输出包括所有系统、块、端口和连接的完整信息。
    ///
    /// # 返回值
    ///
    /// 成功时返回 JSON 字符串，失败时返回序列化错误。
    ///
    /// # 例子
    ///
    /// ```rust
    /// let json_str = topology.to_json().unwrap();
    /// println!("{}", json_str);
    /// ```
    pub fn to_json(&self) -> FlyRulerResult<String> {
        // 为了方便调试，我们将整个 PyTopology 结构序列化
        // 实际中可能只序列化核心的图结构
        serde_json::to_string_pretty(&self).map_err(FlyRulerError::SerializationError)
    }

    pub fn get_system_path(&self, id: SystemId) -> String {
        let mut parts = Vec::new();
        let mut curr = id;

        // 1. 获取 System 名字
        while let Some(sys) = self.systems.get(curr) {
            parts.push(sys.name.clone());
            if let Some(parent_id) = sys.parent {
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
            parts.push(blk.name.clone());
            let mut parent_sys = blk.parent;

            // 2. 向上回溯 System 直到 Root
            while let Some(sys) = self.systems.get(parent_sys) {
                if sys.parent.is_none() {
                    break;
                } // Root 通常不显示，或者显示为 root
                parts.push(sys.name.clone());

                if let Some(p) = sys.parent {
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
            let port_name = &port.name;
            let owner = &port.owner;

            // 2. 获取 Block/System 路径
            let parent_path = match owner {
                PortOwner::Block(bid) => self.get_block_path(*bid),
                PortOwner::System(sid) => self.get_system_path(*sid),
            };

            if parent_path.is_empty() {
                port_name.clone()
            } else {
                format!("{}::{}", parent_path, port_name)
            }
        } else {
            String::new()
        }
    }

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
            if block_data.ports.contains_key(name) {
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
            PortOwner::Block(block_id),
            dim,
            dtype,
            description,
            unit,
        );

        // 3. 插入 SlotMap
        let port_id = self.ports.insert(port_data);

        // 4. 更新块的 ports 和对应的端口列表
        if let Some(block_data) = self.blocks.get_mut(block_id) {
            block_data.ports.insert(name.to_string(), port_id);

            // 根据端口类型添加到对应的 Vec
            match &kind {
                PortKind::Input(_) => block_data.inputs.push(port_id),
                PortKind::Output(_) => block_data.outputs.push(port_id),
                PortKind::State(_) => block_data.continuous_states.push(port_id),
                PortKind::DiscreteState(_) => block_data.discrete_states.push(port_id),
                PortKind::Parameter(_) => block_data.parameters.push(port_id),
                // Derivative, NextState, SystemProxy 等不添加到主要列表
                PortKind::Derivative(_) | PortKind::NextState(_) | PortKind::SystemProxy(_) => {}
            }
        }

        debug!("Added port {:?} to block {:?}", port_id, block_id);
        Ok(port_id)
    }
}

impl Default for Topology {
    fn default() -> Self {
        Self::new()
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

        let block1 = topology
            .add_block(root, "Block1", "TestType", false)
            .unwrap();
        let block2 = topology
            .add_block(root, "Block2", "TestType", false)
            .unwrap();

        let out_port = topology
            .add_output_port_to_block(
                block1,
                "output",
                Dimension::scalar(),
                DType::Float,
                "Output port",
                "unit",
            )
            .unwrap();

        let in_port = topology
            .add_input_port_to_block(
                block2,
                "input",
                Dimension::scalar(),
                false,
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

        let block = topology
            .add_block(root, "Block1", "TypeName", false)
            .unwrap();
        assert!(topology.blocks.contains_key(block));
    }

    #[test]
    fn test_add_block_with_direct_feedthrough() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        let block = topology
            .add_block(root, "Block1", "TypeName", true)
            .unwrap();
        let block_data = topology.blocks.get(block).unwrap();
        assert_eq!(block_data.is_direct_feedthrough, true);
    }

    #[test]
    fn test_add_duplicate_block_fails() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        topology.add_block(root, "Block1", "Type", false).unwrap();
        let result = topology.add_block(root, "Block1", "Type", false);

        assert!(result.is_err());
    }

    #[test]
    fn test_add_block_to_nonexistent_system_fails() {
        let mut topology = setup_basic_topology();
        let fake_id = SystemId::default();

        let result = topology.add_block(fake_id, "Block1", "Type", false);
        assert!(result.is_err());
    }

    #[test]
    fn test_get_child_block() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        let block = topology.add_block(root, "Block1", "Type", false).unwrap();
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

        topology.add_block(root, "Block1", "Type", false).unwrap();
        topology.add_block(root, "Block2", "Type", false).unwrap();

        let count = topology.iter_blocks().count();
        assert_eq!(count, 2);
    }

    // ===================== 端口相关测试 =====================

    #[test]
    fn test_add_input_port() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1", "Type", false).unwrap();

        let port = topology
            .add_input_port_to_block(
                block,
                "input",
                Dimension::scalar(),
                false,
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
        let block = topology.add_block(root, "Block1", "Type", false).unwrap();

        let port = topology
            .add_output_port_to_block(
                block,
                "output",
                Dimension::scalar(),
                DType::Float,
                "description",
                "unit",
            )
            .unwrap();

        assert!(topology.ports.contains_key(port));
    }

    #[test]
    fn test_add_optional_input_port() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1", "Type", false).unwrap();

        let port = topology
            .add_input_port_to_block(
                block,
                "input",
                Dimension::scalar(),
                true,
                DType::Float,
                "description",
                "unit",
            )
            .unwrap();

        let port_data = topology.ports.get(port).unwrap();
        if let PortKind::Input(input_spec) = &port_data.kind {
            assert_eq!(input_spec.optional, true);
        } else {
            panic!("Expected Input port");
        }
    }

    #[test]
    fn test_add_parameter_port() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1", "Type", false).unwrap();

        let default_value = Some(vec![1.0, 2.0, 3.0]);
        let port = topology
            .add_param_port_to_block(
                block,
                "param",
                Dimension::vector(3),
                default_value.clone(),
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
        let block = topology.add_block(root, "Block1", "Type", false).unwrap();

        let port = topology
            .add_state_port_to_block(
                block,
                "state",
                Dimension::scalar(),
                Manifold::Euclidean,
                DType::Float,
                "description",
                "unit",
            )
            .unwrap();

        assert!(topology.ports.contains_key(port));
        // 状态端口应该自动创建导数端口
        assert_eq!(topology.ports.len(), 2); // state port + derivative port
    }

    #[test]
    fn test_add_discrete_state_port() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1", "Type", false).unwrap();

        let port = topology
            .add_discrete_state_port_to_block(
                block,
                "dstate",
                Dimension::scalar(),
                Manifold::Euclidean,
                DType::Float,
                "description",
                "unit",
            )
            .unwrap();

        assert!(topology.ports.contains_key(port));
        // 离散状态端口应该自动创建更新端口
        assert_eq!(topology.ports.len(), 2); // dstate port + update port
    }

    #[test]
    fn test_add_duplicate_port_fails() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1", "Type", false).unwrap();

        topology
            .add_input_port_to_block(
                block,
                "port",
                Dimension::scalar(),
                false,
                DType::Float,
                "",
                "",
            )
            .unwrap();

        let result = topology.add_input_port_to_block(
            block,
            "port",
            Dimension::scalar(),
            false,
            DType::Float,
            "",
            "",
        );
        assert!(result.is_err());
    }

    #[test]
    fn test_get_block_port() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1", "Type", false).unwrap();

        let port = topology
            .add_output_port_to_block(block, "output", Dimension::scalar(), DType::Float, "", "")
            .unwrap();

        let retrieved = topology.get_block_port(block, "output").unwrap();
        assert_eq!(port, retrieved);
    }

    #[test]
    fn test_get_nonexistent_port_fails() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1", "Type", false).unwrap();

        let result = topology.get_block_port(block, "NonExistent");
        assert!(result.is_err());
    }

    // ===================== 端口暴露相关测试 =====================

    #[test]
    fn test_expose_input_port_to_system() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1", "Type", false).unwrap();

        let block_port = topology
            .add_input_port_to_block(
                block,
                "input",
                Dimension::scalar(),
                false,
                DType::Float,
                "",
                "",
            )
            .unwrap();

        let exposed_port = topology
            .expose_input_port_for_system(root, "exposed_input", block_port)
            .unwrap();

        assert!(topology.ports.contains_key(exposed_port));
    }

    #[test]
    fn test_expose_output_port_to_system() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1", "Type", false).unwrap();

        let block_port = topology
            .add_output_port_to_block(block, "output", Dimension::scalar(), DType::Float, "", "")
            .unwrap();

        let exposed_port = topology
            .expose_output_port_for_system(root, "exposed_output", block_port)
            .unwrap();

        assert!(topology.ports.contains_key(exposed_port));
    }

    #[test]
    fn test_expose_duplicate_port_fails() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1", "Type", false).unwrap();

        let block_port = topology
            .add_input_port_to_block(
                block,
                "input",
                Dimension::scalar(),
                false,
                DType::Float,
                "",
                "",
            )
            .unwrap();

        topology
            .expose_input_port_for_system(root, "exposed", block_port)
            .unwrap();

        // 尝试暴露另一个端口但使用相同的暴露名称
        let block_port2 = topology
            .add_input_port_to_block(
                block,
                "input2",
                Dimension::scalar(),
                false,
                DType::Float,
                "",
                "",
            )
            .unwrap();

        let result = topology.expose_input_port_for_system(root, "exposed", block_port2);
        assert!(result.is_err());
    }

    #[test]
    fn test_get_system_port() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1", "Type", false).unwrap();

        let block_port = topology
            .add_input_port_to_block(
                block,
                "input",
                Dimension::scalar(),
                false,
                DType::Float,
                "",
                "",
            )
            .unwrap();

        let exposed_port = topology
            .expose_input_port_for_system(root, "exposed", block_port)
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

        let block1 = topology.add_block(root, "Block1", "Type", false).unwrap();
        let block2 = topology.add_block(root, "Block2", "Type", false).unwrap();

        let out_port = topology
            .add_output_port_to_block(block1, "output", Dimension::scalar(), DType::Float, "", "")
            .unwrap();

        let in_port = topology
            .add_input_port_to_block(
                block2,
                "input",
                Dimension::scalar(),
                false,
                DType::Bool,
                "",
                "",
            )
            .unwrap();

        let result = topology.connect(out_port, in_port);
        assert!(result.is_err());
    }

    #[test]
    fn test_connect_two_output_ports_fails() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        let block1 = topology.add_block(root, "Block1", "Type", false).unwrap();
        let block2 = topology.add_block(root, "Block2", "Type", false).unwrap();

        let out_port1 = topology
            .add_output_port_to_block(block1, "output", Dimension::scalar(), DType::Float, "", "")
            .unwrap();

        let out_port2 = topology
            .add_output_port_to_block(block2, "output", Dimension::scalar(), DType::Float, "", "")
            .unwrap();

        let result = topology.connect(out_port1, out_port2);
        assert!(result.is_err());
    }

    #[test]
    fn test_connect_two_input_ports_fails() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        let block1 = topology.add_block(root, "Block1", "Type", false).unwrap();
        let block2 = topology.add_block(root, "Block2", "Type", false).unwrap();

        let in_port1 = topology
            .add_input_port_to_block(
                block1,
                "input",
                Dimension::scalar(),
                false,
                DType::Float,
                "",
                "",
            )
            .unwrap();

        let in_port2 = topology
            .add_input_port_to_block(
                block2,
                "input",
                Dimension::scalar(),
                false,
                DType::Float,
                "",
                "",
            )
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
    fn test_resolve_proxy_returns_physical_port() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();
        let block = topology.add_block(root, "Block1", "Type", false).unwrap();

        let block_port = topology
            .add_input_port_to_block(
                block,
                "input",
                Dimension::scalar(),
                false,
                DType::Float,
                "",
                "",
            )
            .unwrap();

        let proxy_port = topology
            .expose_input_port_for_system(root, "exposed", block_port)
            .unwrap();

        let resolved = topology.resolve_proxy(proxy_port).unwrap();
        assert_eq!(resolved, block_port);
    }

    #[test]
    fn test_resolve_proxy_physical_port_returns_itself() {
        let (topology, _, _, _, _, in_port) = setup_topology_with_blocks();

        let resolved = topology.resolve_proxy(in_port).unwrap();
        assert_eq!(resolved, in_port);
    }

    // ===================== 序列化相关测试 =====================

    #[test]
    fn test_to_json() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        topology.add_block(root, "Block1", "Type", false).unwrap();

        let json = topology.to_json().unwrap();
        assert!(!json.is_empty());
        assert!(json.contains("Block1"));
    }

    // ===================== 集成测试 =====================

    #[test]
    fn test_create_complex_topology() {
        let mut topology = Topology::new();
        let root = topology.get_root_id();

        // 创建子系统
        let control_sys = topology.add_subsystem(Some(root), "ControlSystem").unwrap();

        // 在子系统中创建块
        let controller = topology
            .add_block(control_sys, "Controller", "PID", false)
            .unwrap();
        let filter = topology
            .add_block(control_sys, "Filter", "LowPass", false)
            .unwrap();

        // 为块添加端口
        let error_input = topology
            .add_input_port_to_block(
                controller,
                "error",
                Dimension::scalar(),
                false,
                DType::Float,
                "Error signal",
                "",
            )
            .unwrap();

        let control_output = topology
            .add_output_port_to_block(
                controller,
                "output",
                Dimension::scalar(),
                DType::Float,
                "Control output",
                "",
            )
            .unwrap();

        let filter_input = topology
            .add_input_port_to_block(
                filter,
                "input",
                Dimension::scalar(),
                false,
                DType::Float,
                "Filter input",
                "",
            )
            .unwrap();

        let filter_output = topology
            .add_output_port_to_block(
                filter,
                "output",
                Dimension::scalar(),
                DType::Float,
                "Filter output",
                "",
            )
            .unwrap();

        // 连接端口
        topology.connect(control_output, filter_input).unwrap();

        // 暴露系统接口
        let _sys_input = topology
            .expose_input_port_for_system(control_sys, "error_in", error_input)
            .unwrap();

        let _sys_output = topology
            .expose_output_port_for_system(control_sys, "output_out", filter_output)
            .unwrap();

        // 验证结构
        assert_eq!(topology.iter_blocks().count(), 2);
        assert!(topology.get_incoming_connection(filter_input).unwrap() == Some(control_output));
    }

    #[test]
    fn test_multiple_connections_to_output() {
        let mut topology = setup_basic_topology();
        let root = topology.get_root_id();

        let source_block = topology.add_block(root, "Source", "Type", false).unwrap();
        let target1 = topology.add_block(root, "Target1", "Type", false).unwrap();
        let target2 = topology.add_block(root, "Target2", "Type", false).unwrap();

        let output = topology
            .add_output_port_to_block(
                source_block,
                "out",
                Dimension::scalar(),
                DType::Float,
                "",
                "",
            )
            .unwrap();

        let input1 = topology
            .add_input_port_to_block(
                target1,
                "in",
                Dimension::scalar(),
                false,
                DType::Float,
                "",
                "",
            )
            .unwrap();

        let input2 = topology
            .add_input_port_to_block(
                target2,
                "in",
                Dimension::scalar(),
                false,
                DType::Float,
                "",
                "",
            )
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
}
