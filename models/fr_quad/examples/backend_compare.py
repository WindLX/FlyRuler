"""在 NumPy、CasADi 与可选 JAX 之间比较一次 fr_quad 求值。

主题：对同一份系统定义、同一套初值与输入，分别用三种后端编译并调用一次连续函数，
以 NumPy 结果为参考，打印各后端的编译耗时以及 `xdot`、`y` 的最大绝对偏差。

运行：

    cd models/fr_quad && just example-backends

预期结果：打印一张 `backend / compile-ms / max|xdot| / max|y|` 表格；NumPy 一行的两个
偏差为 0，CasADi 与 JAX 一行应在 1e-12 量级。未安装 JAX 时会打印跳过信息并只比较
NumPy 与 CasADi。

依赖：CasADi 必须可用，缺失时后端构建会报错；JAX 为可选项。
"""

from importlib.util import find_spec
from pathlib import Path
from time import perf_counter
from typing import TypeVar

import numpy as np
from fly_ruler_core import ModelSettings, OperationContext, compiler, runtime, targets
from fly_ruler_core.runtime.instance import RuntimeInstance
from fly_ruler_core.runtime.jax_config import JaxRuntimePolicy, configure_jax_runtime

from fr_quad import QuadRotorConfig, QuadSystem, build_initial_state, load_config

ROOT = Path(__file__).resolve().parent.parent
ArrayT = TypeVar("ArrayT")


def _evaluate(
    model: RuntimeInstance[ArrayT], cfg: QuadRotorConfig
) -> tuple[np.ndarray, np.ndarray]:
    """装配固定初值与输入，返回一次连续求值的 xdot 与 y 扁平向量。"""
    # 初值离地 1 m、电机指令全零、风速与传感器噪声为零，因此后端间只比较数值路径。
    x = build_initial_state(model, cfg, altitude_agl_m=1.0)
    u = model.u.build(
        {
            "Root::motor_cmds": np.zeros(4),
            "Root::wind_ned": np.zeros(3),
            "Root::sensor_noise": np.zeros(19),
        }
    )
    xdot, _, y, _ = model.continuous_fn(0.0, x, model.xd.build(), u, model.p.default())
    return (
        np.asarray(xdot, dtype=float).reshape(-1),
        np.asarray(y, dtype=float).reshape(-1),
    )


def main() -> None:
    """依次编译可用后端、计时求值，并与 NumPy 结果的偏差一起打印。"""
    cfg = load_config(ROOT / "config.toml")
    # 先按实际安装情况确定后端清单；JAX 需先配置运行时策略才能启用 CPU 与 64 位。
    names = ["numpy", "casadi"]
    if find_spec("jax") is not None:
        configure_jax_runtime(
            JaxRuntimePolicy(
                platforms=("cpu",),
                preallocate=False,
                enable_x64=True,
            )
        )
        names.append("jax")
    else:
        print("JAX is not installed; skipping it.")

    # #region 05-analysis-1
    # 每个后端独立编译一次并计时，compile/ms 包含构建 IR 与生成后端代码的总耗时。
    results: dict[str, tuple[float, np.ndarray, np.ndarray]] = {}
    for name in names:
        started = perf_counter()
        compiler_settings = ModelSettings(integrator="rk4", dt=0.01)
        compiler_context = OperationContext(store=ROOT / "build" / "flyruler")
        builder = QuadSystem.build("Root", cfg)
        program = compiler.prepare(
            builder, settings=compiler_settings, context=compiler_context
        )
        # 走到最后的分支时 name 只能是 jax，因为清单由上面的可用性检查生成。
        if name == "numpy":
            xdot, y = _evaluate(
                runtime.bind(
                    compiler.compile(
                        program,
                        target=targets.numpy,
                        context=compiler_context,
                    )
                ),
                cfg,
            )
        elif name == "casadi":
            xdot, y = _evaluate(
                runtime.bind(
                    compiler.compile(
                        program,
                        target=targets.casadi,
                        context=compiler_context,
                    )
                ),
                cfg,
            )
        else:
            xdot, y = _evaluate(
                runtime.bind(
                    compiler.compile(
                        program,
                        target=targets.jax,
                        context=compiler_context,
                    )
                ),
                cfg,
            )
        compile_ms = (perf_counter() - started) * 1000.0
        results[name] = (
            compile_ms,
            xdot,
            y,
        )

    # 以 NumPy 后端的结果作为参考，偏差用逐分量最大绝对值表示。
    _, xdot_ref, y_ref = results["numpy"]
    print(f"{'backend':>8}  {'compile/ms':>10}  {'max|xdot|':>12}  {'max|y|':>12}")
    for name, (compile_ms, xdot, y) in results.items():
        print(
            f"{name:>8}  {compile_ms:10.1f}  "
            f"{np.max(np.abs(xdot - xdot_ref)):12.3e}  "
            f"{np.max(np.abs(y - y_ref)):12.3e}"
        )


# #endregion 05-analysis-1


if __name__ == "__main__":
    main()
