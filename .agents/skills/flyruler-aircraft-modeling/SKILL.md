---
name: flyruler-aircraft-modeling
description: Create, extend, review, and validate FlyRuler aircraft simulation models. Use when scaffolding a model repository; adding or refactoring aircraft Blocks, Systems, configuration, aerodynamic resources, wind, sensors, uncertainty, examples, trim, codegen, or backend trajectory regressions; or reviewing FlyRuler model conventions and numerical compatibility.
---

# FlyRuler Aircraft Modeling

Create and review aircraft models with the Signal-first FlyRuler DSL, current `fly-ruler` APIs, and the workspace's numerical conventions.

## Workflow

1. Read the nearest `AGENTS.md`, run `just --list` in each target repository, and use maintained examples and current guide pages as API facts. Start with `packages/fly_ruler/examples/mainline/hybrid_system.py`, the relevant `examples/core/` or `examples/std/` topic, `docs/guide/concepts/modeling.md`, and `docs/guide/concepts/compilation.md`.
2. Establish the numerical contract first: reference implementation, fidelity, external data, coordinate frames, units, public vector layout, SO3 representation, disturbance inputs, and acceptance trajectory.
3. For a new repository, run `scripts/scaffold_model.py` and verify its generated project before extending the baseline.
4. Define validated Pydantic configuration for model-owned settings. When a Block or System receives that configuration, associate it with `@fr.block(config=ConfigType)` or `@fr.system(config=ConfigType)` and annotate the callback's first parameter with that exact type; declarations without configuration use the bare decorator. Use named child instances, connect their Signals, and keep top-level systems focused on assembly and exports.
5. Add regressions from local to global: configuration/resource invariants, Block behavior, layout and one-step physics, short trajectory, then reference and cross-backend coverage where required.

## Modeling Rules

- Use `@fr.block` and `@fr.system`; in a System, call child definitions with a stable instance name, connect their Signals with `>>` or `fr.connect`, and expose only intentional root interfaces through `fr.export`. Call `System.build("Root", ...)` to create the root `PyIrBuilder`; nested System calls create child subsystem instances.
- Keep model-specific actuators, aerodynamics, engines, sensors, and data resources in the model package. Reuse `fly_ruler_std` for rigid-body EOM, gravity, atmosphere, wind, runtime, and numerical utilities.
- Use SI units, NED navigation axes, and FRD body axes unless an external numerical contract requires a documented boundary conversion. Choose SO3 storage explicitly: scalar-first BODY→NED quaternion `(4,)` or row-major BODY→NED rotation matrix `(3,3)`.
- Use Pydantic configuration and explicit typed interfaces. Avoid dynamic attribute probing, broad exception handling, hidden fallbacks, and backend-specific Python control flow over symbolic values.
- Treat `model.x`, `model.xd`, `model.u`, and `model.p` as typed `VariableView`s: `build()` packs host values by complete path, `read(..., by="path")` resolves result vectors, and `model.p.default()` creates the declared default parameter vector. The output/effect views are read-only; do not write numeric offsets by hand.
- Keep state/kinematic preprocessing separate from force, moment, and feedback-dependent Blocks. FlyRuler schedules at Block granularity; break true algebraic loops with state, delay, or another physical formulation.
- Keep randomness outside the model: expose standardized disturbance/noise inputs and runtime uncertainty parameters with zero nominal defaults. Preserve authoritative trajectories as checked-in `.npz`; generation tooling may depend on an external reference implementation, but normal tests must not.
- Keep simple offline examples as direct compile/build/`for` flows. Use std `LoopTask` only when multiple rates, async I/O, dependency waits, or realtime scheduling are part of the example.
- Import the DSL explicitly from `fly_ruler_core.api`. Prepare a `ModelProgram` with `compiler.prepare(builder, settings=ModelSettings(...))`, generate a `TargetProgram` with `compiler.compile(program, target=targets.*)`, and bind execution with `runtime.bind(target)`. Use `artifacts.save(program_or_target, output_dir=...)` for closed delivery, `artifacts.open(path)` for pure description/topology reads, and `projects.export(...)` for C++/PX4 projects. See `examples/core/compile.py` and `examples/core/artifacts.py` for the lifecycle.
- Treat backends as distinct value types: NumPy host arrays, CasADi `DM` runtime values, and `SX`/`MX` symbolic expressions have different roles. Use typed compiled models and `model.to_numpy(...)` only at an explicit host-array boundary. For native work, compile the same `ModelProgram` with `targets.NativeTarget()` or fixed-size `targets.NativeBatchTarget(...)`; batch views carry an explicit leading batch dimension. Read `examples/core/types_contracts.py` and `examples/core/native.py` when these targets or type contracts are involved.
- Set `OperationContext(store=Path("build/flyruler"))` for a model-local persistent cache; omitting the store gives an owned temporary workspace. Use an explicit `--output` when a CLI should preserve results. Keep generated source and caches out of the repository root.

## Repository Template

Run the scaffold script from the workspace root:

```bash
python .agents/skills/flyruler-aircraft-modeling/scripts/scaffold_model.py \
  --name trainer --destination models/fr_trainer
```

The scaffold declares the `fly-ruler` distribution, which includes core/std and the Graph/Plot web assets; `fr-graph` is the Graph CLI. To add it to this monorepo, add its path (for example, `models/fr_trainer`) to the root `pyproject.toml` `tool.uv.workspace.members`; the root already maps `fly-ruler` to the workspace member at `packages/fly_ruler`. Then run `uv lock` and `uv sync` from the root. The generated standalone project has no workspace source mapping; local validation can add an explicit path source in its temporary copy to test against the current checkout.

`--name` is an aircraft slug such as `trainer` or `fixed_wing`; the script creates package `fr_<slug>` and refuses an existing destination. The template contains a configured continuous propulsion Block, `ConstantGravity` plus `RigidBody6DOFQuaternion`, full-path initialization, compile/inspect/simulate examples, tests, a flat `just` command list, and `AGENTS.md`. Its CLI examples use temporary directories that are removed after default runs; `--output DIR` explicitly retains cache and recording artifacts. Run `--help` before using scaffold or generated example options.

## Validation

Run the narrowest relevant test first. For a new model, run `just setup`, `just check`, `just test`, `just example-inspect`, `just example-simulate`, and `just build`; finish with `just pre-commit` when preparing a change. Add NumPy/CasADi/native/JAX trajectory comparison for public-layout, SO3, lookup-table, optimizer, or codegen changes. Native, batch-native, C++, PX4, and JAX execution require their explicit options/dependencies. Report only commands actually run and explain unrelated failures.

## References

- Read [references/conventions.md](references/conventions.md) for coordinate, unit, SO3, naming, and vector-I/O rules.
- Read [references/model-patterns.md](references/model-patterns.md) when choosing Block boundaries, adding wind/sensors/uncertainty, importing data, handling feedback, or designing regressions.
- Use `docs/guide/concepts/modeling.md`, `docs/guide/concepts/compilation.md`, `docs/guide/concepts/state-timing.md`, `docs/guide/components/std.md`, current examples, and public exports as maintained facts. For complete API signatures, follow the API reference links in those pages.
