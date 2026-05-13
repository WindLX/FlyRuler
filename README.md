# Quadcopter Model

A FlyRuler quadcopter model built on `fly_ruler_core` and `fly_ruler_std`.

## Structure

| File                       | Description                                       |
| -------------------------- | ------------------------------------------------- |
| `src/quad/blocks/rotor.py` | `QuadRotorMotor` — motor dynamics + aerodynamics  |
| `src/quad/system.py`       | `build_quad_system` — wires rotor + rigid body    |
| `src/quad/config.py`       | Configuration loader from `config.toml`           |
| `config.toml`              | Physical parameters (mass, inertia, motor tables) |

## Topology

```
motor_cmds  →  QuadRotorMotor  →  force_body   →  RigidBody6DOF
                                   moment_body  →  RigidBody6DOF
RigidBody6DOF.vel_body_out  →  QuadRotorMotor.vel_body
```

## Usage

```python
from quad.system import build_quad_system, build_initial_state
from quad.blocks import QuadRotorConfig
from fly_ruler_core import Compiler, CompilerSpec
from fly_ruler_std.backends import NumpyBackend
from fly_ruler_std.integrator import RK4Integrator

config = QuadRotorConfig()
sys = build_quad_system(NumpyBackend, config)
model = Compiler(CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)).compile(sys)

x0 = build_initial_state(model, sys, config)
u0 = model.build_u({sys.motor_cmds.path: [0.5, 0.5, 0.5, 0.5]})
p0 = model.build_p({})
xd0 = model.build_xd()

x, xd, y, mon = model.discrete_fn(0.0, x0, xd0, u0, p0)
```

`RigidBody6DOF` now declares safe parameter defaults (`mass=1 kg`,
identity inertia, zero reference LLA), so `model.build_p({})` is valid for
smoke tests and structural checks. For physically meaningful quadrotor
simulation, load `config.toml` and override the rigid-body parameters, as the
examples do.

## Examples

| File                    | Description                              |
| ----------------------- | ---------------------------------------- |
| `examples/free_fall.py` | Zero-throttle free-fall over 5 s         |
| `examples/hover_sim.py` | Step-response at several throttle levels |

Run an example:

```bash
uv run python examples/free_fall.py
```

`free_fall.py` uses `CasADiBackend` plus `fly_ruler_std.codegen`. Native
codegen is cached by generated source content; repeated runs of the same model
should reuse the cached module.

## Development

```bash
cd models/quad
uv sync
uv run pytest tests/
```
