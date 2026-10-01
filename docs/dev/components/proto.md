# proto 实现：协议、传输与绑定

`fly_ruler_proto` 把一份 protobuf schema 编译成 Rust 类型，再由传输层与各语言绑定把同一套字段暴露给使用方。这页说明 schema、传输、绑定与服务端进程之间的关系，以及改协议、改传输、改绑定时要动的位置和要跑的验证。

## 架构原理

```mermaid
flowchart LR
    proto["core/proto/fly_ruler.proto<br/>wire schema 唯一事实源"]
    core["fly_ruler_proto_core<br/>prost 生成 + UDP 传输 + 内核"]
    py["bindings/python<br/>PyO3 扩展"]
    godot["bindings/godot<br/>GDExtension"]
    msfs["bindings/msfs<br/>SimConnect 桥"]
    server["server<br/>UDP + HTTP/WebSocket 进程"]
    web["web<br/>Vue 控制台"]
    proto --> core
    core --> py
    core --> godot
    core --> msfs
    core --> server
    server --> web
```

**schema 层** 是 `packages/fly_ruler_proto/core/proto/fly_ruler.proto`，定义消息、字段编号与枚举，包括 `AircraftState`、`AircraftCommandInfo`、`Request`、`Response`、`ErrorCode` 与游标流相关的 `CursorFrame`、`CursorEventBatch`、`CursorChunk`。`packages/fly_ruler_proto/core/build.rs` 在构建期用 vendored protoc 与 prost 生成 Rust 类型，`packages/fly_ruler_proto/core/src/pb.rs` 引入生成代码。

**传输层** 在 `packages/fly_ruler_proto/core/src/transport.rs` 下分两个文件：`packages/fly_ruler_proto/core/src/transport/client.rs` 提供 `Client` 与面向单架飞机的 `AircraftClient`，`packages/fly_ruler_proto/core/src/transport/server.rs` 提供 `Server` 与会自管握手、心跳 ACK 的 `ServerRuntime`。会话、序号校验与过期判定都在这一层。

**绑定层** 各自独立：Python 走 `packages/fly_ruler_proto/bindings/python/src/client.rs` 的 PyO3 封装，在其上叠一层纯 Python 的 `packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/client.py`；Godot 走 `packages/fly_ruler_proto/bindings/godot/src/` 的 GDExtension，运行时节点不经过 Python；MSFS 走 `packages/fly_ruler_proto/bindings/msfs/src/` 的 SimConnect 桥。

**进程层** 是 `packages/fly_ruler_proto/server/src/main.rs`，它组合 `KernelRuntime` 与 `TimeSeriesStore`，同时监听 UDP 与管理面 HTTP/WebSocket，`packages/fly_ruler_proto/web/` 是配套的 Vue 控制台。

### 语义边界

- **schema 单向同步**：字段时刻先改 `core/proto/fly_ruler.proto`，再重新生成各绑定；生成的 Rust 代码与绑定胶水都不可手改，字段编号一旦发布不复用。
- **版本比较是严格相等**：`packages/fly_ruler_proto/core/src/lib.rs:34` 定义 `pub const PROTOCOL_VERSION: &str = "0.4.0";`，服务端以 `hs.version == PROTOCOL_VERSION` 判定握手，不做范围匹配或向后兼容；不匹配返回 `ErrorCode::PROTOCOL_VERSION_MISMATCH` 与消息 `"protocol version mismatch"`。
- **握手窗口 1 秒**：`packages/fly_ruler_proto/core/src/transport/client.rs` 的 `HANDSHAKE_TIMEOUT` 为 1 秒，窗口内收不到肯定 ACK 即 `TransportError::HandshakeTimeout`，收到错误响应转成 `TransportError::HandshakeRejected`。
- **UDP 会话是 best-effort**：状态更新不回传结果，会话按单调时钟的 `last_seen_at.elapsed()` 判定过期，按 `client_uuid` 去重；同 UUID 从新地址出现会替换旧地址。
- **角色决定可用命令**：`AircraftEvent` 只接受按 `Producer` 角色握手的会话；游标订阅要求 `CursorSubscriber` 角色，`CursorEventAck` 的序号必须严格连续，跳号即拒绝。
- **一架飞机一个生命周期**：`AircraftClient` 构造即握手加 spawn，`close()` 先补发 `despawn(reason: Some("client_close"))` 再停心跳与后台任务；`core/` 不承担 UI 回放、渲染插值与模型绑定。

## 公开接口

Python 侧的公开面是 14 个名字，详细签名见 [Python API 参考](../../api/proto/index.md) 与 [客户端参考](../../api/proto/client.md)。

| 分组 | 代表名字 | 说明 |
| --- | --- | --- |
| Python 高层 | `FlyRulerClient`、`create_aircraft_state` | 一架飞机的连接、状态、事件、遥测、关闭 |
| Python 数据模型 | `AircraftState`、`DerivedState`、`Attitude`、`Vector3`、`ControlSurfaceState`、`PropulsorState`、`PropulsorKind` | 与 schema 对应的构造类型 |
| Python 遥测 | `TelemetryStreamSchema`、`TelemetryField`、`TelemetryValueType` | 描述遥测流的字段顺序与取值类型 |
| Python 版本 | `PROTOCOL_VERSION`、`get_protocol_version` | 协议版本常量与读取函数 |
| Rust 客户端 | `Client`、`AircraftClient`、`CursorClient` | UDP 传输、飞机生命周期与游标订阅 |
| Rust 服务端 | `Server`、`ServerRuntime`、`Session`、`SessionHandle`、`ServerPublisherHandle` | 会话管理、推送句柄与运行时循环 |
| Rust 内核 | `KernelRuntime`、`TimeSeriesStore`、`PlaybackController`、`Attitude` | 运行时组合、时序存储与回放 |
| Godot | `FlyRulerRuntime`、`FlyRulerRuntimeConfig` | GDExtension 节点与配置资源 |
| 服务端进程 | `fly-ruler-server` | UDP 加管理面 HTTP/WebSocket 的守护进程 |

低层 `PyClient` 是 `client.py` 的实现细节，没有出现在 `fly_ruler_proto_python.__all__` 里。

## 扩展点

| 改动目标与源码位置 | 首先验证 |
| --- | --- |
| 协议字段与枚举：`packages/fly_ruler_proto/core/proto/fly_ruler.proto` | 重新构建后跑 `just test-rust`；同步 Python、Godot、MSFS 三侧字段映射 |
| 协议版本号：`packages/fly_ruler_proto/core/src/lib.rs` 与 `packages/fly_ruler_proto/bindings/python/pyproject.toml` | 用 `just set-version VERSION` 调 `packages/fly_ruler_proto/scripts/update_version.py` 一次改齐 Rust、协议、Python、Web 与锁文件；两侧版本必须同值，不匹配时握手返回 `PROTOCOL_VERSION_MISMATCH` |
| 握手、心跳与 ACK 语义：`packages/fly_ruler_proto/core/src/transport/server.rs`、`packages/fly_ruler_proto/core/src/transport/client.rs` | `just test-rust`；新增拒绝分支或改序号规则时补协议回归 |
| 默认地址与超时：`packages/fly_ruler_proto/core/src/config.rs` | 与 `packages/fly_ruler_proto/server/fly-ruler-server.example.toml` 的示例值保持一致 |
| Python 绑定：`packages/fly_ruler_proto/bindings/python/src/client.rs`、`packages/fly_ruler_proto/bindings/python/src/fly_ruler_proto_python/client.py` | `just test-python`；确认 `close()` 幂等与上下文管理器清理语义不变 |
| Godot 绑定：`packages/fly_ruler_proto/bindings/godot/src/` 与 `packages/fly_ruler_proto/bindings/godot/scripts/install_addon.sh` | 重新打包 addon 后在 Godot 工程里加载 `toolkit/fly-ruler-viz/addons/fly_ruler_proto/` 验证 |
| MSFS 绑定：`packages/fly_ruler_proto/bindings/msfs/src/` | `just check-msfs` 需要 Windows 与 SimConnect 环境，显式执行 |
| Web 控制台：`packages/fly_ruler_proto/web/src/` | `just check-web` 与 `just test-web` |

协议字段变化要一次改到位：schema、生成代码、四侧绑定与协议回归测试属于同一个改动。

## 验证

以下命令在 `packages/fly_ruler_proto/` 下执行。

| 命令 | 覆盖范围 |
| --- | --- |
| `just check-rust` | 格式检查加 `cargo clippy --workspace --all-targets --all-features -- -D warnings` |
| `just test-rust` | `cargo test --workspace`，含 `packages/fly_ruler_proto/core/tests/integration_core_flow.rs` 的协议流程回归 |
| `just check-python` | ruff 格式检查、`ruff check` 与 `compileall`，覆盖 `src`、`tests`、`examples` |
| `just test-python` | 先 `maturin develop` 再跑 `pytest tests/`，即 `packages/fly_ruler_proto/bindings/python/tests/test_core.py` |
| `just check-web`、`just test-web` | Web 控制台的类型检查、lint 与前端测试 |
| `just check`、`just test`、`just pre-commit` | 子模块完整门禁，`pre-commit` 依次执行 `fmt check test` |
| `just check-msfs`、`just build-msfs`、`just package-msfs` | MSFS 与 Windows 专用构建，需显式执行 |

主仓入口 `just check-proto` 与 `just test-proto` 分别转发到该子模块的 `just check` 与 `just test`。

## 相关页面

- [proto 组件](../../guide/components/proto.md)：安装、使用范式与排障
- [Python API 参考](../../api/proto/index.md)：`fly_ruler_proto_python` 的逐条签名
- [开发者手册](../index.md)：分层、组件实现与验证入口
