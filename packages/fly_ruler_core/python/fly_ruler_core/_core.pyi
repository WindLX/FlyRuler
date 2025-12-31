"""
FlyRuler Core - Python Type Stubs

此文件为 Rust FFI 导出的类提供类型提示。
"""

from typing import Any, Iterator

# ===================== ID 类型定义 =====================

class SystemId:
    """
    系统的唯一标识符

    代表拓扑中的一个 System 容器节点。
    """

    def __hash__(self) -> int: ...
    def __eq__(self, other: object) -> bool: ...
    def __repr__(self) -> str: ...

class BlockId:
    """
    块的唯一标识符

    代表拓扑中的一个 Block 计算单元。
    """

    def __hash__(self) -> int: ...
    def __eq__(self, other: object) -> bool: ...
    def __repr__(self) -> str: ...

class PortId:
    """
    端口的唯一标识符

    代表块或系统上的一个端口（输入、输出、状态、参数等）。
    """

    def __hash__(self) -> int: ...
    def __eq__(self, other: object) -> bool: ...
    def __repr__(self) -> str: ...

class SignalId:
    """
    信号的唯一标识符

    代表 IR 图中的一个信号节点。
    """

    def __hash__(self) -> int: ...
    def __eq__(self, other: object) -> bool: ...
    def __repr__(self) -> str: ...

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
    block = topo.add_block(subsys, "PID", "Controller", False)

    # 添加端口
    in_port = topo.add_input_port(block, "error", [1], False, "f64", "误差信号", "")
    out_port = topo.add_output_port(block, "output", [1], "f64", "控制输出", "")
    ```
    """

    def __new__(cls) -> PyTopology:
        """
        创建一个新的拓扑实例

        自动创建一个根系统，所有子系统都可以直接或间接地附加到这个根系统。

        Returns:
            PyTopology: 新创建的拓扑实例
        """
        ...
    # ===================== 系统管理 =====================

    def get_root_id(self) -> SystemId:
        """
        获取根系统的 ID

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

    def get_child_system(self, parent_id: SystemId, name: str) -> SystemId:
        """
        获取父系统中的子系统

        Args:
            parent_id: 父系统的 ID
            name: 子系统的名称

        Returns:
            SystemId: 子系统的 ID

        Raises:
            Exception: 如果父系统不存在或不包含该子系统
        """
        ...
    # ===================== 块管理 =====================

    def add_block(
        self,
        system_id: SystemId,
        type_name: str,
        name: str,
        is_direct_feedthrough: bool,
    ) -> BlockId:
        """
        在系统中添加一个块

        块是系统的基本计算单元。
        在同一个系统中，块的名称必须唯一。

        Args:
            system_id: 块所属的系统 ID
            type_name: 块的类型名称（例如 "Integrator"、"Gain" 等）
            name: 块的名称，在所属系统中必须唯一
            is_direct_feedthrough: 标记该块是否存在直馈关系

        Returns:
            BlockId: 新创建的块的 ID

        Raises:
            Exception: 如果所属系统中已存在同名的块，或指定的系统不存在
        """
        ...

    def get_child_block(self, system_id: SystemId, name: str) -> BlockId:
        """
        获取系统中的子块

        Args:
            system_id: 系统的 ID
            name: 块的名称

        Returns:
            BlockId: 块的 ID

        Raises:
            Exception: 如果系统不存在或不包含该块
        """
        ...
    # ===================== 端口管理 =====================

    def add_input_port(
        self,
        block_id: BlockId,
        name: str,
        dim: list[int],
        optional: bool,
        dtype: str,
        description: str,
        unit: str,
    ) -> PortId:
        """
        为块添加输入端口

        Args:
            block_id: 块的 ID
            name: 端口名称，在块中必须唯一
            dim: 端口的维度，例如 [1] 表示标量，[3] 表示向量，[3, 3] 表示矩阵
            optional: 是否为可选端口（可选端口可以没有输入连接）
            dtype: 端口的数据类型（"f32"、"f64"、"bool"）
            description: 端口的描述文本
            unit: 端口数据的单位

        Returns:
            PortId: 端口的 ID

        Raises:
            Exception: 如果块中已存在同名端口，或指定的块不存在
        """
        ...

    def add_output_port(
        self,
        block_id: BlockId,
        name: str,
        dim: list[int],
        dtype: str,
        description: str,
        unit: str,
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

        Returns:
            PortId: 端口的 ID

        Raises:
            Exception: 如果块中已存在同名端口，或指定的块不存在
        """
        ...

    def add_state_port(
        self,
        block_id: BlockId,
        name: str,
        dim: list[int],
        manifold: str,
        dtype: str,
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
            dtype: 数据类型（"f32"、"f64"、"bool"）
            description: 描述文本
            unit: 单位

        Returns:
            PortId: 状态端口的 ID

        Raises:
            Exception: 端口创建失败或块不存在
        """
        ...

    def add_discrete_state_port(
        self,
        block_id: BlockId,
        name: str,
        dim: list[int],
        manifold: str,
        dtype: str,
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
            manifold: 状态所在的流形信息
            dtype: 数据类型
            description: 描述文本
            unit: 单位

        Returns:
            PortId: 离散状态端口的 ID

        Raises:
            Exception: 端口创建失败或块不存在
        """
        ...

    def add_param_port(
        self,
        block_id: BlockId,
        name: str,
        dim: list[int],
        default_value: list[float] | None,
        dtype: str,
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
            default_value: 参数的默认值。为 None 时表示无默认值
            dtype: 数据类型
            description: 描述文本
            unit: 单位

        Returns:
            PortId: 参数端口的 ID

        Raises:
            Exception: 端口创建失败或块不存在
        """
        ...

    def get_block_port(self, block_id: BlockId, name: str) -> PortId:
        """
        获取块中的端口

        Args:
            block_id: 块的 ID
            name: 端口的名称

        Returns:
            PortId: 端口的 ID

        Raises:
            Exception: 块不存在或块中不存在指定名称的端口
        """
        ...
    # ===================== 端口暴露 =====================

    def expose_input(
        self,
        system_id: SystemId,
        name: str,
        target_port_id: PortId,
    ) -> PortId:
        """
        向系统暴露一个输入端口

        这允许外部系统通过暴露的端口连接到内部块的端口。

        Args:
            system_id: 系统的 ID
            name: 暴露的端口名称，在系统中必须唯一
            target_port_id: 被暴露的块内端口的 ID

        Returns:
            PortId: 暴露的端口的 ID

        Raises:
            Exception: 如果系统中已存在同名的暴露端口，或指定的系统/端口不存在
        """
        ...

    def expose_output(
        self,
        system_id: SystemId,
        name: str,
        target_port_id: PortId,
    ) -> PortId:
        """
        向系统暴露一个输出端口

        这允许外部系统通过暴露的端口连接到内部块的端口。

        Args:
            system_id: 系统的 ID
            name: 暴露的端口名称，在系统中必须唯一
            target_port_id: 被暴露的块内端口的 ID

        Returns:
            PortId: 暴露的端口的 ID

        Raises:
            Exception: 如果系统中已存在同名的暴露端口，或指定的系统/端口不存在
        """
        ...

    def get_system_port(self, system_id: SystemId, name: str) -> PortId:
        """
        获取系统中的端口

        可以获取系统暴露的输入或输出端口。

        Args:
            system_id: 系统的 ID
            name: 端口的名称

        Returns:
            PortId: 端口的 ID

        Raises:
            Exception: 系统不存在或系统中不存在指定名称的端口
        """
        ...
    # ===================== 连接管理 =====================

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
    # ===================== 查询接口 =====================

    def to_json(self) -> str:
        """
        将拓扑结构序列化为 JSON 字符串

        用于调试和检查拓扑的内容。
        输出包括所有系统、块、端口和连接的完整信息。

        Returns:
            str: 拓扑的 JSON 表示

        Raises:
            Exception: 序列化失败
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

class PySymbol:
    """
    符号变量，用于在 compute_* 函数中进行符号计算。

    PySymbol 代表计算图中的一个节点，支持各种数学运算。
    当在 tracing 上下文中执行运算时，这些运算会被记录到 IR 图中。

    支持的运算：
    - 算术运算: +, -, *, /, **, @（矩阵乘法）, -（取负）
    - 三角函数: sin, cos, tan, asin, acos, atan, atan2
    - 双曲函数: sinh, cosh, tanh
    - 指数对数: exp, log, log10, sqrt
    - 矩阵运算: transpose, matmul, det, inv, trace
    - 归约运算: sum, prod, mean, max, min
    - 索引切片: 支持 Python 风格的索引和切片

    Examples:
        >>> def compute_outputs(self, t, x, xd, u, p):
        ...     # 符号运算会被自动记录
        ...     y = x.position + u.velocity * t
        ...     return SignalGroup({"output": y})
    """

    # 基础算术
    def __add__(self, other: "PySymbol") -> "PySymbol": ...
    def __radd__(self, other: "PySymbol") -> "PySymbol": ...
    def __sub__(self, other: "PySymbol") -> "PySymbol": ...
    def __rsub__(self, other: "PySymbol") -> "PySymbol": ...
    def __mul__(self, other: "PySymbol") -> "PySymbol": ...
    def __rmul__(self, other: "PySymbol") -> "PySymbol": ...
    def __truediv__(self, other: "PySymbol") -> "PySymbol": ...
    def __rtruediv__(self, other: "PySymbol") -> "PySymbol": ...
    def __pow__(
        self, other: "PySymbol", modulo: "PySymbol" | None = None
    ) -> "PySymbol": ...
    def __neg__(self) -> "PySymbol": ...
    def __matmul__(self, other: "PySymbol") -> "PySymbol": ...

    # 比较运算
    def __lt__(self, other: "PySymbol") -> "PySymbol": ...
    def __le__(self, other: "PySymbol") -> "PySymbol": ...
    def __gt__(self, other: "PySymbol") -> "PySymbol": ...
    def __ge__(self, other: "PySymbol") -> "PySymbol": ...
    def __eq__(self, other: object) -> bool: ...  # type: ignore[override]
    def __ne__(self, other: object) -> bool: ...  # type: ignore[override]

    # 三角函数
    def sin(self) -> "PySymbol": ...
    def cos(self) -> "PySymbol": ...
    def tan(self) -> "PySymbol": ...
    def asin(self) -> "PySymbol": ...
    def acos(self) -> "PySymbol": ...
    def atan(self) -> "PySymbol": ...
    def atan2(self, other: "PySymbol") -> "PySymbol": ...

    # 双曲函数
    def sinh(self) -> "PySymbol": ...
    def cosh(self) -> "PySymbol": ...
    def tanh(self) -> "PySymbol": ...

    # 指数对数
    def exp(self) -> "PySymbol": ...
    def log(self) -> "PySymbol": ...
    def log10(self) -> "PySymbol": ...
    def sqrt(self) -> "PySymbol": ...
    def abs(self) -> "PySymbol": ...
    def sign(self) -> "PySymbol": ...
    def floor(self) -> "PySymbol": ...
    def ceil(self) -> "PySymbol": ...

    # 矩阵运算
    def transpose(self) -> "PySymbol": ...
    def det(self) -> "PySymbol": ...
    def inv(self) -> "PySymbol": ...
    def trace(self) -> "PySymbol": ...
    def norm(self, ord: str | None = None) -> "PySymbol": ...

    # 归约运算
    def sum(self, axis: int | None = None) -> "PySymbol": ...
    def prod(self, axis: int | None = None) -> "PySymbol": ...
    def mean(self, axis: int | None = None) -> "PySymbol": ...
    def max(self, axis: int | None = None) -> "PySymbol": ...
    def min(self, axis: int | None = None) -> "PySymbol": ...

    # 索引和切片
    def __getitem__(self, key: Any) -> "PySymbol": ...

    # 形状查询
    def shape(self) -> tuple[int, ...]: ...
    def ndim(self) -> int: ...
    def size(self) -> int: ...

    # 构造方法
    @staticmethod
    def zeros(shape: tuple[int, ...]) -> "PySymbol": ...
    @staticmethod
    def ones(shape: tuple[int, ...]) -> "PySymbol": ...
    @staticmethod
    def eye(n: int) -> "PySymbol": ...
    @staticmethod
    def constant(value: float | list[float]) -> "PySymbol": ...

    # 拼接和变形
    def reshape(self, shape: tuple[int, ...]) -> "PySymbol": ...
    def flatten(self) -> "PySymbol": ...
    @staticmethod
    def concat(symbols: list["PySymbol"], axis: int = 0) -> "PySymbol": ...
    @staticmethod
    def stack(symbols: list["PySymbol"], axis: int = 0) -> "PySymbol": ...

    # 条件运算
    @staticmethod
    def where(condition: "PySymbol", x: "PySymbol", y: "PySymbol") -> "PySymbol": ...
    def clip(self, min_val: "PySymbol", max_val: "PySymbol") -> "PySymbol": ...
    def __repr__(self) -> str: ...
    def __hash__(self) -> int: ...

# ===================== PortProxy 类 =====================

class PortProxy:
    """
    端口代理，用于在连接时传递端口引用。

    PortProxy 是一个轻量级包装器，包含对拓扑的引用和端口ID。
    用于简化连接语法：`system.connect(block1.output, block2.input)`

    Attributes:
        topology: 所属的拓扑
        port_id: 端口的唯一标识符

    Examples:
        >>> # 获取块的端口代理
        >>> output_port = my_block.y  # 自动创建 PortProxy
        >>> input_port = other_block.u
        >>> # 建立连接
        >>> system.connect(output_port, input_port)
    """

    port_id: PortId

    def __init__(self, topology: "PyTopology", port_id: PortId) -> None: ...
    @property
    def id(self) -> PortId:
        """端口ID的别名，兼容原有代码"""
        ...

    def get_path(self) -> str:
        """获取端口的完整路径字符串"""
        ...

    def __repr__(self) -> str: ...
    def __str__(self) -> str: ...
    def __hash__(self) -> int: ...
    def __eq__(self, other: object) -> bool: ...

# ===================== SignalGroup 类 =====================

class SignalGroup:
    """
    信号组，用于在 compute_* 函数中访问输入/状态/参数。

    SignalGroup 表现为只读字典，同时支持属性访问和字典索引。
    在编译时，编译器会自动创建 SignalGroup 传递给 Block 的计算方法。

    Attributes:
        支持的访问方式:
        - 属性访问: `x.position`
        - 字典索引: `x["position"]`
        - 迭代: `for name in x`

    Examples:
        >>> def compute_outputs(self, t, x, xd, u, p):
        ...     # 属性访问
        ...     pos = x.position
        ...     # 字典访问
        ...     vel = x["velocity"]
        ...     # 迭代所有信号
        ...     for name in u:
        ...         print(f"Input: {name}")
        ...     return SignalGroup({"output": pos + vel})
    """

    def __init__(self, signals: dict[str, PySymbol]) -> None:
        """
        从字典创建信号组

        Args:
            signals: 信号名称到 PySymbol 的映射
        """
        ...

    @staticmethod
    def empty() -> "SignalGroup":
        """创建一个空的信号组（静态方法）"""
        ...

    @staticmethod
    def from_map(signals: dict[str, PySymbol]) -> "SignalGroup":
        """从字典创建信号组（静态方法）"""
        ...

    def keys(self) -> list[str]:
        """获取所有信号名称"""
        ...

    def values(self) -> list[PySymbol]:
        """获取所有信号值"""
        ...

    def __len__(self) -> int: ...
    def __contains__(self, key: object) -> bool: ...
    def __getitem__(self, key: str) -> PySymbol: ...
    def __getattr__(self, name: str) -> PySymbol: ...
    def __iter__(self) -> Iterator[str]: ...
    def __repr__(self) -> str: ...
    def to_dict(self) -> dict[str, PySymbol]:
        """将信号组转换为字典"""
        ...

    def is_empty(self) -> bool:
        """检查是否为空"""
        ...

    def get(self, key: str) -> PySymbol | None:
        """获取信号，如果不存在返回 None"""
        ...

# ===================== PyCompiler 类 =====================

class PyCompiler:
    """
    FlyRuler 编译器

    PyCompiler 负责将 Python 定义的 Block 计算逻辑编译为 IR（中间表示）。
    它通过 tracing 技术捕获 Block 的 compute_* 方法中的符号运算。

    # 工作流程

    1. 创建编译器: `compiler = PyCompiler(topology)`
    2. 注册所有块: `compiler.register_block(block_id, block_instance)`
    3. 编译: `compiler.compile()`
    4. 获取结果: `compiler.get_ir_summary()`

    # 示例

    ```python
    from fly_ruler_core import PyCompiler, System

    system = System()
    # ... 添加块和连接 ...

    compiler = PyCompiler(system.topology)
    for block in system.blocks.values():
        compiler.register_block(block.block_id, block)

    compiler.compile()
    print(compiler.get_ir_summary())
    ```
    """

    def __init__(self, topology: "PyTopology") -> None:
        """
        创建编译器

        Args:
            topology: 要编译的拓扑
        """
        ...

    def register_block(self, block_id: BlockId, block_instance: Any) -> None:
        """
        注册 Python Block 实例

        Args:
            block_id: 块的 ID
            block_instance: Python Block 对象（需要实现 compute_* 方法）
        """
        ...

    def analyze(self) -> None:
        """
        分析拓扑结构

        计算路由表、执行调度和向量布局。
        """
        ...

    def compile(self) -> None:
        """
        编译所有块

        调用每个块的 compute_* 方法并记录 IR。
        """
        ...

    def get_execution_order(self) -> list[BlockId]:
        """
        获取执行顺序

        Returns:
            按依赖关系排序的块 ID 列表
        """
        ...

    def get_dimensions(self) -> tuple[int, int, int, int, int]:
        """
        获取模型维度

        Returns:
            (连续状态数, 离散状态数, 参数数, 输入数, 输出数)
        """
        ...

    def get_block(self, block_id: BlockId) -> Any:
        """获取已注册的 Block 实例"""
        ...

    def check_all_blocks_registered(self) -> bool:
        """检查是否所有块都已注册"""
        ...

    def get_vector_layout(self) -> dict[str, dict[str, tuple[int, int]]]:
        """获取向量布局信息"""
        ...

    def get_routing(self) -> dict[str, str]:
        """获取路由信息"""
        ...

    def get_ir_node_count(self) -> int:
        """获取 IR 节点数量"""
        ...

    def get_ir_summary(self) -> dict[str, int]:
        """
        获取 IR 摘要

        Returns:
            包含以下键的字典:
            - node_count: 总节点数
            - sources: 源节点数
            - sinks: 汇节点数
            - ops: 运算节点数
        """
        ...
