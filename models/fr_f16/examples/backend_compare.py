"""对比一次 F-16 求值在 NumPy、CasADi 和可选 JAX 后端下的结果。

在 models/fr_f16 下运行：

    just example-backends

脚本对每个可用后端各编译一次默认 F-16，用同一份初值、控制与参数做一次
连续求值，然后以 NumPy 为参考，打印生成、绑定与首次求值耗时、max|xdot| 偏差与
max|y| 偏差。JAX 属于可选依赖：探测不到时只跑前两个后端，并打印一行
跳过提示。

预期结果：三行（或两行）表格，numpy 行的偏差为零，casadi 与 jax 行的
偏差在 1e-12 量级；该偏差用于检查后端一致性，不作为性能基准。
"""

from importlib.util import find_spec
from time import perf_counter

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core.runtime.instance import RuntimeInstance
from fly_ruler_core.runtime.jax_config import JaxRuntimePolicy, configure_jax_runtime

from fr_f16 import (
    F16Config,
    F16System,
    build_initial_state,
    build_input,
)


def _evaluate[ArrayT](
    model: RuntimeInstance[ArrayT], cfg: F16Config
) -> tuple[np.ndarray, np.ndarray]:
    # 同一初值、同一控制、同一默认参数，后端之间只差在 lowering。
    x = build_initial_state(model, cfg)
    u = build_input(
        model,
        (20000.0, -0.04, 0.02, -0.01),
        dryden_noise=(0.3, -0.2, 0.1, 0.4),
        sensor_noise=(0.1,) * 23,
    )
    # 取一次连续求值；xd 先留零，因为这里不推进离散状态。
    xdot, _, y, _ = model.continuous_fn(0.0, x, model.xd.build(), u, model.p.default())
    # 统一展平成 float ndarray，便于跨后端做逐元素比较。
    return (
        np.asarray(xdot, dtype=float).reshape(-1),
        np.asarray(y, dtype=float).reshape(-1),
    )


def main() -> None:
    # 初值由模型使用层提供，编译配置只含物理参数。
    cfg = F16Config.default()
    # JAX 是可选依赖，先用 find_spec 探测再决定是否加入名单。
    names = ["numpy", "casadi"]
    if find_spec("jax") is not None:
        # JAX 需要显式打开 x64，否则会降到 float32 而掩盖后端差异。
        configure_jax_runtime(
            JaxRuntimePolicy(
                platforms=("cpu",),
                preallocate=False,
                enable_x64=True,
            )
        )
        names.append("jax")
    else:
        # 探测失败时给出提示，让缺少依赖的运行照常继续。
        print("JAX is not installed; skipping it.")

    # 结果按后端名保存编译耗时与两条向量，稍后统一打印。
    results: dict[str, tuple[float, np.ndarray, np.ndarray]] = {}
    # 同一份准备后的资源与布局用于所有后端。
    program = fr.compiler.prepare(
        F16System.build("Root", cfg),
        settings=fr.ModelSettings(integrator="euler", dt=0.01),
    )
    for name in names:
        # 计时包括目标生成、绑定与首次求值，不作为性能基准。
        started = perf_counter()
        # 三个分支只切换 target，_evaluate 的调用方式完全一致。
        if name == "numpy":
            xdot, y = _evaluate(
                fr.runtime.bind(
                    fr.compiler.compile(
                        program,
                        target=fr.targets.numpy,
                    )
                ),
                cfg,
            )
        elif name == "casadi":
            xdot, y = _evaluate(
                fr.runtime.bind(
                    fr.compiler.compile(
                        program,
                        target=fr.targets.casadi,
                    )
                ),
                cfg,
            )
        else:
            xdot, y = _evaluate(
                fr.runtime.bind(
                    fr.compiler.compile(
                        program,
                        target=fr.targets.jax,
                    )
                ),
                cfg,
            )
        # 毫秒单位便于阅读；JAX 首次运行还会包含 tracing 时间。
        compile_ms = (perf_counter() - started) * 1000.0
        results[name] = (
            compile_ms,
            xdot,
            y,
        )

    # 以 NumPy 作为参考解，逐后端比较最大绝对偏差。
    _, xdot_ref, y_ref = results["numpy"]
    # 表头右对齐，便于并排比较三种后端的量级。
    print(f"{'backend':>8}  {'elapsed/ms':>10}  {'max|xdot|':>12}  {'max|y|':>12}")
    for name, (compile_ms, xdot, y) in results.items():
        print(
            f"{name:>8}  {compile_ms:10.1f}  "
            f"{np.max(np.abs(xdot - xdot_ref)):12.3e}  "
            f"{np.max(np.abs(y - y_ref)):12.3e}"
        )


if __name__ == "__main__":
    main()
