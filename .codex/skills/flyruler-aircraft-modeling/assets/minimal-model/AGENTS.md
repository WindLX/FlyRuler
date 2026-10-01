# __MODEL_TITLE__ Model Guide

## Project Purpose

`__MODEL_PACKAGE__` is a FlyRuler aircraft model. Keep its aircraft-specific configuration, Blocks, reference data, tests, and examples inside this repository; reuse the FlyRuler standard library for shared physics and runtime capabilities.

## Tooling and Validation

- Run `just --list` before editing; use its commands as the source of truth.
- Use `just test-one <path>` for the narrowest regression, then run `just check` and `just test`.
- Run `just example-inspect` and `just example-simulate` when changing topology, layout, or integration behavior.
- Do not claim unrun checks passed. Report failures and whether they are related.

## Model Rules

- Use SI units, NED/FRD frames, an explicit SO3 representation, and complete FlyRuler paths.
- Reuse std `RigidBody6DOFQuaternion`/`RigidBody6DOFMatrix`, gravity, atmosphere, and wind Blocks; do not duplicate their equations.
- Keep table axis order, unit conversions, sign conventions, and public layouts under numerical regression tests.
- Expose noise/disturbance samples and bounded uncertainty as explicit inputs/parameters; do not draw randomness inside the model.
- Add a regression for every new behavior. Keep external-reference generation separate from normal tests.
- When writing Markdown, do not wrap an existing paragraph merely because a line is long.
