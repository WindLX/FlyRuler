"""用外部 c2d 准备矩阵，再运行离散参数 SS、固定 SS 与外部调度 LPV。

运行：python packages/fly_ruler/examples/std/discrete_state_space.py
[--backend numpy|casadi|jax|all] [--output DIR]，默认 numpy。
预期：各后端打印离散 SS/LPV 的旧状态输出、下一状态及缓存复用验证通过。

三个 Block 只有离散状态。每次 discrete_fn 进行一次采样更新，返回 y[k]
和 xd_next；这里不把返回 y 当作下一拍输出，也不再次执行离散核补输出。
"""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from fly_ruler_core import ModelSettings, OperationContext, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
from fly_ruler_core.runtime.instance import RuntimeInstance
from fly_ruler_core.runtime.jax_config import JaxRuntimePolicy, configure_jax_runtime
from fly_ruler_std.blocks.discrete import (
    LPVStateSpace,
    LPVStateSpaceConfig,
    StateSpace,
    StateSpaceConfig,
)
from fly_ruler_std.libs.linear_system import c2d

# #region discrete-state-space
# 用户在模型外明确选择 ZOH 和采样周期；Block 不会自动离散化。
DT = 0.1
AD, BD, C, D = c2d(
    np.array([[0.0, 1.0], [0.0, -2.0]]),
    np.array([[0.0], [1.0]]),
    np.array([[1.0, 2.0]]),
    np.array([[3.0]]),
    DT,
)
FIXED_CONFIG = StateSpaceConfig(
    A=AD.tolist(), B=BD.tolist(), C=C.tolist(), D=D.tolist(), sparse=True
)
LPV_CONFIG = LPVStateSpaceConfig(
    grids=(np.array([0.0, 2.0]),),
    A=np.stack([AD, 1.1 * AD]),
    B=np.stack([BD, BD]),
    C=np.stack([C, C]),
    D=np.stack([D, D]),
    sparse=True,
)


@fr.system
def DiscreteBlocks() -> None:
    """实例化只接受 cfg 的离散 Block，rho 是标准外部输入。"""
    u = fr.input("u", (1,), unit="1")
    rho = fr.input("rho", (1,), unit="1")
    fixed = StateSpace("fixed", FIXED_CONFIG)
    parameter = StateSpace("parameter", StateSpaceConfig(xdim=2))
    lpv = LPVStateSpace("lpv", LPV_CONFIG)
    u >> fixed.u
    u >> parameter.u
    u >> lpv.u
    rho >> lpv.rho
    fr.export(fixed=fixed.y, parameter=parameter.y, lpv=lpv.y, state=fixed.x_out)


# #endregion discrete-state-space


def verify[ArrayT](name: str, model: RuntimeInstance[ArrayT]) -> None:
    """逐拍核对手算矩阵更新与提交前输出。"""
    assert model.x.total_size == 0 and model.xd.total_size == 6
    x_fixed = np.array([1.0, 0.0])
    x_lpv = x_fixed.copy()
    xd = model.xd.build(
        {f"Root.{block}::x": [1.0, 0.0] for block in ("fixed", "parameter", "lpv")}
    )
    p = model.p.build(
        {
            f"Root.parameter::{key}": value
            for key, value in (("A", AD), ("B", BD), ("C", C), ("D", D))
        }
    )
    for k in range(4):
        rho = 0.5 * k
        u = model.u.build({"Root::u": [0.7], "Root::rho": [rho]})
        step = model.discrete_fn(k * DT, model.x.build(), xd, u, p)
        outputs = model.y.read(step.y, by="path")
        # y 和 x_out 均来自旧 xd，下一状态单独在 xd_next 中。
        np.testing.assert_allclose(
            model.to_numpy(outputs["Root::state"]).ravel(), x_fixed, atol=1e-12
        )
        for block in ("fixed", "parameter"):
            np.testing.assert_allclose(
                model.to_numpy(outputs[f"Root::{block}"]).ravel(),
                C @ x_fixed + D @ [0.7],
                atol=1e-12,
            )
        np.testing.assert_allclose(
            model.to_numpy(outputs["Root::lpv"]).ravel(),
            C @ x_lpv + D @ [0.7],
            atol=1e-12,
        )
        x_fixed = AD @ x_fixed + BD @ [0.7]
        x_lpv = (1.0 + 0.05 * rho) * AD @ x_lpv + BD @ [0.7]
        states = model.xd.read(step.xd_next, by="path")
        for block in ("fixed", "parameter"):
            np.testing.assert_allclose(
                model.to_numpy(states[f"Root.{block}::x"]).ravel(), x_fixed, atol=1e-12
            )
        np.testing.assert_allclose(
            model.to_numpy(states["Root.lpv::x"]).ravel(), x_lpv, atol=1e-12
        )
        xd = step.xd_next
    print(f"{name}：离散 SS/LPV 的旧状态输出、下一状态及缓存复用验证通过")


def run(name: str, output: Path) -> None:
    """按指定后端编译，并实际验证第二次构建的缓存命中。"""
    compiler_settings = ModelSettings(dt=DT)
    compiler_context = OperationContext(store=output / name / "artifacts")
    hit = False
    if name == "numpy":
        model_program = compilation.prepare(
            DiscreteBlocks.build("Root"),
            settings=compiler_settings,
            context=compiler_context,
        )
        model_target = compilation.compile(
            model_program, target=targets.numpy, context=compiler_context
        )
        model = runtime.bind(model_target)
        warm_program = compilation.prepare(
            DiscreteBlocks.build("Root"),
            settings=compiler_settings,
            context=compiler_context,
        )
        warm_target = compilation.compile(
            warm_program, target=targets.numpy, context=compiler_context
        )
        warm = runtime.bind(warm_target)
        verify(name, model)
        verify(name, warm)
        hit = warm.artifact is not None and warm.artifact.cache_hit
    elif name == "casadi":
        ca_model_program = compilation.prepare(
            DiscreteBlocks.build("Root"),
            settings=compiler_settings,
            context=compiler_context,
        )
        ca_model_target = compilation.compile(
            ca_model_program, target=targets.casadi, context=compiler_context
        )
        ca_model = runtime.bind(ca_model_target)
        ca_warm_program = compilation.prepare(
            DiscreteBlocks.build("Root"),
            settings=compiler_settings,
            context=compiler_context,
        )
        ca_warm_target = compilation.compile(
            ca_warm_program, target=targets.casadi, context=compiler_context
        )
        ca_warm = runtime.bind(ca_warm_target)
        verify(name, ca_model)
        verify(name, ca_warm)
        hit = ca_warm.artifact is not None and ca_warm.artifact.cache_hit
    elif name == "jax":
        jax_model_program = compilation.prepare(
            DiscreteBlocks.build("Root"),
            settings=compiler_settings,
            context=compiler_context,
        )
        jax_model_target = compilation.compile(
            jax_model_program, target=targets.jax, context=compiler_context
        )
        jax_model = runtime.bind(jax_model_target)
        jax_warm_program = compilation.prepare(
            DiscreteBlocks.build("Root"),
            settings=compiler_settings,
            context=compiler_context,
        )
        jax_warm_target = compilation.compile(
            jax_warm_program, target=targets.jax, context=compiler_context
        )
        jax_warm = runtime.bind(jax_warm_target)
        verify(name, jax_model)
        verify(name, jax_warm)
        hit = jax_warm.artifact is not None and jax_warm.artifact.cache_hit
    else:
        raise ValueError(name)
    assert hit


def main() -> None:
    """运行选定后端；未指定输出目录时清理临时产物。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--backend", choices=("numpy", "casadi", "jax", "all"), default="numpy"
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    names = ("numpy", "casadi", "jax") if args.backend == "all" else (args.backend,)
    if "jax" in names:
        configure_jax_runtime(
            JaxRuntimePolicy(platforms=("cpu",), enable_x64=True, preallocate=False)
        )
    if args.output is not None:
        for name in names:
            run(name, args.output)
        return
    with TemporaryDirectory(prefix="flyruler-discrete-state-space-") as directory:
        for name in names:
            run(name, Path(directory))


if __name__ == "__main__":
    main()
