# fly_ruler_px4

`fly_ruler_px4` is the Rust-backed PX4 integration SDK for FlyRuler. The Rust core owns MAVLink transport, encoding and decoding, connection and heartbeat lifecycle, PX4 state aggregation, sensor synthesis, link metrics, and FlyRuler Proto conversion. Python is a typed synchronous lifecycle wrapper only.

The SDK uses SI units, NED positions and velocities, FRD body vectors, and the shared `fly_ruler_proto_python.Attitude` type. Models may construct that type from scalar-first `[w, x, y, z]` quaternions or row-major 3×3 rotation matrices. It does not own the simulation loop, aircraft dynamics, actuator mapping, or experiment safety state machine.

## Clients

`Px4HilClient` owns one non-reconnecting HITL connection. Construction waits in Rust for the initial PX4 heartbeat; heartbeat loss disconnects the client and subsequent sends fail. It provides independent IMU, magnetometer, barometer, airspeed, and GPS samples so applications can model physical devices and rates separately.

```python
import fly_ruler_px4 as px4

policy = px4.HilClientConfig(
    connection_timeout_s=5.0,
    heartbeat_timeout_s=3.0,
)
with px4.Px4HilClient("tcpout:127.0.0.1:4560", config=policy) as client:
    vehicle = px4.create_vehicle_state(
        position_ned_m=(0.0, 0.0, 0.0),
        velocity_ned_m_s=(0.0, 0.0, 0.0),
        attitude=px4.Attitude.identity(),
    )
    sensors = px4.create_sensor_suite_from_state(vehicle)
    client.send_imu(sensors.imu)
    client.send_magnetometer(sensors.magnetometer)
    client.send_barometer(sensors.barometer)
    client.send_airspeed(sensors.airspeed)
    client.send_gps(sensors.gps)
    controls = client.take_actuator_controls()
```

For messages outside the small HITL command surface, `send_message()` accepts the serde representation of any MAVLink common-dialect message. The Rust core strictly validates the message before transmission:

```python
client.send_message(
    {
        "type": "SET_ATTITUDE_TARGET",
        "time_boot_ms": 10,
        "q": [1.0, 0.0, 0.0, 0.0],
        "body_roll_rate": 0.0,
        "body_pitch_rate": 0.0,
        "body_yaw_rate": 0.0,
        "thrust": 0.5,
        "target_system": client.state.target_system,
        "target_component": client.state.target_component,
        "type_mask": "ATTITUDE_TARGET_TYPEMASK_BODY_ROLL_RATE_IGNORE | ATTITUDE_TARGET_TYPEMASK_BODY_PITCH_RATE_IGNORE | ATTITUDE_TARGET_TYPEMASK_BODY_YAW_RATE_IGNORE",
        "thrust_body": [0.0, 0.0, 0.0],
    }
)
```

`Px4TelemetryClient` owns a reconnecting MAVLink receiver and one FlyRuler Proto aircraft client. Construction waits in Rust for the initial ready state. During later MAVLink reconnects it stops publishing stale state and preserves the aircraft UUID. Closing it despawns the aircraft.

The Proto lifecycle uses one zero-based source timeline: spawn is published at `0.0`, state and telemetry use monotonic elapsed seconds since bridge start, and despawn uses the same base. FlyRuler server freshness is based on packet receipt time rather than comparing this simulation timeline with Unix wall time.

```python
policy = px4.TelemetryConfig.from_file("examples/telemetry.toml")
with px4.Px4TelemetryClient(
    "serial:/dev/ttyUSB0:57600",
    "127.0.0.1:18002",
    "PX4 quad",
    config=policy,
) as client:
    client.wait()
```

Both clients send a MAVLink GCS heartbeat at 1 Hz from Rust-owned background loops. Python never schedules, pumps, or waits for heartbeat traffic. There are intentionally no asynchronous client facades.

## Configuration and CLI

Endpoints have an explicit direction:

- `serial:/dev/ttyUSB0:921600`

The built-in serial transport uses a 20 ms receive timeout, a 1 s write timeout,
and explicitly asserts DTR. These settings are required for reliable bidirectional
PX4 USB CDC operation; the upstream MAVLink direct-serial transport defaults to a
zero-duration I/O timeout, which can receive PX4 frames but fail every host write
with `TimedOut`.
- `tcpin:0.0.0.0:4560` / `tcpout:127.0.0.1:4560`
- `udpin:0.0.0.0:14550` / `udpout:127.0.0.1:14550`

Frequently changing connection values are direct Client arguments. Stable timeout, reconnect, stream, propulsor, and logging policy can be supplied as an immutable config object. `HilClientConfig.from_file()` and `TelemetryConfig.from_file()` load strict TOML, while explicit Client arguments override the corresponding endpoint, source identity, Proto address, or aircraft name stored in that config. Config-only construction remains available for fixed deployments. See `examples/hil.toml` and `examples/telemetry.toml`.

Telemetry conversion is configuration-driven for position, velocity, navigation values, controls, propulsors, and diagnostic fields. Aircraft attitude is deliberately not configurable: the state accumulator consumes the newest valid PX4 `ATTITUDE_QUATERNION` or `ATTITUDE` message and publishes one canonical Proto quaternion. `[telemetry].fields` defines the ordered diagnostic schema and maps MAVLink or link-statistic sources into field IDs.

Array fields use paths such as `mavlink.HIL_ACTUATOR_CONTROLS.controls[0]`. Runtime metrics use `link.received_messages`, `link.sequence_gap_percent`, `link.wire_rate_bps`, `link.bad_data_rate_hz`, `link.heartbeat_age_s`, or `link.rates.MESSAGE_NAME`. TOML field order is also the frame value order. Duplicate field IDs and malformed sources are rejected. The telemetry example contains all fields currently published by the PX4 bridge.

```bash
fly-ruler-px4 telemetry --config examples/telemetry.toml
fly-ruler-px4 diagnose --config examples/telemetry.toml --duration 10
```

## Development

```bash
just setup
just pre-commit
```

Real USB/TELEM HITL validation is separate from automated loopback tests. Remove propellers and verify the PX4 HITL and failsafe configuration before arming hardware.
