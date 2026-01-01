use serde::{Deserialize, Serialize};
use std::collections::HashMap;

use crate::core::entity::PortKind;
use crate::core::ids::{PortId, SystemId};

/// 块 (Block) 的元数据结构
///
/// 表示 FlyRuler 控制系统中的一个基本计算块。块是系统中最小的计算单元，
/// 包含输入、输出、状态和参数等端口信息。块可以是简单的数学运算、
/// 物理模型或控制算法实现。
///
/// # 字段说明
///
/// - `name` - 块的文本名称，用于调试和用户界面显示
/// - `type_name` - 块的类型名称（如 "Integrator"、"Gain"、"Add"），用于标识块的行为
/// - `is_direct_feedthrough` - 布尔标志，指示是否为直接传递块（输出直接依赖于输入）
/// - `parent` - 该块所属的父系统 ID，用于构建系统层次结构
/// - `ports` - 块内所有端口的映射，键为端口名称，值为端口 ID
///
/// # 端口列表
///
/// - `inputs` - 输入端口的 ID 列表，表示该块接收的外部输入
/// - `outputs` - 输出端口的 ID 列表，表示该块生成的计算结果
/// - `continuous_states` - 连续状态端口的 ID 列表（用于 ODE 求解器）
/// - `discrete_states` - 离散状态端口的 ID 列表（用于离散更新）
/// - `parameters` - 参数端口的 ID 列表，表示可配置的块参数
/// - `probes` - 探针端口的 ID 列表，用于监测和诊断
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct BlockData {
    // Metadata
    name: String,
    is_direct_feedthrough: bool,

    /// Hierarchy
    parent: SystemId,

    /// Ports
    pub(crate) inputs: Vec<PortId>,
    pub(crate) outputs: Vec<PortId>,
    pub(crate) continuous_states: Vec<PortId>,
    pub(crate) discrete_states: Vec<PortId>,
    pub(crate) parameters: Vec<PortId>,
    pub(crate) probes: Vec<PortId>,

    /// Relationships
    ports: HashMap<String, PortId>,
}

impl BlockData {
    /// 创建一个新的块元数据结构
    ///
    /// 初始化所有端口列表为空向量。端口应该通过后续操作添加到块中。
    ///
    /// # 参数
    ///
    /// - `name` - 块的文本名称
    /// - `parent` - 父系统的 ID
    /// - `is_direct_feedthrough` - 是否为直接传递块
    ///
    /// # 返回值
    ///
    /// 返回一个新的 `BlockData` 实例，所有端口列表均为空。
    pub fn new(name: &str, parent: SystemId, is_direct_feedthrough: bool) -> Self {
        BlockData {
            name: name.to_string(),
            parent,
            is_direct_feedthrough,
            ports: HashMap::new(),
            inputs: Vec::new(),
            outputs: Vec::new(),
            continuous_states: Vec::new(),
            discrete_states: Vec::new(),
            parameters: Vec::new(),
            probes: Vec::new(),
        }
    }

    pub fn name(&self) -> &str {
        &self.name
    }

    pub fn is_direct_feedthrough(&self) -> bool {
        self.is_direct_feedthrough
    }

    pub fn parent(&self) -> SystemId {
        self.parent
    }

    pub fn contains_port(&self, port_name: &str) -> bool {
        self.ports.contains_key(port_name)
    }

    pub fn get_port(&self, port_name: &str) -> Option<&PortId> {
        self.ports.get(port_name)
    }

    pub fn add_port(&mut self, port_name: &str, port_id: PortId, port_kind: &PortKind) {
        self.ports.insert(port_name.to_string(), port_id);
        match port_kind {
            PortKind::Input => self.inputs.push(port_id),
            PortKind::Output => self.outputs.push(port_id),
            PortKind::State(_) => self.continuous_states.push(port_id),
            PortKind::DiscreteState(_) => self.discrete_states.push(port_id),
            PortKind::Parameter(_) => self.parameters.push(port_id),
            _ => {}
        }
    }

    pub fn iter_inputs(&self) -> impl Iterator<Item = &PortId> {
        self.inputs.iter()
    }

    pub fn iter_outputs(&self) -> impl Iterator<Item = &PortId> {
        self.outputs.iter()
    }

    pub fn iter_continuous_states(&self) -> impl Iterator<Item = &PortId> {
        self.continuous_states.iter()
    }

    pub fn iter_discrete_states(&self) -> impl Iterator<Item = &PortId> {
        self.discrete_states.iter()
    }

    pub fn iter_parameters(&self) -> impl Iterator<Item = &PortId> {
        self.parameters.iter()
    }

    pub fn iter_probes(&self) -> impl Iterator<Item = &PortId> {
        self.probes.iter()
    }

    #[cfg(test)]
    pub fn set_is_direct_feedthrough(&mut self, value: bool) {
        self.is_direct_feedthrough = value;
    }
}
