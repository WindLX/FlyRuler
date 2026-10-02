# proto 实现：协议、传输与绑定

`fly_ruler_proto` 把一份 protobuf schema 编译成 Rust 类型，再由传输层与各语言绑定把同一套字段暴露给使用方。这页给出实现侧的关键约束与章节导览，架构分层、生成链路与各绑定的细节都在对应章节里。

## 不变式

- schema 单向同步：字段时刻先改 `packages/fly_ruler_proto/core/proto/fly_ruler.proto`，再由 `packages/fly_ruler_proto/core/build.rs` 的 prost 生成链路产出 Rust 类型；字段编号一旦发布不复用。
- 版本比较严格相等：`packages/fly_ruler_proto/core/src/lib.rs:34` 定义 `pub const PROTOCOL_VERSION: &str = "0.4.0";`，握手以相等判定，不匹配返回 `ErrorCode::PROTOCOL_VERSION_MISMATCH`。
- 握手窗口 1 秒：`packages/fly_ruler_proto/core/src/transport/client.rs:18` 的 `HANDSHAKE_TIMEOUT` 到期即 `TransportError::HandshakeTimeout`。
- 依赖方向单一：server、Python、Godot 与 MSFS 四个构件只依赖 core，core 不反向依赖任何绑定。
- 一架飞机一个生命周期：`AircraftClient` 构造即握手加 spawn，`close()` 先补发 `despawn` 再停心跳与后台任务。

## 章节导览

| 章节 | 内容 |
| --- | --- |
| [架构总览](/dev/components/proto/01-architecture) | workspace 成员、依赖方向、一条数据从 client 到控制台的路径 |
| [Python 绑定](/dev/components/proto/02-python-binding) | PyO3 注册面、数据模型转换与生命周期 |
| [控制台前端](/dev/components/proto/03-console-frontend) | 运行配置注入、接口层、状态管理与降采样 |
| [MSFS 绑定](/dev/components/proto/04-msfs-binding) | 帧模型、映射、平滑缓冲与 SimConnect 层 |
| [扩展与验证](/dev/components/proto/05-extending) | 改 schema、改传输、改绑定的动手路径 |
| [wire schema 与兼容规则](/dev/components/proto/advanced/wire-schema) | proto 事实源、生成链路、字段编号与兼容规则 |
| [UDP 会话与可靠性](/dev/components/proto/advanced/udp-session) | 握手、心跳、序号校验、会话过期与角色 |
| [存储与回放](/dev/components/proto/advanced/storage-playback) | parquet 会话存储、时间序列查询、回放与游标 |
| [管理服务与路由](/dev/components/proto/advanced/management-api) | 管理接口路由、WebSocket 推送与静态资源托管 |
| [内核分层与并发](/dev/components/proto/advanced/kernel-concurrency) | `KernelRuntime` 组装、任务与通道、存储与回放的并发边界 |
| [接口参考](/dev/components/proto/api) | Python 公开面与 Rust 公开模块清单 |

## 验证入口

| 命令 | 覆盖范围 |
| --- | --- |
| `just check` | 版本一致性加 Rust、Python、Web 三面检查（`packages/fly_ruler_proto/justfile:18`） |
| `just test` | `cargo test --workspace`、`pytest` 与前端测试（`packages/fly_ruler_proto/justfile:21`） |
| `just check-release` | `check`、`test` 加 `just msfs check` 与 `just msfs package`（`packages/fly_ruler_proto/justfile:69`） |
| `just pre-commit` | 依次执行 `fmt`、`check`、`test`（`packages/fly_ruler_proto/justfile:76`） |

## 相关页面

- [proto 用户手册](/guide/components/proto)：安装、使用范式与排障
- [Python API 参考](/api/proto/)：`fly_ruler_proto_python` 的逐条签名
- [开发者手册首页](/dev/)：分层、组件实现与验证入口
