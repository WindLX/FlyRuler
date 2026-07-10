# __MODEL_TITLE__ Model

`__MODEL_PACKAGE__` is a minimal FlyRuler aircraft-model baseline. It combines a first-order propulsion Block, standard gravity, and `RigidBody6DOF` using SI units, NED navigation coordinates, FRD body coordinates, and a scalar-first quaternion.

Run `just setup`, `just example-inspect`, `just example-simulate`, `just check`, and `just test`. Replace the baseline propulsion model incrementally with aircraft-specific actuator, engine, aerodynamic, wind, and sensor Blocks while preserving the public input/output contract and adding regressions.
