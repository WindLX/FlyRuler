# fly_ruler_px4

`fly_ruler_px4` 是 Rust-backed PX4 MAVLink/HIL 与 FlyRuler Proto telemetry SDK。Rust core 拥有 transport、消息编解码、heartbeat、状态聚合、传感器合成、link metrics 和 telemetry bridge；PyO3 binding 与 Python wrapper 只暴露严格类型和同步生命周期。CLI 复用同一 core，不复制通信逻辑。

## 仓库结构

```text
packages/fly_ruler_px4/
├── core/             # MAVLink/HIL、状态、sensor、telemetry
├── bindings/python/  # PyO3 与 typed Python wrapper
├── cli/              # telemetry / diagnose 命令
└── examples/         # strict TOML 配置
```

## 姿态所有权

PX4 core 直接依赖 `fly_ruler_proto_core::Attitude`。`VehicleState` 必须携带合法 attitude；`StateAccumulator` 只保存一个 `Option<Attitude>` 和一个 target attitude，Euler/quaternion/matrix 均为派生视图。`ATTITUDE` 与 `ATTITUDE_QUATERNION` 使用 `time_boot_ms` 排序，同周期优先 quaternion。

Telemetry bridge 的 AircraftState attitude 固定从聚合状态生成。TOML `aircraft_fields` 不接受 `attitude.w/x/y/z` 或 `derived.roll/pitch/yaw`，避免四个分量跨消息拼装；原始 MAVLink 字段仍可作为普通 diagnostics telemetry。

Python 根包重新导出 `fly_ruler_proto_python.Attitude`。raw quaternion tuple 只存在于私有 PyO3 调用边界，模型和用户代码应显式使用 `Attitude.from_quaternion()` 或 `Attitude.from_rotation_matrix()`；前者接受 Hamilton scalar-first `[w, x, y, z]`，后者接受 BODY-FRD→NED 的 3×3 row-major matrix。

## 生命周期边界

- `Px4HilClient`：单连接、不自动重连；Rust 后台线程管理 GCS heartbeat，Python loop 只消费 actuator 和发送独立 sensor sample。
- `Px4TelemetryClient`：MAVLink 侧自动重连，Proto aircraft identity 保持稳定；断链时停止发布 stale state，关闭时 despawn。
- CLI：调用 telemetry client 或 finite-duration diagnose，不实现模型或仿真 loop。

SDK 不拥有 actuator mapping、FlyRuler model stepping、Recorder 或 HITL 安全状态机。它们应由 `fly_ruler_std.runtime.loop` 的用户 task 显式组合。

## 验证

```bash
cd packages/fly_ruler_px4
just check
just test
just pre-commit
```

真实 USB/TELEM HITL 属于人工环境验收，不进入默认 check；联调必须去桨并验证 arming、heartbeat timeout 与 PX4 failsafe。
