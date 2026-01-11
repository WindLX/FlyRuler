use serde::{Deserialize, Serialize};
use std::collections::HashMap;

use crate::model::ids::{BlockId, PortId, SystemId};

/// 系统 (System) 的元数据结构
///
/// 表示 FlyRuler 控制系统中的一个系统。系统是对块的组织和管理结构，
/// 用于实现模块化设计、层次化系统架构和可视化。一个系统可以包含
/// 块和其他系统，形成嵌套的树形结构。
///
/// # 字段说明
///
/// - `name` - 系统的文本名称，用于调试和用户界面显示
/// - `parent` - 可选的父系统 ID，若为 `None` 则该系统为顶级系统
/// - `children_systems` - 直接包含的子系统的名称到 ID 映射
/// - `children_blocks` - 直接包含的块的名称到 ID 映射
/// - `exposed_inputs` - 系统暴露的输入端口名称到 ID 映射
/// - `exposed_outputs` - 系统暴露的输出端口名称到 ID 映射
///
/// # 系统层次结构
///
/// 子系统支持嵌套结构，形成树形组织：
/// ```text
/// Root System (parent = None)
/// ├── SubSystem 1 (parent = Root)
/// │   ├── Block 1
/// │   └── Block 2
/// └── SubSystem 2 (parent = Root)
///     ├── Block 3
///     └── SubSystem 3 (parent = SubSystem 2)
/// ```
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SystemData {
    /// Metadata
    name: String,

    /// Hierarchy
    parent: Option<SystemId>,

    /// Relationships
    children_systems: HashMap<String, SystemId>,
    children_blocks: HashMap<String, BlockId>,
    exposed_inputs: HashMap<String, PortId>,
    exposed_outputs: HashMap<String, PortId>,
}

impl SystemData {
    /// 创建一个新的系统元数据结构
    ///
    /// 初始化块列表和子系统列表为空向量。可以通过后续操作添加块和子系统。
    ///
    /// # 参数
    ///
    /// - `name` - 子系统的文本名称
    /// - `parent` - 可选的父系统 ID
    ///   - `None` - 该子系统是顶级系统（根系统）
    ///   - `Some(parent_id)` - 该子系统是 `parent_id` 系统的子系统
    ///
    /// # 返回值
    ///
    /// 返回一个新的 `SystemData` 实例，块列表和子系统列表均为空。
    pub fn new(name: String, parent: Option<SystemId>) -> Self {
        SystemData {
            name,
            parent,
            children_blocks: HashMap::new(),
            children_systems: HashMap::new(),
            exposed_inputs: HashMap::new(),
            exposed_outputs: HashMap::new(),
        }
    }

    pub fn root() -> Self {
        SystemData {
            name: "Root".to_string(),
            parent: None,
            children_blocks: HashMap::new(),
            children_systems: HashMap::new(),
            exposed_inputs: HashMap::new(),
            exposed_outputs: HashMap::new(),
        }
    }

    pub fn name(&self) -> &str {
        &self.name
    }

    pub fn parent(&self) -> Option<SystemId> {
        self.parent
    }

    pub fn contains_subsystem(&self, name: &str) -> bool {
        self.children_systems.contains_key(name)
    }

    pub fn get_subsystem(&self, name: &str) -> Option<SystemId> {
        self.children_systems.get(name).cloned()
    }

    pub fn add_subsystem(&mut self, name: String, id: SystemId) {
        self.children_systems.insert(name, id);
    }

    pub fn contains_block(&self, name: &str) -> bool {
        self.children_blocks.contains_key(name)
    }

    pub fn get_block(&self, name: &str) -> Option<BlockId> {
        self.children_blocks.get(name).cloned()
    }

    pub fn add_block(&mut self, name: String, id: BlockId) {
        self.children_blocks.insert(name, id);
    }

    pub fn contains_exposed_input_name(&self, name: &str) -> bool {
        self.exposed_inputs.contains_key(name)
    }

    pub fn contains_exposed_input(&self, target: &PortId) -> bool {
        self.exposed_inputs.values().any(|id| id == target)
    }

    pub fn get_exposed_input(&self, name: &str) -> Option<PortId> {
        self.exposed_inputs.get(name).cloned()
    }

    pub fn add_exposed_input(&mut self, name: String, id: PortId) {
        self.exposed_inputs.insert(name, id);
    }

    pub fn iter_inputs(&self) -> impl Iterator<Item = (&String, &PortId)> {
        self.exposed_inputs.iter()
    }

    pub fn contains_exposed_output_name(&self, name: &str) -> bool {
        self.exposed_outputs.contains_key(name)
    }

    pub fn contains_exposed_output(&self, target: &PortId) -> bool {
        self.exposed_outputs.values().any(|id| id == target)
    }

    pub fn get_exposed_output(&self, name: &str) -> Option<PortId> {
        self.exposed_outputs.get(name).cloned()
    }

    pub fn add_exposed_output(&mut self, name: String, id: PortId) {
        self.exposed_outputs.insert(name, id);
    }

    pub fn iter_outputs(&self) -> impl Iterator<Item = (&String, &PortId)> {
        self.exposed_outputs.iter()
    }
}
