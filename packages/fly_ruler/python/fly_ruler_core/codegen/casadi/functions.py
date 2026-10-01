"""构造并持久化第二阶段代码生成使用的符号函数。

这里是后端编译与 C/C++ 生成之间的接缝。后端编译已经确定向量布局与积分语义，
本模块只给这些可调用对象稳定的 CasADi 名称与序列化，使 native 重建不必重新构造
庞大的符号图。
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import cast

import casadi as ca

from ...artifacts import ArtifactFile
from ...runtime import CompiledModel
from ...runtime.backend import CasadiArray


def create_casadi_functions(
    model: CompiledModel[CasadiArray],
) -> tuple[ca.Function, ca.Function, ca.Function]:
    """把已编译模型的可调用对象转成标准 CasADi Function。

    Args:
        model: CasADi 后端的已编译模型。

    Returns:
        `continuous_fn`、`constrain_fn`、`discrete_fn` 三个 Function。

    Note:
        这里对 SX 输出统一 `densify`。生成的 C 只按 `nnz` 写入稀疏结果，
        若把稀疏输出直接接到稠密缓冲区，首个稀疏结果之后的切片都会错位。
    """
    t = ca.SX.sym("t", 1)
    x = ca.SX.sym("x", model.n_x)
    xd = ca.SX.sym("xd", model.n_xd)
    u = ca.SX.sym("u", model.n_u)
    p = ca.SX.sym("p", model.n_p)

    xdot, xd_next, y, effects = model.continuous_fn(t, x, xd, u, p)
    # 即使 CasADi 能证明某些分量是结构零，FlyRuler 的公开 ABI
    # 仍是稠密平铺向量。对稀疏 SX 输出，生成的 C 只写入 `nnz` 个值；
    # 若把稠密 N_Y 缓冲区传给该函数，第一个稀疏结果之后的所有切片
    # 都会错位。在这处共享的 Function 边界上统一稠密化，
    # 可让 native Python、C++ 与 PX4 获得一致的存储布局，
    # 而无需让每个包装层了解 CasADi 的稀疏模式。
    continuous = ca.Function(
        "continuous_fn",
        [t, x, xd, u, p],
        [
            cast(ca.SX, ca.densify(xdot)),
            cast(ca.SX, ca.densify(xd_next)),
            cast(ca.SX, ca.densify(y)),
            cast(ca.SX, ca.densify(effects)),
        ],
        ["t", "x", "xd", "u", "p"],
        ["x_dot", "xd_next", "y", "effects"],
    )
    constrained = model.constrain_fn(t, x, xd, u, p)
    constrain = ca.Function(
        "constrain_fn",
        [t, x, xd, u, p],
        [cast(ca.SX, ca.densify(constrained))],
        ["t", "x", "xd", "u", "p"],
        ["x_constrained"],
    )
    x_next, xd_next_discrete, _, _ = model.discrete_fn(t, x, xd, u, p)
    _, _, y_next, effects_next = model.continuous_fn(t + model.dt, x_next, xd, u, p)
    discrete = ca.Function(
        "discrete_fn",
        [t, x, xd, u, p],
        [
            cast(ca.SX, ca.densify(x_next)),
            cast(ca.SX, ca.densify(xd_next_discrete)),
            cast(ca.SX, ca.densify(y_next)),
            cast(ca.SX, ca.densify(effects_next)),
        ],
        ["t", "x", "xd", "u", "p"],
        ["x_next", "xd_next", "y", "effects"],
    )
    return continuous, constrain, discrete


def load_or_create_casadi_functions(
    model: CompiledModel[CasadiArray],
) -> tuple[ca.Function, ca.Function, ca.Function]:
    """优先从后端 artifact 加载标准函数，文件缺失时在内存中重建。

    Args:
        model: CasADi 后端的已编译模型。

    Returns:
        `continuous_fn`、`constrain_fn`、`discrete_fn` 三个 Function。

    Raises:
        ValueError: 后端 artifact 缺少任一 CasADi Function 文件。
    """
    if model.artifact is None:
        return create_casadi_functions(model)
    paths = tuple(
        model.artifact.file(role)
        for role in (
            ArtifactFile.CONTINUOUS_FUNCTION,
            ArtifactFile.CONSTRAIN_FUNCTION,
            ArtifactFile.DISCRETE_FUNCTION,
        )
    )
    if not all(path.is_file() for path in paths):
        raise ValueError(
            "CasADi function files are missing from backend artifact "
            f"{model.artifact.path}."
        )
    return cast(
        tuple[ca.Function, ca.Function, ca.Function],
        tuple(ca.Function.load(str(path)) for path in paths),
    )


def persist_casadi_functions(
    model: CompiledModel[CasadiArray], directory: Path
) -> tuple[ca.Function, ca.Function, ca.Function]:
    """冷编译时创建标准函数并原子地发布到给定目录。

    Args:
        model: CasADi 后端的已编译模型。
        directory: 存放 `.casadi` 文件的目录，不存在时创建。

    Returns:
        `continuous_fn`、`constrain_fn`、`discrete_fn` 三个 Function。
    """
    functions = create_casadi_functions(model)
    paths = tuple(
        directory / name
        for name in ("continuous.casadi", "constrain.casadi", "discrete.casadi")
    )
    directory.mkdir(parents=True, exist_ok=True)
    for function, path in zip(functions, paths, strict=True):
        staging = path.with_name(f".{path.stem}.{os.getpid()}.tmp.casadi")
        function.save(str(staging))
        staging.replace(path)
    return functions
