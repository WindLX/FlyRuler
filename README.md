# FlyRuler Graph

`fly_ruler_graph` 是 FlyRuler 的可视化系统图编辑器，用于浏览和检查模型拓扑结构。它通过一个 Deno 进程同时提供 Web 界面与数据 API，读取由 `fly_ruler_core.serializers.dump_system_to_file()` 生成的系统 JSON 文件并以交互式节点图展示。

## 工作流

```bash
# Python 端：将 System 序列化为 JSON
python -c "
from fly_ruler_core.serializers import dump_system_to_file
dump_system_to_file(system, 'my_system.json')
"

# 可视化端：启动 graph 查看器
fr-graph --file my_system.json
```

## 快速安装

```bash
# 1. 编译二进制
pnpm build               # 构建前端 dist/
deno task compile        # 编译 → bin/fr-graph

# 2. 安装到系统 PATH
bash scripts/install.sh

# 3. 卸载
bash scripts/install.sh --uninstall
```

## 功能概览

- 读取系统 JSON 描述文件，自动生成交互式节点图
- 支持 Block、Subsystem、Exposed Port 节点类型
- 双击子系统节点进入层级导航
- VueFlow 内置 dagre 自动布局
- 单文件 CLI 部署（无需 Node/Deno 运行时）

## 使用

### 快速启动

```bash
fr-graph serve --file /path/to/system.json
```

### 开发模式（前端 HMR + 后端 API）

```bash
# 终端1：启动 Deno API 后端
deno task dev serve --file test_data/test_system.json

# 终端2：启动 Vite 前端（自动代理 /api → 后端）
pnpm dev
```

### CLI 参数

| 参数     | 默认值      | 说明               |
| -------- | ----------- | ------------------ |
| `--file` | (必填)      | 系统 JSON 文件路径 |
| `--host` | `127.0.0.1` | 监听地址           |
| `--port` | `18001`     | 监听端口           |
| `--help` | -           | 显示帮助信息       |

## 数据格式

系统 JSON 由 `fly_ruler_core.serializers.dump_system_to_file()` 生成：

```json
{
  "name": "AircraftControl",
  "blocks": [
    {
      "name": "PID",
      "type_id": "PID",
      "config": { "kp": 1.0 },
      "interface": {
        "inputs": {
          "setpoint": {
            "name": "setpoint",
            "dim": [1],
            "dtype": "Float",
            "description": "",
            "unit": ""
          }
        },
        "outputs": {
          "control": {
            "name": "control",
            "dim": [1],
            "dtype": "Float",
            "description": "",
            "unit": ""
          }
        },
        "states": {},
        "discrete_states": {},
        "params": {}
      }
    }
  ],
  "subsystems": [],
  "connections": [{ "src": "RefSource::output", "dst": "PID::setpoint" }],
  "exposed_inputs": [],
  "exposed_outputs": [],
  "interface_aliases": [
    { "name": "attitude", "port_paths": ["IMU::quat", "IMU::omega"] }
  ]
}
```

- `interface` 直接来自 `BlockInterface.model_dump()`，按类别组织端口（inputs/outputs/states/discrete_states/params）
- `interface_aliases` 来自 `SystemInterface.alias()`，将多个编译变量端口按语义名分组
- 连接路径格式：`owner::port_name`（相对路径）
- 层级导航通过递归 `subsystems` 实现

## API

| 路由          | 方法 | 说明                     |
| ------------- | ---- | ------------------------ |
| `/api/health` | GET  | 健康检查 + 当前文件路径  |
| `/api/system` | GET  | 返回完整 SystemData JSON |

## 开发

### 技术栈

- **运行时**：Deno（后端）、Node.js（仅前端构建）
- **后端**：Hono
- **前端**：Vue 3 + Pinia + Vue Flow + Tailwind CSS
- **打包**：`deno compile` 单文件可执行程序

### 项目结构

```text
toolkit/fly_ruler_graph/
├── server/        # Deno 后端
│   ├── cli.ts     # CLI 入口
│   ├── app.ts     # Hono HTTP 应用
│   └── data.ts    # JSON 文件读取
├── tests/server/  # 服务端测试
├── scripts/       # 安装脚本
├── src/           # Vue 前端
├── dist/          # 前端构建产物
├── bin/           # CLI 编译产物
├── deno.jsonc     # Deno 配置
└── package.json   # Node 前端依赖
```

claude --resume 287ab8c1-b580-4a57-b858-cbc96093bb0e
