use serde::{Deserialize, Serialize};

use crate::model::ids::{BlockId, SystemId};
use crate::model::types::{DType, Dimension, Manifold};

/// 连续状态端口规格 (StateSpec)
///
/// 定义连续状态端口的特性。连续状态在 ODE 求解器中使用，
/// 表示系统的动态状态变量（如位置、速度等）。
///
/// # 字段说明
///
/// - `manifold` - 状态所在的流形（Euclidean 或 SO3）
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct StateSpec {
    manifold: Manifold,
}

impl StateSpec {
    /// 创建新的连续状态端口规格
    ///
    /// # 参数
    ///
    /// - `manifold` - 状态所在的流形
    ///
    /// # 返回值
    ///
    /// 返回新创建的 `StateSpec` 实例
    pub fn new(manifold: Manifold) -> Self {
        StateSpec { manifold }
    }

    pub fn manifold(&self) -> Manifold {
        self.manifold
    }
}

/// 输出端口规格 (OutputSpec)
///
/// 定义输出端口的特性。输出端口可以向其他块发送计算结果。
///
/// # 字段说明
///
/// - `is_input_dependent` - 该输出是否依赖于当前输入（即是否为 input-dep 输出）
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct OutputSpec {
    is_input_dependent: bool,
}

impl OutputSpec {
    /// 创建新的输出端口规格
    ///
    /// # 参数
    ///
    /// - `is_input_dependent` - 该输出是否依赖于当前输入
    ///
    /// # 返回值
    ///
    /// 返回新创建的 `OutputSpec` 实例
    pub fn new(is_input_dependent: bool) -> Self {
        OutputSpec { is_input_dependent }
    }

    pub fn is_input_dependent(&self) -> bool {
        self.is_input_dependent
    }
}

/// 端口类型枚举 (PortKind)
///
/// 表示端口的不同类型和对应的规格。每种端口类型都有其特定的含义和用途。
///
/// # 变体说明
///
/// - `Input` - 块的输入端口，接收来自其他块的数据
/// - `Output(OutputSpec)` - 块的输出端口，发送计算结果到其他块。`OutputSpec` 标记该输出是否依赖当前输入
/// - `State(StateSpec)` - 连续状态端口，在 ODE 求解器中使用
/// - `DiscreteState` - 离散状态端口，在采样时刻更新
/// - `Parameter` - 参数端口，表示块的可配置参数
/// - `SystemInput` - 系统的输入端口，可作为 `connect` 的源，向多个块输入分发数据
/// - `SystemOutput` - 系统的输出端口，可作为 `connect` 的目标，聚合单个块输出
#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum PortKind {
    Input,
    Output(OutputSpec),
    State(StateSpec),
    DiscreteState,
    Parameter,
    SystemInput,
    SystemOutput,
}

impl PortKind {
    pub fn input() -> Self {
        PortKind::Input
    }

    pub fn output(is_input_dependent: bool) -> Self {
        PortKind::Output(OutputSpec::new(is_input_dependent))
    }

    pub fn state(manifold: Manifold) -> Self {
        PortKind::State(StateSpec::new(manifold))
    }

    pub fn discrete_state() -> Self {
        PortKind::DiscreteState
    }

    pub fn parameter() -> Self {
        PortKind::Parameter
    }

    pub fn system_input() -> Self {
        PortKind::SystemInput
    }

    pub fn system_output() -> Self {
        PortKind::SystemOutput
    }
}

/// 端口所有者枚举 (PortOwner)
///
/// 表示端口属于哪个实体（块或子系统）。用于确定端口的上下文和访问权限。
///
/// # 变体说明
///
/// - `Block(BlockId)` - 端口属于某个块
/// - `System(SystemId)` - 端口属于某个子系统（系统级输入/输出端口）
#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum PortOwner {
    Block(BlockId),
    System(SystemId),
}

/// 端口 (PortData) 的元数据结构
///
/// 表示 FlyRuler 控制系统中的一个端口。端口是块和子系统之间的数据传输通道，
/// 包含端口的标识信息、类型、数据特性和描述信息。
///
/// # 字段说明
///
/// - `name` - 端口的文本名称，用于调试和用户界面显示
/// - `kind` - 端口的类型及其规格信息（通过 `PortKind` 枚举表示）
/// - `dtype` - 端口中数据的数值类型（F32、F64 或 Bool）
/// - `dim` - 端口数据的维度信息
/// - `owner` - 端口所属的实体（块或子系统）
/// - `description` - 端口的文本描述，说明其用途和含义
/// - `unit` - 端口数据的物理单位（如 "m/s"、"rad" 等）
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PortData {
    /// Metadata
    name: String,
    kind: PortKind,
    dim: Dimension,
    dtype: DType,
    description: String,
    unit: String,

    /// Hierarchy
    owner: PortOwner,
}

impl PortData {
    /// 创建新的端口元数据
    ///
    /// 使用默认值初始化部分字段：
    /// - `dtype` 默认为 `DType::F64`
    /// - `description` 和 `unit` 默认为空字符串
    ///
    /// # 参数
    ///
    /// - `name` - 端口的名称
    /// - `kind` - 端口的类型和规格
    /// - `owner` - 端口所属的实体
    /// - `dim` - 端口数据的维度信息
    /// - `dtype` - 端口数据的数值类型
    /// - `description` - 端口的描述信息
    /// - `unit` - 端口数据的物理单位
    ///
    /// # 返回值
    ///
    /// 返回新创建的 `Port` 实例
    pub fn new(
        name: String,
        kind: PortKind,
        dim: Dimension,
        dtype: DType,
        description: &str,
        unit: &str,
        owner: PortOwner,
    ) -> Self {
        PortData {
            name,
            kind,
            dtype,
            dim,
            description: description.into(),
            unit: unit.into(),
            owner,
        }
    }

    pub fn system_input(
        name: &str,
        dim: Dimension,
        dtype: DType,
        description: &str,
        unit: &str,
        system_id: SystemId,
    ) -> Self {
        PortData {
            name: name.to_string(),
            kind: PortKind::system_input(),
            dtype,
            dim,
            description: description.into(),
            unit: unit.into(),
            owner: PortOwner::System(system_id),
        }
    }

    pub fn system_output(
        name: &str,
        dim: Dimension,
        dtype: DType,
        description: &str,
        unit: &str,
        system_id: SystemId,
    ) -> Self {
        PortData {
            name: name.to_string(),
            kind: PortKind::system_output(),
            dtype,
            dim,
            description: description.into(),
            unit: unit.into(),
            owner: PortOwner::System(system_id),
        }
    }

    pub fn name(&self) -> &str {
        &self.name
    }

    pub fn kind(&self) -> &PortKind {
        &self.kind
    }

    pub fn owner(&self) -> &PortOwner {
        &self.owner
    }

    pub fn dim(&self) -> Dimension {
        self.dim
    }

    pub fn dtype(&self) -> DType {
        self.dtype
    }

    pub fn description(&self) -> &str {
        &self.description
    }

    pub fn unit(&self) -> &str {
        &self.unit
    }
}
