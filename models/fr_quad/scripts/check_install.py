"""用隔离环境的 Python 从源码目录外运行本脚本，验收 wheel 的导入与数值执行。"""

import sys
from pathlib import Path

import fly_ruler_core as fr
import numpy as np

import fr_quad


def main() -> None:
    """确认模型与 SDK 来自安装环境，并运行十步带风的无动力下落。"""
    prefix = Path(sys.prefix).resolve()
    for module in (fr, fr_quad):
        filename = module.__file__
        assert filename is not None
        assert Path(filename).resolve().is_relative_to(prefix)
    cfg = fr_quad.QuadRotorConfig()
    program = fr.compiler.prepare(
        fr_quad.QuadSystem.build("InstalledQuad", cfg),
        settings=fr.ModelSettings(integrator="rk4", dt=0.005),
    )
    model = fr.runtime.bind(fr.compiler.compile(program, target=fr.targets.numpy))
    x = fr_quad.build_initial_state(model, cfg, altitude_agl_m=1.0, motor_rpm=0.0)
    xd = model.xd.build()
    u = fr_quad.build_input(model, (-1.0,) * 4, wind_ned=(1.0, 0.0, 0.0))
    for step in range(10):
        x, xd, y, effects = model.discrete_fn(step * 0.005, x, xd, u, model.p.default())
        assert np.isfinite(x).all()
    observation = fr_quad.read_observation(model, y, clean=True)
    assert observation.velocity_ned[2] > 0.0
    assert model.n_y == 38
    assert np.isfinite(effects).all()
    print(
        f"installed quad: {fr_quad.__file__}; "
        f"10-step velocity={observation.velocity_ned}"
    )


if __name__ == "__main__":
    main()
