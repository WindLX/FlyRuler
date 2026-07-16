# PX4 Python API

`fly_ruler_px4` 提供 PX4 MAVLink/HIL 通信辅助 API。它只负责消息连接、类型、坐标/传感器辅助和上下文管理；模型、loop、控制映射和安全策略由用户代码负责。

## 导入

```python
import fly_ruler_px4 as px4
```

公开导出包括：

- `Px4HilClient`
- `MavlinkTransport`
- `Endpoint` / `parse_endpoint`
- `ActuatorControls`
- `VehicleState`
- `SensorSample`
- `SensorConfig`
- `create_vehicle_state()`
- `create_sensor_sample()`
- `create_sensor_sample_from_state()`
- 坐标/传感器 helper：`ned_to_geodetic_approx()`、`quat_wxyz_to_euler_rad()`、`rotate_ned_to_frd()`、`pressure_from_altitude_hpa()` 等

## Px4HilClient

```python
client = px4.Px4HilClient(
    "tcp:127.0.0.1:4560",
    source_system=254,
)
```

| 方法 | 说明 |
| --- | --- |
| `wait_heartbeat(timeout=None)` | 等待 PX4 MAVLink heartbeat |
| `recv_actuator_controls(blocking=False, timeout=None)` | 接收 `HIL_ACTUATOR_CONTROLS`，返回 `ActuatorControls | None` |
| `send_sensor_sample(sample)` | 发送 `HIL_SENSOR` 和 `HIL_GPS` |
| `send_hil_sensor(sample)` | 只发送 `HIL_SENSOR`，用于独立 IMU-class sensor rate |
| `send_hil_gps(sample)` | 只发送 `HIL_GPS`，用于独立 GPS rate |
| `send_vehicle_state(state)` | 由 `VehicleState` 合成 baseline sensor sample 后发送 |
| `close()` | 关闭连接 |

`Px4HilClient` 支持 context manager：

```python
with px4.Px4HilClient("tcp:127.0.0.1:4560") as client:
    client.wait_heartbeat(timeout=5.0)
```

## Endpoint

```python
endpoint = px4.parse_endpoint("tcp:127.0.0.1:4560")
```

| 格式               | 说明         |
| ------------------ | ------------ |
| `tcp:host:port`    | TCP MAVLink  |
| `udp:host:port`    | UDP MAVLink  |
| `serial:path:baud` | 串口 MAVLink |

## Data Types

### ActuatorControls

```python
controls = client.recv_actuator_controls(blocking=False)
```

字段：

- `values: np.ndarray` — PX4 normalized actuator controls。
- `timestamp_us: int`
- `armed: bool`
- `mode: int`

库不把 `values` 映射到 FlyRuler 模型输入；用户需要自己实现 actuator/control mapping。

### VehicleState

```python
state = px4.create_vehicle_state(
    position_ned_m=(0.0, 0.0, -10.0),
    velocity_ned_m_s=(0.0, 0.0, 0.0),
    quat_wxyz=(1.0, 0.0, 0.0, 0.0),
    angular_velocity_frd_rad_s=(0.0, 0.0, 0.0),
    acceleration_frd_m_s2=(0.0, 0.0, -9.81),
    timestamp_us=0,
)
```

字段使用 PX4 常见坐标约定：位置/速度为 NED，角速度和 IMU 比力为 FRD，四元数为 scalar-first `wxyz` body-to-NED 姿态。静止水平载体的加速度计 z 输入约为 `-9.81 m/s²`。`lat_deg`、`lon_deg`、`alt_m` 可选；缺省时 sensor helper 会用 `SensorConfig` 的 origin 做近似 NED → geodetic 转换，并用 quaternion 把 NED 磁场旋转到 FRD。

### SensorSample

`SensorSample` 是已经可以打包为 MAVLink HIL message 的传感器 payload：

- IMU：`gyro_rad_s`、`accel_m_s2`
- 磁力计：`mag_gauss`
- 气压：`abs_pressure_hpa`、`diff_pressure_hpa`、`pressure_alt_m`
- GPS：`gps_lat_e7`、`gps_lon_e7`、`gps_alt_mm`、速度和航向字段

可直接构造：

```python
sample = px4.create_sensor_sample(timestamp_us=now_us)
client.send_sensor_sample(sample)
```

或从 vehicle state 合成：

```python
sample = px4.create_sensor_sample_from_state(state, px4.SensorConfig())
client.send_sensor_sample(sample)
```

## MavlinkTransport

`MavlinkTransport` 是较低层 pymavlink wrapper，供测试或自定义 client 使用。普通用户优先使用 `Px4HilClient`。transport 暴露 `open()`、`close()`、`wait_heartbeat()`、 `recv_actuator_controls()` 和 `send_sensor_sample()`。

## 相关页面

- [PX4 SDK](/guide/px4)
- [PX4 SDK 开发](/dev/px4)
