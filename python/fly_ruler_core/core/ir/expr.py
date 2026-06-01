"""
Signal 表达式核心类型
====================

定义了 FlyRuler Signal-first API 的基础类型系统：

- ``Expr`` — 纯符号表达式节点（冻结的 IR，不可变）
- ``Signal`` — 符号值 + 端口元数据（声明期可变，用户可见）
- ``SignalKind`` — 端口/信号的语义分类
- ``ResourceIR`` — 可序列化的外部资源声明（如插值器）

``Expr`` 和 ``Signal`` 的关系
-----------------------------
``Expr`` 是编译期表达式树的节点，记录操作符与参数，不可变。
``Signal`` 在声明期间是可变数据对象（name/dim/path/owner 在追踪过程中被填充），
但在运行时求值阶段充当指向 ``Expr`` 树的引用。

用户通过 ``Signal`` 上的运算符重载（``+ - * / @ ** [] .T``）构建表达式树，
每个运算符返回一个新的表达式 ``Signal``（kind="expr"）。
``Signal.__bool__`` 故意抛错，强制用户用 ``fr.math.where/if_else`` 做符号分支。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Literal

from ...basic import Dimension, DType, ManifoldType
from .ops import get_op

if TYPE_CHECKING:
    from .model import BlockIR

# ---------------------------------------------------------------------------
# SignalKind — 端口/信号的语义分类
# ---------------------------------------------------------------------------

SignalKind = Literal[
    "input",  # 组件输入端口（在 @fr.block 内声明）
    "state",  # 连续状态端口
    "dstate",  # 离散状态端口
    "param",  # 参数端口
    "output",  # 组件输出端口
    "system_input",  # 系统输入端口（在 @fr.system 内声明）
    "system_output",  # 系统输出端口（fr.outputs(...) 返回）
    "expr",  # 表达式节点（运算符产物，无对应物理端口）
    "const",  # 常量（as_signal() 将非 Signal 值包装为此类型）
]


# ---------------------------------------------------------------------------
# Expr — 纯符号表达式节点（冻结 dataclass，不可变）
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Expr:
    """
    纯符号表达式节点，表示一次数学操作。

    所有字段均不可变。运行时求值由 ``eval_expr()``（evaluator.py）完成：
    递归遍历 ``Expr`` 树，调用 ``MathBackend`` 上的对应方法。

    Attributes
    ----------
    op : str
        操作符名称。可以是后端方法名（如 ``"add"``, ``"sin"``），
        也可以是特殊内置操作（``"const"``, ``"identity"``, ``"resource_call"``）。
    args : tuple[Any, ...]
        位置参数，可以是 Signal、Expr、Python 原生值或嵌套结构。
    kwargs : dict[str, Any]
        关键字参数，仅元数据。
    shape : Dimension | None
        预期的输出维度，用于编译期 shape inference。
    dtype : DType
        输出数据类型，默认 Float。
    """

    op: str
    args: tuple[Any, ...] = ()
    kwargs: dict[str, Any] = field(default_factory=dict)
    shape: Dimension | None = None
    dtype: DType = "Float"


# ---------------------------------------------------------------------------
# ResourceIR — 外部资源声明
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ResourceIR:
    """
    可序列化的外部资源声明。

    目前支持的资源类型：``interpolator``通过 ``fr.resource.interpolator(...)`` 创建。

    在运行时，``ResourceIR`` 实例可被调用（传入坐标），
    生成一个 ``resource_call`` 表达式 Signal。

    Attributes
    ----------
    path : str
        资源的全局路径（如 ``"Root.my_block::my_interp"``）。
    name : str
        资源名称。
    kind : str
        资源类型（当前仅 ``"interpolator"``）。
    data : dict[str, Any]
        资源参数（grid_points, values, method, n_out 等）。
    """

    path: str
    name: str
    kind: str
    data: dict[str, Any]

    def __call__(self, *coords: Any) -> "Signal":
        return expr("resource_call", *coords, resource=self)


# ===========================================================================
# 表达式工厂（纯函数，无作用域依赖）
# ===========================================================================


def expr(op: str, *args: Any, **kwargs: Any) -> "Signal":
    """
    创建表达式 Signal（纯函数，无追踪作用域依赖）。

    这是所有运算符重载的底层工厂。从关键字参数中提取
    ``shape`` 和 ``dtype``（如果提供），其余参数传递给 ``Expr`` 节点。

    注意：此函数不涉及追踪作用域——它只是把操作符和参数
    包装为 Signal + Expr 节点。
    """
    get_op(op)
    shape: Dimension | None = kwargs.pop("shape", None)
    dtype: DType = kwargs.pop("dtype", "Float")
    return Signal(
        name=op,
        kind="expr",
        dim=shape or (),
        dtype=dtype,
        expr=Expr(op, tuple(args), dict(kwargs), shape=shape, dtype=dtype),
    )


# ===========================================================================
# Signal — 符号值兼端口元数据
# ===========================================================================


@dataclass(eq=False)
class Signal:
    """
    符号值——在声明期间同时承担端口元数据角色。

    用户在 ``@fr.block`` / ``@fr.system`` 函数体内通过声明函数
    （``fr.input``, ``fr.state`` 等）创建输入/状态/参数 Signal。
    随后对这些 Signal 进行运算符操作产生表达式 Signal。

    在运行时，每个 Signal 通过 ``eval_expr()`` 递归求值为
    后端的具体数值（numpy/jax/casadi 数组）。

    .. note::

        ``__bool__`` 故意抛 ``TypeError``。
        所有符号分支必须使用 ``fr.math.where`` 或 ``fr.math.if_else``。

    Attributes
    ----------
    name : str
        端口或操作的名称。
    dim : Dimension
        端口/信号的维度（标量=()，向量=(n,)，矩阵=(m,n)）。
    dtype : DType
        数据类型（Float 或 Bool）。
    unit : str
        物理单位（可选）。
    description : str
        描述文字（可选）。
    kind : SignalKind
        语义分类（input/state/output/expr/const/...）。
    path : str
        全局路径（如 ``"Root.plant::x"``），由追踪器在声明时填充。
    expr : Expr | None
        若为表达式节点则指向其 Expr 树；否则为 None（端口声明）。
    default : Any | None
        参数的默认值（仅对 param 类型有效）。
    manifold : ManifoldType
        流形类型（Euclidean 或 SO3），仅对连续状态有效。
    owner : BlockIR | None
        所属的组件 IR（仅在追踪期间设置）。
    """

    name: str
    dim: Dimension = ()
    dtype: DType = "Float"
    unit: str = ""
    description: str = ""
    kind: SignalKind = "expr"
    path: str = ""
    expr: Expr | None = None
    default: Any | None = None
    manifold: ManifoldType = "Euclidean"
    owner: "BlockIR | None" = None

    # ---- 属性 ----

    @property
    def T(self) -> "Signal":
        """转置运算符（等价于 ``.T``）。"""
        return expr("transpose", self)

    # ---- 对象协议 ----

    def __hash__(self) -> int:
        """基于对象标识的哈希（Signal 是可变对象，不能用值哈希）。"""
        return id(self)

    def __bool__(self) -> bool:
        raise TypeError(
            "Signal cannot be used as a Python boolean. Use fr.math.where or "
            "fr.math.if_else for symbolic branching."
        )

    # ---- 算术运算符 ----

    def __add__(self, other: Any) -> "Signal":
        return expr("add", self, other)

    def __radd__(self, other: Any) -> "Signal":
        return expr("add", other, self)

    def __sub__(self, other: Any) -> "Signal":
        return expr("sub", self, other)

    def __rsub__(self, other: Any) -> "Signal":
        return expr("sub", other, self)

    def __mul__(self, other: Any) -> "Signal":
        return expr("mul", self, other)

    def __rmul__(self, other: Any) -> "Signal":
        return expr("mul", other, self)

    def __truediv__(self, other: Any) -> "Signal":
        return expr("truediv", self, other)

    def __rtruediv__(self, other: Any) -> "Signal":
        return expr("truediv", other, self)

    # ---- 矩阵运算符 ----

    def __matmul__(self, other: Any) -> "Signal":
        return expr("matmul", self, other)

    def __rmatmul__(self, other: Any) -> "Signal":
        return expr("matmul", other, self)

    # ---- 指数 / 取负 ----

    def __pow__(self, other: Any) -> "Signal":
        return expr("pow", self, other)

    def __rpow__(self, other: Any) -> "Signal":
        return expr("pow", other, self)

    def __neg__(self) -> "Signal":
        return expr("neg", self)

    # ---- 索引 ----

    def __getitem__(self, idx: Any) -> "Signal":
        return expr("getitem", self, idx)
