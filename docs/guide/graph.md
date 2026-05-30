# Graph 工具

`fly_ruler_graph` 是系统拓扑可视化编辑器，用于浏览和检查由 `fly_ruler_core` 构建的分层 System 模型。它将 `dump_system_to_file()` 生成的 JSON 文件渲染为交互式节点图，支持层级导航、端口检查和接口别名展示。

## 快速安装

```bash
cd toolkit/fly_ruler_graph

# 1. 编译二进制
pnpm build               # 构建前端 dist/
deno task compile        # 编译 → bin/fr-graph

# 2. 安装到系统 PATH
bash scripts/install.sh

# 卸载
bash scripts/install.sh --uninstall
```

## 启动

### 快速启动（单文件 CLI）

```bash
cd toolkit/fly_ruler_graph
pnpm build                        # 构建前端
deno task compile                 # 编译为单文件
./bin/fr-graph serve --file ./test_data/test_system.json
```

### 开发模式（前端 HMR + 后端 API）

需要同时启动前后端：

```bash
# 终端1：启动 Deno 后端
deno task dev serve --file test_data/test_system.json

# 终端2：启动 Vite 前端（自动代理 /api → 后端）
pnpm dev
```

浏览器打开 `http://localhost:5173`。

### CLI 命令

| 命令                | 说明                 |
| ------------------- | -------------------- |
| `fr-graph serve`    | 启动服务（默认命令） |
| `fr-graph --version` | 显示版本号           |
| `fr-graph --help`   | 显示帮助信息         |

### serve 参数

| 参数     | 默认值      | 说明             |
| -------- | ----------- | ---------------- |
| `--file` | (必填)      | 系统 JSON 文件路径 |
| `--host` | `127.0.0.1` | 监听地址         |
| `--port` | `18001`     | 监听端口         |

## 基本操作

### 界面布局

启动后界面分为三个区域：

- **左侧概览栏**：当前层级的系统名称、统计信息（Blocks / Subsystems / Connections）、暴露端口列表、接口别名和子系统/Block 清单
- **中央画布**：Vue Flow 交互式节点图，展示 Block、Subsystem 和暴露端口节点，通过 dagre 自动布局
- **右侧检查器**：选中节点的详细信息，根据节点类型（Block / Subsystem / 暴露端口）展示不同内容

### 拓扑浏览

1. **查看系统概览**：左侧栏显示当前层级的全部 Block 和 Subsystem 列表，点击可选中
2. **进入子系统**：双击画布中的 Subsystem 节点或左侧列表中的子系统行，进入子层级
3. **返回上级**：使用左上角的"返回上级"按钮或顶部面包屑导航，回到父系统
4. **选中节点**：单击节点在右侧检查器查看详细信息

### 检查器详情

- **Block**：展示 name、type_id、配置参数、全部端口（inputs / outputs / states / discrete_states / params），含 dtype、dim、描述和单位
- **Subsystem**：展示内部 Block 和 Subsystem 数量、连接数、暴露端口、接口别名和连接详情
- **暴露端口**：展示信号元数据（dtype、dim、unit、description）和目标端口路径

### 接口别名

系统拓扑中通过 `SystemInterface.alias()` 定义的语义变量组在左侧概览栏和右侧检查器中均以"接口别名"区块展示：

- 别名名称：用户定义的语义名（如 `navigation`、`control_law`）
- 端口路径：该别名绑定的所有端口路径列表（如 `FlightDynamics::pos_ned`、`FlightDynamics::quat`）

## 数据格式

系统 JSON 由 `fly_ruler_core.serializers.dump_system_to_file()` 生成，采用递归树形结构：

```json
{
  "name": "AircraftSystem",
  "blocks": [
    {
      "name": "PID",
      "type_id": "PIDController",
      "config": { "kp": 1.0, "ki": 0.1 },
      "definition": {
        "inputs": {
          "setpoint": { "name": "setpoint", "dim": [1], "dtype": "Float", "description": "目标值", "unit": "" }
        },
        "outputs": {
          "control": { "name": "control", "dim": [1], "dtype": "Float", "description": "控制输出", "unit": "" }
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

| 字段 | 说明 |
| ---- | ---- |
| `name` | 系统名称 |
| `blocks` | Block 列表，含 `type_id`、`config` 和完整 `definition`（端口按类别分组） |
| `subsystems` | 递归嵌套的子系统列表 |
| `connections` | 内部连接列表，路径格式 `owner::port_name` |
| `exposed_inputs` | 暴露输入端口，含 `target_port_path` 指向内部真实端口 |
| `exposed_outputs` | 暴露输出端口 |
| `interface_aliases` | 接口别名，`port_paths` 为相对路径的端口列表 |

- `definition` 直接来自 `BlockDefinition.model_dump()`，按类别组织端口（inputs / outputs / states / discrete_states / params）
- 连接和别名路径使用相对路径（相对于当前系统层级）
- 层级导航通过递归 `subsystems` 实现

## 技术栈

- 后端：Deno + Hono + TypeScript
- CLI 框架：Cliffy
- 前端：Vue 3 (Composition API + `<script setup>`) + Pinia + Vue Flow（dagre 自动布局）
- 样式：Tailwind CSS 4（暗色/亮色主题）
- 打包：`deno compile` 单文件 CLI，无需运行时依赖

## 相关页面

- [系统搭建](/guide/system-building) — 如何构建 System 拓扑并导出 JSON
- [Plot 工具](/guide/plot) — 仿真结果数据可视化
- [Graph 开发](/dev/graph-dev) — 架构概览与扩展指南
