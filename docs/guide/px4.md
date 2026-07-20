# PX4 SDK

`fly_ruler_px4` 可以让用户自建的 FlyRuler loop 充当 PX4 的 headless dynamics/sensor simulator。它不替代 Gazebo 的世界、碰撞和视觉传感器，也不隐藏模型 stepping、actuator mapping、调度与 Recorder。

```text
PX4 SITL/HITL
  ├─ HIL_ACTUATOR_CONTROLS ──▶ user loop ──▶ FlyRuler model
  └◀─ IMU / mag / baro / airspeed / GPS ◀── sensor tasks
```

## 使用模型姿态

模型可以使用 quaternion 或 rotation-matrix SO3 state，但进入 PX4/Proto 边界时必须构造共享 `Attitude`：

```python
import fly_ruler_px4 as px4

attitude = px4.Attitude.from_quaternion(tuple(model_quat))
# rotation-matrix model:
# attitude = px4.Attitude.from_rotation_matrix(tuple(model_dcm.reshape(-1)))

vehicle = px4.create_vehicle_state(
    position_ned_m=tuple(position_ned),
    velocity_ned_m_s=tuple(velocity_ned),
    attitude=attitude,
    angular_velocity_frd_rad_s=tuple(omega_body),
    acceleration_frd_m_s2=tuple(specific_force_body),
    timestamp_us=timestamp_us,
)
```

`create_sensor_suite_from_state()` 使用 canonical attitude 将配置中的 NED 磁场旋转到 FRD。Python、PX4 core 和 Proto 不再各自实现 quaternion normalization 或 Euler conversion。

## 与 runtime loop 组合

HIL input、模型、各类传感器和记录器应作为普通 `fly_ruler_std.runtime.loop` task 组合。模型 task 通常使用最高固定频率；controller、GPS 和 I/O 可以使用各自 rate。真实时间任务使用 `AsyncRealtimeLoop`，离线联调和回归使用 `SyncLoop`。

PX4 client 本身是同步生命周期对象，Rust 后台线程负责 MAVLink heartbeat 与接收。不要再为 client 单独创建 asyncio heartbeat task。

## Telemetry bridge

独立的 `Px4TelemetryClient` 与 CLI 可把真实 PX4 telemetry 转发到 FlyRuler Proto Web。姿态始终来自状态聚合器中最新有效的 `ATTITUDE_QUATERNION` 或 `ATTITUDE`，不属于 TOML scalar mapping；配置仍可选择其他 AircraftState 字段和任意 schema-first diagnostics。

相关接口见 [PX4 Python API](/api/px4-api)、[Proto Runtime API](/api/proto-api) 和 [runtime loop](/guide/runtime/loop)。
