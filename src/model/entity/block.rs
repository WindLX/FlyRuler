use serde::{Deserialize, Serialize};
use std::collections::HashMap;

use crate::ids::{PortId, SystemId};

use super::port::PortKind;

/// 块 (Block) 的元数据结构
///
/// 表示 FlyRuler 控制系统中的一个基本计算块。块是系统中最小的计算单元，
/// 包含输入、输出、状态和参数等端口信息。块可以是简单的数学运算、
/// 物理模型或控制算法实现。
///
/// # 字段说明
///
/// - `name` - 块的文本名称，用于调试和用户界面显示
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
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct BlockData {
    // Metadata
    name: String,

    /// Hierarchy
    parent: SystemId,

    /// Ports
    inputs: Vec<PortId>,
    outputs: Vec<PortId>,
    continuous_states: Vec<PortId>,
    discrete_states: Vec<PortId>,
    parameters: Vec<PortId>,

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
    ///
    /// # 返回值
    ///
    /// 返回一个新的 `BlockData` 实例，所有端口列表均为空。
    pub(crate) fn new(name: &str, parent: SystemId) -> Self {
        BlockData {
            name: name.to_string(),
            parent,
            ports: HashMap::new(),
            inputs: Vec::new(),
            outputs: Vec::new(),
            continuous_states: Vec::new(),
            discrete_states: Vec::new(),
            parameters: Vec::new(),
        }
    }

    pub(crate) fn name(&self) -> &str {
        &self.name
    }

    pub(crate) fn parent(&self) -> SystemId {
        self.parent
    }

    pub(crate) fn contains_port(&self, port_name: &str) -> bool {
        self.ports.contains_key(port_name)
    }

    #[cfg(test)]
    pub(crate) fn get_port(&self, port_name: &str) -> Option<&PortId> {
        self.ports.get(port_name)
    }

    pub(crate) fn add_port(&mut self, port_name: &str, port_id: PortId, port_kind: &PortKind) {
        self.ports.insert(port_name.to_string(), port_id);
        match port_kind {
            PortKind::Input => self.inputs.push(port_id),
            PortKind::Output(_) => self.outputs.push(port_id),
            PortKind::State(_) => self.continuous_states.push(port_id),
            PortKind::DiscreteState => self.discrete_states.push(port_id),
            PortKind::Parameter => self.parameters.push(port_id),
            PortKind::SystemInput | PortKind::SystemOutput => {}
        }
    }

    pub(crate) fn iter_inputs(&self) -> impl Iterator<Item = &PortId> {
        self.inputs.iter()
    }

    pub(crate) fn iter_outputs(&self) -> impl Iterator<Item = &PortId> {
        self.outputs.iter()
    }

    pub(crate) fn iter_continuous_states(&self) -> impl Iterator<Item = &PortId> {
        self.continuous_states.iter()
    }

    pub(crate) fn iter_discrete_states(&self) -> impl Iterator<Item = &PortId> {
        self.discrete_states.iter()
    }

    pub(crate) fn iter_parameters(&self) -> impl Iterator<Item = &PortId> {
        self.parameters.iter()
    }
}

#[cfg(test)]
impl BlockData {
    /// 判断该块是否含有任何 input-dep 的输出端口
    pub(crate) fn has_input_dependent_outputs(&self, topo: &crate::model::Topology) -> bool {
        for &output_port_id in self.iter_outputs() {
            if let Ok(port_data) = topo.get_port_data(output_port_id)
                && let PortKind::Output(spec) = port_data.kind()
                && spec.is_input_dependent()
            {
                return true;
            }
        }
        false
    }
}
