"""
FlyRuler Core - Python Type Stubs

此文件为 Rust FFI 导出的类提供类型提示。
所有 runtime-facing 类型均为 path-keyed（使用稳定字符串路径），
不再暴露内部 Rust ID（BlockId/PortId）。
"""

from collections.abc import Iterator
from typing import Any, Literal, NoReturn, overload

# ===================== Rust-owned authoring handles =====================

class BuildBudgetError(ValueError):
    """声明表达式的实际 DAG 节点数或依赖深度超过配置预算。"""

class PySignal:
    """声明期的符号信号句柄，公开名称为 `fly_ruler_core.api.types.Signal`。

    端口与数学表达式都用此类型表示；运算构造表达式，不立即求值。
    完整运算符、内建算子与形状示例见
    [信号数学与形状](/guide/modeling/signal-math)。"""

    @property
    def name(self) -> str:
        """信号名；表达式信号取算子名，端口信号取局部端口名。"""
        ...

    @property
    def path(self) -> str:
        """稳定路径，如 `Root.plant::mass`；表达式信号为空字符串。"""
        ...

    @property
    def kind(self) -> str:
        """信号种类名。

        取值为 input、state、dstate、param、output、system_input、
        system_output、expr 或 const。
        """
        ...

    @property
    def dim(self) -> list[int]:
        """形状的各维长度；标量为空列表。"""
        ...

    @property
    def dtype(self) -> str:
        """数据类型名，如 Float。"""
        ...

    @property
    def unit(self) -> str:
        """单位字符串；未声明时为空字符串。"""
        ...

    @property
    def description(self) -> str:
        """端口描述；未声明时为空字符串。"""
        ...

    @property
    def default_value(self) -> str | None:
        """参数默认值的 JSON 文本；无默认值或其他信号为 None。"""
        ...

    @property
    def manifold(self) -> str | None:
        """流形名，如 Euclidean 或 SO3；未声明时为 None。"""
        ...

    @property
    def T(self) -> "PySignal":
        """该信号的转置表达式信号（transpose 算子）。"""
        ...

    def to_expr_dict(self) -> dict[str, Any]:
        """把信号导出为带局部引用的紧凑 DAG 文档。

        Returns:
            含 kind="dag"、version、root 与 nodes 的表达式文档。
        """
        ...

    def __repr__(self) -> str:
        """显示 Signal(完整路径) 或 Signal(<expr 算子名>)，用于声明期调试。"""
        ...
    def __hash__(self) -> int:
        """按端口路径或表达式 ID 取哈希，使信号可作为 dynamics 等映射的键。"""
        ...
    def __bool__(self) -> NoReturn:
        """信号不能用作布尔值；调用即抛 TypeError。"""
        ...
    def __add__(self, other: Any) -> "PySignal":
        """`a + b`：逐元素加法；支持标量与向量或矩阵混算。"""
        ...
    def __radd__(self, other: Any) -> "PySignal":
        """`常量 + a`：反向逐元素加法，常量在左、信号在右。"""
        ...
    def __sub__(self, other: Any) -> "PySignal":
        """`a - b`：逐元素减法，保留左右操作数顺序。"""
        ...
    def __rsub__(self, other: Any) -> "PySignal":
        """`常量 - a`：从左侧常量逐元素减去信号。"""
        ...
    def __mul__(self, other: Any) -> "PySignal":
        """`a * b`：逐元素乘法，不是矩阵乘法；矩阵乘法用 `@`。"""
        ...
    def __rmul__(self, other: Any) -> "PySignal":
        """`常量 * a`：反向逐元素乘法，可用标量缩放信号。"""
        ...
    def __truediv__(self, other: Any) -> "PySignal":
        """`a / b`：逐元素真除法；不会自动保护零分母。"""
        ...
    def __rtruediv__(self, other: Any) -> "PySignal":
        """`常量 / a`：逐元素用左侧常量除以信号。"""
        ...
    def __matmul__(self, other: Any) -> "PySignal":
        """`a @ b`：矩阵乘法或向量内积，等价于 `fr.math.matmul(a, b)`。"""
        ...
    def __rmatmul__(self, other: Any) -> "PySignal":
        """`常量 @ a`：常量在左、信号在右的矩阵乘法。"""
        ...
    def __pow__(self, other: Any, modulo: Any | None = None) -> "PySignal":
        """`a ** b`：逐元素幂；三参数 pow 的 modulo 当前被忽略。"""
        ...
    def __rpow__(self, other: Any, modulo: Any | None = None) -> "PySignal":
        """`常量 ** a`：逐元素以左侧常量为底、信号为指数；modulo 被忽略。"""
        ...
    def __neg__(self) -> "PySignal":
        """`-a`：逐元素取负，返回新的表达式信号。"""
        ...
    def __getitem__(self, index: Any) -> "PySignal":
        """静态索引支持整数/切片与矩阵元组；符号索引用 ``fr.math.get_at``。"""
        ...
    def __rshift__(self, other: Any) -> "PySignal":
        """`a >> b` 等价于 `fr.connect(a, b)`，返回 b 以便链式书写。"""
        ...
    def __gt__(self, other: Any) -> "PySignal":
        """`a > b`：逐元素大于比较，返回 Bool 信号而非 Python bool。"""
        ...
    def __lt__(self, other: Any) -> "PySignal":
        """`a < b`：逐元素小于比较，返回 Bool 信号而非 Python bool。"""
        ...
    def __ge__(self, other: Any) -> "PySignal":
        """`a >= b`：逐元素大于等于比较，返回 Bool 信号而非 Python bool。"""
        ...
    def __le__(self, other: Any) -> "PySignal":
        """`a <= b`：逐元素小于等于比较，返回 Bool 信号而非 Python bool。"""
        ...

class PyResource:
    """声明期的插值表或矩阵资源句柄。"""

    @property
    def path(self) -> str:
        """资源在 IR 中的稳定路径。"""
        ...

    @property
    def name(self) -> str:
        """资源名。"""
        ...

    @property
    def kind(self) -> str:
        """资源种类名：interpolator 或 matrix。"""
        ...

    def __call__(self, *coords: Any) -> PySignal:
        """在给定坐标处采样资源，返回符号采样信号。

        Args:
            *coords: 采样坐标，个数需与资源的输入维度一致。

        Returns:
            表示本次 resource_call 的表达式信号。

        Raises:
            TypeError: 传入关键字参数时。
        """
        ...

class PyBlockHandle:
    """`end_block()` 返回的块句柄，按端口名访问该块的信号。"""

    @property
    def path(self) -> str:
        """块的稳定路径。"""
        ...

    def __getitem__(self, name: str) -> PySignal:
        """按端口名取出该块的信号。

        Args:
            name: 块内端口名，如 `mass`。

        Returns:
            对应的端口信号。

        Raises:
            KeyError: 块内不存在该端口。
        """
        ...

    def __getattr__(self, name: str) -> PySignal:
        """属性式取端口，等价于 `block[name]`。"""
        ...

class PySubsystemHandle:
    """`end_subsystem()` 返回的子系统句柄，暴露其公开输入与输出端口。"""

    @property
    def path(self) -> str:
        """子系统的稳定路径。"""
        ...

    @property
    def name(self) -> str:
        """子系统名。"""
        ...

    def __getitem__(self, port_name: str) -> PySignal:
        """按端口名取出子系统暴露的信号。

        Args:
            port_name: 子系统公开端口名。

        Returns:
            对应的系统输入或系统输出信号。

        Raises:
            KeyError: 子系统没有该公开端口。
        """
        ...

    def __getattr__(self, port_name: str) -> PySignal:
        """属性式取端口，等价于 `subsystem[port_name]`。"""
        ...

class PySystemIr:
    """构建完成的系统 IR 句柄，可序列化并交给编译器。"""

    def _artifact_schema(
        self, *, include_exprs: bool = True, canonical: bool = False
    ) -> dict[str, Any]:
        """生成规范化的 artifact 字典。

        Args:
            include_exprs: 为 False 时省略各块的表达式体。
            canonical: 为 True 时移除会话 ID 并写入外置载荷摘要；默认保留调试形式。

        Returns:
            与 SystemIR schema 对应的嵌套字典。
        """
        ...

    @staticmethod
    def from_json(ir_json: str) -> PySystemIr:
        """从 Rust IR JSON 恢复只读声明句柄。"""
        ...

    def to_json(self) -> str:
        """返回独立的声明 JSON 编码。"""
        ...

    @property
    def name(self) -> str:
        """系统名。"""
        ...

    @property
    def resource_paths(self) -> list[str]:
        """封口声明中按完整路径排序的资源路径。"""
        ...

    @property
    def block_count(self) -> int:
        """顶层块数量。"""
        ...

class PyIrBuilder:
    """供 Python 声明流程逐步写入的 Rust 系统 IR 构建器。"""

    def __init__(
        self, *, include_effects: bool = True, effect_groups: list[str] | None = None
    ) -> None:
        """创建一个空构建器，系统与块由后续方法逐步写入。

        Args:
            include_effects: 是否保留整树诊断。
            effect_groups: 可选的组保留名单；不能与 include_effects=False 同用。
        """
        ...

    def set_build_limits(
        self, max_expression_nodes: int, max_expression_depth: int, max_total_nodes: int
    ) -> None:
        """在 begin_system 前设置正整数声明预算。

        Args:
            max_expression_nodes: 单个已登记表达式根可达的去重节点上限。
            max_expression_depth: 最大表达式深度。
            max_total_nodes: 一次声明的累计新建节点上限，包含丢弃的临时节点。
        """
        ...

    @property
    def build_stats(self) -> dict[str, int]:
        """累计新建节点、最大根节点数、依赖深度与 IR 保留节点数。"""
        ...

    def begin_system(self, name: str, *, description: str = "") -> None:
        """进入顶层系统作用域并登记为当前构建器。

        Args:
            name: 系统名。
            description: 系统说明，随 IR 导出。

        Raises:
            ValueError: 已经在某个作用域内。
        """
        ...

    def end_system(self) -> None:
        """退出顶层系统作用域并注销当前构建器。

        Raises:
            ValueError: 当前不在系统作用域。
        """
        ...

    def _mark_failed(self) -> None:
        """Mark the active root construction unusable after any declaration error."""
        ...

    def begin_subsystem(self, name: str, *, description: str = "") -> str:
        """进入嵌套子系统作用域，后续声明写入子系统 IR。

        Args:
            name: 子系统名。
            description: 子系统说明，随 IR 导出。

        Returns:
            子系统的稳定路径。

        Raises:
            ValueError: 不在系统或子系统作用域内。
        """
        ...

    def end_subsystem(self) -> PySubsystemHandle:
        """退出子系统作用域并把子系统 IR 挂到父 IR 上。

        Returns:
            填充了子系统公开端口的句柄。

        Raises:
            ValueError: 当前不在子系统作用域。
        """
        ...

    def begin_block(self, name: str, type_id: str, *, description: str = "") -> str:
        """进入块作用域并登记块类型。

        Args:
            name: 块名。
            type_id: 块类型标识。
            description: 块说明，随 IR 导出。

        Returns:
            块的稳定路径。
        """
        ...

    def end_block(self) -> PyBlockHandle:
        """退出块作用域，返回携带该块信号的句柄。

        Returns:
            按端口名索引信号的块句柄。

        Raises:
            ValueError: 当前不在块作用域。
        """
        ...

    def finalize(self) -> PySystemIr:
        """在作用域栈为空时返回构建完成的系统 IR。

        Returns:
            可序列化、可编译的系统 IR 句柄。

        Raises:
            ValueError: 作用域栈尚未清空。
        """
        ...

    def _operator_calls_json(self) -> str:
        """返回用户调用描述，不包含实现。"""
        ...

    def _artifact_schema(
        self, *, include_exprs: bool = True, canonical: bool = False
    ) -> dict[str, Any]:
        """生成规范化的 artifact 字典。

        Args:
            include_exprs: 为 False 时省略各块的表达式体。
            canonical: 为 True 时移除会话 ID 并写入外置载荷摘要；默认保留调试形式。

        Returns:
            与 SystemIR schema 对应的嵌套字典。
        """
        ...

    def iter_blocks(self) -> list[tuple[str, str, str]]:
        """按路径排序枚举已登记的块。

        Returns:
            (块路径, 块名, 类型 ID) 三元组列表。
        """
        ...

    @property
    def name(self) -> str:
        """当前系统名。"""
        ...

    @property
    def block_count(self) -> int:
        """当前 IR 中的块数量。"""
        ...

    @property
    def scope_kind(self) -> str:
        """当前作用域种类：system、subsystem 或 block。

        Raises:
            ValueError: 当前没有活动作用域。
        """
        ...

    @property
    def scope_path(self) -> str:
        """当前作用域的稳定路径。

        Raises:
            ValueError: 当前没有活动作用域。
        """
        ...

    @property
    def resource_paths(self) -> list[str]:
        """已声明资源的路径列表。"""
        ...

def expr(op: str, *args: Any, **kwargs: Any) -> PySignal:
    """按算子名和参数构造表达式信号。

    Args:
        op: 已注册的算子名。
        *args: 算子的位置参数，可为信号、数值或序列。
        **kwargs: 其余算子关键字参数；`shape` 与 `dtype` 单独解析。

    Returns:
        表示该算子的表达式信号。

    Raises:
        ValueError: 算子未注册，或推导形状、类型与显式声明冲突。
    """
    ...

def registered_ops_json() -> str:
    """返回已注册算子名的 JSON 数组字符串。

    Returns:
        按字典序排列的算子名 JSON 文本。
    """
    ...

# ===================== Declaration functions (TLS-based) =====================

def _fr_input(
    name: str,
    dim: list[int] | tuple[int, ...],
    *,
    dtype: str = "Float",
    unit: str = "",
    description: str = "",
) -> PySignal:
    """声明输入端口；系统作用域内建系统输入，块作用域内建块输入。

    Args:
        name: 端口名。
        dim: 端口形状。
        dtype: 数据类型名。
        unit: 单位字符串。
        description: 端口描述。

    Returns:
        新声明的输入信号。

    Raises:
        ValueError: 没有活动作用域，或形状、类型不合法。
    """
    ...

def _fr_state(
    name: str,
    dim: list[int] | tuple[int, ...],
    *,
    default_value: object | None = None,
    manifold: str = "Euclidean",
    dtype: str = "Float",
    unit: str = "",
    description: str = "",
) -> PySignal:
    """在块作用域内声明连续状态。

    Args:
        name: 状态名。
        dim: 状态形状。
        default_value: 数值常量初值；省略时由运行环境按零初始化。
        manifold: 状态所在流形，如 Euclidean 或 SO3。
        dtype: 数据类型名。
        unit: 单位字符串。
        description: 状态描述。

    Returns:
        新声明的状态信号。

    Raises:
        ValueError: 不在块作用域，或形状、类型、流形不合法。
    """
    ...

def _fr_dstate(
    name: str,
    dim: list[int] | tuple[int, ...],
    *,
    default_value: object | None = None,
    dtype: str = "Float",
    unit: str = "",
    description: str = "",
) -> PySignal:
    """在块作用域内声明离散状态。

    Args:
        name: 离散状态名。
        dim: 状态形状。
        default_value: 数值常量初值；省略时由运行环境按零初始化。
        dtype: 数据类型名。
        unit: 单位字符串。
        description: 状态描述。

    Returns:
        新声明的离散状态信号。

    Raises:
        ValueError: 不在块作用域，或形状、类型不合法。
    """
    ...

def _fr_param(
    name: str,
    dim: list[int] | tuple[int, ...],
    *,
    default_value: object | None = None,
    dtype: str = "Float",
    unit: str = "",
    description: str = "",
) -> PySignal:
    """在块作用域内声明参数及其默认值。

    Args:
        name: 参数名。
        dim: 参数形状。
        default_value: 参数默认值，可为标量或序列。
        dtype: 数据类型名。
        unit: 单位字符串。
        description: 参数描述。

    Returns:
        新声明的参数信号。

    Raises:
        ValueError: 不在块作用域，或形状、类型不合法。
    """
    ...

def _fr_output(
    name: str,
    signal: PySignal,
    dim: list[int] | tuple[int, ...],
    *,
    dtype: str = "Float",
    unit: str = "",
    description: str = "",
) -> PySignal:
    """在块作用域内把表达式登记为输出端口。

    Args:
        name: 输出端口名。
        signal: 定义输出的表达式信号。
        dim: 输出形状。
        dtype: 数据类型名。
        unit: 单位字符串。
        description: 输出描述。

    Returns:
        新声明的输出信号。

    Raises:
        ValueError: 不在块作用域，或形状、类型不合法。
    """
    ...

def _fr_dynamics(mapping: dict[Any, Any]) -> None:
    """在块作用域内登记连续状态导数。

    Args:
        mapping: 状态信号到导数表达式的映射。

    Raises:
        ValueError: 不在块作用域，或键不是带路径的信号。
    """
    ...

def _fr_next_step(
    mapping: dict[Any, Any], *, sample_at: Literal["start", "end"] = "end"
) -> None:
    """在块作用域内登记离散状态次态。

    Args:
        mapping: 离散状态信号到次态表达式的映射。

    Raises:
        ValueError: 不在块作用域，或键不是带路径的信号。
    """
    ...

def _fr_constrain(mapping: dict[Any, Any]) -> None:
    """在块作用域内登记状态约束。

    Args:
        mapping: 状态信号到约束表达式的映射。

    Raises:
        ValueError: 不在块作用域，或键不是带路径的信号。
    """
    ...

def _fr_effect(
    name: str,
    value: PySignal,
    *,
    unit: str = "",
    description: str = "",
    dim: list[int] | tuple[int, ...] | None = None,
    dtype: str | None = None,
    group: str = "default",
) -> None:
    """登记一个诊断量，校验重复名及显式形状/逻辑类型，保存声明元数据。"""
    ...

def _fr_connect(src_signal: PySignal, dst_signal: PySignal) -> None:
    """在系统或子系统作用域内连接源信号与目标输入。

    Args:
        src_signal: 源信号；表达式源会先降为合成块。
        dst_signal: 目标信号，必须是块输入或子系统输入。

    Raises:
        ValueError: 作用域不对，目标不是输入，或源信号没有路径。
    """
    ...

def _fr_jacobian(
    output_signal: PySignal,
    wrt_signal: PySignal,
    *,
    name: str | None = None,
) -> PySignal:
    """记录系统级导数查询并建出承载它的雅可比块。

    Args:
        output_signal: 被求导的物理输出信号。
        wrt_signal: 求导自变量的物理信号。
        name: 查询名；省略时自动生成。

    Returns:
        雅可比结果输出信号。

    Raises:
        ValueError: 作用域不对、名字非法或重复、信号不在当前作用域，
            或两者类型、流形不一致。
    """
    ...

def _fr_system_output(
    name: str,
    signal: PySignal,
    dim: list[int] | tuple[int, ...],
    *,
    dtype: str = "Float",
    unit: str = "",
    description: str = "",
) -> PySignal:
    """把表达式导出为系统对外输出端口。

    Args:
        name: 输出端口名。
        signal: 定义输出的表达式信号。
        dim: 输出形状。
        dtype: 数据类型名。
        unit: 单位字符串。
        description: 输出描述。

    Returns:
        新声明的系统输出信号。

    Raises:
        ValueError: 不在系统或子系统作用域，或形状、类型不合法。
    """
    ...

def _fr_resource(
    path: str,
    name: str,
    kind: str,
    *,
    data: Any | None = None,
    input_dims: list[list[int]] | None = None,
    output_dim: list[int] | None = None,
    value_shape: list[int] | None = None,
    grid_shape: list[int] | None = None,
    method: str | None = None,
    n_out: int | None = None,
    output_shape: list[int] | None = None,
) -> PyResource:
    """登记一份资源元数据并返回其句柄。

    Args:
        path: 资源稳定路径。
        name: 资源名。
        kind: 资源种类：interpolator 或 matrix。
        data: 资源载荷，通常是网格点和值的字典。
        input_dims: 各输入维度的形状。
        output_dim: 输出维度形状。
        value_shape: 数值数组形状。
        grid_shape: 网格形状。
        method: 插值方法名。
        n_out: 插值输出个数。
        output_shape: 插值结果形状。

    Returns:
        新登记的资源句柄。

    Raises:
        ValueError: 没有活动作用域，或资源种类不受支持。
    """
    ...

@overload
def _get_current_builder(*, required: Literal[True] = True) -> PyIrBuilder:
    """返回活动构建器；没有作用域时报告声明错误。"""
    ...

@overload
def _get_current_builder(*, required: Literal[False]) -> PyIrBuilder | None:
    """查询活动构建器，作用域外返回 None 而不创建构建状态。"""
    ...

# ===================== Typed metadata types =====================

class PyPortSpec:
    """单个端口的类型化规格，说明输入、输出、状态、离散状态或参数。"""

    @property
    def name(self) -> str:
        """端口名。"""
        ...

    @property
    def dim(self) -> list[int]:
        """端口形状的各维长度。"""
        ...

    @property
    def dtype(self) -> str:
        """数据类型名。"""
        ...

    @property
    def unit(self) -> str:
        """单位字符串。"""
        ...

    @property
    def description(self) -> str:
        """端口描述。"""
        ...

    @property
    def manifold(self) -> str | None:
        """流形名；仅状态端口有值。"""
        ...

    @property
    def source(self) -> str | None:
        """输出端口来源，state 或 input；其他端口为 None。"""
        ...

class PyBlockInterface:
    """单个块的接口元数据，按类别列出其端口规格。"""

    @property
    def type_id(self) -> str:
        """块类型标识；由 `PyCompiledPlan.block_interface()` 取得时为块路径。"""
        ...

    @property
    def inputs(self) -> dict[str, PyPortSpec]:
        """输入名到规格的映射。"""
        ...

    @property
    def outputs(self) -> dict[str, PyPortSpec]:
        """输出名到规格的映射。"""
        ...

    @property
    def states(self) -> dict[str, PyPortSpec]:
        """连续状态名到规格的映射。"""
        ...

    @property
    def discrete_states(self) -> dict[str, PyPortSpec]:
        """离散状态名到规格的映射。"""
        ...

    @property
    def params(self) -> dict[str, PyPortSpec]:
        """参数名到规格的映射。"""
        ...

class PyDiagnostic:
    """编译诊断条目，报告校验或编译阶段发现的问题。"""

    @property
    def level(self) -> str:
        """级别：error、warning 或 info。"""
        ...

    @property
    def code(self) -> str:
        """稳定的诊断码。"""
        ...

    @property
    def message(self) -> str:
        """诊断正文。"""
        ...

    @property
    def location(self) -> str | None:
        """出错位置描述；无位置时为 None。"""
        ...

    @property
    def help(self) -> str | None:
        """修复建议；无建议时为 None。"""
        ...

class PyPortMetadata:
    """单个端口的编译期元数据，按端口路径查询得到。"""

    @property
    def name(self) -> str:
        """端口局部名。"""
        ...

    @property
    def path(self) -> str:
        """端口稳定路径。"""
        ...

    @property
    def dim(self) -> list[int]:
        """端口形状的各维长度。"""
        ...

    @property
    def dtype(self) -> str:
        """数据类型名。"""
        ...

    @property
    def unit(self) -> str:
        """单位字符串。"""
        ...

    @property
    def description(self) -> str:
        """端口描述。"""
        ...

    @property
    def default_value(self) -> Any | None:
        """参数默认值或状态初值；无默认值时为 None。"""
        ...

    @property
    def manifold(self) -> str | None:
        """流形名；未声明时为 None。"""
        ...

    @property
    def representation(self) -> str | None:
        """SO3 状态的表示：Quaternion 或 RotationMatrix；其他端口为 None。"""
        ...

class PyExprNode:
    """共享表达式 DAG 的只读节点视图，用于检查块程序的符号结构。"""

    @property
    def call_json(self) -> str | None:
        """用户调用规格的 JSON；普通表达式为 None。"""
        ...

    @property
    def kind(self) -> str:
        """节点种类：list、index、expr、signal、literal 或 resource。"""
        ...

    @property
    def name(self) -> str | None:
        """信号或资源节点的名字；其他节点为 None。"""
        ...

    @property
    def path(self) -> str | None:
        """信号或资源节点的稳定路径；其他节点为 None。"""
        ...

    @property
    def signal_kind(self) -> str | None:
        """信号节点的种类字符串；其他节点为 None。"""
        ...

    @property
    def dim(self) -> list[int] | None:
        """形状；仅信号节点有值。"""
        ...

    @property
    def dtype(self) -> str | None:
        """数据类型名；信号、表达式和字面量节点可能有值。"""
        ...

    @property
    def unit(self) -> str | None:
        """信号节点的单位；其他节点为 None。"""
        ...

    @property
    def description(self) -> str | None:
        """信号节点的描述；其他节点为 None。"""
        ...

    @property
    def expr(self) -> "PyExprNode" | None:
        """信号节点内嵌的表达式；没有内嵌表达式时为 None。"""
        ...

    @property
    def expr_id(self) -> str | None:
        """表达式或信号的唯一编号；其他节点为 None。"""
        ...

    @property
    def op(self) -> str | None:
        """表达式节点的算子名；其他节点为 None。"""
        ...

    @property
    def args(self) -> list["PyExprNode"] | None:
        """表达式节点的位置参数子节点列表。"""
        ...

    @property
    def kwargs(self) -> dict[str, "PyExprNode"] | None:
        """表达式节点的关键字参数子节点映射。"""
        ...

    @property
    def shape(self) -> list[int] | None:
        """表达式或字面量节点的形状。"""
        ...

    @property
    def value(self) -> Any | None:
        """字面量节点的 Python 值；其他节点为 None。"""
        ...

    @property
    def items(self) -> list["PyExprNode"] | None:
        """列表节点的子节点列表。"""
        ...

    @property
    def index_items(self) -> list["PyIndexItem"] | None:
        """索引节点的选择器列表。"""
        ...

    @property
    def resource_kind(self) -> str | None:
        """资源节点的种类；其他节点为 None。"""
        ...

    @property
    def data(self) -> Any | None:
        """字面量节点的值；资源节点为空字典；其他节点为 None。"""
        ...

    def to_dict(self) -> dict[str, object]:
        """导出紧凑表达式 DAG 文档，不展开共享子图。

        Returns:
            含 kind="dag"、version、root 与 nodes 的局部引用文档。
        """
        ...

class PyIndexItem:
    """索引表达式的单个选择器：整数或切片。"""

    @property
    def kind(self) -> str:
        """选择器种类：integer 或 slice。"""
        ...

    @property
    def value(self) -> int | None:
        """整数选择器的下标；切片选择器为 None。"""
        ...

    @property
    def start(self) -> int | None:
        """切片起点；整数选择器或省略时为 None。"""
        ...

    @property
    def stop(self) -> int | None:
        """切片终点；整数选择器或省略时为 None。"""
        ...

    @property
    def step(self) -> int | None:
        """切片步长；整数选择器或省略时为 None。"""
        ...

    def to_dict(self) -> dict[str, Any]:
        """把选择器导出为字典。

        Returns:
            含 kind 及 value、start、stop、step 的字典。
        """
        ...

class PyBlockProgramEntry:
    """块程序中一条按信号路径登记的表达式。"""

    @property
    def path(self) -> str:
        """表达式对应的信号路径。"""
        ...

    @property
    def name(self) -> str:
        """路径末端的局部名。"""
        ...

    @property
    def expr(self) -> PyExprNode:
        """表达式 DAG 根节点。"""
        ...

class PyBlockProgram:
    """单个块编译后的程序：输出、动力学、次态、约束与效应表达式。"""

    @property
    def path(self) -> str:
        """块的稳定路径。"""
        ...

    @property
    def state_outputs(self) -> dict[str, PyExprNode]:
        """状态输出名到表达式的映射。"""
        ...

    @property
    def input_outputs(self) -> dict[str, PyExprNode]:
        """输入直通输出名到表达式的映射。"""
        ...

    @property
    def dynamics_entries(self) -> list[PyBlockProgramEntry]:
        """连续状态导数条目。"""
        ...

    @property
    def next_step_entries(self) -> list[PyBlockProgramEntry]:
        """离散状态次态条目。"""
        ...

    @property
    def constraint_entries(self) -> list[PyBlockProgramEntry]:
        """状态约束条目。"""
        ...

    @property
    def effects(self) -> dict[str, PyExprNode]:
        """效应名到表达式的映射。"""
        ...

    @property
    def effect_output_paths(self) -> dict[str, str]:
        """效应名到公开效应输出路径的映射。"""
        ...

class PyJacobianPlan:
    """系统级雅可比查询的编译结果，供后端生成导数代码。"""

    @property
    def name(self) -> str:
        """查询名。"""
        ...

    @property
    def block_path(self) -> str:
        """承载该查询的块路径。"""
        ...

    @property
    def result_path(self) -> str:
        """结果信号路径。"""
        ...

    @property
    def output_path(self) -> str:
        """被求导的输出信号路径。"""
        ...

    @property
    def wrt_path(self) -> str:
        """求导自变量的信号路径。"""
        ...

    @property
    def output_shape(self) -> list[int]:
        """输出信号形状。"""
        ...

    @property
    def wrt_shape(self) -> list[int]:
        """自变量形状。"""
        ...

    @property
    def output_manifold(self) -> str:
        """输出信号流形名。"""
        ...

    @property
    def wrt_manifold(self) -> str:
        """自变量流形名。"""
        ...

    @property
    def output_representation(self) -> str | None:
        """输出信号的 SO3 表示；非 SO3 时为 None。"""
        ...

    @property
    def wrt_representation(self) -> str | None:
        """自变量的 SO3 表示；非 SO3 时为 None。"""
        ...

    @property
    def expression(self) -> PyExprNode:
        """展开后的共享雅可比表达式 DAG。"""
        ...

    @property
    def leaf_inputs(self) -> list[tuple[str, str]]:
        """表达式依赖的叶端信号 (路径, 端口名) 列表。"""
        ...

class PyBlockExecutionSlice:
    """某个块在一次生成内核中的执行根表达式路径集合。"""

    @property
    def block_path(self) -> str:
        """块的稳定路径。"""
        ...

    @property
    def input_routes(self) -> list[str]:
        """该切片表达式直接依赖的块输入端口名。"""
        ...

    @property
    def state_outputs(self) -> list[str]:
        """状态输出表达式路径。"""
        ...

    @property
    def input_outputs(self) -> list[str]:
        """输入直通输出表达式路径。"""
        ...

    @property
    def dynamics(self) -> list[str]:
        """导数表达式路径。"""
        ...

    @property
    def next_step(self) -> list[str]:
        """次态表达式路径。"""
        ...

    @property
    def constraints(self) -> list[str]:
        """约束表达式路径。"""
        ...

    @property
    def effects(self) -> list[str]:
        """效应表达式路径。"""
        ...

class PyExecutionSlice:
    """按调度顺序排列的一组块执行根，对应一个生成的内核。"""

    @property
    def blocks(self) -> list[PyBlockExecutionSlice]:
        """调度序中的块切片列表。"""
        ...

class PyOpSpec:
    """算子注册表中的一个算子规格。"""

    @property
    def name(self) -> str:
        """算子名。"""
        ...

    @property
    def lowering(self) -> str:
        """下降方式：builtin、backend 或 alias。"""
        ...

    @property
    def backend_name(self) -> str | None:
        """后端实现名；内建或别名算子为 None。"""
        ...

def get_op_spec(name: str) -> PyOpSpec:
    """按名字查询算子规格。

    Args:
        name: 已注册的算子名。

    Returns:
        该算子的规格对象。

    Raises:
        ValueError: 算子未注册。
    """
    ...

# ===================== Path-keyed runtime types =====================

class PyBlockContext:
    """路径键控的块执行上下文，描述单个块的输入、输出与状态切片。"""

    @property
    def block_path(self) -> str:
        """块的稳定路径。"""
        ...

    @property
    def input_routes(self) -> list[tuple[str, str]]:
        """(输入名, 源信号路径) 列表。"""
        ...

    @property
    def output_ports(self) -> list[tuple[str, str]]:
        """(输出名, 输出信号路径) 列表。"""
        ...

    @property
    def state_slices(self) -> list[tuple[str, int, int, list[int]]]:
        """(状态名, 起始下标, 元素数, 形状) 列表。"""
        ...

    @property
    def state_slice_paths(self) -> list[tuple[str, int, int, list[int]]]:
        """(状态路径, 起始下标, 元素数, 形状) 列表。"""
        ...

    @property
    def discrete_state_slices(self) -> list[tuple[str, int, int, list[int]]]:
        """(离散状态名, 起始下标, 元素数, 形状) 列表。"""
        ...

    @property
    def discrete_state_slice_paths(self) -> list[tuple[str, int, int, list[int]]]:
        """(离散状态路径, 起始下标, 元素数, 形状) 列表。"""
        ...

    @property
    def param_slices(self) -> list[tuple[str, int, int, list[int]]]:
        """(参数名, 起始下标, 元素数, 形状) 列表。"""
        ...

    @property
    def param_slice_paths(self) -> list[tuple[str, int, int, list[int]]]:
        """(参数路径, 起始下标, 元素数, 形状) 列表。"""
        ...

    @property
    def state_port_paths(self) -> list[tuple[str, str]]:
        """(状态名, 状态信号路径) 列表。"""
        ...

    @property
    def dstate_port_paths(self) -> list[tuple[str, str]]:
        """(离散状态名, 离散状态信号路径) 列表。"""
        ...

    @property
    def output_sources(self) -> dict[str, str]:
        """输出名到 state 或 input 的映射。"""
        ...

class PySignalMapping:
    """一个扁平信号向量的内存布局：信号路径到 (起点, 元素数, 形状)。"""

    @property
    def keys(self) -> list[str]:
        """已登记信号的路径列表。"""
        ...

    @property
    def total_size(self) -> int:
        """扁平向量的总元素数。"""
        ...

    def get_layout(self, path: str) -> tuple[int, int, list[int]] | None:
        """按信号路径查询布局。

        Args:
            path: 信号稳定路径。

        Returns:
            (起始下标, 元素数, 形状)；路径未登记时为 None。
        """
        ...

    def get_start(self, path: str) -> int | None:
        """按信号路径查询起始下标。

        Args:
            path: 信号稳定路径。

        Returns:
            起始下标；路径未登记时为 None。
        """
        ...

    def get_size(self, path: str) -> int | None:
        """按信号路径查询扁平元素数。

        Args:
            path: 信号稳定路径。

        Returns:
            元素数；路径未登记时为 None。
        """
        ...

    def get_shape(self, path: str) -> list[int] | None:
        """按信号路径查询形状。

        Args:
            path: 信号稳定路径。

        Returns:
            形状；路径未登记时为 None。
        """
        ...

    def dump(self) -> dict[str, tuple[int, int, list[int]]]:
        """导出全部布局。

        Returns:
            路径到 (起始下标, 元素数, 形状) 的字典。
        """
        ...

    def __len__(self) -> int: ...
    def __iter__(self) -> Iterator[tuple[str, int, int, list[int]]]:
        """逐个产出 (路径, 起始下标, 元素数, 形状)。"""
        ...

class PyRouting:
    """路径键控的路由表，把汇聚信号路径映射到其源信号路径。"""

    def get_source(self, sink: str) -> str | None:
        """查询汇聚信号的直接源路径。

        Args:
            sink: 汇聚信号路径。

        Returns:
            直接源路径；没有路由时为 None。
        """
        ...

    def resolve_source(self, sink: str) -> str | None:
        """沿代理链把汇聚信号解析到最终源路径。

        Args:
            sink: 汇聚信号路径。

        Returns:
            最终源路径；没有路由时为 None。
        """
        ...

    def has_source(self, sink: str) -> bool:
        """判断汇聚信号是否存在源。

        Args:
            sink: 汇聚信号路径。

        Returns:
            存在直接源时为 True。
        """
        ...

    def dump(self) -> dict[str, str]:
        """导出全部路由。

        Returns:
            汇聚路径到源路径的字典。
        """
        ...

    def __repr__(self) -> str: ...

class PyEffectLayout:
    """效应信号的内存布局：效应路径到 (起点, 元素数, 形状)。"""

    @property
    def paths(self) -> list[str]:
        """效应路径列表。"""
        ...

    @property
    def total_size(self) -> int:
        """效应向量的总元素数。"""
        ...

    def get_layout(self, path: str) -> tuple[int, int, list[int]] | None:
        """按效应路径查询布局。

        Args:
            path: 效应稳定路径。

        Returns:
            (起始下标, 元素数, 形状)；路径未登记时为 None。
        """
        ...

    def get_start(self, path: str) -> int | None:
        """按效应路径查询起始下标。

        Args:
            path: 效应稳定路径。

        Returns:
            起始下标；路径未登记时为 None。
        """
        ...

    def get_size(self, path: str) -> int | None:
        """按效应路径查询扁平元素数。

        Args:
            path: 效应稳定路径。

        Returns:
            元素数；路径未登记时为 None。
        """
        ...

    def contains(self, path: str) -> bool:
        """判断效应路径是否已登记。

        Args:
            path: 效应稳定路径。

        Returns:
            已登记时为 True。
        """
        ...

    def dump(self) -> dict[str, tuple[int, int, list[int]]]:
        """导出全部效应布局。

        Returns:
            路径到 (起始下标, 元素数, 形状) 的字典。
        """
        ...

    def __len__(self) -> int: ...
    def __iter__(self) -> Iterator[tuple[str, int, int, list[int]]]:
        """逐个产出 (路径, 起始下标, 元素数, 形状)。"""
        ...

class PyModelDimensions:
    """模型各信号向量的维度合计。"""

    @property
    def n_continuous_states(self) -> int:
        """连续状态总数。"""
        ...

    @property
    def n_discrete_states(self) -> int:
        """离散状态总数。"""
        ...

    @property
    def n_parameters(self) -> int:
        """参数总数。"""
        ...

    @property
    def n_inputs(self) -> int:
        """输入总数。"""
        ...

    @property
    def n_outputs(self) -> int:
        """输出总数。"""
        ...

    def dump(self) -> dict[str, int]:
        """导出五个维度计数。

        Returns:
            各计数以属性名为键的字典。
        """
        ...

class PyVectorLayout:
    """模型全部信号向量的内存布局集合。"""

    @property
    def inputs(self) -> PySignalMapping:
        """输入信号的布局。"""
        ...

    @property
    def continuous_states(self) -> PySignalMapping:
        """连续状态的布局。"""
        ...

    @property
    def continuous_tangents(self) -> PySignalMapping:
        """连续状态切向量的布局。"""
        ...

    @property
    def discrete_states(self) -> PySignalMapping:
        """离散状态的布局。"""
        ...

    @property
    def outputs(self) -> PySignalMapping:
        """输出信号的布局。"""
        ...

    @property
    def parameters(self) -> PySignalMapping:
        """参数的布局。"""
        ...

    @property
    def dimensions(self) -> PyModelDimensions:
        """各类信号的维度合计。"""
        ...

    @property
    def manifold_segments_plan(self) -> list[PyManifoldSegment]:
        """流形状态段的存储与切空间映射列表。"""
        ...

    def has_continuous_dynamics(self) -> bool:
        """判断模型是否含连续状态。

        Returns:
            连续状态数大于零时为 True。
        """
        ...

    def has_discrete_dynamics(self) -> bool:
        """判断模型是否含离散状态。

        Returns:
            离散状态数大于零时为 True。
        """
        ...

class PySlicePlan:
    """一个向量在扁平存储中的切片计划：起点、形状与键。"""

    @property
    def slices(self) -> list[tuple[int, int, list[int], str]]:
        """(起始下标, 元素数, 形状, 键) 列表。"""
        ...

    @property
    def total_size(self) -> int:
        """计划覆盖的总元素数。"""
        ...

    @property
    def keys(self) -> list[str]:
        """各切片键的列表。"""
        ...

    def __len__(self) -> int: ...
    def __bool__(self) -> bool: ...
    def __iter__(self) -> Iterator[tuple[int, int, list[int], str]]:
        """逐个产出 (起始下标, 元素数, 形状, 键)。"""
        ...

class PyVariableRefPlan:
    """编译结果中一个用户可见变量在扁平向量中的位置与元数据。"""

    @property
    def name(self) -> str:
        """变量显示名；短名重复时改用限定名。"""
        ...

    @property
    def path(self) -> str:
        """变量的稳定信号路径。"""
        ...

    @property
    def kind(self) -> str:
        """所属向量空间：x、xdot、xd、u、p、y 或 effects。"""
        ...

    @property
    def dim(self) -> list[int]:
        """变量形状。"""
        ...

    @property
    def dtype(self) -> str:
        """声明或表达式的逻辑类型 Float/Bool，不是打包缓冲区的存储 dtype。"""
        ...

    @property
    def unit(self) -> str:
        """单位字符串。"""
        ...

    @property
    def description(self) -> str:
        """变量描述。"""
        ...

    @property
    def start(self) -> int:
        """在扁平向量中的起始下标。"""
        ...

    @property
    def size(self) -> int:
        """占用的元素数。"""
        ...

    @property
    def default_value(self) -> str | None:
        """参数默认值或状态初值的 JSON 文本；无默认值时为 None。"""
        ...

    @property
    def manifold(self) -> str | None:
        """流形名；未声明时为 None。"""
        ...

    @property
    def representation(self) -> str | None:
        """SO3 表示；非 SO3 变量为 None。"""
        ...

class PyManifoldSegment:
    """一个流形状态段在存储向量与切向量中的对应区间。"""

    @property
    def path(self) -> str:
        """状态段的信号路径。"""
        ...

    @property
    def manifold(self) -> str:
        """流形名。"""
        ...

    @property
    def representation(self) -> str | None:
        """SO3 表示；其他流形为 None。"""
        ...

    @property
    def storage_start(self) -> int:
        """在存储向量中的起始下标。"""
        ...

    @property
    def storage_end(self) -> int:
        """在存储向量中的结束下标（不含）。"""
        ...

    @property
    def tangent_start(self) -> int:
        """在切向量中的起始下标。"""
        ...

    @property
    def tangent_end(self) -> int:
        """在切向量中的结束下标（不含）。"""
        ...

    @property
    def storage_shape(self) -> list[int]:
        """存储形状。"""
        ...

class PyVariableSpacePlan:
    """一个完整扁平变量空间（如 x、u、y）的说明。"""

    @property
    def kind(self) -> str:
        """空间种类：x、xdot、xd、u、p、y 或 effects。"""
        ...

    @property
    def refs(self) -> list[PyVariableRefPlan]:
        """变量条目列表。"""
        ...

    @property
    def names(self) -> list[str]:
        """变量显示名列表。"""
        ...

    @property
    def total_size(self) -> int:
        """空间总元素数。"""
        ...

    def __len__(self) -> int:
        """变量条目数量。"""
        ...

# ===================== Compiler 类 =====================

class PyCompiledPlan:
    def _operator_calls_json(self, *, prune_unused: bool = True) -> str:
        """返回当前计划的保留用户调用。"""
        ...

    """编译器产出的完整计划：调度、布局、块程序、雅可比与诊断。"""

    def to_artifact_bytes(self) -> bytes:
        """把计划序列化为带版本号的 zstd 压缩字节。

        Returns:
            可写入磁盘或跨进程传递的字节串。
        """
        ...

    @staticmethod
    def from_artifact_bytes(data: bytes) -> PyCompiledPlan:
        """从 `to_artifact_bytes()` 产物还原计划。

        Args:
            data: 此前导出的压缩字节。

        Returns:
            还原出的编译计划。

        Raises:
            ValueError: 数据无法解压、解码，或 schema 版本不匹配。
        """
        ...

    @property
    def execution_order(self) -> list[str]:
        """按调度顺序排列的块路径列表。"""
        ...

    @property
    def contexts(self) -> list[PyBlockContext]:
        """各块的执行上下文列表。"""
        ...

    @property
    def full_slice(self) -> PyExecutionSlice:
        """包含全部块表达式根的完整依赖闭包。"""
        ...

    @property
    def continuous_slice(self) -> PyExecutionSlice:
        """连续/递推/公开输出/效应根的联合依赖切片。"""
        ...

    @property
    def dynamics_slice(self) -> PyExecutionSlice:
        """连续动力学内核的块执行切片。"""
        ...

    @property
    def start_transition_slice(self) -> PyExecutionSlice:
        """步初离散候选及其生产者的依赖闭包。"""
        ...
    @property
    def end_transition_slice(self) -> PyExecutionSlice:
        """步末离散候选及其生产者的依赖闭包。"""
        ...
    @property
    def transition_slice(self) -> PyExecutionSlice:
        """离散转移内核的块执行切片。"""
        ...

    @property
    def constraint_slice(self) -> PyExecutionSlice:
        """约束内核的块执行切片。"""
        ...

    @property
    def has_output_slice(self) -> bool:
        """产物是否具有独立纯输出切片。"""
        ...

    @property
    def output_slice(self) -> PyExecutionSlice:
        """纯输出依赖闭包，不包含独立效应根。"""
        ...

    @property
    def observation_slice(self) -> PyExecutionSlice:
        """观测输出内核的块执行切片。"""
        ...

    @property
    def continuous_states_plan(self) -> PySlicePlan | None:
        """连续状态切片计划；未完成编译时为 None。"""
        ...

    @property
    def continuous_tangents_plan(self) -> PySlicePlan | None:
        """连续切向量切片计划；未完成编译时为 None。"""
        ...

    @property
    def discrete_states_plan(self) -> PySlicePlan | None:
        """离散状态切片计划；未完成编译时为 None。"""
        ...

    @property
    def parameters_plan(self) -> PySlicePlan | None:
        """参数切片计划；未完成编译时为 None。"""
        ...

    @property
    def inputs_plan(self) -> PySlicePlan | None:
        """输入切片计划；未完成编译时为 None。"""
        ...

    @property
    def outputs_plan(self) -> PySlicePlan | None:
        """输出切片计划；未完成编译时为 None。"""
        ...

    @property
    def x_plan(self) -> PyVariableSpacePlan | None:
        """连续状态变量空间；未完成编译时为 None。"""
        ...

    @property
    def xdot_plan(self) -> PyVariableSpacePlan | None:
        """连续状态导数变量空间；未完成编译时为 None。"""
        ...

    @property
    def xd_plan(self) -> PyVariableSpacePlan | None:
        """离散状态变量空间；未完成编译时为 None。"""
        ...

    @property
    def u_plan(self) -> PyVariableSpacePlan | None:
        """输入变量空间；未完成编译时为 None。"""
        ...

    @property
    def p_plan(self) -> PyVariableSpacePlan | None:
        """参数变量空间；未完成编译时为 None。"""
        ...

    @property
    def y_plan(self) -> PyVariableSpacePlan | None:
        """输出变量空间；未完成编译时为 None。"""
        ...

    @property
    def effect_plan(self) -> PyVariableSpacePlan:
        """效应变量空间；始终可用。"""
        ...

    @property
    def routing(self) -> PyRouting | None:
        """路由表；未完成编译时为 None。"""
        ...

    @property
    def layout(self) -> PyVectorLayout | None:
        """向量布局；未完成编译时为 None。"""
        ...

    @property
    def diagnostics_list(self) -> list[PyDiagnostic]:
        """编译诊断列表。"""
        ...

    @property
    def block_programs(self) -> dict[str, PyBlockProgram]:
        """块路径到块程序的映射。"""
        ...

    @property
    def jacobian_plans(self) -> list[PyJacobianPlan]:
        """雅可比查询计划列表。"""
        ...

    def block_program(self, block_path: str) -> PyBlockProgram | None:
        """按块路径取块程序。

        Args:
            block_path: 块的稳定路径。

        Returns:
            对应的块程序；块不存在时为 None。
        """
        ...

    def block_interface(self, block_path: str) -> PyBlockInterface | None:
        """按块路径取块接口。

        Args:
            block_path: 块的稳定路径。

        Returns:
            对应的块接口；块不存在时为 None。
        """
        ...

    def port_metadata(self, port_path: str) -> PyPortMetadata | None:
        """按端口路径取端口元数据。

        Args:
            port_path: 端口的稳定路径。

        Returns:
            对应的端口元数据；路径未登记时为 None。
        """
        ...

    def param_default(self, port_path: str) -> Any | None:
        """按端口路径取参数默认值。

        Args:
            port_path: 参数端口的稳定路径。

        Returns:
            默认值的 Python 对象；未登记时为 None。
        """
        ...

    @property
    def param_defaults(self) -> dict[str, Any]:
        """参数路径到默认值的映射。"""
        ...

    @property
    def state_defaults(self) -> dict[str, object]:
        """连续状态完整路径到默认值的映射；不含无默认值状态。"""
        ...

    @property
    def discrete_state_defaults(self) -> dict[str, object]:
        """离散状态完整路径到默认值的映射；不含无默认值状态。"""
        ...

    @property
    def resources(self) -> dict[str, Any]:
        """资源路径到资源数据字典的映射。"""
        ...

    def output_sources(self, block_path: str) -> dict[str, str] | None:
        """查询块各输出的来源分类。

        Args:
            block_path: 块的稳定路径。

        Returns:
            输出名到 state 或 input 的映射；块不存在时为 None。
        """
        ...

    @property
    def effect_layout(self) -> PyEffectLayout:
        """效应信号的内存布局。"""
        ...

    @property
    def has_errors(self) -> bool:
        """是否存在 error 级诊断。"""
        ...

    def __repr__(self) -> str: ...

class PyCompiler:
    """编译入口，把构建完成的 IR 交给 Rust 编译器。"""

    @staticmethod
    def compile_from_ir(ir: PySystemIr) -> PyCompiledPlan:
        """编译封口的 Rust 声明，不访问 Python 声明环境。"""
        ...

# ===================== Error =====================

def raise_missing_output_error(block_path: str, port_name: str) -> NoReturn:
    """在 Python 侧抛出缺少输出的错误。

    Args:
        block_path: 缺少输出的块路径。
        port_name: 未返回的输出端口名。

    Raises:
        ValueError: 恒被抛出，提示 `compute_outputs()` 未返回该端口。
    """
    ...

def raise_missing_derivative_error(block_path: str, port_name: str) -> NoReturn:
    """在 Python 侧抛出缺少导数的错误。

    Args:
        block_path: 缺少导数的块路径。
        port_name: 未返回导数的状态名。

    Raises:
        ValueError: 恒被抛出，提示 `compute_derivatives()` 未返回该状态。
    """
    ...

def raise_missing_next_state_error(block_path: str, port_name: str) -> NoReturn:
    """在 Python 侧抛出缺少次态的错误。

    Args:
        block_path: 缺少次态的块路径。
        port_name: 未返回次态的状态名。

    Raises:
        ValueError: 恒被抛出，提示 `compute_next_step()` 未返回该状态。
    """
    ...

def operator_call(call_json: str, *args: object) -> PySignal:
    """按可序列化契约构造用户调用，并在 Rust 中校验元数据。"""
    ...
