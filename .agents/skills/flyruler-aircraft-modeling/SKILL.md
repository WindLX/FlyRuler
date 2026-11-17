---
name: flyruler-aircraft-modeling
description: Design, scaffold, extend, or review FlyRuler aircraft models, using GTM as a reference for configuration ownership, assembly, path-based model use, numerical validation, and delivery.
---

# FlyRuler aircraft model engineering

Build a small, usable model package with explicit physical contracts. Use GTM as evidence for responsibility boundaries, not as a mandatory inventory of components or aircraft-specific equations.

## Start from the task and the current interfaces

Read the target repository's AGENTS.md and `just --list`. Check current public exports and executable core/std examples before using an interface; do not reproduce a separate SDK manual here. The workspace references below are relative to the FlyRuler root; outside this workspace use the target's documented SDK and model sources.

Establish the reference equations/data, units and frames, exposed channels, state representation, and intended use first. For an existing model, inspect its actual configuration, assembly, initialization, and validation before changing them.

Use `import fly_ruler_core as fr`. `System.build(...)` returns ModelDeclaration; `fr.compiler.prepare(..., settings=...)` produces ModelProgram; `fr.compiler.compile(..., target=...)` produces TargetProgram; `fr.runtime.bind(...)` creates the runtime instance. Model settings belong to preparation, target/build choices to generation, live state and time to the caller. Consult current artifact/project examples for persistence and export signatures rather than guessing archive fields.

## Choose the relevant guidance

- [architecture.md](references/architecture.md): module responsibilities, component ownership, subsystem composition, and GTM source navigation.
- [model-contracts.md](references/model-contracts.md): units, physical channels, state/observation/effect separation, relocatable paths, and model-use interfaces.
- [configuration-resources.md](references/configuration-resources.md): configuration objects, explicit cross-component derivation, resource loading and packaging.
- [validation-delivery.md](references/validation-delivery.md): numerical evidence, backend comparisons, recovery, Graph inspection, and installed-package acceptance.

Keep single-rate offline examples explicit: prepare, generate, bind, build vectors, and iterate. Introduce std scheduling only for actual multirate/async needs. Keep external protocol adapters outside the physical model.

## Scaffold a new model

```bash
python .agents/skills/flyruler-aircraft-modeling/scripts/scaffold_model.py \
  --name trainer --destination models/fr_trainer
```

The template provides one lagged propulsion component, std gravity and quaternion EOM, physical initialization, relocatable paths, one observation vector, named effects, recovery and recording examples. It is a falling/propelled rigid body, not a trimmed aircraft or an aerodynamic flight model. Add aero/wind/sensors/resources only when required; do not create empty modules.

The generated repository is independent by default: its own environment, lockfile and published `fly-ruler` dependency. Adding it to a uv workspace is a separate explicit choice. Do not change a downstream's daily environment to a local candidate without authorization.

`just example-inspect` prints model facts and opens Graph; `--no-graph` makes it noninteractive. Graph ships with fly-ruler, so no separate graph/plot installation is needed. See the generated README for output retention and example commands.

Validate the generated project in a temporary directory, including actual numerical behavior and wheel installation. Follow the target's requested scope; this skill does not authorize commits, publishing, hardware access, or compatibility layers.
