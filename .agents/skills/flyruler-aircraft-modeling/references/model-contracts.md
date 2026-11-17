# Physical contracts and model-use interfaces

Write channel order, meaning, unit and frame before wiring the model. Prefer SI internally, NED navigation axes, FRD body axes and scalar-first BODY-to-NED quaternions. Preserve a reference model's intentional public degree/percent units by converting explicitly at the documented boundary. Altitude in NED is -position_down.

SO3 storage and tangent dimensions differ: quaternion storage has four components, rotation matrix storage nine row-major components, and angular velocity tangent three. Read SDK layout/state pairs; do not infer tangent size from x. Neither std rigid body adds gravity: construct gravity force, rotate NED force into BODY, and sum forces explicitly. Aerodynamics uses air-relative velocity/rate; gust velocity is not itself a force.

## Choose the right model space

- x/xd: continuous/discrete state; read existing state instead of duplicating state aliases as diagnostics.
- u: commands and external stochastic drivers. Random sampling happens outside Blocks.
- p: physical runtime parameters and uncertainty owned by the affected component; zero uncertainty preserves nominal behavior.
- y: intentional physical feedback with stable documented channels. Commands remain inputs, not appended telemetry.
- effects: named diagnostics such as component loads, mass and atmosphere; use `fr.effect(name, value, unit=..., description=...)` and do not redeclare diagnostics already owned by children.

Add clean_y and measured y when an actual sensor error/noise path exists. Do not duplicate identical observation vectors just to imitate GTM.

## Model-use layer

Keep semantic channel indices and immutable instance paths in layout.py. A Paths object accepts the model instance root and, where parent ports differ, a separate public I/O root. Use SDK VariableViews for packing and reading; paths are not a second offset table. Model display names are not a way to guess variable path prefixes.

Keep physical initial conditions and input/observation conversion in init.py, outside system.py. Return arrays in the runtime backend's type; use model.to_numpy only at an explicit host observation boundary. Preserve declared defaults for unspecified states and parameters. Validate finite host inputs and physical shape constraints; do not silently normalize a supplied attitude. For trim, initialize actuator/engine lag states to the same physical steady operating condition as their outputs.

An immutable host Observation may use dataclass. Add an Initializer object only when reuse or backend transforms justify construction work once; a simple model starts with functions. Backend-native JAX/SX/MX paths must not call NumPy or extract Python scalars from traced values.

Read `models/fr_gtm/src/fr_gtm/layout.py` and `init.py` for nested instances and physical command/observation conversion. Read current `docs/guide/concepts/state-timing.md` before recording hybrid results: discrete outputs use endpoint x but pre-commit xd, not the newly committed history.
