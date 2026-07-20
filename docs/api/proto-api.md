# Proto Runtime API

`fly_ruler_proto` 的公开接口由 protobuf schema、UDP 输入通道、HTTP 管理 API 和 WebSocket 实时通道组成。它服务于实时状态流和会话回放，不参与 FlyRuler 模型编译。

如果目标是 PX4 SITL/HITL 的 MAVLink/HIL 消息交换，使用 [PX4 Python API](/api/px4-api)；实时曲线使用 Proto Web，已经落盘的 Recorder Parquet 使用 [Plot API](/api/plot-api)。

## Wire Schema

| 位置                                             | 说明                      |
| ------------------------------------------------ | ------------------------- |
| `packages/fly_ruler_proto/core/proto/fly_ruler.proto` | 唯一 protobuf wire schema |

Python 客户端、Godot 绑定、MSFS 2024 桥接器和内置服务器复用同一套消息定义。自定义事件通过 UDP 发送事件名与载荷，不需要为简单控制事件扩展 schema。

## Runtime Channels

| 通道      | 默认地址          | 说明                             |
| --------- | ----------------- | -------------------------------- |
| UDP       | `127.0.0.1:18002` | 接收飞机状态和事件               |
| HTTP      | `127.0.0.1:18003` | 健康检查、会话、查询、保存和加载 |
| WebSocket | `127.0.0.1:18003` | 实时推送状态、事件和回放位置     |

## Data Semantics

- `attitude` 是唯一权威姿态，wire 上使用 Hamilton scalar-first quaternion。Python 使用 `from_quaternion()`、`from_rotation_matrix()`、`from_euler()` 构造，分别接受 `[w, x, y, z]`、BODY-FRD→NED 的 row-major 3×3 matrix、单位为 rad 的 Z-Y-X `[roll, pitch, yaw]`；对应的 `quaternion`、`rotation_matrix`、`euler` 属性按需转换，Euler 不进入 `DerivedState`。
- `ControlSurfaceState` 承载标准舵面；`PropulsorState` 使用稳定 `propulsor_id`，并可用可选 `index` 映射 MSFS 1–4 槽位。油门统一为 `throttle_ratio`。
- 会话数据保存在内存时序 Store 中，可写出 Parquet。
- Server 不裁剪已经收到的 telemetry frame；ECharts 只对显示点做降采样。UDP 是 best-effort，因此严格数值回归仍应使用 Recorder Parquet。
- 查询和 seek 使用原始秒时间戳；Web 控制台以数据起点为零展示相对时间。
- 加载 Session 后会校验查询范围和飞机绑定，失效范围自动恢复为完整数据范围。
- 多机 Session 可在控制台 Inspector 中手动重新绑定曲线。

Proto Web 右侧 Inspector 的“绘图性能”可设置每条曲线最多显示 `100–20000` 个点。历史查询由 server 使用 LTTB 降采样，实时增量在合并后再次执行客户端 LTTB，因此浏览器缓存不会随仿真时长无限增长；该设置只影响查询与显示，server 保存的原始样本不受影响。

```python
import fly_ruler_proto_python as proto

state = proto.create_aircraft_state(
    attitude=proto.Attitude.from_quaternion((qw, qx, qy, qz)),
    derived=proto.DerivedState(lat, lon, altitude),
    control_surfaces=proto.ControlSurfaceState(elevator_rad=elevator),
    propulsors=[
        proto.PropulsorState(
            "engine.left",
            kind=proto.PropulsorKind.JET,
            throttle_ratio=throttle,
            index=1,
        )
    ],
)
```

## Schema-first Telemetry

`AircraftState` 只承载位置、姿态、空速、操纵面和 propulsor 等跨工具语义，不提供无 schema 的动态字段。模型内部量、控制器、传感器和 runtime 诊断通过独立 telemetry stream 发布。Schema 随 spawn 注册并在 aircraft 生命周期内保持不变，因此 Proto Web 可以在首帧到达前列出字段并保存 chart 配置。

```python
import fly_ruler_proto_python as proto

controller = proto.TelemetryStreamSchema(
    "controller",
    [
        proto.TelemetryField("controller.pitch.error", "Pitch error", "Pitch", "rad"),
        proto.TelemetryField(
            "controller.saturated",
            "Saturated",
            "Status",
            value_type=proto.TelemetryValueType.Bool,
        ),
    ],
    nominal_rate_hz=100.0,
)

with proto.FlyRulerClient(
    "127.0.0.1:18002",
    "GTM",
    telemetry_schemas=[controller],
    spawn_timestamp=0.0,
) as client:
    client.publish_telemetry("controller", (pitch_error, saturated), timestamp=t)
```

每个字段都是 `f64`、`i64` 或 `bool` 标量，frame 的值顺序必须与 schema 完全一致。向量和矩阵需要展开成稳定字段，例如 `sensor.imu.accel.x`。推荐命名空间为 `flight.*`、`actuator.<id>.*`、`propulsion.<id>.*`、`controller.*`、`sensor.<id>.*` 和 `runtime.*`。

## 启动示例

```bash
cd packages/fly_ruler_proto
just build-web
just run-server
```

Standalone server 默认读取当前工作目录的 `fly-ruler-server.toml`，也可用 `--config` 显式指定。配置 section 与 core 当前 runtime 对齐：

```toml
schema_version = 1

[transport]
udp_listen = "127.0.0.1:18002"
heartbeat_interval_secs = 5
heartbeat_timeout_secs = 15

[management]
enabled = true
listen = "127.0.0.1:18003"
data_root = "sessions"
web_root = "web/dist"
websocket_hz = 30.0

[playback]
default_speed = 1.0
min_speed = 0.1
max_speed = 16.0

[logging]
level = "info"
```

模板位于 `packages/fly_ruler_proto/server/fly-ruler-server.example.toml`。相对路径以启动目录为基准，CLI 参数优先于 TOML；例如 `just run-server --config ./deploy/server.toml --log-level debug`。`management.enabled = false` 或 `--no-http` 会保留 UDP runtime 并关闭 HTTP/WebSocket。

Proto 0.3 不兼容旧 workspace 中已经删除的 `engine_throttle` / `custom` selector。若 `/api/v1/workspace` 报告这类旧 selector，可先备份再重建开发工作区：`mv sessions/.fly-ruler/workspace.json sessions/.fly-ruler/workspace.pre-0.3.json`。Server 不会静默迁移旧 selector；新 workspace 应使用 `propulsor` 或 schema-first `telemetry`。

开发模式：

```bash
just dev-console
```

## 相关页面

- [fly_ruler_proto 开发](/dev/proto)
- [Graph HTTP API](/api/graph-api)
- [Plot HTTP API](/api/plot-api)
