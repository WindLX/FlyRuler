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

返回 `SystemData` JSON，即由 `fly_ruler_core.serializers.dump_system_to_file()` 生成的系统拓扑数据。默认建议使用轻量 payload 输出，避免大插值表或大参数默认值阻塞前端。

**响应：**

```json
{
  "schema": "fly-ruler.system-ir",
  "name": "AircraftSystem",
  "blocks": {
    "PID": {
      "key": "PID",
      "type_id": "PIDController",
      "config": { "kp": 1.0 },
      "inputs": {
        "setpoint": { "name": "setpoint", "path": "Root.PID::setpoint", "dim": [1], "dtype": "Float", "kind": "input", "description": "", "unit": "" }
      },
      "outputs": {
        "control": { "name": "control", "path": "Root.PID::control", "dim": [1], "dtype": "Float", "kind": "output", "description": "", "unit": "" }
      },
      "states": {},
      "discrete_states": {},
      "params": {},
      "output_exprs": {},
      "dynamics": {},
      "next_step": {},
      "constraints": {},
      "effects": {}
    }
  },
  "connections": [
    { "src": "RefSource::output", "dst": "PID::setpoint" }
  ],
  "system_inputs": [],
  "system_outputs": [],
  "resources": {},
  "subsystems": []
}
```

### 响应字段说明

| 字段 | 类型 | 说明 |
| ---- | ---- | ---- |
| `schema` | string | 固定为 `"fly-ruler.system-ir"` |
| `name` | string | 系统名称 |
| `blocks` | `Record<string, BlockData>` | 按路径名索引的 Block 字典 |
| `blocks[].key` | string | Block 实例名 / 路径 |
| `blocks[].type_id` | string | Block 类名 |
| `blocks[].config` | object | Block 实例化配置参数 |
| `blocks[].inputs` / `outputs` / `states` / `discrete_states` / `params` | object | 顶层端口声明，键为端口名，值为 `PortDecl` |
| `blocks[].output_exprs` / `dynamics` / `next_step` / `constraints` / `effects` | object | 代码生成元数据；轻量 JSON 可省略完整表达式 |
| `connections` | object[] | 当前层级内部连接列表 |
| `connections[].src` | string | 源端口相对路径，格式 `owner::port_name` |
| `connections[].dst` | string | 目标端口相对路径 |
| `system_inputs` | object[] | 暴露输入端口列表，含 `signal_kind` 标记 |
| `system_outputs` | object[] | 暴露输出端口列表 |
| `resources` | object | 资源元数据（`Record<string, ResourceMeta>`），大 payload 以外置引用或摘要表示 |
| `subsystems` | object[] | 递归嵌套的子系统列表（当前实现恒为空） |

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
