"""
FlyRuler Core - Python Type Stubs

此文件为 Rust FFI 导出的类提供类型提示。
"""

from typing import Iterator, NoReturn

from .basic import DType, ManifoldIndicesPlan, ManifoldType

# ===================== ID 类型定义 =====================

class SystemId:
    """
    系统的唯一标识符

    代表拓扑中的一个 System 容器节点。
    """

    def __hash__(self) -> int: ...
    def __eq__(self, other: object) -> bool: ...
    def __repr__(self) -> str: ...
    def __str__(self) -> str: ...

class BlockId:
    """
    块的唯一标识符

    代表拓扑中的一个 Block 计算单元。
    """

    def __hash__(self) -> int: ...
    def __eq__(self, other: object) -> bool: ...
    def __repr__(self) -> str: ...
    def __str__(self) -> str: ...

class PortId:
    """
    端口的唯一标识符

    代表块或系统上的一个端口（输入、输出、状态、参数等）。
    """

    def __hash__(self) -> int: ...
    def __eq__(self, other: object) -> bool: ...
    def __repr__(self) -> str: ...
    def __str__(self) -> str: ...

# ===================== Topology 类 =====================

class PyTopology:
    """
    FlyRuler 拓扑管理器

    `PyTopology` 是 FlyRuler 的核心数据结构，用于表示和管理复杂系统的结构。
    它维护了系统中的所有实体（System、Block、Port）以及它们之间的连接关系。

    # 核心概念

    - **Systems（系统）**: 分层的系统容器，支持嵌套结构。
                           一个系统可以包含子系统和多个块。
    - **Blocks（块）**: 系统的基本计算单元，代表一个功能模块。
    - **Ports（端口）**: 块或系统的输入/输出接口，用于数据交互。
    - **Connections（连接）**: 端口之间的有向连接，用于数据流。

    # 端口类型

    - `input`: 块的输入端口
    - `output`: 块的输出端口
    - `state`: 连续状态端口
    - `discrete_state`: 离散状态端口
    - `parameter`: 参数端口

    # 示例

    ```python
    from fly_ruler_core import PyTopology
    from fly_ruler_core.types import Dimension

    # 创建拓扑
    topo = PyTopology()
    root = topo.get_root_id()

    # 添加子系统
    subsys = topo.add_subsystem(root, "ControlSystem")

    # 添加块
    block = topo.add_block(subsys, "PID", False)

    # 添加端口
    in_port = topo.add_input_port(block, "error", [1], False, "f64", "误差信号", "")
    out_port = topo.add_output_port(block, "output", [1], "f64", "控制输出", "")
    ```
    """

    def __init__(self) -> None:
        """
        创建一个新的拓扑实例

        自动创建一个根系统，所有子系统都可以直接或间接地附加到这个根系统。

        Returns:
            PyTopology: 新创建的拓扑实例
        """
        ...

    @property
    def root(self) -> SystemId:
        """
        获取根系统

        Returns:
            SystemId: 根系统的 ID
        """
        ...

    def add_subsystem(self, parent_id: SystemId | None, name: str) -> SystemId:
        """
        添加一个子系统

        在指定的父系统下创建一个新的子系统。
        在同一个父系统中，系统名称必须唯一。

        Args:
            parent_id: 父系统的 ID。如果为 None，则使用根系统作为父系统。
            name: 子系统的名称，在父系统中必须唯一。

        Returns:
            SystemId: 新创建的子系统的 ID

        Raises:
            Exception: 如果父系统中已存在同名的子系统，或指定的父系统不存在
        """
        ...

    def add_block(
        self,
        system_id: SystemId,
        name: str,
    ) -> BlockId:
        """
        在系统中添加一个块

        块是系统的基本计算单元。
        在同一个系统中，块的名称必须唯一。

        Args:
            system_id: 块所属的系统 ID
            name: 块的名称，在所属系统中必须唯一

        Returns:
            BlockId: 新创建的块的 ID

        Raises:
            Exception: 如果所属系统中已存在同名的块，或指定的系统不存在
        """
        ...

    def add_input(
        self,
        block_id: BlockId,
        name: str,
        dim: list[float],
        dtype: DType,
        description: str,
        unit: str,
    ) -> PortId:
        """
        为块添加输入端口

        Args:
            block_id: 块的 ID
            name: 端口名称，在块中必须唯一
            dim: 端口的维度，例如 [1] 表示标量，[3] 表示向量，[3, 3] 表示矩阵
            dtype: 端口的数据类型（DType）
            description: 端口的描述文本
            unit: 端口数据的单位

        Returns:
            PortId: 端口的 ID

        Raises:
            Exception: 如果块中已存在同名端口，或指定的块不存在
        """
        ...

    def add_output(
        self,
        block_id: BlockId,
        name: str,
        dim: list[float],
        dtype: DType,
        description: str,
        unit: str,
        is_input_dependent: bool,
    ) -> PortId:
        """
        为块添加输出端口

        Args:
            block_id: 块的 ID
            name: 端口名称，在块中必须唯一
            dim: 端口的维度
            dtype: 端口的数据类型（"f32"、"f64"、"bool"）
            description: 端口的描述文本
            unit: 端口数据的单位
            is_input_dependent: 是否为输入依赖的输出端口（即是否存在直接馈通）

        Returns:
            PortId: 端口的 ID

        Raises:
            Exception: 如果块中已存在同名端口，或指定的块不存在
        """
        ...

    def add_state(
        self,
        block_id: BlockId,
        name: str,
        dim: list[float],
        manifold: ManifoldType,
        dtype: DType,
        description: str,
        unit: str,
    ) -> PortId:
        """
        为块添加连续状态端口

        连续状态端口会自动创建一个对应的导数端口（derivative port），
        用于表示该状态的时间导数。

        Args:
            block_id: 块的 ID
            name: 状态端口名称
            dim: 端口的维度
            manifold: 状态所在的流形信息（例如 "Euclidean"）
            dtype: 数据类型（DType）
            description: 描述文本
            unit: 单位

        Returns:
            PortId: 状态端口的 ID

        Raises:
            Exception: 端口创建失败或块不存在
        """
        ...

    def add_discrete_state(
        self,
        block_id: BlockId,
        name: str,
        dim: list[float],
        dtype: DType,
        description: str,
        unit: str,
    ) -> PortId:
        """
        为块添加离散状态端口

        离散状态端口会自动创建一个对应的更新端口（update port），
        用于表示该离散状态的更新。

        Args:
            block_id: 块的 ID
            name: 离散状态端口名称
            dim: 端口的维度
            dtype: 数据类型（DType）
            description: 描述文本
            unit: 单位

        Returns:
            PortId: 离散状态端口的 ID

        Raises:
            Exception: 端口创建失败或块不存在
        """
        ...

    def add_param(
        self,
        block_id: BlockId,
        name: str,
        dim: list[float],
        dtype: DType,
        description: str,
        unit: str,
    ) -> PortId:
        """
        为块添加参数端口

        参数端口用于存储块的参数值，可以具有默认值。

        Args:
            block_id: 块的 ID
            name: 参数端口名称
            dim: 端口的维度
            dtype: 数据类型（DType）
            description: 描述文本
            unit: 单位

        Returns:
            PortId: 参数端口的 ID

        Raises:
            Exception: 端口创建失败或块不存在
        """
        ...

    def add_input_to_system(
        self,
        system_id: SystemId,
        name: str,
        dim: list[float],
        dtype: DType,
        description: str,
        unit: str,
    ) -> PortId:
        """
        为系统添加输入端口

        Args:
            system_id: 系统的 ID
            name: 端口名称，在系统中必须唯一
            dim: 端口的维度
            dtype: 数据类型（DType）
            description: 描述文本
            unit: 单位

        Returns:
            PortId: 系统输入端口的 ID

        Raises:
            Exception: 如果系统中已存在同名端口，或指定的系统不存在
        """
        ...

    def add_output_to_system(
        self,
        system_id: SystemId,
        name: str,
        dim: list[float],
        dtype: DType,
        description: str,
        unit: str,
    ) -> PortId:
        """
        为系统添加输出端口

        Args:
            system_id: 系统的 ID
            name: 端口名称，在系统中必须唯一
            dim: 端口的维度
            dtype: 数据类型（DType）
            description: 描述文本
            unit: 单位

        Returns:
            PortId: 系统输出端口的 ID

        Raises:
            Exception: 如果系统中已存在同名端口，或指定的系统不存在
        """
        ...

    def connect(self, source_port_id: PortId, target_port_id: PortId) -> None:
        """
        连接两个端口

        建立从源端口到目标端口的连接。此操作会验证：
        1. 两个端口都存在
        2. 源端口是有效的输出端口
        3. 目标端口是有效的输入端口
        4. 两个端口的数据类型相同
        5. 两个端口的维度兼容

        Args:
            source_port_id: 源端口（输出端口）的 ID
            target_port_id: 目标端口（输入端口）的 ID

        Raises:
            Exception: 连接无效，可能的原因包括：
                - 源或目标端口不存在
                - 源端口不是有效的输出端口
                - 目标端口不是有效的输入端口
                - 数据类型不匹配
                - 维度不兼容

        Examples:
            ```python
            # 连接块1的输出到块2的输入
            out_port = topo.add_output_port(block1, "out", [1], "f64", "", "")
            in_port = topo.add_input_port(block2, "in", [1], False, "f64", "", "")
            topo.connect(out_port, in_port)
            ```
        """
        ...

    def get_system_path(self, id: SystemId) -> str:
        """
        获取系统的完整路径字符串

        该路径表示系统在拓扑中的位置，格式为 "System1.System2.Subsystem"。

        Args:
            id: 系统的 ID

        Returns:
            str: 系统的完整路径字符串

        Raises:
            Exception: 系统不存在
        """
        ...

    def get_block_path(self, id: BlockId) -> str:
        """
        获取块的完整路径字符串

        该路径表示块在拓扑中的位置，格式为 "System1.System2.Block"。

        Args:
            id: 块的 ID

        Returns:
            str: 块的完整路径字符串

        Raises:
            Exception: 块不存在
        """
        ...

    def get_port_path(self, id: PortId) -> str:
        """
        获取端口的完整路径字符串

        该路径表示端口在拓扑中的位置，格式为 "System1.System2.Block::Port"。

        Args:
            id: 端口的 ID

        Returns:
            str: 端口的完整路径字符串

        Raises:
            Exception: 端口不存在
        """
        ...

# ===================== Analysis 分析类 =====================

class PyRoutingTable:
    """
    路由表

    映射输入端口到其源输出端口。
    自动解析代理链，提供直接的端口映射关系。
    """

    def __init__(self, topo: PyTopology) -> None:
        """
        从拓扑创建路由表

        Args:
            topo: 拓扑对象

        Raises:
            Exception: 如果拓扑无效
        """
        ...

    def get_source(self, sink: PortId) -> PortId | None:
        """
        获取输入端口的源端口

        Args:
            sink: 输入端口 ID

        Returns:
            源端口 ID，如果没有连接则返回 None
        """
        ...

    def has_source(self, sink: PortId) -> bool:
        """
        检查端口是否有源连接

        Args:
            sink: 输入端口 ID

        Returns:
            是否有源连接
        """
        ...

    def dump(self) -> dict[str, str]:
        """
        转换为字典

        Returns:
            端口路径映射字典
        """
        ...

    def __len__(self) -> int:
        """路由数量"""
        ...

    def __bool__(self) -> bool:
        """是否非空"""
        ...

    def __iter__(self) -> Iterator[tuple[PortId, PortId]]:
        """迭代路由对"""
        ...

    def __repr__(self) -> str: ...

class PyExecutionSchedule:
    """
    执行调度

    基于数据依赖关系的拓扑排序的块执行顺序。
    确保每个块的输入在执行前已经计算完成。
    """

    def __init__(self, topo: PyTopology, routing: PyRoutingTable) -> None:
        """
        从拓扑和路由表创建执行调度

        Args:
            topo: 拓扑对象
            routing: 路由表

        Raises:
            Exception: 如果存在代数环（循环依赖）
        """
        ...

    @property
    def order(self) -> list[BlockId]:
        """
        获取执行顺序

        Returns:
            按执行顺序排列的块 ID 列表
        """
        ...

    def position(self, block: BlockId) -> int | None:
        """
        获取块在调度中的位置

        Args:
            block: 块 ID

        Returns:
            位置索引，如果不存在则返回 None
        """
        ...

    def dependencies_of(self, block: BlockId) -> list[BlockId]:
        """
        获取块的依赖

        Args:
            block: 块 ID

        Returns:
            依赖的块 ID 列表
        """
        ...

    def dependents_of(self, block: BlockId) -> list[BlockId]:
        """
        获取依赖此块的块

        Args:
            block: 块 ID

        Returns:
            依赖此块的块 ID 列表
        """
        ...

    def __len__(self) -> int:
        """块数量"""
        ...

    def __bool__(self) -> bool:
        """是否非空"""
        ...

    def __iter__(self) -> Iterator[BlockId]:
        """迭代块"""
        ...

    def __repr__(self) -> str: ...

class PySignalMapping:
    """
    信号映射

    将端口 ID 映射到平坦向量中的索引位置和大小。
    用于管理状态向量、输入向量、输出向量等的内存布局。
    """

    def get_layout(self, port: PortId) -> tuple[int, int, list[int]] | None:
        """
        获取端口的布局信息

        Args:
            port: 端口 ID

        Returns:
            (起始索引, 大小, 形状) 元组，如果不存在则返回 None
        """
        ...

    def get_start(self, port: PortId) -> int | None:
        """
        获取端口的起始索引

        Args:
            port: 端口 ID

        Returns:
            起始索引，如果不存在则返回 None
        """
        ...

    def get_size(self, port: PortId) -> int | None:
        """
        获取端口的大小

        Args:
            port: 端口 ID

        Returns:
            大小，如果不存在则返回 None
        """
        ...

    def get_shape(self, port: PortId) -> list[int] | None:
        """
        获取端口的形状

        Args:
            port: 端口 ID

        Returns:
            形状列表，如果不存在则返回 None
        """
        ...

    @property
    def total_size(self) -> int:
        """
        获取总大小

        Returns:
            所有端口的总大小
        """
        ...

    def dump(self) -> dict[str, tuple[int, int, list[int]]]:
        """
        转换为字典

        Returns:
            端口路径到布局元组的映射字典
        """
        ...

    def __len__(self) -> int:
        """端口数量"""
        ...

    def __bool__(self) -> bool:
        """是否非空"""
        ...

    def __iter__(self) -> Iterator[tuple[PortId, int, int, list[int]]]:
        """迭代端口布局 (port_id, start, size, shape)"""
        ...

    def __repr__(self) -> str: ...

class PyManifoldMapping:
    """
    流形映射

    将端口 ID 映射到其所在的流形类型。
    用于跟踪每个状态端口的流形类型（Euclidean、SO3），
    这对于正确的状态积分和数值计算至关重要。
    """

    def get_manifold(self, port: PortId) -> str | None:
        """
        获取端口的流形类型

        Args:
            port: 端口 ID

        Returns:
            流形类型字符串，如果不存在则返回 None
        """
        ...

    def has_manifold(self, port: PortId) -> bool:
        """
        检查端口是否有流形信息

        Args:
            port: 端口 ID

        Returns:
            是否有流形信息
        """
        ...

    def dump(self) -> dict[str, ManifoldType]:
        """
        转换为字典

        Returns:
            端口路径到流形类型的映射字典
        """
        ...

    def __len__(self) -> int:
        """端口数量"""
        ...

    def __bool__(self) -> bool:
        """是否非空"""
        ...

    def __iter__(self) -> Iterator[tuple[PortId, ManifoldType]]:
        """迭代端口流形对"""
        ...

    def __repr__(self) -> str: ...

class PyProbeMapping:
    """
    探针信号映射

    用于动态探针/监控信号，这些信号在编译追踪阶段被发现。
    与使用 PortId 的 SignalMapping 不同，这使用字符串路径
    如 "block_name.probe_name"。
    """

    def __init__(self) -> None:
        """
        创建一个新的空探针映射
        """
        ...

    def add(self, path: str, dim: list[int]) -> int:
        """
        添加一个探针条目

        Args:
            path: 探针路径，如 "block_name.probe_name"
            dim: 探针数据的形状

        Returns:
            添加的探针的起始索引
        """
        ...

    def get_layout(self, path: str) -> tuple[int, int, list[int]] | None:
        """
        获取探针的布局信息

        Args:
            path: 探针路径

        Returns:
            (起始索引, 大小, 形状) 元组，如果不存在则返回 None
        """
        ...

    def get_start(self, path: str) -> int | None:
        """
        获取探针的起始索引

        Args:
            path: 探针路径

        Returns:
            起始索引，如果不存在则返回 None
        """
        ...

    def get_size(self, path: str) -> int | None:
        """
        获取探针的大小

        Args:
            path: 探针路径

        Returns:
            大小，如果不存在则返回 None
        """
        ...

    def contains(self, path: str) -> bool:
        """
        检查探针路径是否存在

        Args:
            path: 探针路径

        Returns:
            是否存在
        """
        ...

    @property
    def total_size(self) -> int:
        """
        获取总大小

        Returns:
            所有探针的总大小
        """
        ...

    def dump(self) -> dict[str, tuple[int, int, list[int]]]:
        """
        转换为字典

        Returns:
            探针路径到布局元组的映射字典
        """
        ...

    @property
    def paths(self) -> list[str]:
        """
        获取所有探针路径

        Returns:
            探针路径列表（按插入顺序）
        """
        ...

    def __len__(self) -> int:
        """探针数量"""
        ...

    def __bool__(self) -> bool:
        """是否非空"""
        ...

    def __iter__(self) -> Iterator[tuple[str, int, int, list[int]]]:
        """迭代探针布局"""
        ...

    def __repr__(self) -> str: ...

class PyModelDimensions:
    """
    模型维度
    提供模型中各种信号的维度信息。
    """

    @property
    def n_continuous_states(self) -> int: ...
    @property
    def n_discrete_states(self) -> int: ...
    @property
    def n_parameters(self) -> int: ...
    @property
    def n_inputs(self) -> int: ...
    @property
    def n_outputs(self) -> int: ...
    def dump(self) -> dict[str, int]: ...
    def __repr__(self) -> str: ...

class PyVectorLayout:
    """
    向量布局
    提供模型中各种信号在平坦向量中的布局信息。
    """

    def __init__(self, topo: PyTopology) -> None:
        """
        从拓扑和路由表创建向量布局

        Args:
            topo: 拓扑对象

        Raises:
            Exception: 如果布局计算失败
        """
        ...

    def has_continuous_dynamics(self) -> bool:
        """是否有连续动态"""
        ...

    def has_discrete_dynamics(self) -> bool:
        """是否有离散动态"""
        ...

    @property
    def dimensions(self) -> PyModelDimensions:
        """获取模型维度"""
        ...

    @property
    def continuous_states(self) -> PySignalMapping:
        """获取连续状态布局"""
        ...

    @property
    def continuous_tangents(self) -> PySignalMapping:
        """获取连续状态切空间速度布局"""
        ...

    @property
    def discrete_states(self) -> PySignalMapping:
        """获取离散状态布局"""
        ...

    @property
    def parameters(self) -> PySignalMapping:
        """获取参数布局"""
        ...

    @property
    def inputs(self) -> PySignalMapping:
        """获取输入布局"""
        ...

    @property
    def outputs(self) -> PySignalMapping:
        """获取输出布局"""
        ...

    @property
    def continuous_manifolds(self) -> PyManifoldMapping:
        """获取连续状态流形映射"""
        ...

    @property
    def manifold_indices_plan(self) -> ManifoldIndicesPlan:
        """获取流形索引计划"""
        ...

    def __repr__(self) -> str: ...

# ===================== Execution Context 执行上下文类 =====================

class PySlicePlan:
    """
    切片计划

    预计算的向量切片信息，用于高效地从/向平坦向量提取/组装信号。
    每个切片包含 (起始索引, 大小, 形状, 名称) 元组，按起始索引排序。
    """

    @property
    def slices(self) -> list[tuple[int, int, list[int], str]]:
        """
        获取所有切片（带形状信息）

        Returns:
            (起始索引, 形状, 名称) 的列表
        """
        ...

    @property
    def total_size(self) -> int:
        """总大小"""
        ...

    @property
    def keys(self) -> list[str]:
        """切片名称列表"""
        ...

    def __len__(self) -> int:
        """切片数量"""
        ...

    def __bool__(self) -> bool:
        """是否非空"""
        ...

    def __iter__(self) -> Iterator[tuple[int, int, list[int], str]]:
        """迭代切片 (start, size, shape, key)"""
        ...

    def iter(self) -> Iterator[tuple[int, int, list[int], str]]:
        """迭代切片（带形状信息）(start, size, shape, key)"""
        ...

    def __repr__(self) -> str: ...

class PyBlockContext:
    """
    块执行上下文

    包含执行单个块所需的所有预计算信息，
    包括输入路由、状态切片、输出端口等。
    """

    @property
    def block_id(self) -> BlockId:
        """块 ID"""
        ...

    @property
    def block_name(self) -> str:
        """块名称"""
        ...

    @property
    def input_routes(self) -> list[tuple[str, PortId]]:
        """
        输入路由

        返回 (输入端口名称, 源端口ID) 的列表。
        """
        ...

    @property
    def state_slices(self) -> list[tuple[str, int, int, list[int]]]:
        """
        状态切片

        返回 (端口名称, 起始索引, 大小, 形状) 的列表。
        """
        ...

    @property
    def discrete_state_slices(self) -> list[tuple[str, int, int, list[int]]]:
        """
        离散状态切片

        返回 (端口名称, 起始索引, 大小, 形状) 的列表。
        """
        ...

    @property
    def param_slices(self) -> list[tuple[str, int, int, list[int]]]:
        """
        参数切片

        返回 (端口名称, 起始索引, 大小, 形状) 的列表。
        """
        ...

    @property
    def output_ports(self) -> list[tuple[str, PortId]]:
        """
        输出端口

        返回 (端口名称, 端口ID) 的列表。
        """
        ...

    def __repr__(self) -> str: ...

class PyExecutionPlan:
    """
    执行计划

    包含执行整个模型所需的所有预计算信息，
    包括所有块的上下文和全局切片计划。
    """

    @property
    def contexts(self) -> list[PyBlockContext]:
        """
        块上下文列表

        返回按执行顺序排列的所有块上下文。
        """
        ...

    @property
    def continuous_states_plan(self) -> PySlicePlan:
        """连续状态向量切片计划"""
        ...

    @property
    def continuous_tangents_plan(self) -> PySlicePlan:
        """连续状态切空间速度向量切片计划"""
        ...

    @property
    def discrete_states_plan(self) -> PySlicePlan:
        """离散状态向量切片计划"""
        ...

    @property
    def parameters_plan(self) -> PySlicePlan:
        """参数向量切片计划"""
        ...

    @property
    def inputs_plan(self) -> PySlicePlan:
        """输入向量切片计划"""
        ...

    @property
    def outputs_plan(self) -> PySlicePlan:
        """输出向量切片计划"""
        ...

    @property
    def input_port_ids(self) -> list[tuple[str, PortId]]:
        """系统输入端口 ID 列表"""
        ...

    @property
    def output_routes(self) -> list[tuple[PortId, PortId | None]]:
        """系统输出路由列表"""
        ...

    def __len__(self) -> int:
        """计划中的块数量"""
        ...

    def __bool__(self) -> bool:
        """计划是否非空"""
        ...

    def __repr__(self) -> str: ...

# ===================== Compiler 编译器类 =====================

class PyCompiler:
    """
    编译器

    协调拓扑分析并提供编译后的模型信息。

    工作流程:
    1. Python 使用 Topology 创建 Compiler
    2. Python 调用 analyze() 计算:
       - 路由表 (端口连接关系)
       - 执行调度 (拓扑排序的块执行顺序)
       - 向量布局 (状态向量、输入、输出等的内存布局)
    3. Python 查询编译结果以了解模型结构
    """

    def __init__(self, topology: PyTopology) -> None:
        """
        为给定的拓扑创建一个新的编译器。
        """
        ...

    def analyze(self) -> None:
        """
        分析拓扑并准备所有编译信息。

        计算内容:
        - 路由表: 解析代理链并将输入映射到输出
        - 向量布局: 计算所有信号向量的内存布局
        - 执行调度: 基于依赖关系对块进行拓扑排序
        """
        ...

    @property
    def is_analyzed(self) -> bool:
        """
        检查拓扑是否已被分析。
        """
        ...

    @property
    def routing(self) -> PyRoutingTable:
        """
        获取路由表。

        返回将输入端口映射到其源输出端口的路由表。
        必须先调用 analyze()。
        """
        ...

    @property
    def schedule(self) -> PyExecutionSchedule:
        """
        获取执行调度。

        返回拓扑排序后的执行调度。
        必须先调用 analyze()。
        """
        ...

    @property
    def layout(self) -> PyVectorLayout:
        """
        获取向量布局。

        返回所有信号向量的内存布局信息。
        必须先调用 analyze()。
        """
        ...

    @property
    def execution_order(self) -> list[BlockId]:
        """
        获取执行顺序 (BlockId 列表)。

        仅返回块执行顺序的便捷方法。
        必须先调用 analyze()。
        """
        ...

    @property
    def dimensions(self) -> tuple[int, int, int, int, int]:
        """
        获取模型维度。

        返回 (n_continuous_states, n_discrete_states,
              n_parameters, n_inputs, n_outputs) 的元组。
        必须先调用 analyze()。
        """
        ...

    @property
    def topology(self) -> PyTopology:
        """
        获取拓扑引用。
        """
        ...

    @property
    def execution_plan(self) -> PyExecutionPlan:
        """
        获取执行计划。

        返回预计算的执行计划，包含所有块的上下文信息和切片计划。
        必须先调用 analyze()。
        """
        ...

    def __bool__(self) -> bool: ...
    def __repr__(self) -> str: ...

# ===================== Error =====================

def raise_missing_output_error(blcok_path: str, port_name: str) -> NoReturn:
    """
    引发缺失输出错误

    用于报告块的预期输出端口未生成数据的情况。
    提供块路径和端口名称以生成详细的异常信息。

    Args:
        block_path: 块的完整路径字符串
        port_name: 缺失数据的输出端口名称

    Raises:
        Exception: 包含块路径和端口名称的异常
    """
    ...

def raise_missing_derivative_error(block_path: str, port_name: str) -> NoReturn:
    """
    引发缺失导数错误

    用于报告块的连续状态端口未生成对应导数数据的情况。
    提供块路径和端口名称以生成详细的异常信息。

    Args:
        block_path: 块的完整路径字符串
        port_name: 缺失导数数据的状态端口名称

    Raises:
        Exception: 包含块路径和端口名称的异常
    """
    ...

def raise_missing_next_state_error(block_path: str, port_name: str) -> NoReturn:
    """
    引发缺失下一个状态错误

    用于报告块的离散状态端口未生成对应下一个状态数据的情况。
    提供块路径和端口名称以生成详细的异常信息。

    Args:
        block_path: 块的完整路径字符串
        port_name: 缺失下一个状态数据的离散状态端口名称

    Raises:
        Exception: 包含块路径和端口名称的异常
    """
    ...
