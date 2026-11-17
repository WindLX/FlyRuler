# Behavior validation and delivery

Match evidence to the physical claim. Start with a known local response and progress to assembly invariants, initial conditions, a short trajectory and an authoritative frozen reference where available. Check current behavior; do not preserve deleted interfaces or create source/config-text tests.

## Minimal template acceptance

- Lagged propulsion: compare a step with the Euler discrete formula, not merely a positive result.
- Gravity/frame: zero thrust accelerates NED Down; attitude storage and tangent layout remain correct.
- Model use: host physical initialization, command packing and observation reading work for both root and nested instances.
- Observation/effects: diagnostic loads remain separate from the feedback vector.
- Runtime: NumPy and CasADi run the same prepared model and agree on a short trajectory.
- Artifacts: save, relocate and restore a model; generate/bind and compare actual execution without inspecting private archive fields.
- Recording: recorded endpoint time/state match returned outputs under the model's state timing.
- Graph: open a real server on a system-assigned port, fetch topology and close it. Interactive inspection is not a blocking automated gate.
- Delivery: build wheel/sdist, install into an independent environment and import/run from outside the checkout. Include resource loading if the model has package data.

`inspect_model.py` prints model facts, saves the program and opens Graph by default. It does not need a bound runtime for topology inspection. Use the graph Python API with the saved path, not a subprocess around fr-graph. `--no-graph` exits after printing; `--no-open-browser` keeps the server without launching a browser. Temporary artifacts stay alive until the server exits. An explicit --output retains artifacts and refuses accidental overwrite. The just recipe forwards options; automated pre-commit uses --no-graph. A retained saved model can also be opened with `uv run fr-graph serve --artifact <model-path>`.

## Mature-model extensions

Add native/JAX and frozen-reference trajectories for changes to public layout, SO3, interpolation or generation behavior. Compare forces/moments and clean/noisy observations when they explain a discrepancy. Preserve authoritative NPZ references and separate their external-data generators from regular tests. Reuse one prepared program where valid, and isolate large tests by file/process when graph memory requires it; do not turn GTM's heavy matrix into the default for every new model.

Use GTM `tests/test_model_tools.py`, `test_engine_first_order.py`, `test_reference.py`, `test_backends.py` and `scripts/check_install.py` as targeted examples. Real devices, CUDA, board builds and network integration need their own explicit environments. Report actual evidence and genuine remaining dependencies.

Choose fixture inputs that discriminate the claim: nonzero commands for backend comparison, displaced/rotated states for frame checks, and a nested instance with a distinct root for path relocation. Do not replace missing reference evidence with a larger collection of self-comparisons.
