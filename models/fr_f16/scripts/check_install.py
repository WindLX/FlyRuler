"""用隔离环境的 Python 从源码目录外运行本脚本，验收 wheel 的导入与数值执行。"""

import sys
from pathlib import Path

import fly_ruler_core as fr
import numpy as np

import fr_f16


def main() -> None:
    """确认模型与 SDK 来自安装环境，校验包内 HIFI 资源并运行十步受控前飞。"""
    prefix = Path(sys.prefix).resolve()
    for module in (fr, fr_f16):
        filename = module.__file__
        assert filename is not None
        assert Path(filename).resolve().is_relative_to(prefix)
    cfg = fr_f16.F16Config.default()
    model = fr.runtime.bind(
        fr.compiler.compile(
            fr.compiler.prepare(
                fr_f16.F16System.build("InstalledF16", cfg),
                settings=fr.ModelSettings(integrator="rk4", dt=0.005),
            ),
            target=fr.targets.numpy,
        )
    )
    x = fr_f16.build_initial_state(model, cfg)
    xd = model.xd.build()
    u = fr_f16.build_input(model, (20000.0, -0.04, 0.02, -0.01))
    for step in range(10):
        x, xd, y, effects = model.discrete_fn(step * 0.005, x, xd, u, model.p.default())
        assert np.isfinite(x).all()
    observation = fr_f16.read_observation(model, y, clean=True)
    assert observation.tas > 100.0 and observation.qbar > 0.0
    assert model.n_y == 53 and np.isfinite(effects).all()
    from fr_f16.resources import load_axis, load_table

    assert load_axis("ALPHA1.dat").shape == (20,)
    assert load_table("CX0120_ALPHA1_BETA1_DH1_201.dat", (20, 19, 5)).shape == (
        20,
        19,
        5,
    )
    print(f"installed F16: {fr_f16.__file__}; TAS={observation.tas:.6f}")


if __name__ == "__main__":
    main()
