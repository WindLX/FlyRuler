"""一次编译产物的运行时所有权与公开向量空间。

`CompiledModel` 把三份不可变描述组合在一起：Rust 计划定义路径与切片，生成
模块持有可执行函数，后端负责数组构造。持久化的 `Artifact` 只是来源信息；
当 `cache_policy='off'` 时没有 artifact 也能正常执行。

连续 SO3 状态说明了这些视图为何由计划驱动：`x` 保存四元数或九个矩阵元素，
而 `xdot` 保存动力学声明的三个切空间坐标。消费方不得按数组长度从一方推断
另一方布局，`VariableView` 分别暴露每个编译空间。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Generic, TypeVar, cast

from .._core import PyCompiledPlan, PyVariableSpacePlan
from ..artifacts import Artifact, ConstrainFn, DiscreteFn, GeneratedModule, StepFn
from ..backend_spec import Backend
from ..payloads import PAYLOADS
from ..progress import CompilationReport
from .backend import BuildValue, NumpyArray
from .variable import VariableView

ArrayT = TypeVar("ArrayT")
"""任意后端数组类型。"""


@dataclass
class CompiledModel(Generic[ArrayT]):
    """某个编译后端的可执行函数，以及覆盖全部扁平 ABI 向量的路径视图。

    初始化时参数 payload 引用被解析一次并作为 `p` 的默认值。`x/xd/u/p.build`
    把命名值转换为后端原生的扁平向量，`x/xd/y/effects.read` 执行反向映射；
    生成的数值函数本身只接受扁平向量。

    Args:
        module: 生成模块，持有连续与可选的离散、约束函数。
        plan: Rust 编译计划，定义各变量空间的路径、切片与执行顺序。
        backend: 负责数组构造与宿主转换的后端实现。
        dt: 离散步长，单位为秒，`0.0` 表示未声明。
        artifact: 编译产物的来源信息，没有持久化产物时为 `None`。
        compilation_report: 编译过程报告，未收集时为 `None`。
    """

    module: GeneratedModule[ArrayT]
    """生成模块，持有可执行的扁平向量函数与维度常量。"""

    plan: PyCompiledPlan
    """Rust 编译计划，提供各变量空间的路径、切片与执行顺序。"""

    backend: Backend[ArrayT]
    """负责数组构造、扁平化与宿主转换的后端实现。"""

    dt: float = 0.0
    """离散步长，单位为秒，`0.0` 表示未声明。"""

    artifact: Artifact | None = None
    """编译产物的来源信息，没有持久化产物时为 `None`。"""

    compilation_report: CompilationReport | None = None
    """编译过程报告，未收集时为 `None`。"""

    x: VariableView[ArrayT] = field(init=False)
    """状态空间视图，按计划顺序暴露全部状态切片。"""

    xdot: VariableView[ArrayT] = field(init=False)
    """状态导数空间视图，坐标由动力学声明而非由 `x` 长度推断。"""

    xd: VariableView[ArrayT] = field(init=False)
    """离散状态空间视图，用于逐步更新的状态量。"""

    u: VariableView[ArrayT] = field(init=False)
    """输入空间视图，覆盖全部外部输入切片。"""

    p: VariableView[ArrayT] = field(init=False)
    """参数空间视图，缺失取值由 `param_defaults` 提供默认值。"""

    y: VariableView[ArrayT] = field(init=False)
    """输出空间视图，只读，不参与 `build` 打包。"""

    effects: VariableView[ArrayT] = field(init=False)
    """效应空间视图，只读，汇总非状态、非输出的副作用量。"""

    def __post_init__(self) -> None:
        if not isinstance(self.backend, Backend):
            raise TypeError(
                "CompiledModel.backend must be a Backend instance "
                "such as fr.backends.numpy, fr.backends.casadi, or fr.backends.jax."
            )
        self.x = self._view(self.plan.x_plan)
        self.xdot = self._view(self.plan.xdot_plan)
        self.xd = self._view(self.plan.xd_plan)
        self.u = self._view(self.plan.u_plan)
        self.p = self._view(
            self.plan.p_plan,
            defaults=cast(
                dict[str, BuildValue[ArrayT]],
                PAYLOADS.resolve(self.plan.param_defaults),
            ),
        )
        self.y = self._view(self.plan.y_plan, buildable=False)
        self.effects = self._view(self.plan.effect_plan, buildable=False)

    @property
    def continuous_fn(self) -> StepFn[ArrayT]:
        """连续动力学与输出函数，签名为 `(t0, x0, xd0, u, p)`。

        Returns:
            生成模块暴露的连续函数。
        """
        return self.module.continuous_fn

    @property
    def discrete_fn(self) -> DiscreteFn[ArrayT]:
        """内联积分器的一步更新函数。

        Returns:
            生成模块暴露的离散函数。

        Raises:
            RuntimeError: 当生成模块没有离散函数时抛出。
        """
        if self.module.discrete_fn is None:
            raise RuntimeError("Generated module has no discrete_fn")
        return self.module.discrete_fn

    @property
    def constrain_fn(self) -> ConstrainFn[ArrayT]:
        """状态约束函数，把状态投影回声明的约束集合。

        Returns:
            生成模块暴露的约束函数。

        Raises:
            RuntimeError: 当生成模块没有约束函数时抛出。
        """
        if self.module.constrain_fn is None:
            raise RuntimeError("Generated module has no constrain_fn")
        return self.module.constrain_fn

    @property
    def n_x(self) -> int:
        """状态向量的标量总数。

        Returns:
            状态维度。
        """
        return self.module.n_x

    @property
    def n_xdot(self) -> int:
        """状态导数向量的标量总数。

        Returns:
            状态导数维度。
        """
        return self.module.n_xdot

    @property
    def n_xd(self) -> int:
        """离散状态向量的标量总数。

        Returns:
            离散状态维度。
        """
        return self.module.n_xd

    @property
    def n_p(self) -> int:
        """参数向量的标量总数。

        Returns:
            参数维度。
        """
        return self.module.n_p

    @property
    def n_u(self) -> int:
        """输入向量的标量总数。

        Returns:
            输入维度。
        """
        return self.module.n_u

    @property
    def n_y(self) -> int:
        """输出向量的标量总数。

        Returns:
            输出维度。
        """
        return self.module.n_y

    @property
    def n_e(self) -> int:
        """效应向量的标量总数。

        Returns:
            效应维度。
        """
        return self.module.n_e

    @property
    def param_defaults(self) -> dict[str, object]:
        """解析后的参数默认值。

        Returns:
            完整参数路径到默认值的字典，payload 引用已解析为具体对象。
        """
        return cast(dict[str, object], PAYLOADS.resolve(self.plan.param_defaults))

    def to_numpy(self, value: BuildValue[ArrayT], *, copy: bool = True) -> NumpyArray:
        """把后端值转换为可预期的宿主 NumPy 数组。

        Args:
            value: 待转换的后端值或宿主值。
            copy: 是否强制复制，默认为 `True`。

        Returns:
            类型为 `float64`、按 C 顺序存储的 NumPy 数组。

        Note:
            默认 `copy=True` 时结果总是可写；`copy=False` 可能返回只读或由后端
            持有的视图，只适合立即检查。含自由变量的符号 CasADi 值必须先求值
            才能跨越这条数值宿主边界。
        """
        return self.backend.to_numpy(value, copy=copy)

    def _view(
        self,
        plan: PyVariableSpacePlan | None,
        *,
        defaults: dict[str, BuildValue[ArrayT]] | None = None,
        buildable: bool = True,
    ) -> VariableView[ArrayT]:
        """按给定计划构造一个变量视图。

        Args:
            plan: 变量空间计划，`None` 表示编译产物缺少该空间。
            defaults: 按完整路径给出的默认值，`None` 表示没有默认值。
            buildable: 是否允许 `build` 打包该空间，默认为 `True`。

        Returns:
            可读且按需可写的变量视图。

        Raises:
            RuntimeError: 当 `plan` 为 `None` 时抛出。
        """
        if plan is None:
            raise RuntimeError("Compiled plan missing variable-space plan")
        return VariableView(
            plan=plan,
            backend=self.backend,
            defaults=defaults,
            buildable=buildable,
            readable=True,
        )

    def dump(self) -> dict[str, object]:
        """返回模型的可序列化摘要。

        Returns:
            含后端名、步长、各空间维度、执行顺序与 artifact 键的字典。
        """
        return {
            "backend": self.backend.name,
            "dt": self.dt,
            "n_x": self.n_x,
            "n_u": self.n_u,
            "n_y": self.n_y,
            "n_e": self.n_e,
            "execution_order": list(self.plan.execution_order),
            "artifact_key": self.artifact.key if self.artifact is not None else None,
        }


def render_layout_markdown(
    model: CompiledModel[Any], *, include_defaults: bool = False
) -> str:
    """渲染随后端产物保存的向量布局文档。

    Args:
        model: 待渲染的已编译模型。
        include_defaults: 是否把内联默认值展开写进表格，默认为 `False`。

    Returns:
        Markdown 文本，以换行结尾。
    """
    sections = [
        ("x", model.x),
        ("xdot", model.xdot),
        ("xd", model.xd),
        ("u", model.u),
        ("p", model.p),
        ("y", model.y),
        ("effects", model.effects),
    ]
    lines = [
        "# FlyRuler Vector Layout",
        "",
        f"- backend: `{model.backend.name}`",
        f"- dt: `{model.dt}`",
        "",
    ]
    lines.extend(_generated_code_interface_markdown(model))
    for name, view in sections:
        lines.extend(_layout_section_markdown(name, view, include_defaults))
    return "\n".join(lines).rstrip() + "\n"


def _generated_code_interface_markdown(model: CompiledModel[Any]) -> list[str]:
    """渲染生成模块的常量、函数与最小用法示例。"""
    return [
        "## Generated Code Interface",
        "",
        "The generated Python module is intentionally usable without importing "
        "`fly_ruler_core` at runtime. It exposes flat-vector functions and "
        "integer dimensions so users can integrate it into custom simulators.",
        "",
        "### Files",
        "",
        "- source: `Artifact.file(ArtifactFile.BACKEND_SOURCE)`",
        "- assets: referenced by the adjacent artifact `manifest.json` when "
        "external payloads are used",
        "- layout: `generated_<backend>_layout.md` in the same backend artifact",
        "",
        "When external payloads exist, preserve the backend manifest and its "
        "relative reference to the system-level `assets.npz` file.",
        "",
        "### Module constants",
        "",
        f"- `_N_X = {model.n_x}`",
        f"- `_N_XDOT = {model.n_xdot}`",
        f"- `_N_XD = {model.n_xd}`",
        f"- `_N_U = {model.n_u}`",
        f"- `_N_P = {model.n_p}`",
        f"- `_N_Y = {model.n_y}`",
        f"- `_N_E = {model.n_e}`",
        f"- `_DT = {model.dt!r}`",
        "",
        "### Functions",
        "",
        "- `default_p() -> p`: returns the default parameter vector with shape "
        "`(_N_P,)`.",
        "- `continuous_fn(t0, x0, xd0, u, p) -> (xdot, xd_next, y, effects)`: "
        "evaluates continuous dynamics and outputs.",
        "- `discrete_fn(t0, x0, xd0, u, p) -> "
        "(x_next, xd_next, y, effects)`: runs one inlined integrator step.",
        "- `constrain_fn(t0, x0, xd0, u, p) -> x_constrained`: applies declared "
        "state constraints when present.",
        "",
        "### Minimal manual usage",
        "",
        "```python",
        "import importlib.util",
        "import numpy as np",
        "",
        "spec = importlib.util.spec_from_file_location(",
        "    'generated_model', 'generated_numpy_flyruler.py'",
        ")",
        "mod = importlib.util.module_from_spec(spec)",
        "assert spec.loader is not None",
        "spec.loader.exec_module(mod)",
        "",
        "x = np.zeros(mod._N_X)",
        "xd = np.zeros(mod._N_XD)",
        "u = np.zeros(mod._N_U)",
        "p = mod.default_p()",
        "xdot, xd_next, y, effects = mod.continuous_fn(0.0, x, xd, u, p)",
        "x_next, xd_next, y, effects = mod.discrete_fn(0.0, x, xd, u, p)",
        "```",
        "",
        "Use the tables below to fill slices such as `x[start:stop]`, "
        "`u[start:stop]`, or `p[start:stop]` by complete path.",
        "",
        "SO3 `Quaternion` slices use scalar-first `[w, x, y, z]`; SO3 "
        "`RotationMatrix` slices use row-major 3x3 storage. Initialize them "
        "with `[1, 0, 0, 0]` or `np.eye(3).reshape(-1)`, not zeros.",
        "",
    ]


def _layout_section_markdown(
    name: str,
    view: VariableView[Any],
    include_defaults: bool,
) -> list[str]:
    """渲染一个变量空间的 Markdown 表格。"""
    lines = [
        f"## `{name}`",
        "",
        f"- total size: `{view.total_size}`",
        "",
        "| slice | path | name | dim | manifold | representation | "
        "unit | description | default |",
        "|---:|---|---|---|---|---|---|---|---|",
    ]
    rows = view.layout_rows()
    if not rows:
        lines.append("| - | - | - | - | - | - | - | - | - |")
        lines.append("")
        return lines
    for row in rows:
        default = _default_markdown(row["default_value"], include_defaults)
        lines.append(
            "| "
            f"`{row['start']}:{row['stop']}` | "
            f"`{row['path']}` | "
            f"`{row['name']}` | "
            f"`{_format_dim(row['dim'])}` | "
            f"{_escape_cell(row['manifold'] or '')} | "
            f"{_escape_cell(row['representation'] or '')} | "
            f"{_escape_cell(row['unit'])} | "
            f"{_escape_cell(row['description'])} | "
            f"{_escape_cell(default)} |"
        )
    lines.append("")
    return lines


def _default_markdown(value: object, include_defaults: bool) -> str:
    """把默认值渲染为表格单元格文本。"""
    if value is None:
        return ""
    if PAYLOADS.is_ref(value):
        summary = cast(dict[str, object], PAYLOADS.for_json(value))
        return str(summary["summary"])
    if not include_defaults:
        return "inline default"
    return repr(value)


def _format_dim(dim: object) -> str:
    """把维度渲染为逗号分隔的文本。"""
    if isinstance(dim, tuple):
        return ",".join(str(item) for item in dim) if dim else "1"
    return str(dim)


def _escape_cell(value: object) -> str:
    """转义 Markdown 表格单元格中的竖线与换行。"""
    return str(value).replace("|", "\\|").replace("\n", " ")


__all__ = [
    "CompiledModel",
    "render_layout_markdown",
]
