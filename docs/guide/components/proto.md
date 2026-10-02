# proto：与可视化工具的实时桥接

`fly_ruler_proto` 是 FlyRuler 的 protobuf over UDP 桥接层。仿真进程把飞机状态、事件与遥测推给 UDP 服务端，控制台与 Godot 运行时插件从同一服务端读取数据并渲染。wire schema 定义在 `packages/fly_ruler_proto/core/proto/fly_ruler.proto`，各语言绑定共享这一份定义。

Python 侧的最小用法：

```python
from fly_ruler_proto_python import FlyRulerClient

with FlyRulerClient("127.0.0.1:18002", "F-16") as aircraft:
    print(aircraft.client_uuid, aircraft.aircraft_uuid)
```

## 能做什么

| 能力 | 入口 |
| --- | --- |
| 在 Python 里把仿真状态推到可视化端 | `fly_ruler_proto_python.FlyRulerClient` |
| 手工构造一条飞机状态 | `fly_ruler_proto_python.create_aircraft_state` |
| 描述一路遥测流的字段与类型 | `TelemetryStreamSchema`、`TelemetryField`、`TelemetryValueType` |
| 读取协议版本 | `PROTOCOL_VERSION`、`get_protocol_version` |
| 在 Godot 中直接消费数据 | `toolkit/fly-ruler-viz/addons/fly_ruler_proto/` 的 `FlyRulerRuntime` 节点 |
| 跑一个带 HTTP 控制台的服务端 | `just dev server`（`packages/fly_ruler_proto/justfile:28-29`） |

## 组成

| 部分 | 产物 | 说明 |
| --- | --- | --- |
| core | crate `fly_ruler_proto_core` | wire schema、传输、存储、回放与管理接口 |
| server | 二进制 `fly-ruler-server` | 把 core 装成可执行进程，可托管 Web 控制台 |
| Python 绑定 | 包 `fly_ruler_proto_python` | PyO3 扩展 `_core` 加薄封装 `client.py` |
| 控制台 | `web/dist` 静态资源 | Vue 单页应用，经管理接口读取会话与时间序列 |
| MSFS 桥接 | 二进制 `fly-ruler-msfs-bridge` | 把会话状态写进 MSFS 2024，在 Windows 与 Proton 上运行 |
| Godot 绑定 | GDExtension addon | 实验性，只在 Linux x86_64 上构建 |

## 章节导览

| 章节 | 内容 |
| --- | --- |
| [安装与快速开始](/guide/components/proto/01-install) | 编译扩展、起服务端、跑通第一个客户端 |
| [客户端连接](/guide/components/proto/02-client-connection) | 握手、心跳、会话 UUID、状态更新与事件 |
| [遥测与时间序列](/guide/components/proto/03-telemetry) | 登记遥测流、发布数据帧、按会话查询 |
| [回放与游标](/guide/components/proto/04-playback) | 历史会话回放与游标订阅 |
| [服务端与控制台](/guide/components/proto/05-server-and-console) | 服务端配置、管理接口、Web 控制台 |
| [MSFS 桥接使用](/guide/components/proto/06-msfs-bridge) | 交叉编译、配置与运行 AI 飞机 |
| [排障](/guide/components/proto/07-troubleshooting) | 常见报错与排查顺序 |

## 相关页面

- [proto 开发者手册](/dev/components/proto)：架构、wire schema、各绑定实现与扩展点
- [Python API 参考](/api/proto/)：`fly_ruler_proto_python` 的全部签名
- [用户手册首页](/guide/)：组件在整体架构中的位置
