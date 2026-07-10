# Aircraft Model Patterns

Start with Pydantic configuration split by ownership: airframe/mass, actuator, propulsion, aero, atmosphere/wind, and sensor. Give each Block only the configuration it owns. Keep source-data loading at the configuration/resource boundary; do not load MATLAB, SciPy, or external reference files during normal model execution.

Use `fr.resource.interpolator` for aerodynamic and propulsion tables. Preserve source table axis ordering, breakpoint units, interpolation policy, and coefficient sign conventions with direct data tests. Freeze external-reference trajectories into checked-in `.npz` fixtures and make generation scripts explicitly separate from normal tests.

Compose the top system as actuator/input → propulsion and aero → summed BODY force/moment → `RigidBody6DOF`; connect kinematic outputs to aero, wind, and sensor Blocks. Reuse std atmosphere, wind, gravity, trim, linearization, recorder, and EOM capabilities. Do not copy their equations into an aircraft package.

FlyRuler schedules whole Blocks. When a state-derived quantity feeds a downstream Block whose output returns to the original Block, construct the quantity in the system layer or extract a dedicated preprocessing Block. Model genuine instantaneous feedback with delay, state, filtering, or another explicit physical formulation.

Validate from local to global: data/config invariants; Block compile and numerical tests; system dimensions, path layout, and one-step physical invariants; short simulation; trim/linearization; then NumPy/CasADi/JAX trajectory comparisons when a change touches shared semantics. Recheck SO3 behavior, units, NED down-positive signs, force/moment frames, and public path layouts in every regression review.
