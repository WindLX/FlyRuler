from __future__ import annotations

import fly_ruler_px4 as px4


vehicle = px4.create_vehicle_state(
    position_ned_m=(0.0, 0.0, -100.0),
    velocity_ned_m_s=(25.0, 0.0, 0.0),
    attitude=px4.Attitude.identity(),
    timestamp_us=1_000_000,
)
sample = px4.create_sensor_suite_from_state(vehicle)

assert sample.gps_alt_mm > 0
