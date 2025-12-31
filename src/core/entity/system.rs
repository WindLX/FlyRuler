use serde::{Deserialize, Serialize};
use std::collections::HashMap;

use crate::core::ids::{BlockId, PortId, SystemId};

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
    pub name: String,

    /// Hierarchy
    pub parent: Option<SystemId>,

    /// Relationships
    pub children_systems: HashMap<String, SystemId>,
    pub children_blocks: HashMap<String, BlockId>,
    pub exposed_inputs: HashMap<String, PortId>,
    pub exposed_outputs: HashMap<String, PortId>,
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
}
