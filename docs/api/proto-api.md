# Proto Runtime API

`fly_ruler_proto` 的公开接口由 protobuf schema、UDP 输入通道、HTTP 管理 API 和 WebSocket 实时通道组成。它服务于实时状态流和会话回放，不参与 FlyRuler 模型编译。

如果目标是 PX4 SITL/HITL 的 MAVLink/HIL 消息交换，使用 [PX4 Python API](/api/px4-api)；如果目标是查看 FlyRuler 模型仿真曲线，使用 [Plot API](/api/plot-api)。

## Wire Schema

| 位置                                             | 说明                      |
| ------------------------------------------------ | ------------------------- |
| `packages/fly_ruler_proto/proto/fly_ruler.proto` | 唯一 protobuf wire schema |

Python 客户端、Godot 绑定、MSFS 2024 桥接器和内置服务器复用同一套消息定义。自定义事件通过 UDP 发送事件名与载荷，不需要为简单控制事件扩展 schema。

## Runtime Channels

| 通道      | 默认地址          | 说明                             |
| --------- | ----------------- | -------------------------------- |
| UDP       | `127.0.0.1:18002` | 接收飞机状态和事件               |
| HTTP      | `127.0.0.1:18003` | 健康检查、会话、查询、保存和加载 |
| WebSocket | `127.0.0.1:18003` | 实时推送状态、事件和回放位置     |

## Data Semantics

- 会话数据保存在内存时序 Store 中，可写出 Parquet。
- 查询和 seek 使用原始秒时间戳；Web 控制台以数据起点为零展示相对时间。
- 加载 Session 后会校验查询范围和飞机绑定，失效范围自动恢复为完整数据范围。
- 多机 Session 可在控制台 Inspector 中手动重新绑定曲线。

## 启动示例

```bash
cd packages/fly_ruler_proto
just build-web
just run-server
```

开发模式：

```bash
just dev-console
```

## 相关页面

- [fly_ruler_proto 开发](/dev/proto)
- [Graph HTTP API](/api/graph-api)
- [Plot HTTP API](/api/plot-api)
