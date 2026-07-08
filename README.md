# FlyRuler RL

`fly_ruler_rl` provides stateless reinforcement-learning environment wrappers
and JAX-based RL algorithms for `fly_ruler_core.CompiledModel` objects. It
supports NumPy, JAX, and CasADi-native execution through a common `reset` /
`step` interface, plus model-agnostic PPO, SAC, DPC, and PIDM building blocks.

## Installation

```bash
cd packages/fly_ruler_rl
just setup
```

As a Python package:

```bash
uv add fly-ruler-rl
```

## Quick start

```python
import fly_ruler_core as fr
import jax.numpy as jnp
import numpy as np
from fly_ruler_rl import JaxEnv
from fly_ruler_std.blocks.continous import StateSpace


@fr.system
def Sys():
    u = fr.input("control_input", (1,))
    plant = StateSpace(StateSpace.Config(xdim=2, udim=1, ydim=1), name="plant")
    u >> plant.u
    fr.export(position=plant.y)


model = fr.Compiler(
    fr.CompilerSpec(backend=fr.backends.jax, integrator="rk4", dt=0.01)
).compile(Sys())

p = model.p.build({
    "Root.plant::A": np.array([[0.0, 1.0], [-4.0, -1.2]]),
    "Root.plant::B": np.array([[0.0], [1.0]]),
    "Root.plant::C": np.array([[1.0, 0.0]]),
    "Root.plant::D": np.array([[0.0]]),
})

env = JaxEnv(model)
state = env.reset(p=p)
next_state, info = env.step(state, jnp.array([0.5]))
```

## Generic JAX RL hooks

Algorithms are driven by small user hooks instead of aircraft-specific logic:

```python
import jax
import jax.numpy as jnp
from fly_ruler_rl import DoneInfo, EnvSpec
from fly_ruler_rl.algorithms import ppo, sac, dpc, pidm

spec = EnvSpec(obs_dim=model.n_y, action_dim=model.n_u)


def obs_fn(state):
    return state.y


def reward_fn(state, action, next_state, info):
    reward = -jnp.sum(jnp.square(next_state.y))
    return reward, {"reward/total": reward}


def done_fn(state, action, next_state, info):
    timeout = next_state.step_count >= 200
    return DoneInfo(done=timeout, success=False, failure=False, timeout=timeout)


def reset_sampler(key):
    del key
    return env.reset(p=p)


train_state = ppo.create_train_state(
    jax.random.PRNGKey(0),
    obs_dim=spec.obs_dim,
    action_dim=spec.action_dim,
)
```

`ppo` and `sac` provide standard actor/critic losses and update helpers. `dpc`
and `pidm` provide differentiable rollout training shells where users inject the
trajectory loss or dynamics-matching loss.

## Logging

`ExperimentLogger` writes a unified local experiment directory:

- `metrics.jsonl`
- `metrics.csv`
- TensorBoard events
- `config.toml`
- `run_manifest.json`

Metric names use slash-separated namespaces such as `train/loss`,
`ppo/entropy`, `env/success_rate`, and `reward/total`.

## API

`State` contains flat vectors matching the compiled model layout:

```python
State(
    step_count,
    t,
    x,
    xd,
    p,
    u,
    y,
    effects,
    custom_data=None,
)
```

Available wrappers:

| Class | Model backend | Array type | Notes |
|---|---|---|---|
| `NumpyEnv` | `fr.backends.numpy` | `np.ndarray` | Python NumPy execution |
| `JaxEnv` | `fr.backends.jax` | `jnp.ndarray` | Compatible with JAX arrays |
| `JaxVectorizedEnv` | `fr.backends.jax` | `jnp.ndarray` | Uses `jax.vmap` |
| `CasADiEnv` | `fr.backends.casadi` | `np.ndarray` | Uses native C++ codegen |
| `CasADiVectorizedEnv` | `fr.backends.casadi` | `np.ndarray` | Native codegen with fixed batch size |

All `step()` methods call the standard FlyRuler model contract:

```python
x, xd, y, effects = model.discrete_fn(t, x, xd, u, p)
```

The environment updates `State.x`, `State.xd`, `State.y`, and `State.effects`
directly from this single-step discrete function.
