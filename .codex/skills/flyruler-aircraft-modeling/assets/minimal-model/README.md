# __MODEL_TITLE__ Model

`__MODEL_PACKAGE__` is a minimal FlyRuler aircraft-model baseline. It combines a first-order propulsion Block, standard gravity, and `RigidBody6DOFQuaternion` using SI units, NED navigation coordinates, FRD body coordinates, and a scalar-first BODY→NED quaternion.

Run `just setup` and `just pre-commit`. Replace the baseline propulsion model incrementally with aircraft-specific mass, actuator, engine, aerodynamic, wind, and sensor Blocks while preserving the public vector contract and adding regressions. Keep simple fixed-rate examples as direct loops; use std Loop only for multirate or realtime systems.

When this model is created inside the FlyRuler workspace, add its destination (for example, `models/fr_trainer`) to the root `pyproject.toml` `tool.uv.workspace.members`, then run `uv lock` from the root before `just setup` so it uses the shared workspace environment.
