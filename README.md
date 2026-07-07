# fr_f16

FlyRuler F-16 model ported from `pyf16`.

The model uses FlyRuler-native SI + quaternion rigid-body states:

- `pos_ned` in meters
- `vel_body` in m/s
- `quat` as scalar-first SO3 state
- `omega_body` in rad/s
- controls as `[thrust_N, elevator_rad, aileron_rad, rudder_rad]`

The HIFI NASA/pyf16 aerodynamic tables are preserved; table inputs are converted
internally and all public forces/moments/air-data are exported in SI units.

```bash
uv sync
uv run pytest
uv run python examples/simulate.py
```
