# FlyRuler Modeling Conventions

Use SI units: m, m/s, rad, rad/s, m/s², Pa, N, N·m, kg, and kg·m². Use NED navigation axes (north, east, down) and FRD body axes (forward, right, down). Wind direction is radians clockwise from NED North. Convert degree-valued reference tables only at their lookup boundary.

Name ports by quantity and frame: `pos_ned`, `vel_body`, `vel_ned`, `omega_body`, `force_body`, and `moment_body`. Calculate altitude from NED as `-pos_ned[2]`. Document the order, unit, frame, and meaning of every public vector channel.

SO3 storage must be explicit. `fr.state("quat", (4,), manifold="SO3")` is scalar-first `[w,x,y,z]`; `fr.state("rotation_matrix", (3,3), manifold="SO3")` is row-major. Both represent BODY→NED and both return 3-D BODY angular velocity as their tangent derivative. Choose `RigidBody6DOFQuaternion` or `RigidBody6DOFMatrix` and keep the representation consistent in configuration, state paths, and numerical references.

Build root vector spaces with fully qualified paths: `model.x.build({"Root.eom::quat": ...})`, `model.u.build({"Root::u": ...})`, and `model.p.default()`. Read results with `by="path"`. Root inputs, exports, and `x/xd/u/p/y` slices are public compatibility surfaces; rename or reshape them only with synchronized examples, tests, references, and documentation.

Neither rigid-body Block adds gravity. Produce gravity in NED, rotate it into BODY with `DCM.T @ gravity_ned`, add it to BODY-frame aerodynamic/propulsive force, and connect total BODY force and moment to the EOM. Aerodynamics must use air-relative velocity and angular rate; Dryden gust outputs perturb air data, not force ports directly.

Expose stochastic drivers rather than sampling inside Blocks: for example root `d` for Dryden white noise and root `n` for standardized sensor noise. Define `clean_y` from truth and `y` from configured bias/scale/noise. Runtime relative uncertainties should be dimensionless, bounded, and default to zero so the nominal trajectory stays deterministic.

Recorder uses `x:`, `xd:`, `u:`, `p:`, `y:`, and `effect:` prefixes, with fixed `batch`, `step`, and `time` columns. Use `Recorder` for simple offline loops and `AsyncRecorder` in realtime loops; publish live telemetry through proto rather than coupling it to Recorder.
