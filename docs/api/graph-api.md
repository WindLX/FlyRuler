# Graph HTTP API

`fly_ruler_graph` 提供的本地 HTTP API。默认运行在 `http://127.0.0.1:18001`。

## `GET /api/health`

健康检查，返回服务状态和当前加载的系统文件路径。

**响应：**

```json
{
  "status": "ok",
  "file": "/path/to/system.json"
}
```

## `GET /api/system`

返回完整的 `SystemData` JSON，即由 `fly_ruler_core.serializers.dump_system_to_file()` 生成的系统拓扑数据。

**响应：**

```json
{
  "name": "AircraftSystem",
  "blocks": [
    {
      "name": "PID",
      "type_id": "PIDController",
      "config": { "kp": 1.0 },
      "interface": {
        "inputs": {
          "setpoint": { "name": "setpoint", "dim": [1], "dtype": "Float", "description": "", "unit": "" }
        },
        "outputs": {
          "control": { "name": "control", "dim": [1], "dtype": "Float", "description": "", "unit": "" }
        },
        "states": {},
        "discrete_states": {},
        "params": {}
      }
    }
  ],
  "subsystems": [],
  "connections": [
    { "src": "RefSource::output", "dst": "PID::setpoint" }
  ],
  "exposed_inputs": [],
  "exposed_outputs": [],
  "interface_aliases": [
    { "name": "attitude", "port_paths": ["IMU::quat", "IMU::omega"] }
  ]
}
```

### 响应字段说明

| 字段 | 类型 | 说明 |
| ---- | ---- | ---- |
| `name` | string | 系统名称 |
| `blocks` | object[] | 当前层级的 Block 列表 |
| `blocks[].name` | string | Block 实例名称 |
| `blocks[].type_id` | string | Block 类名 |
| `blocks[].config` | object | Block 实例化配置参数 |
| `blocks[path].interface` | object | `BlockInterface` 端口元数据，按类别分组（inputs / outputs / states / discrete_states / params） |
| `subsystems` | object[] | 递归嵌套的子系统列表，结构与顶层相同 |
| `connections` | object[] | 当前层级内部连接列表 |
| `connections[].src` | string | 源端口相对路径，格式 `owner::port_name` |
| `connections[].dst` | string | 目标端口相对路径 |
| `exposed_inputs` | object[] | 暴露输入端口列表，含 `target_port_path` 指向内部目标端口 |
| `exposed_outputs` | object[] | 暴露输出端口列表 |
| `interface_aliases` | object[] | `SystemInterface.alias()` 定义的语义变量组 |
| `interface_aliases[].name` | string | 别名名称 |
| `interface_aliases[].port_paths` | string[] | 该别名绑定的端口路径列表 |

### 端口路径规则

- System / Subsystem / Block 之间用 `.` 连接
- Port 与其所属 Block 用 `::` 连接
- 所有路径均为相对于当前系统的相对路径

示例：
- `"Controller.LQR::y"` — Controller 子系统下 LQR Block 的 y 输出
- `"rigid_body::quat_out"` — 当前系统下 rigid_body Block 的 quat_out 输出

## 相关页面

- [Graph 工具 (用户手册)](/guide/graph)
- [Graph 开发](/dev/graph-dev)
- [Plot HTTP API](/api/plot-api)
