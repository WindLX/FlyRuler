//! Block and system builder methods for Topology, plus the core struct definition.

use serde::Serialize;
use slotmap::{SecondaryMap, SlotMap};

use crate::error::{FlyRulerError, FlyRulerResult};

use crate::ids::{BlockId, PortId, SystemId};
use crate::model::entity::{BlockData, PortData, PortKind, PortOwner, SystemData};
use crate::model::types::{DType, Dimension, Manifold, OutputSource};

#[derive(Debug, Default, Serialize)]
pub struct Topology {
    pub(super) systems: SlotMap<SystemId, SystemData>,
    pub(super) blocks: SlotMap<BlockId, BlockData>,
    pub(super) ports: SlotMap<PortId, PortData>,

    #[serde(serialize_with = "serialize_connections")]
    pub(super) connections: SecondaryMap<PortId, PortId>,

    pub(super) root_id: SystemId,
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
    pub(crate) fn new() -> Self {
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

    pub(crate) fn get_root_id(&self) -> SystemId {
        self.root_id
    }

    pub(crate) fn get_root_system(&self) -> FlyRulerResult<&SystemData> {
        self.systems
            .get(self.root_id)
            .ok_or(FlyRulerError::SystemNotFound {
                system_id: self.root_id,
            })
    }

    pub(crate) fn add_subsystem(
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
    pub(crate) fn add_block(&mut self, system_id: SystemId, name: &str) -> FlyRulerResult<BlockId> {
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

    fn add_port_to_block(
        &mut self,
        block_id: BlockId,
        name: &str,
        kind: PortKind,
        dim: Dimension,
        dtype: DType,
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

    /// 为块添加输入端口
    ///
    /// # 参数
    ///
    /// - `block_id`: 块的 ID
    /// - `name`: 端口名称，在块中必须唯一
    /// - `dimension`: 端口的维度信息
    /// - `dtype`: 端口的数据类型
    ///
    /// # 返回值
    ///
    /// 成功时返回端口的 ID，失败时返回错误。
    ///
    /// # 错误
    ///
    /// - `PortAlreadyExists`: 块中已存在同名端口
    /// - `BlockNotFound`: 指定的块不存在
    pub(crate) fn add_input_to_block(
        &mut self,
        block_id: BlockId,
        name: &str,
        dimension: Dimension,
        dtype: DType,
    ) -> FlyRulerResult<PortId> {
        self.add_port_to_block(block_id, name, PortKind::input(), dimension, dtype)
    }

    /// 为块添加输出端口
    ///
    /// # 参数
    ///
    /// - `block_id`: 块的 ID
    /// - `name`: 端口名称，在块中必须唯一
    /// - `dimension`: 端口的维度
    /// - `dtype`: 端口的数据类型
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
    pub(crate) fn add_output_to_block(
        &mut self,
        block_id: BlockId,
        name: &str,
        dimension: Dimension,
        dtype: DType,
        source: OutputSource,
    ) -> FlyRulerResult<PortId> {
        self.add_port_to_block(block_id, name, PortKind::output(source), dimension, dtype)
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
    ///
    /// # 返回值
    ///
    /// 成功时返回状态端口的 ID，失败时返回错误。
    ///
    /// # 错误
    ///
    /// 可能返回与 `add_port_to_block` 相同的错误，或端口创建失败的错误。
    pub(crate) fn add_state_to_block(
        &mut self,
        block_id: BlockId,
        name: &str,
        dimension: Dimension,
        manifold: Manifold,
        dtype: DType,
    ) -> FlyRulerResult<PortId> {
        manifold.try_get_tangent_dim(dimension).map_err(|message| {
            crate::error::FlyRulerError::InvalidManifold {
                message: message.to_string(),
            }
        })?;
        self.add_port_to_block(block_id, name, PortKind::state(manifold), dimension, dtype)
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
    ///
    /// # 返回值
    ///
    /// 成功时返回离散状态端口的 ID，失败时返回错误。
    pub(crate) fn add_discrete_state_to_block(
        &mut self,
        block_id: BlockId,
        name: &str,
        dimension: Dimension,
        dtype: DType,
    ) -> FlyRulerResult<PortId> {
        self.add_port_to_block(block_id, name, PortKind::discrete_state(), dimension, dtype)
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
    ///
    /// # 返回值
    ///
    /// 成功时返回参数端口的 ID，失败时返回错误。
    pub(crate) fn add_param_to_block(
        &mut self,
        block_id: BlockId,
        name: &str,
        dimension: Dimension,
        dtype: DType,
    ) -> FlyRulerResult<PortId> {
        self.add_port_to_block(block_id, name, PortKind::parameter(), dimension, dtype)
    }

    /// 向系统添加一个输入端口
    ///
    /// 创建一个独立的系统级输入端口，可通过 `connect` 连接到系统内部的多个块输入。
    ///
    /// # 参数
    ///
    /// - `system_id`: 系统的 ID
    /// - `name`: 端口名称，在系统中必须唯一
    /// - `dim`: 端口数据的维度
    /// - `dtype`: 端口数据的数值类型
    ///
    /// # 返回值
    ///
    /// 成功时返回新创建的端口 ID，失败时返回错误。
    ///
    /// # 错误
    ///
    /// - `InvalidPortExpose`: 端口创建无效（如同名端口已存在）
    /// - `SystemNotFound`: 指定的系统不存在
    pub(crate) fn add_input_to_system(
        &mut self,
        system_id: SystemId,
        name: &str,
        dim: Dimension,
        dtype: DType,
    ) -> FlyRulerResult<PortId> {
        // 1. 验证系统存在
        let system_data = self
            .systems
            .get(system_id)
            .ok_or(FlyRulerError::SystemNotFound { system_id })?;

        // 2. 检查系统中是否已存在同名端口
        if system_data.contains_input_name(name) {
            let system_name = self.get_system_path(system_id);
            return Err(FlyRulerError::InvalidPortExpose {
                port_name: name.to_string(),
                port_id: PortId::default(),
                system_name,
                system_id,
                reason: "An input port with the same name already exists in the system."
                    .to_string(),
            });
        }

        // 3. 创建 PortData
        let port_data = PortData::system_input(name, dim, dtype, system_id);
        let port_id = self.ports.insert(port_data);

        // 4. 注册到系统
        if let Some(system_data) = self.systems.get_mut(system_id) {
            system_data.add_input(name.to_string(), port_id);
        }

        Ok(port_id)
    }

    /// 向系统添加一个输出端口
    ///
    /// 创建一个独立的系统级输出端口，可通过 `connect` 接收单个块输出。
    ///
    /// # 参数
    ///
    /// - `system_id`: 系统的 ID
    /// - `name`: 端口名称，在系统中必须唯一
    /// - `dim`: 端口数据的维度
    /// - `dtype`: 端口数据的数值类型
    ///
    /// # 返回值
    ///
    /// 成功时返回新创建的端口 ID，失败时返回错误。
    ///
    /// # 错误
    ///
    /// - `InvalidPortExpose`: 端口创建无效（如同名端口已存在）
    /// - `SystemNotFound`: 指定的系统不存在
    pub(crate) fn add_output_to_system(
        &mut self,
        system_id: SystemId,
        name: &str,
        dim: Dimension,
        dtype: DType,
    ) -> FlyRulerResult<PortId> {
        // 1. 验证系统存在
        let system_data = self
            .systems
            .get(system_id)
            .ok_or(FlyRulerError::SystemNotFound { system_id })?;

        // 2. 检查系统中是否已存在同名端口
        if system_data.contains_output_name(name) {
            let system_name = self.get_system_path(system_id);
            return Err(FlyRulerError::InvalidPortExpose {
                port_name: name.to_string(),
                port_id: PortId::default(),
                system_name,
                system_id,
                reason: "An output port with the same name already exists in the system."
                    .to_string(),
            });
        }

        // 3. 创建 PortData
        let port_data = PortData::system_output(name, dim, dtype, system_id);
        let port_id = self.ports.insert(port_data);

        // 4. 注册到系统
        if let Some(system_data) = self.systems.get_mut(system_id) {
            system_data.add_output(name.to_string(), port_id);
        }

        Ok(port_id)
    }
}
