# fly_ruler_px4

`fly_ruler_px4` 是 PX4 MAVLink/HIL 通信 SDK。它采用 Python-first API，风格接近 `fly_ruler_proto_python`：少量高层 client、明确数据类型、便捷构造函数和 context manager 生命周期管理。

## 定位

FlyRuler 在 PX4 生态中的合理位置是 headless dynamics/sensor simulator：

- 可以替代 Gazebo 的“动力学 + 传感器流”部分，用于 SITL/HITL 联调。
- 不替代 Gazebo 的 3D 世界、碰撞、视觉/激光雷达、复杂场景和机器人仿真能力。
- 不把模型 adapter、仿真 loop、调度频率、Recorder 或安全策略放进 SDK。

## 模块结构

```text
packages/fly_ruler_px4/
├── src/fly_ruler_px4/
│   ├── client.py        # Px4HilClient 高层 API
│   ├── transport/       # pymavlink transport 和 endpoint parser
│   ├── types.py         # ActuatorControls / VehicleState / SensorSample
│   ├── sensors.py       # baseline HIL sensor synthesis
│   └── frames.py        # 坐标和姿态辅助函数
└── tests/               # endpoint、client、sensor、frame、transport 单测
```

## 数据流

```text
PX4 SITL/HITL
  ├─ HIL_ACTUATOR_CONTROLS ──▶ MavlinkTransport.recv_actuator_controls()
  │                              ↓
  │                            用户控制映射
  │                              ↓
  │                            FlyRuler model.discrete_fn()
  │                              ↓
  │                            create_vehicle_state()
  │                              ↓
  └◀─ HIL_SENSOR / HIL_GPS ◀── Px4HilClient.send_vehicle_state()
```

SDK 不缓存模型状态，也不决定 PX4 控制输出如何映射到舵面、电机或油门。用户可以把 PX4 收发、模型推进、传感器合成、Recorder 和 Proto telemetry 都写成 `fly_ruler_std.runtime.loop` 的 `LoopTask`。

## SITL / HITL

- SITL：通常连接 PX4 simulator MAVLink endpoint，例如 `tcp:127.0.0.1:4560`。
- HITL：连接真实飞控的 serial/UDP endpoint，例如 `serial:/dev/ttyACM0:921600`。

HITL 安全策略不在 SDK 内部实现。用户 loop 必须处理：

- 未 armed 时 actuator 是否归零。
- 断联或 PX4 timeout 时是否停止发送有效 sensor sample。
- actuator clamp、failsafe、bench-only 限制。
- 去桨和 `SYS_HITL=1` 等硬件安全流程。

## 与其它组件关系

- `fly_ruler_core` / `fly_ruler_std`：声明、编译和推进模型。
- `fly_ruler_std.runtime.loop`：组织 PX4 I/O、控制器、模型、传感器、记录等多频率任务。
- `fly_ruler_plot`：读取 Recorder 的 Parquet 结果；实时状态曲线使用 schema-first Proto Web。
- `fly_ruler_proto`：面向通用外部状态流、会话回放和 MSFS/Godot 等绑定；PX4 SDK 面向 PX4 MAVLink/HIL。

## 开发检查

```bash
cd packages/fly_ruler_px4
uv sync --group dev
uv run ruff check .
uv run mypy
uv run pytest
```

或：

```bash
just pre-commit
```

## 相关页面

- [PX4 SDK](/guide/px4)
- [PX4 Python API](/api/px4-api)
- [Simulation Loop](/guide/runtime/loop)
