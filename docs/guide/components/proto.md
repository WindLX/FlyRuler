# proto：用 Python 控制飞机，在控制台里看数据

`fly_ruler_proto` 让一段程序成为飞机状态的来源。程序按固定频率把位置、姿态、操纵面与发动机推力推给协议服务端，服务端据此记录整段会话、把数据实时转发给 Web 控制台，并可以经 MSFS 桥接写回 Microsoft Flight Simulator 2024，让游戏里的飞机跟着动。数据源通常写成 Python 脚本，也可以换成任何说同一套 UDP 协议的程序。

面向 MSFS 的路径最短：启动桥接进程，它本身就是协议服务端并自带 Web 控制台；再跑一个 Python 脚本，游戏里的飞机就开始跟随。

```python
from fly_ruler_proto_python import FlyRulerClient

with FlyRulerClient("127.0.0.1:18002", "F-16") as aircraft:
    print(aircraft.client_uuid, aircraft.aircraft_uuid)
```

## 三条使用路径

| 想做的事 | 需要什么 | 走哪几章 |
| --- | --- | --- |
| 让 MSFS 里的飞机跟随 Python 状态 | MSFS 2024（Windows 原生或 Linux 上的 Proton）加桥接进程 | [安装与准备](/guide/components/proto/01-install) → [五分钟跑通](/guide/components/proto/02-quickstart) → [用 client 控制飞行](/guide/components/proto/04-control) |
| 手里只有仿真数据，想看清曲线 | 独立服务端，不必安装 MSFS | [独立服务端](/guide/components/proto/08-standalone-server) → [遥测与图表](/guide/components/proto/05-telemetry) |
| 复盘一段跑过的飞行 | 会话文件与控制台 | [控制台使用](/guide/components/proto/03-console) → [会话与回放](/guide/components/proto/06-sessions) |

## 能做什么

| 能力 | 入口 |
| --- | --- |
| 在 Python 里推飞机状态 | `fly_ruler_proto_python.FlyRulerClient` |
| 把状态写进 MSFS 2024 | 二进制 `fly-ruler-msfs-bridge`，发布于 `fly-ruler-msfs-windows-x86_64.zip` |
| 在浏览器里看曲线、事件与会话 | 服务端托管的 Web 控制台 |
| 手工构造一条飞机状态 | `fly_ruler_proto_python.create_aircraft_state` |
| 描述一路遥测流的字段与类型 | `TelemetryStreamSchema`、`TelemetryField`、`TelemetryValueType` |
| 读取协议版本 | `PROTOCOL_VERSION`、`get_protocol_version` |
| 在 Godot 中直接消费数据 | `toolkit/fly-ruler-viz/addons/fly_ruler_proto/` 的 `FlyRulerRuntime` 节点 |
| 起一个带控制台的服务端 | `just dev server`（`packages/fly_ruler_proto/justfile:32-33`） |

## 组成

| 部分 | 产物 | 说明 |
| --- | --- | --- |
| MSFS 桥接 | 二进制 `fly-ruler-msfs-bridge` | 把会话状态写进 MSFS 2024，在 Windows 与 Proton 上运行，内置协议服务端与控制台 |
| server | 二进制 `fly-ruler-server` | 把 core 装成可执行进程，可托管 Web 控制台，无 MSFS 时也能用 |
| core | crate `fly_ruler_proto_core` | wire schema、传输、存储、回放与管理接口 |
| Python 绑定 | 包 `fly_ruler_proto_python` | PyO3 扩展 `_core` 加薄封装 `client.py` |
| 控制台 | `web/dist` 静态资源 | Vue 单页应用，经管理接口读取会话与时间序列 |
| Godot 绑定 | GDExtension addon | 实验性，只在 Linux x86_64 上构建 |

## 章节导览

| 章节 | 内容 |
| --- | --- |
| [安装与准备](/guide/components/proto/01-install) | 两条安装路径：取 MSFS 桥接产物，或用 uv 装 Python 客户端与独立服务端 |
| [五分钟跑通](/guide/components/proto/02-quickstart) | 起桥接、跑 `02_control_msfs.py`、在控制台里确认飞机在动 |
| [控制台使用](/guide/components/proto/03-console) | 四象限界面、字段目录、会话列表、图表检查器与时间轴 |
| [用 client 控制飞行](/guide/components/proto/04-control) | 状态更新频率、姿态与操纵面、事件、多架飞机 |
| [遥测与图表](/guide/components/proto/05-telemetry) | 登记遥测流、发布数据帧、在图表里画出来 |
| [会话与回放](/guide/components/proto/06-sessions) | 会话文件、回放、逐帧与逐事件步进 |
| [排障](/guide/components/proto/07-troubleshooting) | 常见报错与排查顺序 |
| [独立服务端](/guide/components/proto/08-standalone-server) | 没有 MSFS 时的 `fly-ruler-server`、数据目录与端口 |

## 相关页面

- [proto 开发者手册](/dev/components/proto)：架构、各绑定实现与高级专题
- [Python API 参考](/api/proto/)：`fly_ruler_proto_python` 的全部签名
- [用户手册首页](/guide/)：组件在整体架构中的位置
