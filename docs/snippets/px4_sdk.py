from __future__ import annotations

import fly_ruler_px4 as px4


vehicle = px4.create_vehicle_state(
    position_ned_m=(0.0, 0.0, -100.0),
    velocity_ned_m_s=(25.0, 0.0, 0.0),
    timestamp_us=1_000_000,
)
sample = px4.create_sensor_sample_from_state(vehicle)

assert sample.gps_alt_mm > 0
assert px4.parse_endpoint("udp:127.0.0.1:14560").scheme == "udp"
