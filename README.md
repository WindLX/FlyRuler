# fr_f16

FlyRuler F-16 model ported from `pyf16`.

The model uses FlyRuler-native SI + quaternion rigid-body states:

- `pos_ned` in meters
- `vel_body` in m/s
- `quat` as scalar-first SO3 state
- `omega_body` in rad/s
- controls as `[thrust_N, elevator_rad, aileron_rad, rudder_rad]`

The HIFI NASA/pyf16 aerodynamic tables are preserved; table inputs are converted
internally and all public forces/moments/air-data are exported in SI units.

The default atmosphere model is the original pyf16 reference approximation for
numeric compatibility. To use the standard FlyRuler atmosphere model instead:

```python
from fr_f16 import F16Config

cfg = F16Config.default()
cfg.atmosphere = "atmos76"
```

```bash
uv sync
uv run pytest
uv run python examples/simulate.py
```

## 手柄闭环飞行 + FlyRuler Proto

`examples/fly_stick_f16.py` 可以用 `fly_stick` 读取手柄 alias 输入，闭环推进
F-16，并向 `fly_ruler_proto` UDP server / MSFS bridge 发送状态。
这些依赖是可选的，不影响普通安装：

```bash
cd models/fr_f16
just setup-fly-stick

# 先启动 fly_ruler_proto server 或 MSFS bridge，默认 UDP 为 127.0.0.1:18002
just example-fly-stick -- --profile examples/fly_stick_profiles/t16000m.toml
```

实时示例默认使用 native runtime：先用 CasADi 编译模型，再通过
`fly_ruler_std.codegen` 生成并缓存 C++/pybind11 模块。首次运行可能会花
一些时间编译，之后会复用缓存。调试 Python runtime 时可显式指定：

```bash
just example-fly-stick -- --backend numpy --no-proto
just example-fly-stick -- --backend casadi --no-proto
```

默认映射为 `ABS_X` 副翼、`ABS_Y` 升降、`ABS_RZ` 方向舵、
`ABS_THROTTLE` 油门，`BTN_TRIGGER` 切换并发送起落架事件。无手柄/无
server 的 smoke test：

```bash
uv run python examples/fly_stick_f16.py --dry-run --no-stick --no-proto --duration 0.05
```

## Backend trajectory regression

`tests/data/pyf16_backend_trajectory.npz` contains a frozen short trajectory
from the external `pyf16` implementation. The case uses the common reference
initial condition:

- altitude: `10000 ft`
- true airspeed: `500 ft/s`
- Euler attitude and rates: zero
- command: `[thrust_lbf, elevator_deg, aileron_deg, rudder_deg] = [1000, 0, 0, 0]`
- integrator: `rk4`
- step size: `dt = 0.01 s`
- samples: steps `0, 1, 2, 3`

The test maps the FlyRuler SI + quaternion state back to pyf16's native state
layout `[npos, epos, altitude, phi, theta, psi, velocity, alpha, beta, p, q, r]`
and compares NumPy, CasADi, native, and JAX backend rollouts.

Run the normal backend test set:

```bash
uv run pytest tests/test_backends.py -q
```

This checks NumPy, CasADi, and native. JAX is optional and skipped when it is not
installed. To run the JAX case with a temporary install:

```bash
JAX_ENABLE_X64=1 uv run --with jax --with jaxlib \
  pytest tests/test_backends.py -q -k jax
```

`JAX_ENABLE_X64=1` is required for meaningful dynamics comparison. The JAX case
uses the same short trajectory because the HIFI F-16 table expressions are heavy
in eager JAX mode; the goal is backend semantic regression, not JAX performance
benchmarking.

Regenerate the frozen pyf16 trajectory from a local checkout with:

```bash
PYF16_PATH=/path/to/pyf16 \
  uv run python tests/generate_pyf16_backend_reference.py
```

If `PYF16_PATH` is omitted, the script looks for the sibling project path used
in this workspace: `/home/windlx/Work/Project/AircraftModels/pyf16`.
