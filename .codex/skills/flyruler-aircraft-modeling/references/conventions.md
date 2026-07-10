# FlyRuler Modeling Conventions

Use SI units: m, m/s, rad/s, m/s², N, N·m, kg, and kg·m². Use NED navigation axes (north, east, down) and FRD body axes (forward, right, down). The default quaternion is scalar-first `[w, x, y, z]`, represents body relative to NED, and is an SO3 state when declared directly.

Name ports by quantity and frame: `pos_ned`, `vel_body`, `vel_ned`, `omega_body`, `force_body`, and `moment_body`. Document exceptions such as degree-valued engineering inputs beside their declarations. Calculate altitude from NED as `-pos_ned[2]`.

Build root vector spaces with fully qualified paths: `model.x.build({"Root.eom::quat": ...})`, `model.u.build({"Root::u": ...})`, and `model.p.default()`. Read results with `by="path"`. Root inputs and exports are public compatibility surfaces; rename or reshape them only with synchronized examples, tests, and documentation.

`RigidBody6DOF` does not add gravity. Produce gravity in NED, rotate it into BODY with the rigid-body attitude, add it to BODY-frame aerodynamic/propulsive force, and connect the total force plus BODY-frame moment to the EOM.

Recorder uses `x:`, `xd:`, `u:`, `p:`, `y:`, and `effect:` prefixes, with fixed `batch`, `step`, and `time` columns. See `fly_ruler_docs/docs/guide/conventions.md` for the full canonical reference.
