---
name: flyruler-aircraft-modeling
description: Create, extend, review, and validate FlyRuler aircraft simulation models. Use when creating a new FlyRuler aircraft-model repository; adding aircraft Blocks, Systems, configuration, aerodynamic tables, simulation examples, trim, or backend regressions; or reviewing FlyRuler modeling conventions and numerical compatibility.
---

# FlyRuler Aircraft Modeling

Create aircraft models as Python packages under `models/`, using the Signal-first FlyRuler DSL and the workspace's model conventions.

## Workflow

1. Read the nearest `AGENTS.md`, run `just --list`, and inspect the relevant model plus the authoritative workspace docs before editing.
2. State the reference model, fidelity target, external data, coordinate frames, units, public inputs/outputs, state convention, and acceptance trajectory before implementing physics.
3. Start from `assets/minimal-model` with `scripts/scaffold_model.py`; replace its simple propulsion model with aircraft-specific subsystems incrementally.
4. Define configuration with Pydantic, reusable behavior with `@fr.block`, and the aircraft assembly with `@fr.system`. Compile before adding higher-fidelity physics.
5. Add the smallest regression at each layer: configuration/data invariant, Block behavior, system layout/one-step physics, then trajectory and cross-backend coverage when applicable.

## Modeling Rules

- Use `@fr.block` and `@fr.system`; connect Signals with `>>` or `fr.connect`, and expose only intentional root interfaces through `fr.export`.
- Keep model-specific actuators, aerodynamics, engines, sensors, and data resources in the model package. Reuse `fly_ruler_std` for rigid-body EOM, gravity, atmosphere, wind, runtime, and numerical utilities.
- Use SI units, NED navigation axes, FRD body axes, and scalar-first quaternions `[w, x, y, z]` unless the model explicitly documents a compatibility exception. Treat table axes, sign conventions, rotor ordering, and unit conversions as numerical compatibility surfaces.
- Use Pydantic configuration and explicit typed interfaces. Avoid dynamic attribute probing, broad exception handling, hidden fallbacks, and backend-specific Python control flow over symbolic values.
- Build and read model vectors by complete FlyRuler path (for example, `Root.eom::quat` and `Root::throttle`); do not depend on abbreviated names.
- Keep state/kinematic preprocessing separate from force, moment, and feedback-dependent Blocks. FlyRuler schedules at Block granularity; break true algebraic loops with state, delay, or another physical formulation.
- Preserve reference trajectories as checked-in, self-contained data. Generation tooling may depend on an external reference implementation, but normal tests must not.

## Repository Template

Run the scaffold script from the workspace root:

```bash
python .codex/skills/flyruler-aircraft-modeling/scripts/scaffold_model.py \
  --name trainer --destination models/fr_trainer
```

`--name` is an aircraft slug such as `trainer` or `fixed_wing`; the script creates the package `fr_<slug>`. It refuses an existing destination and replaces only template tokens. The template contains a Pydantic configuration, a minimal continuous propulsion Block, standard gravity plus `RigidBody6DOF`, path-keyed initialization, tests, inspect/simulate examples, a `justfile`, README, and scoped `AGENTS.md`.

## Validation

Run the narrowest relevant test first. For a new model, run its topology inspection and simulation examples, then `just check` and `just test`; use `just pre-commit` when the project defines it. Add NumPy/CasADi/JAX trajectory comparison for public-layout, SO3, lookup-table, optimizer, or native-codegen changes. Report only commands actually run and explain unrelated failures.

## References

- Read `references/conventions.md` for fixed coordinate, unit, naming, and vector-I/O rules.
- Read `references/model-patterns.md` when adding aircraft subsystems, imported numerical data, feedback paths, or regression coverage.
- Treat `fly_ruler_docs/docs/guide/system-building.md`, `fly_ruler_docs/docs/guide/conventions.md`, and `fly_ruler_docs/docs/dev/architecture.md` as the authoritative API and architecture sources.
