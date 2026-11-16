"""同一个稳定衰减模型核对subnormal输入、下溢、矩阵输出和数值策略。

运行：python subnormal.py --backend numpy [--output 目录]。
将backend改为casadi/jax核对各自实际行为；native/native-batch显式编译。
原生目标可选--denormal-mode flush_to_zero；默认inherit不修改执行线程环境。
预期：极端缩放在逐渐下溢下约为0.01，FTZ/DAZ下为0；普通值计算保持一致。
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import platform
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from typing import Literal, cast

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core.runtime import BatchModel, NativeModel, NumpyArray, RuntimeInstance
from fly_ruler_core.targets import DenormalMode

SIZE = 64
SEED = 223


@fr.block
def Decay() -> None:
    """固定种子稠密载荷消费稳定状态；不含飞机资产或人为epsilon截断。"""
    u = fr.input("u", 6)
    z = fr.state("z", SIZE, default=np.linspace(1.0, 2.0, SIZE) * 1e-300)
    memory = fr.dstate("memory", 1)
    gain = fr.param("gain", default=1e308)
    half = fr.param("half", default=0.5)
    rates = fr.math.vector(np.linspace(10.0, 30.0, SIZE).tolist())
    loads = fr.math.matrix(np.random.default_rng(SEED).normal(size=(32, SIZE)))
    fr.dynamics({z: -rates * z + u[5]})
    fr.next_step({memory: u[0] * gain})
    fr.constrain({z: z * half})
    fr.output(
        "probe",
        fr.math.vector(
            [
                u[0] * gain,
                u[1] * half,
                u[2] * half,
                fr.math.clip(u[3], -1.0, 1.0),
                u[4] ** 2,
            ]
        ),
    )
    fr.output("loads", loads @ z)


@fr.system
def ProbeSystem() -> None:
    """只负责输入接线和公开输出；所有backend使用完全相同的声明。"""
    u = fr.input("u", 6)
    decay = Decay("decay")
    u >> decay.u
    fr.export(probe=decay.probe, loads=decay.loads)


def evaluate[ArrayT](
    model: RuntimeInstance[ArrayT] | BatchModel[ArrayT], *, benchmark: bool = False
) -> dict[str, object]:
    """保存实际结果的位模式；不把其他backend预设为flush或IEEE。"""
    batch_size = model.batch_size if isinstance(model, BatchModel) else None
    u = np.array([1e-310, np.finfo(np.float64).tiny, -0.0, -1e-310, 2.0, 0.0])
    late = np.linspace(1.0, 2.0, SIZE) * 1e-310
    if batch_size is not None:
        u = np.tile(u, (batch_size, 1))
        late = np.tile(late, (batch_size, 1))
    x = model.x.build({"Root.decay::z": late})
    xd = model.xd.build()
    inputs = model.u.build({"Root::u": u})
    p = model.p.default()
    args = (0.0, x, xd, inputs, p)
    continuous = model.continuous_fn(*args)
    discrete = model.discrete_fn(*args)
    arrays = {
        "continuous_y": model.to_numpy(continuous.y),
        "xdot": model.to_numpy(continuous.xdot),
        "discrete_y": model.to_numpy(discrete.y),
        "x_next": model.to_numpy(discrete.x_next),
        "xd_next": model.to_numpy(discrete.xd_next),
        "observe": model.to_numpy(model.observe_fn(*args)),
        "constrain": model.to_numpy(model.constrain_fn(*args)),
        "flow": model.to_numpy(model.flow_fn(*args, 0.01)),
    }
    arrays = {
        name: array.reshape((batch_size, -1) if batch_size else (-1,))
        for name, array in arrays.items()
    }
    report: dict[str, object] = {
        "probe": arrays["observe"][..., model.y.slice_for("Root::probe")].tolist(),
        "arrays": {name: array.tolist() for name, array in arrays.items()},
        "bits": {
            name: array.astype(np.float64).view(np.uint64).tolist()
            for name, array in arrays.items()
        },
        "dtype": "float64",
        "seed": SEED,
        "batch_size": batch_size,
        "backend_options": dict(model.backend.options),
    }
    if benchmark:
        # 同一编译核、固定普通/晚期快照，交替保存完整批次；不推进活动状态。
        normal = model.x.build({"Root.decay::z": np.ones_like(late) * 0.01})
        neutral_inputs = model.u.build({"Root::u": np.zeros_like(u)})
        times: dict[str, list[float]] = {"normal_us": [], "subnormal_us": []}
        for _name, state in (("normal_us", normal), ("subnormal_us", x)):
            for _ in range(50):
                model.discrete_fn(0.0, state, xd, neutral_inputs, p)
        for _ in range(5):
            for name, state in (("normal_us", normal), ("subnormal_us", x)):
                started = perf_counter_ns()
                for _ in range(300):
                    result = model.discrete_fn(0.0, state, xd, neutral_inputs, p)
                    # JAX设备求值在取回时同步；不把调度耗时当作执行完成。
                    model.to_numpy(result.x_next)
                times[name].append((perf_counter_ns() - started) / 300 / 1000)
        report["benchmark"] = times
    return report


def run(
    output: Path,
    backend: Literal[("numpy", "casadi", "jax", "native", "native-batch")],
    mode: DenormalMode,
    *,
    benchmark: bool = False,
) -> dict[str, object]:
    """非native后端只测现有行为，不配置或修改其线程/设备浮点环境。"""
    settings = fr.ModelSettings(dt=0.01)
    options = fr.CompileOptions()
    context = fr.OperationContext(store=output / "cache")
    if backend not in ("native", "native-batch") and mode != "inherit":
        raise ValueError("This backend does not expose a scoped denormal policy")
    source = ProbeSystem.build("Root")
    match backend:
        case "numpy":
            program = fr.compiler.prepare(source, settings=settings, context=context)
            report = evaluate(
                fr.runtime.bind(
                    fr.compiler.compile(
                        program,
                        target=fr.targets.numpy,
                        options=options,
                        context=context,
                    )
                ),
                benchmark=benchmark,
            )
        case "casadi":
            program = fr.compiler.prepare(source, settings=settings, context=context)
            report = evaluate(
                fr.runtime.bind(
                    fr.compiler.compile(
                        program,
                        target=fr.targets.casadi,
                        options=options,
                        context=context,
                    )
                ),
                benchmark=benchmark,
            )
        case "jax":
            program = fr.compiler.prepare(source, settings=settings, context=context)
            report = evaluate(
                fr.runtime.bind(
                    fr.compiler.compile(
                        program, target=fr.targets.jax, options=options, context=context
                    )
                ),
                benchmark=benchmark,
            )
        case "native" | "native-batch":
            program = fr.compiler.prepare(source, settings=settings, context=context)
            symbolic_program = fr.compiler.compile(
                program, target=fr.targets.casadi, options=options, context=context
            )
            symbolic = fr.runtime.bind(symbolic_program)
            # #region denormal-mode
            native: NativeModel | BatchModel[NumpyArray]
            if backend == "native":
                scalar_program = fr.compiler.compile(
                    symbolic.program,
                    target=fr.targets.NativeTarget(denormal_mode=mode),
                    options=options,
                    context=context,
                )
                native = fr.runtime.bind(scalar_program)
            else:
                batch_program = fr.compiler.compile(
                    symbolic.program,
                    target=fr.targets.NativeBatchTarget(
                        batch_size=4, num_threads=2, denormal_mode=mode
                    ),
                    options=options,
                    context=context,
                )
                native = fr.runtime.bind(batch_program)
            report = evaluate(native, benchmark=benchmark)
            # #endregion denormal-mode
            report["denormal_mode"] = mode
            # 保存的执行策略属于归档契约；恢复时直接绑定已有目标，不重编译。
            bundle = fr.artifacts.save(
                native.target_program, output_dir=output / "bundle"
            )
            # 路径加载返回后端联合；这个路径刚由上述native目标保存。
            restored = cast(
                NativeModel | BatchModel[NumpyArray], fr.runtime.bind(bundle)
            )
            np.testing.assert_array_equal(evaluate(restored)["probe"], report["probe"])
    backend_package = {
        "numpy": "numpy",
        "casadi": "casadi",
        "jax": "jax",
        "native": "casadi",
        "native-batch": "casadi",
    }[backend]
    report.update(
        {
            "backend": backend,
            "platform": platform.platform(),
            "machine": platform.machine(),
            "fly_ruler": importlib.metadata.version("fly-ruler"),
            "backend_package": backend_package,
            "backend_version": importlib.metadata.version(backend_package),
        }
    )
    (output / "report.json").write_text(json.dumps(report, indent=2))
    print(
        json.dumps(
            {"backend": backend, "mode": mode, "report": str(output / "report.json")}
        )
    )
    return report


def main() -> None:
    """显式选择backend和策略，默认NumPy；省略输出时自动清理产物。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--backend",
        choices=("numpy", "casadi", "jax", "native", "native-batch"),
        default="numpy",
    )
    parser.add_argument(
        "--denormal-mode", choices=("inherit", "flush_to_zero"), default="inherit"
    )
    parser.add_argument("--benchmark", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.output is not None:
        args.output.mkdir(parents=True, exist_ok=True)
        run(args.output, args.backend, args.denormal_mode, benchmark=args.benchmark)
    else:
        with TemporaryDirectory(prefix="flyruler-subnormal-") as directory:
            run(
                Path(directory),
                args.backend,
                args.denormal_mode,
                benchmark=args.benchmark,
            )


if __name__ == "__main__":
    main()
