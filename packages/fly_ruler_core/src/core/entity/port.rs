use serde::{Deserialize, Serialize};

use crate::core::ids::{BlockId, PortId, SystemId};
use crate::core::types::{DType, Dimension, Manifold};

/// 输入端口规格 (InputSpec)
///
/// 定义块或系统的输入端口的特性。输入端口接收来自其他块的数据，
/// 并可以是必需的或可选的。
///
/// # 字段说明
///
/// - `dim` - 端口的维度信息（标量、向量或矩阵）
/// - `optional` - 是否为可选输入，若为 `true`，则输入端口可以不连接
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct InputSpec {
    pub optional: bool,
}

impl InputSpec {
    /// 创建新的输入端口规格
    ///
    /// # 参数
    ///
    /// - `optional` - 输入是否为可选
    ///
    /// # 返回值
    ///
    /// 返回新创建的 `InputSpec` 实例
    pub fn new(optional: bool) -> Self {
        InputSpec { optional }
    }
}

/// 连续状态端口规格 (StateSpec)
///
/// 定义连续状态端口的特性。连续状态在 ODE 求解器中使用，
/// 表示系统的动态状态变量（如位置、速度等）。
///
/// # 字段说明
///
/// - `manifold` - 状态所在的流形（欧几里得、四元数、SO3、SE3 等）
/// - `derivative_port` - 关联的导数端口 ID，若存在则指向该状态的导数 dx/dt
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct StateSpec {
    pub manifold: Manifold,
    pub derivative_port: PortId,
}

impl StateSpec {
    /// 创建新的连续状态端口规格
    ///
    /// # 参数
    ///
    /// - `manifold` - 状态所在的流形
    /// - `derivative_port` - 可选的导数端口 ID
    ///
    /// # 返回值
    ///
    /// 返回新创建的 `StateSpec` 实例
    pub fn new(manifold: Manifold, derivative_port: PortId) -> Self {
        StateSpec {
            manifold,
            derivative_port,
        }
    }
}

/// 导数端口规格 (DerivativeSpec)
///
/// 定义导数端口的特性。导数端口用于表示连续状态的时间导数，
/// 通常与连续状态端口配对使用。
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DerivativeSpec {}

impl DerivativeSpec {
    pub fn new() -> Self {
        DerivativeSpec {}
    }
}

impl Default for DerivativeSpec {
    fn default() -> Self {
        Self::new()
    }
}

/// 离散状态端口规格 (DiscreteStateSpec)
///
/// 定义离散状态端口的特性。离散状态用于表示在特定时间步长更新的状态
/// （如计数器、模式切换标志等）。
///
/// # 字段说明
///
/// - `manifold` - 状态所在的流形
/// - `update_port` - 关联的更新端口 ID，指向触发该状态更新的端口
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DiscreteStateSpec {
    pub manifold: Manifold,
    pub update_port: PortId,
}

impl DiscreteStateSpec {
    /// 创建新的离散状态端口规格
    ///
    /// # 参数
    ///
    /// - `manifold` - 离散状态所在的流形
    /// - `update_port` - 可选的更新端口 ID
    ///
    /// # 返回值
    ///
    /// 返回新创建的 `DiscreteStateSpec` 实例
    pub fn new(manifold: Manifold, update_port: PortId) -> Self {
        DiscreteStateSpec {
            manifold,
            update_port,
        }
    }
}

/// 下一个状态端口规格 (NextStateSpec)
///
/// 定义下一个状态端口的特性。下一个状态端口用于表示离散状态在下一个时间步长的值，
/// 通常与离散状态端口配对使用。
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct NextStateSpec {}

impl NextStateSpec {
    pub fn new() -> Self {
        NextStateSpec {}
    }
}

impl Default for NextStateSpec {
    fn default() -> Self {
        Self::new()
    }
}

/// 参数端口规格 (ParamSpec)
///
/// 定义参数端口的特性。参数是块的可配置属性，
/// 在仿真执行前设置，通常在运行时不改变（除非显式重新配置）。
///
/// # 字段说明
///
/// - `default_value` - 参数的默认值，存储为浮点数向量，若为 `None` 则无默认值
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ParamSpec {
    pub default_value: Option<Vec<f64>>,
}

impl ParamSpec {
    /// 创建新的参数端口规格
    ///
    /// # 参数
    ///
    /// - `default_value` - 可选的默认值向量
    ///
    /// # 返回值
    ///
    /// 返回新创建的 `ParamSpec` 实例
    pub fn new(default_value: Option<Vec<f64>>) -> Self {
        ParamSpec { default_value }
    }
}

/// 输出端口规格 (OutputSpec)
///
/// 定义块的输出端口的特性。输出端口表示块计算的结果，
/// 可以被其他块的输入端口使用。
///
/// # 字段说明
///
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct OutputSpec {}

impl OutputSpec {
    /// 创建新的输出端口规格
    ///
    /// # 参数
    ///
    /// # 返回值
    ///
    /// 返回新创建的 `OutputSpec` 实例
    pub fn new() -> Self {
        OutputSpec {}
    }
}

impl Default for OutputSpec {
    fn default() -> Self {
        Self::new()
    }
}

/// 系统代理端口规格 (SystemProxySpec)
///
/// 定义系统代理端口，用于在子系统的边界上代理内部块的端口。
/// 这允许外部系统通过子系统的代理端口访问内部块的端口，
/// 实现了端口的可视化和逻辑分组。
///
/// # 字段说明
///
/// - `target_port_id` - 被代理的目标端口 ID（通常是子系统内部块的端口）
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SystemProxySpec {
    pub target_port_id: PortId,
}

impl SystemProxySpec {
    /// 创建新的系统代理端口规格
    ///
    /// # 参数
    ///
    /// - `target_port_id` - 被代理的目标端口 ID
    ///
    /// # 返回值
    ///
    /// 返回新创建的 `SystemProxySpec` 实例
    pub fn new(target_port_id: PortId) -> Self {
        SystemProxySpec { target_port_id }
    }
}

/// 端口类型枚举 (PortKind)
///
/// 表示端口的不同类型和对应的规格。每种端口类型都有其特定的含义和用途。
///
/// # 变体说明
///
/// - `Input(InputSpec)` - 输入端口，接收来自其他块的数据，可为可选
/// - `Output(OutputSpec)` - 输出端口，发送计算结果到其他块
/// - `State(StateSpec)` - 连续状态端口，在 ODE 求解器中使用
/// - `DiscreteState(DiscreteStateSpec)` - 离散状态端口，在采样时刻更新
/// - `Parameter(ParamSpec)` - 参数端口，表示块的可配置参数
/// - `SystemProxy(SystemProxySpec)` - 系统代理端口，用于子系统边界的端口代理
#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum PortKind {
    Input(InputSpec),
    Output(OutputSpec),
    State(StateSpec),
    Derivative(DerivativeSpec),
    DiscreteState(DiscreteStateSpec),
    NextState(NextStateSpec),
    Parameter(ParamSpec),
    SystemProxy(SystemProxySpec),
}

impl PortKind {
    pub fn input(optional: bool) -> Self {
        PortKind::Input(InputSpec::new(optional))
    }

    pub fn output() -> Self {
        PortKind::Output(OutputSpec::new())
    }

    pub fn state(manifold: Manifold, derivative_port: PortId) -> Self {
        PortKind::State(StateSpec::new(manifold, derivative_port))
    }

    pub fn derivative() -> Self {
        PortKind::Derivative(DerivativeSpec::new())
    }

    pub fn discrete_state(manifold: Manifold, update_port: PortId) -> Self {
        PortKind::DiscreteState(DiscreteStateSpec::new(manifold, update_port))
    }

    pub fn next_state() -> Self {
        PortKind::NextState(NextStateSpec::new())
    }

    pub fn parameter(default_value: Option<Vec<f64>>) -> Self {
        PortKind::Parameter(ParamSpec::new(default_value))
    }

    pub fn system_proxy(target_port_id: PortId) -> Self {
        PortKind::SystemProxy(SystemProxySpec::new(target_port_id))
    }
}

/// 端口所有者枚举 (PortOwner)
///
/// 表示端口属于哪个实体（块或子系统）。用于确定端口的上下文和访问权限。
///
/// # 变体说明
///
/// - `Block(BlockId)` - 端口属于某个块
/// - `System(SystemId)` - 端口属于某个子系统（通常是代理端口）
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
    pub name: String,
    pub kind: PortKind,
    pub dim: Dimension,
    pub dtype: DType,
    pub description: String,
    pub unit: String,

    /// Hierarchy
    pub owner: PortOwner,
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
        owner: PortOwner,
        dim: Dimension,
        dtype: DType,
        description: &str,
        unit: &str,
    ) -> Self {
        PortData {
            name,
            kind,
            dtype,
            dim,
            owner,
            description: description.into(),
            unit: unit.into(),
        }
    }
}
