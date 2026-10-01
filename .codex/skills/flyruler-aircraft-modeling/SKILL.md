---
name: flyruler-aircraft-modeling
description: Create, extend, review, and validate FlyRuler aircraft simulation models. Use when scaffolding a model repository; adding or refactoring aircraft Blocks, Systems, configuration, aerodynamic resources, wind, sensors, uncertainty, examples, trim, codegen, or backend trajectory regressions; or reviewing FlyRuler model conventions and numerical compatibility.
---

# FlyRuler Aircraft Modeling

Create aircraft models as Python packages under `models/`, using the Signal-first FlyRuler DSL and the workspace's model conventions.

## Workflow

1. Read the nearest `AGENTS.md`, run `just --list`, and inspect the current core/std API plus the closest maintained aircraft model before editing.
2. Establish the numerical contract first: reference implementation, fidelity, external data, coordinate frames, units, public vector layout, SO3 representation, disturbance inputs, and acceptance trajectory.
3. For a new repository, run `scripts/scaffold_model.py`; compile and simulate its small baseline before replacing the example propulsion Block incrementally.
4. Define validated Pydantic configuration, reusable physical behavior with `@fr.block`, optional hierarchy with `@fr.system`, and keep top-level assembly focused on signal connections and exported interfaces.
5. Add regressions from local to global: configuration/resource invariants, Block behavior, layout and one-step physics, short trajectory, then reference and cross-backend coverage where required.

## Modeling Rules

- Use `@fr.block` and `@fr.system`; connect Signals with `>>` or `fr.connect`, and expose only intentional root interfaces through `fr.export`.
- Keep model-specific actuators, aerodynamics, engines, sensors, and data resources in the model package. Reuse `fly_ruler_std` for rigid-body EOM, gravity, atmosphere, wind, runtime, and numerical utilities.
- Use SI units, NED navigation axes, and FRD body axes unless an external numerical contract requires a documented boundary conversion. Choose SO3 storage explicitly: scalar-first BODY→NED quaternion `(4,)` or row-major BODY→NED rotation matrix `(3,3)`.
- Use Pydantic configuration and explicit typed interfaces. Avoid dynamic attribute probing, broad exception handling, hidden fallbacks, and backend-specific Python control flow over symbolic values.
- Build and read model vectors by complete FlyRuler path (for example, `Root.eom::quat` and `Root::throttle`); do not depend on abbreviated names.
- Keep state/kinematic preprocessing separate from force, moment, and feedback-dependent Blocks. FlyRuler schedules at Block granularity; break true algebraic loops with state, delay, or another physical formulation.
- Keep randomness outside the model: expose standardized disturbance/noise inputs and runtime uncertainty parameters with zero nominal defaults. Preserve authoritative trajectories as checked-in `.npz`; generation tooling may depend on an external reference implementation, but normal tests must not.
- Keep simple offline examples as direct compile/build/`for` flows. Use std `LoopTask` only when multiple rates, async I/O, dependency waits, or realtime scheduling are part of the example.
- Compile into the model-local `build/flyruler` artifact tree. Use `NativeCodegenSpec`、`CppProjectCodegenSpec` or `Px4ModuleCodegenSpec` with the unified `fly_ruler_core.codegen.codegen()` entry; `fly_ruler_std` does not own codegen. Inspect source, topology and layout through `model.artifact.files`. Use `cache_policy="off"` only for an intentional in-memory test, and never write generated sources into the repository root.

## Repository Template

Run the scaffold script from the workspace root:

```bash
python .codex/skills/flyruler-aircraft-modeling/scripts/scaffold_model.py \
  --name trainer --destination models/fr_trainer
```

When adding the generated model to the FlyRuler workspace, register its destination in the root `pyproject.toml` `tool.uv.workspace.members` and run `uv lock` from the root before `just setup`.

`--name` is an aircraft slug such as `trainer` or `fixed_wing`; the script creates package `fr_<slug>` and refuses an existing destination. The template contains validated Pydantic configuration, a small continuous propulsion Block, `ConstantGravity` plus `RigidBody6DOFQuaternion`, complete-path initialization, direct inspect/simulate examples, tests, build tooling, `AGENTS.md`.

## Validation

Run the narrowest relevant test first. For a new model, run topology inspection and simulation, then `just check`, `just test`, and `just build`; finish with `just pre-commit`. Add NumPy/CasADi/native/JAX trajectory comparison for public-layout, SO3, lookup-table, optimizer, or codegen changes. Report only commands actually run and explain unrelated failures.

## References

- Read `references/conventions.md` for coordinate, unit, SO3, naming, and vector-I/O rules.
- Read `references/model-patterns.md` when choosing Block boundaries, adding wind/sensors/uncertainty, importing data, handling feedback, or designing regressions.
- Treat `fly_ruler_docs/docs/guide/aircraft-modeling.md`, `fly_ruler_docs/docs/guide/system-building.md`, `fly_ruler_docs/docs/guide/conventions.md`, and the actual public exports as authoritative current sources.
