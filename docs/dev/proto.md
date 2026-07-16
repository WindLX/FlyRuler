# fly_ruler_proto

`fly_ruler_proto` 是 FlyRuler 的协议运行时与时序数据中间件。它以 protobuf/UDP 接收飞行器状态，在内存中维护可持久化的时序数据，并通过 HTTP、WebSocket 和内置 Web 控制台提供实时监控、历史曲线、事件导航、会话保存和回放。

## 组件定位

| 目录               | 职责                                                   |
| ------------------ | ------------------------------------------------------ |
| `proto/`           | 唯一 protobuf wire schema                              |
| `core/`            | UDP 会话、时序 Store、Parquet 持久化、回放和管理 API   |
| `server/`          | 独立 `fly-ruler-server` daemon，托管 API 与 Web 控制台 |
| `web/`             | Vue 3 + Tailwind + Pinia + ECharts 管理台              |
| `bindings/python/` | 仿真与控制程序使用的 Python 客户端                     |
| `bindings/godot/`  | Godot 4 GDExtension，用于可视化集成                    |
| `bindings/msfs/`   | MSFS 2024 SimConnect 桥接器                            |

## 默认服务

| 通道      | 默认地址          | 说明                         |
| --------- | ----------------- | ---------------------------- |
| UDP       | `127.0.0.1:18002` | 飞行器状态和事件输入         |
| HTTP / WS | `127.0.0.1:18003` | 管理 API、WebSocket 和控制台 |

`fly_ruler_proto` 可以不依赖 MSFS 独立运行；MSFS 桥接器只是其中一个绑定。

Standalone server 与 MSFS bridge 都支持外部 TOML 和 CLI 覆盖。server 的 `transport/management/playback/logging` 配置会完整转换为 core `RuntimeConfig`，而不是只配置监听地址；默认文件名为 `fly-ruler-server.toml`，模板在 `server/fly-ruler-server.example.toml`。

## 开发命令

```bash
cd packages/fly_ruler_proto
just setup
just check
just test
just build-web
just run-server
```

MSFS 2024 桥接器：

```bash
just build-msfs
just package-msfs
```

## 与其他组件的关系

- `fly_ruler_core` / `fly_ruler_std` 负责模型声明、编译和仿真推进。
- `fly_ruler_plot` 只读取 Recorder 产生的 Parquet 结果做离线分析。
- `fly_ruler_proto` 面向 schema-first 实时遥测、状态流、会话回放和外部可视化 / 仿真器桥接。
- `fly_ruler_px4` 面向 PX4 MAVLink/HIL 消息边界；proto 面向通用状态流和 MSFS/Godot 等外部绑定。

## 相关页面

- [Proto Runtime API](/api/proto-api)
- [系统架构](/dev/architecture)
- [Plot 开发](/dev/plot-dev)
