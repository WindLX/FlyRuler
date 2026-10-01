use serde::{Deserialize, Serialize};

use crate::ids::{BlockId, SystemId};
use crate::model::types::{DType, Dimension, Manifold, OutputSource};

/// 连续状态端口规格 (StateKind)
///
/// 定义连续状态端口的特性。连续状态在 ODE 求解器中使用，
/// 表示系统的动态状态变量（如位置、速度等）。
///
/// # 字段说明
///
/// - `manifold` - 状态所在的流形（Euclidean 或 SO3）
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct StateKind {
    manifold: Manifold,
}

impl StateKind {
    /// 创建新的连续状态端口规格
    ///
    /// # 参数
    ///
    /// - `manifold` - 状态所在的流形
    ///
    /// # 返回值
    ///
    /// 返回新创建的 `StateKind` 实例
    pub(crate) fn new(manifold: Manifold) -> Self {
        StateKind { manifold }
    }

    pub(crate) fn manifold(&self) -> Manifold {
        self.manifold
    }
}

/// 输出端口规格 (OutputKind)
///
/// 定义输出端口的特性。输出端口可以向其他块发送计算结果。
///
/// # 字段说明
///
/// - `source` - 该输出的依赖源 (`State` 表示仅依赖 state/param，`Input` 表示依赖当前输入)
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct OutputKind {
    source: OutputSource,
}

impl OutputKind {
    /// 创建新的输出端口规格
    ///
    /// # 参数
    ///
    /// - `source` - 输出的依赖源分类
    ///
    /// # 返回值
    ///
    /// 返回新创建的 `OutputKind` 实例
    pub(crate) fn new(source: OutputSource) -> Self {
        OutputKind { source }
    }

    /// 该输出是否依赖当前输入（即是否为 input-dep 输出）。
    ///
    /// `OutputSource::Input` → `true`，`OutputSource::State` → `false`。
    pub(crate) fn is_input_dependent(&self) -> bool {
        matches!(self.source, OutputSource::Input)
    }

    /// 获取输出的依赖源分类。
    #[cfg(test)]
    pub(crate) fn source(&self) -> OutputSource {
        self.source
    }
}

/// 端口类型枚举 (PortKind)
///
/// 表示端口的不同类型和对应的规格。每种端口类型都有其特定的含义和用途。
///
/// # 变体说明
///
/// - `Input` - 块的输入端口，接收来自其他块的数据
/// - `Output(OutputKind)` - 块的输出端口，发送计算结果到其他块。`OutputKind` 标记该输出是否依赖当前输入
/// - `State(StateKind)` - 连续状态端口，在 ODE 求解器中使用
/// - `DiscreteState` - 离散状态端口，在采样时刻更新
/// - `Parameter` - 参数端口，表示块的可配置参数
/// - `SystemInput` - 系统的输入端口，可作为 `connect` 的源，向多个块输入分发数据
/// - `SystemOutput` - 系统的输出端口，可作为 `connect` 的目标，聚合单个块输出
#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum PortKind {
    Input,
    Output(OutputKind),
    State(StateKind),
    DiscreteState,
    Parameter,
    SystemInput,
    SystemOutput,
}

impl PortKind {
    pub(crate) fn input() -> Self {
        PortKind::Input
    }

    pub(crate) fn output(source: OutputSource) -> Self {
        PortKind::Output(OutputKind::new(source))
    }

    pub(crate) fn state(manifold: Manifold) -> Self {
        PortKind::State(StateKind::new(manifold))
    }

    pub(crate) fn discrete_state() -> Self {
        PortKind::DiscreteState
    }

    pub(crate) fn parameter() -> Self {
        PortKind::Parameter
    }

    pub(crate) fn system_input() -> Self {
        PortKind::SystemInput
    }

    pub(crate) fn system_output() -> Self {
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

/// 端口 (PortData) 的分析期元数据结构
///
/// `PortData` 只保存拓扑分析必需的信息：名称、类型、维度、数值类型和所有者。
/// 面向用户的展示元数据（description/unit/default 等）保留在 IR 与
/// `CompiledPlan.port_metadata` 中，避免定义期说明文字污染纯拓扑模型。
///
/// # 字段说明
///
/// - `name` - 端口的文本名称，用于路径生成和调试
/// - `kind` - 端口类型及其规格信息（通过 `PortKind` 枚举表示）
/// - `dim` - 端口数据的维度信息
/// - `dtype` - 端口中数据的数值类型
/// - `owner` - 端口所属的实体（块或系统）
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PortData {
    /// Metadata required by analysis
    name: String,
    kind: PortKind,
    dim: Dimension,
    dtype: DType,

    /// Hierarchy
    owner: PortOwner,
}

impl PortData {
    /// 创建新的块端口元数据。
    pub(crate) fn new(
        name: String,
        kind: PortKind,
        dim: Dimension,
        dtype: DType,
        owner: PortOwner,
    ) -> Self {
        PortData {
            name,
            kind,
            dtype,
            dim,
            owner,
        }
    }

    /// 创建根/子系统输入端口。
    pub(crate) fn system_input(
        name: &str,
        dim: Dimension,
        dtype: DType,
        system_id: SystemId,
    ) -> Self {
        PortData {
            name: name.to_string(),
            kind: PortKind::system_input(),
            dtype,
            dim,
            owner: PortOwner::System(system_id),
        }
    }

    /// 创建根/子系统输出端口。
    pub(crate) fn system_output(
        name: &str,
        dim: Dimension,
        dtype: DType,
        system_id: SystemId,
    ) -> Self {
        PortData {
            name: name.to_string(),
            kind: PortKind::system_output(),
            dtype,
            dim,
            owner: PortOwner::System(system_id),
        }
    }

    pub(crate) fn name(&self) -> &str {
        &self.name
    }

    pub(crate) fn kind(&self) -> &PortKind {
        &self.kind
    }

    pub(crate) fn owner(&self) -> &PortOwner {
        &self.owner
    }

    pub(crate) fn dim(&self) -> Dimension {
        self.dim
    }

    pub(crate) fn dtype(&self) -> DType {
        self.dtype
    }
}
