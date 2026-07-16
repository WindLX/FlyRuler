# PX4 SDK

`fly_ruler_px4` 是 FlyRuler 面向 PX4 SITL/HITL 的 MAVLink/HIL 通信 SDK。它不是仿真应用：不内置模型、不提供 `fr_quad` / `fr_gtm` / `fr_f16` adapter，也不启动仿真 loop。用户自行搭建 FlyRuler 模型、控制映射、调度频率、Recorder 和安全策略，然后引入 `fly_ruler_px4` 与 PX4 交换消息。

## 生态位

FlyRuler 可以在 PX4 SITL/HITL 中承担“飞行动力学 + 传感器流”部分，类似 headless 外部模拟器。它不替代 Gazebo 的 3D 世界、碰撞、相机/LiDAR 和复杂场景仿真。

推荐分层：

```text
PX4 SITL/HITL
  ├─ HIL_ACTUATOR_CONTROLS ──▶ 用户仿真 loop
  │                              ├─ FlyRuler model.discrete_fn()
  │                              ├─ 控制量映射 / actuator 模型
  │                              ├─ 传感器合成
  │                              ├─ Recorder → Parquet / fly_ruler_plot
  │                              └─ proto telemetry → Proto Web
  └◀─ HIL_SENSOR / HIL_GPS ◀──── fly_ruler_px4
```

## 基本用法

```python
import time
import fly_ruler_px4 as px4

with px4.Px4HilClient("tcp:127.0.0.1:4560") as client:
    client.wait_heartbeat(timeout=5.0)

    state = my_model.initial_state()
    dt = 1.0 / 400.0

    while True:
        controls = client.recv_actuator_controls(blocking=False)
        u = my_control_mapping(controls)
        state = my_model.step(u, dt)

        vehicle = px4.create_vehicle_state(
            position_ned_m=tuple(state.position_ned_m),
            velocity_ned_m_s=tuple(state.velocity_ned_m_s),
            quat_wxyz=tuple(state.quat_wxyz),
            angular_velocity_frd_rad_s=tuple(state.omega_frd_rad_s),
            acceleration_frd_m_s2=tuple(state.accel_frd_m_s2),
            timestamp_us=int(time.time() * 1_000_000),
        )
        client.send_vehicle_state(vehicle)

        time.sleep(dt)
```

如果用户已经自己合成 PX4 sensor payload，可直接发送：

```python
sample = px4.create_sensor_sample(...)
client.send_sensor_sample(sample)
```

`create_sensor_sample_from_state()` 把 `quat_wxyz` 解释为 scalar-first body-to-NED quaternion，并在生成 `HIL_SENSOR` 前把配置中的 NED 磁场旋转到 FRD。

## Endpoint

支持三种 endpoint 字符串：

| 格式               | 说明              |
| ------------------ | ----------------- |
| `tcp:host:port`    | PX4 SITL TCP 连接 |
| `udp:host:port`    | UDP MAVLink 连接  |
| `serial:path:baud` | HITL 串口连接     |

## 与 runtime loop 集成

`fly_ruler_px4` 不提供 loop，但可以作为 `fly_ruler_std.runtime.loop` 的普通 task：

```python
from fly_ruler_std.runtime import (
    LoopTask,
    OverrunPolicy,
    SimulationContext,
    TaskMode,
    run_async_realtime,
)

ctx = SimulationContext(dt=1.0 / 400.0)
client = px4.Px4HilClient("tcp:127.0.0.1:4560")

async def recv_px4(ctx):
    ctx.data["controls"] = client.recv_actuator_controls(blocking=False)

def aircraft(ctx):
    ctx.state["u"] = my_control_mapping(ctx.data["controls"])
    x, xd, y, effects = model.discrete_fn(ctx.time, ctx.state["x"], ctx.state["xd"], ctx.state["u"], ctx.state["p"])
    ctx.state.update({"x": x, "xd": xd, "y": y, "effects": effects})

def send_px4(ctx):
    client.send_vehicle_state(my_vehicle_state_from_ctx(ctx))

tasks = [
    LoopTask("px4_recv", recv_px4, rate_hz=200, stage="input"),
    LoopTask("aircraft", aircraft, rate_hz=400, stage="dynamics"),
    LoopTask("px4_send", send_px4, rate_hz=100, stage="io", mode=TaskMode.BACKGROUND, overrun=OverrunPolicy.SKIP),
]

await run_async_realtime(ctx, tasks)
```

## fr_quad 完整链路示例

`models/fr_quad/examples/px4_hil.py` 组合了 native fr_quad、`AsyncRealtimeLoop`、PX4 HIL、Proto schema-first telemetry 和 Recorder。默认调度为 400 Hz 动力学、200 Hz HIL_SENSOR、10 Hz HIL_GPS、100 Hz Recorder 和 50 Hz Proto；前四路 actuator 使用 PX4 Quad-X 顺序：front-right、rear-left、front-left、rear-right。

```bash
cd models/fr_quad
just example-px4-hil --px4-endpoint tcp:127.0.0.1:4560
```

无 PX4/Proto 环境时可验证 native 模型和实时调度链路：

```bash
just example-px4-hil --dry-run
```

示例从 fr_quad 四点接触模型的静态预压位置启动。disarmed 或 actuator 超时时电机命令归零，但刚体和接触动力学继续推进，不再使用 freeze 代理。PX4 的 position/velocity/gyro/specific-force 来自 noisy `y`，Proto AircraftState 继续发布 clean truth；`--wind-north/--wind-east/--wind-down` 和 `--sensor-noise-seed` 可用于可复现场景。

## HITL 安全

HITL 时必须把安全策略放在用户 loop 中：

- 去除螺旋桨或断开危险执行机构。
- 确认 PX4 设置 `SYS_HITL=1`。
- armed/disarmed、failsafe、actuator clamp 和断联行为由用户显式处理。
- 先确认 PX4 正在接收模拟传感器，再允许进入 armed 测试。

## 相关页面

- [PX4 Python API](/api/px4-api)
- [PX4 SDK 开发](/dev/px4)
- [Simulation Loop](/guide/runtime/loop)
- [Recorder](/guide/runtime/recorder)
