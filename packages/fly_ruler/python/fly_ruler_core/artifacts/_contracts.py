"""生成和恢复共用的领域校验；输入已类型化，不读取清单或查找 provider。"""

from collections.abc import Mapping

from fly_ruler_core.model.analysis import ExpressionRoot
from fly_ruler_core.model.program import ModelProgram
from fly_ruler_core.operators._requirements import _validate_declarations

from .optimization import OptimizationReport
from .project import CppInterface, ProjectDescription
from .target import EntryContract, TargetDescription, TargetKind


def _validate_target(program: ModelProgram, description: TargetDescription) -> None:
    """在交付目标前核对入口、优化切片及有序活调用与来源模型一致。"""
    _validate_execution(
        program,
        description.entries,
        description.batch_size,
        description.optimization,
        description.backend,
    )
    _validate_declarations(
        description.operator_requirements,
        program.plan._operator_calls_json(prune_unused=description.prune_unused),
        description.backend if description.kind is TargetKind.PYTHON else "casadi",
    )


def _validate_project(
    program: ModelProgram, description: ProjectDescription, key: str
) -> None:
    """在交付工程前核对限定 C++ 接口、链接目标、布局和优化切片。"""
    expected = CppInterface._for_project(
        key, external=description.resource_mode == "external_npz"
    )
    if description.cpp != expected or description.library_target != (
        f"flyruler::p_{key}"
    ):
        raise ValueError("SourceProject C++ interface does not match project identity")
    _validate_execution(
        program, description.entries, None, description.optimization, "numpy"
    )


def _validate_execution(
    program: ModelProgram,
    entries: Mapping[str, EntryContract],
    batch_size: int | None,
    optimization: OptimizationReport,
    backend: str,
) -> None:
    """以模型的根集合、空间和批量大小核对实际生成的执行契约。"""
    if tuple(item.entry for item in optimization.entries) != tuple(
        program.analysis.entries
    ):
        raise ValueError("Target optimization has invalid plan entries")
    retained: set[ExpressionRoot] = set()
    for pruning in optimization.entries:
        if (
            pruning.total != len(program.analysis.roots)
            or not set(pruning.roots) <= program.analysis.roots
            or len(set(pruning.roots)) != len(pruning.roots)
        ):
            raise ValueError("Target optimization has invalid expression roots")
        retained.update(pruning.roots)
    if set(optimization.removed_roots) != program.analysis.roots - retained:
        raise ValueError("Target optimization has invalid removed roots")
    signatures = {
        "continuous": (
            ("xdot", "xdot"),
            ("xd_next", "xd"),
            ("y", "y"),
            ("effects", "effects"),
        ),
        "discrete": (
            ("x_next", "x"),
            ("xd_next", "xd"),
            ("y", "y"),
            ("effects", "effects"),
        ),
        "constrain": (("x", "x"),),
        "observe": (("y", "y"),),
        "flow": (("x", "x"),),
    }
    if entries.keys() != signatures.keys():
        raise ValueError(
            "Target execution contract requires all five entry declarations"
        )
    for name, entry in entries.items():
        arguments: tuple[tuple[str, str | None], ...] = (
            ("t0", None),
            ("x0", "x"),
            ("xd0", "xd"),
            ("u", "u"),
            ("p", "p"),
        )
        if name == "flow":
            arguments += (("duration_s", None),)
        if (
            tuple((a.name, a.space) for a in entry.arguments) != arguments
            or tuple((a.name, a.space) for a in entry.results) != signatures[name]
            or not entry.symbol
            or not entry.time_semantics
            or entry.duration_constraint
            != ("nonnegative" if name == "flow" else "none")
        ):
            raise ValueError("Target execution contract has an invalid entry signature")
        for argument in (*entry.arguments, *entry.results):
            shapes: tuple[tuple[int, ...], ...]
            shared: tuple[int, ...] | None
            unit: str | None
            if argument.space is None:
                shapes = ((),) if batch_size is None else ((batch_size, 1),)
                shared = (
                    () if batch_size is not None and argument.name == "t0" else None
                )
                unit = "s"
            else:
                size = program.layout.spaces[argument.space].total_size
                if batch_size is not None:
                    shapes = ((batch_size, size),)
                elif backend == "casadi":
                    shapes = ((size, 1),)
                elif backend in ("numpy", "jax"):
                    shapes = ((size,),)
                else:
                    # 自定义后端由生成器声明一维数组或列向量。
                    shapes = ((size,), (size, 1))
                shared = (
                    (size,)
                    if batch_size is not None and argument.name in ("u", "p")
                    else None
                )
                unit = None
            if (
                argument.shape not in shapes
                or argument.shared_shape != shared
                or argument.unit != unit
                or not argument.dtype
            ):
                raise ValueError(
                    f"Target execution contract {name}.{argument.name} does not "
                    f"match model layout (shape {argument.shape}, expected {shapes})"
                )
