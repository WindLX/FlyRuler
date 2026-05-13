# Quadcopter Model

A FlyRuler quadcopter model built on `fly_ruler_core` and `fly_ruler_std`.

## Structure

| File                       | Description                                       |
| -------------------------- | ------------------------------------------------- |
| `src/fr_quad/blocks/rotor.py` | Motor dynamics, aerodynamic force/moment, gravity force helpers |
| `src/fr_quad/system.py`       | `build_quad_system` — wires motor, aero, gravity + rigid body |
| `src/fr_quad/config.py`       | Configuration loader from `config.toml`           |
| `config.toml`              | Physical parameters (mass, inertia, motor tables) |

## Topology

```
motor_cmds -> QuadRotorMotor -> QuadRotorAerodynamics -> moment_body -> RigidBody6DOF
                                      |
ConstantGravity -> GravityForce ------+-> BodyForceSum -> force_body -> RigidBody6DOF

RigidBody6DOF.vel_body_out -> QuadRotorAerodynamics.vel_body
RigidBody6DOF.quat_out     -> GravityForce.quat
```

## Usage

```python
from fr_quad.system import build_quad_system, build_initial_state
from fr_quad.blocks import QuadRotorConfig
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

`RigidBody6DOF`, `ConstantGravity`, and `GravityForce` declare safe parameter
defaults, so `model.build_p({})` is valid for smoke tests and structural
checks. For physically meaningful quadrotor simulation, load `config.toml` and
override both the rigid-body mass and `gravity_force.mass`, as the examples do.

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
just setup
# uv sync
# uv run pytest tests/
```
