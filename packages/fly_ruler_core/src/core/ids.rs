use pyo3::pyclass;
use slotmap::new_key_type;

new_key_type! {
    /// 唯一标识一个 Block (原子节点):
    /// + 职责: 定义数学方程（动力学、输出方程）。
    /// + 特性: 有计算逻辑。是 IR 生成的源头。
    /// + 关系: 必须属于某个 System。不可包含其他 System 或 Block。
    #[pyclass]
    pub struct BlockId;

    /// 唯一标识一个 System (容器节点):
    /// + 职责: 命名空间管理、层级组织、端口代理（暴露内部端口给外部）。
    /// + 特性: 无计算逻辑。不产生 IR 指令, 只负责路由连接。
    /// + 关系: 可以包含 Block 和其他 System。必须有一个父 System，除非是根 System。
    #[pyclass]
    pub struct SystemId;

    /// 唯一标识一个 Block 上的端口
    /// + 职责: 标识 Block 的输入、输出、状态、参数等端口。
    /// + 特性: 仅作为标识符使用, 不包含具体数据。
    /// + 关系: 必须属于某个 Block。
    #[pyclass]
    pub struct PortId;

    /// 唯一标识一个中间计算信号或 IR 节点
    /// + 职责: 标识 IR 图中的计算节点或中间信号。
    /// + 特性: 仅作为标识符使用, 不包含具体数据。
    /// + 关系: 可作为 IR 图中节点的输入或输出。
    #[pyclass]
    pub struct SymbolId;
}
