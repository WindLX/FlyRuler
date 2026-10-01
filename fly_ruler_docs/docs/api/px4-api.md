# PX4 Python API

`fly_ruler_px4` 是 Rust-backed PX4 MAVLink/HIL SDK。Rust core 拥有 transport、heartbeat、状态聚合、传感器合成、telemetry bridge 与重连逻辑；Python 只提供严格类型的同步生命周期包装，不拥有仿真 loop。

## Attitude 与坐标约定

位置和速度使用 NED，机体系向量使用 FRD，单位采用 SI。`VehicleState.attitude` 直接复用 `fly_ruler_proto_python.Attitude`，表示 BODY-FRD→NED：

```python
import fly_ruler_px4 as px4

quaternion_attitude = px4.Attitude.from_quaternion((1.0, 0.0, 0.0, 0.0))
matrix_attitude = px4.Attitude.from_rotation_matrix(
    (1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0)
)
```

PX4 state 只保存一个 canonical `Attitude`。`ATTITUDE` 与 `ATTITUDE_QUATERNION` 按 `time_boot_ms` 合并，同时间戳优先 quaternion；`quaternion`、`rotation_matrix` 和 `euler` 属性分别派生 Hamilton scalar-first quaternion、BODY-FRD→NED row-major matrix 和单位为 rad 的 Z-Y-X `[roll, pitch, yaw]`。

## Px4HilClient

`Px4HilClient` 管理一条不自动重连的 HIL 连接。构造时等待首个 PX4 heartbeat，之后 heartbeat 超时会使连接失效。

```python
with px4.Px4HilClient(
    "tcpout:127.0.0.1:4560",
    config=px4.HilClientConfig(connection_timeout_s=5.0),
) as client:
    vehicle = px4.create_vehicle_state(
        position_ned_m=(0.0, 0.0, -10.0),
        attitude=px4.Attitude.identity(),
    )
    suite = px4.create_sensor_suite_from_state(vehicle)
    client.send_imu(suite.imu)
    client.send_magnetometer(suite.magnetometer)
    client.send_barometer(suite.barometer)
    client.send_airspeed(suite.airspeed)
    client.send_gps(suite.gps)
    controls = client.take_actuator_controls()
```

传感器分别发送，用户可以为 IMU、magnetometer、barometer、airspeed 和 GPS 配置不同 task rate。`take_actuator_controls()` 只取尚未消费的最新控制帧，不执行模型输入映射。

## Px4TelemetryClient

`Px4TelemetryClient` 管理可重连 MAVLink receiver 和一架 FlyRuler Proto aircraft。它停止发布断链期间的 stale state，重连后保留 aircraft UUID，关闭时主动 despawn。

```python
config = px4.TelemetryConfig.from_file("examples/telemetry.toml")
with px4.Px4TelemetryClient(config=config) as client:
    client.wait()
```

`[telemetry].aircraft_fields` 只映射 position、velocity、navigation、control 和其他非姿态字段。Aircraft attitude 固定来自 PX4 状态聚合器，不允许用四个独立 scalar mapping 覆盖。原始 MAVLink quaternion/Euler 仍可加入普通 telemetry fields 用于诊断。

## Endpoint 与 CLI

Endpoint 必须显式声明连接方向：

- `serial:/dev/ttyUSB0:921600`
- `tcpin:0.0.0.0:4560` / `tcpout:127.0.0.1:4560`
- `udpin:0.0.0.0:14550` / `udpout:127.0.0.1:14550`

```bash
fly-ruler-px4 telemetry --config examples/telemetry.toml
fly-ruler-px4 diagnose --config examples/telemetry.toml --duration 10
```

HITL 操作必须拆除桨叶并验证 PX4 failsafe、arming 与 `SYS_HITL` 配置；这些安全策略不由 SDK 静默代替用户决定。
