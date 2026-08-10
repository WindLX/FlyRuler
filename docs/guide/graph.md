# Graph 工具

`fly_ruler_graph` 是系统拓扑可视化浏览器，用于检查由 `fly_ruler_core` 编译的分层 System 模型。它从 artifact manifest 定位并校验轻量 `system_ir.json`，支持层级导航、端口检查、接口别名、表达式 mini 节点和分层自动布局。

## 快速安装

```bash
cd toolkit/fly_ruler_graph
just setup
just build               # 构建前端 dist/ 后编译 bin/fr-graph

# 2. 安装到系统 PATH
bash scripts/install.sh

# 卸载
bash scripts/install.sh --uninstall
```

## 启动

### 快速启动（单文件 CLI）

```bash
cd toolkit/fly_ruler_graph
just build
./bin/fr-graph serve --artifact ./test_data/artifact
```

### 开发模式（前端 HMR + 后端 API）

需要同时启动前后端：

```bash
# 终端1：启动 Deno 后端
just dev-server serve --artifact test_data/artifact

# 终端2：启动 Vite 前端（自动代理 /api → 后端）
just dev-web
```

浏览器打开 `http://localhost:5173`。

### CLI 命令

| 命令                 | 说明                 |
| -------------------- | -------------------- |
| `fr-graph serve`     | 启动服务（默认命令） |
| `fr-graph --version` | 显示版本号           |
| `fr-graph --help`    | 显示帮助信息         |

### serve 参数

| 参数         | 默认值      | 说明                               |
| ------------ | ----------- | ---------------------------------- |
| `--artifact` | (必填)      | FlyRuler artifact 或 manifest 路径 |
| `--host`     | `127.0.0.1` | 监听地址                           |
| `--port`     | `18001`     | 监听端口                           |

## 基本操作

### 界面布局

启动后界面分为三个区域：

- **左侧概览栏**：当前层级的系统名称、统计信息（Blocks / Subsystems / Connections）、暴露端口列表、接口别名和子系统/Block 清单
- **中央画布**：Vue Flow 交互式节点图，展示 Block、Subsystem、表达式 mini 节点和暴露端口节点，通过分层 dagre 自动布局
- **右侧检查器**：选中节点的详细信息，根据节点类型（Block / Subsystem / 暴露端口）展示不同内容

### 拓扑浏览

1. **查看系统概览**：左侧栏显示当前层级的全部 Block 和 Subsystem 列表，点击可选中
2. **选中节点**：单击节点在右侧检查器查看详细信息
3. **进入子系统**：双击 Subsystem 节点进入内部层级，使用面包屑返回上级
4. **表达式与 Jacobian 节点**：表达式默认显示为 `expr` mini node，System derivative query 显示为 `JAC` mini node；JAC 的两条输入边分别表示 derivative target 与 operating-point wrt 依赖，打开“展开表达式节点”后可查看完整 Block metadata
5. **主题切换**：支持暗色/亮色主题，设置持久化到 localStorage

自动布局会把系统输入固定在左侧紧凑列，系统输出固定在右侧紧凑列，中间只让语义 Block、Subsystem 和表达式节点参与 dagre 排布。

### 检查器详情

- **Block**：展示 name、type_id、配置参数、全部端口（inputs / outputs / states / discrete_states / params），含 dtype、dim、描述、单位、manifold 和 representation
- **Subsystem**：展示内部 Block 和 Subsystem 数量、连接数、暴露端口、接口别名和连接详情
- **暴露端口**：展示信号元数据（dtype、dim、unit、description）和目标端口路径

### 接口别名

系统拓扑中通过 `SystemInterface.alias()` 定义的语义变量组在左侧概览栏和右侧检查器中均以"接口别名"区块展示：

- 别名名称：用户定义的语义名（如 `navigation`、`control_law`）
- 端口路径：该别名绑定的所有端口路径列表（如 `FlightDynamics::pos_ned`、`FlightDynamics::quat`）

## 数据格式

`system_ir.json` 由 core 内部 artifact store 生成，采用递归树形结构；Graph 必须从 artifact 入口加载，而不直接接受该 JSON：

```json
{
  "name": "AircraftSystem",
  "blocks": {
    "PID": {
      "name": "PID",
      "type_id": "PIDController",
      "config": { "kp": 1.0, "ki": 0.1 },
      "inputs": {
        "setpoint": {
          "name": "setpoint",
          "dim": [1],
          "dtype": "Float",
          "description": "目标值",
          "unit": ""
        }
      },
      "outputs": {
        "control": {
          "name": "control",
          "dim": [1],
          "dtype": "Float",
          "description": "控制输出",
          "unit": ""
        }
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
  "subsystems": {},
  "connections": [{ "src": "RefSource::output", "dst": "PID::setpoint" }],
  "system_inputs": {},
  "system_outputs": {},
  "resources": {}
}
```

| 字段 | 说明 |
| --- | --- |
| `name` | 系统名称 |
| `blocks` | `Record<string, BlockData>`，按路径名索引的 Block 字典（非数组） |
| `subsystems` | `Record<string, SystemData>`，递归嵌套的子系统 |
| `connections` | 内部连接列表，路径格式 `owner::port_name` |
| `system_inputs` | 暴露输入端口，含 `target_port_path` 指向内部真实端口 |
| `system_outputs` | 暴露输出端口 |
| `resources` | 资源元数据（`Record<string, ResourceMeta>`） |

Block 端口（`inputs`、`outputs`、`states`、`discrete_states`、`params`）在顶层直接出现，不再嵌套在 `interface` 包装中。轻量 JSON 默认不展开完整表达式 payload；大 resource 和参数默认值以摘要或外置引用展示。Block 仍可包含代码生成元数据字段（`output_exprs`、`dynamics`、`next_step`、`constraints`、`effects`）；synthetic expression block 渲染为 `expr` mini node，带 typed `jacobian` request 的 synthetic Block 渲染为 `JAC` mini node。

SO3 state 在 JSON 中同时携带 `manifold: "SO3"` 和 `representation: "Quaternion" | "RotationMatrix"`。Graph 只展示该元数据，不根据 `(4,)` 或 `(3,3)` 自行猜测表示；矩阵外部布局为 row-major。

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
