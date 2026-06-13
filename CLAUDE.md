# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

`fr_quad` is a quadcopter 6-DOF simulation model built on FlyRuler's Signal-first API. It composes rotor dynamics, aerodynamics, gravity, and rigid-body blocks into a `QuadSystem`.

## Commands

```bash
just setup          # uv sync
just test           # run all tests
just test-single tests/test_rotor.py  # run one test file
just check          # ruff check + format --check
just fmt            # auto-format
just fix            # ruff --fix + format
just dev            # fmt + test
just pre-commit     # check + test

# Run examples
just example-free-fall
just example-hover
```

## Architecture

### Topology (data flow)

```
motor_cmds(4) → QuadRotorMotor → motor_rpms(4) → QuadRotorAerodynamics
                                                       ├── force_body(3)  ──→ BodyForceSum ──→ RigidBody6DOF
                                                       └── moment_body(3) ────────────────────→ RigidBody6DOF

ConstantGravity → g_ned(3) → GravityForce → gravity_force_body(3) ──→ BodyForceSum

RigidBody6DOF.vel_body_out → QuadRotorAerodynamics.vel_body   (feedback)
RigidBody6DOF.quat_out     → GravityForce.quat                (feedback)
```

### Block inventory

| Block | File | Role |
|-------|------|------|
| `QuadRotorMotor` | `blocks/rotor.py` | cmd→PWM→target RPM look-up + 1st-order RPM dynamics, state constraint `rpm ≥ 0` |
| `QuadRotorAerodynamics` | `blocks/rotor.py` | RPM→thrust look-up, X-frame moment allocation, quadratic body drag |
| `_GravityForce` | `system.py` | NED gravity rotated to body frame via quaternion conjugate |
| `_ForceSum` | `system.py` | Adder block: aero force + gravity force |
| `RigidBody6DOF` | `fly_ruler_std` | 6-DOF rigid body (position, velocity, quaternion, angular velocity) |
| `ConstantGravity` | `fly_ruler_std` | Produces force vector `mass * [0, 0, g_ned]` in NED (N) — already multiplied by mass |

### `QuadRotorConfig` (Pydantic model in `blocks/rotor.py`)

All block parameters live here: look-up table breakpoints/values, motor time constant, arm length, drag coefficient, PWM ranges, motor directions, etc. Defaults match the physical quad.

### `config.py` → TOML bridge

`load_config(path)` reads `config.toml` (sections `[uav_model]` + `[fm_model]`) and returns `(QuadRotorConfig, rigid_body_params_dict)`. The dict has keys `mass`, `inertia`, `inertia_inv`, `ref_lla`, and init conditions.

## Key Conventions

### Coordinate frames & quaternions

- **NED**: North-East-Down. `pos_ned[2] > 0` = downward, `< 0` = above reference.
- **Body frame**: thrust is negative-z (pushes "up" in body). Gravity rotates NED→body via `conjugate(quat)`.
- **Quaternion**: scalar-first `[w, x, y, z]`, body relative to NED. Stored as SO3 manifold state; the integrator evolves it on the manifold using 3D angular velocity.

### Signal-first API patterns

- Blocks are decorated with `@fr.block`; systems with `@fr.system`.
- Within `@fr.block`: declare `fr.input`, `fr.state`, `fr.param`; call `fr.output(name, value)`, `fr.dynamics({})`, `fr.constrain({})` — **no `return` statement**.
- Within `@fr.system`: declare `fr.input`, instantiate blocks with `name="..."`, wire with `fr.connect(src, dst)` or `src >> dst`, call `fr.export(...)` — **no `return` statement**.
- `@fr.block` functions receive config via `cfg: SomeConfig = default` keyword argument (config classes are `pydantic.BaseModel`).
- Interpolator resources: `fr.resource.interpolator(name, grid_points, values, method)` returns a callable used like `interp(motor_rpms[i])`.
- Constraints: `fr.constrain({state: expr})` enforces state bounds after integration (e.g., `rpm ≥ 0`).
- Compilation: `Compiler(CompilerSpec(backend="numpy", integrator="rk4", dt=0.01)).compile(ir)`. Backend and integrator are strings.
- Variable access: `model.get_x(x_flat)`, `model.get_y(y_flat)` return `SymbolGroup` (dict-like); `model.x.build(...)`, `model.p.build(...)` take dict of path-keyed values.
- `discrete_fn(t0, x0, xd0, u, p, n_steps, resource_data=r)` returns `(xs, ys, effects)` lists.
- Resource data must be passed explicitly: `resource_data={path: data}`. Use `_RESOURCE_REGISTRY` from `fly_ruler_core.core.api.resource_namespace`.

### State / input / output dimensions

| | Count | Breakdown |
|---|---|---|
| Continuous states | 17 | pos_ned(3) + vel_body(3) + quat(4) + omega_body(3) + motor_rpms(4) |
| Inputs | 4 | motor_cmds(4) |
| Outputs | 23 | pos_ned(3) + vel_body(3) + vel_ned(3) + quat(4) + omega_body(3) + euler(3) + rpm(4) |
| Parameters | 6 | gravity.g0(1) + gravity.mass(1) + rb.mass(1) + rb.inertia(3×3) + rb.inertia_inv(3×3) + rb.ref_lla(3) |

### Testing pattern

Tests use `CompilerSpec(integrator="euler")` for fast compilation. Access state/output via path-based keys like `model.get_x(xs[0])["Root.rotor::motor_rpms"]` or iterate keys by substring match. Resource data is injected via `_RESOURCE_REGISTRY`.
