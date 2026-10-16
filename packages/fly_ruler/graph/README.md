# FlyRuler Graph

`fly_ruler_graph` 是 FlyRuler 的可视化系统图编辑器，用于浏览和检查编译 artifact 中的模型拓扑。Deno 服务校验 artifact manifest 与 checksum 后读取轻量 `system_ir.json`，Vue 前端将其显示为交互式节点图。

## 工作流

```python
from pathlib import Path

import fly_ruler_core as fr

model = fr.Compiler(fr.CompilerSpec(artifact_dir=Path("build/flyruler"))).compile(
    system
)
print(model.artifact.path)
```

Graph 接收 schema 6 / layout 2 的 system、plan、program、native、project artifact 或自包含 bundle，也可传入 `manifest.json`。传入 `build/flyruler` 等搜索目录时，它自动选择最近发布的有效产物；沿 manifest 依赖图找到模型拓扑，校验轻量 `system_ir.json`，浏览器不加载压缩执行计划和外置数值载荷。

```bash
fr-graph serve
# Equivalent explicit search root:
fr-graph serve --artifact build/flyruler
```

## 快速安装

```bash
# 下载最新发行的 Linux x86_64 二进制包；私有仓库需先用 gh auth login 登录有权限的账号
gh release download --repo WindLX/FlyRuler --pattern 'fr-graph-linux-x86_64.tar.gz'
tar -xzf fr-graph-linux-x86_64.tar.gz
install -Dm755 fr-graph/fr-graph ~/.local/bin/fr-graph

# 以下脚本在源码树内使用，不随 Release 分发
# 指定版本或自定义目录；--version 使用 Release tag（匿名下载仅适用于公开仓库）
sh scripts/install.sh --version v0.1.5 --dir ~/.local/bin

# 从本地源码树安装：--source 指向仓库根、包目录或本目录
# 优先用已构建的 bin/fr-graph，缺失时执行 just build；--no-build 表示缺失即报错
sh scripts/install.sh --source /path/to/FlyRuler

# 卸载可执行文件，保留用户缓存和数据
sh scripts/install.sh --uninstall

# 源码开发：冻结锁文件，构建前端及独立程序 bin/fr-graph
just setup
just build
```

Graph 独立于 `pip install fly-ruler`。Windows 从同一 GitHub Release 下载 `fr-graph-windows-x86_64.zip`，解压并将程序目录加入 PATH。完整安装、使用与排障见[Graph 指南](../../../docs/guide/components/graph.md)；本地脚本支持 `--source`、`--help` 与 `--dry-run`。

## 功能概览

- 读取系统 JSON 描述文件，自动生成交互式节点图
- 支持 Block、Subsystem、Exposed Port 节点类型
- 双击子系统节点进入层级导航
- dagre 自动布局，系统输入输出跟随连接高度自然排列，发生重叠时才调整间距
- Block、System、Port 描述统一支持 Markdown 与 KaTeX 数学公式
- 长说明默认最多显示 144px，可展开/收起；代码块、宽表格和长公式局部横向滚动
- 单文件 CLI 部署（无需 Node/Deno 运行时）

## 使用

### 快速启动

```bash
cd /path/to/model
fr-graph serve
```

### 开发模式（前端 HMR + 后端 API）

```bash
# 终端1：启动 Deno API 后端
deno task dev serve --artifact test_data/artifact

# 终端2：启动 Vite 前端（自动代理 /api → 后端）
pnpm dev
```

### CLI 参数

| 参数     | 默认值      | 说明               |
| -------- | ----------- | ------------------ |
| `--artifact` | `build/flyruler` | FlyRuler artifact、manifest 或包含多个 artifact 的搜索目录；搜索目录自动选择最新产物 |
| `--host` | `127.0.0.1` | 监听地址           |
| `--port` | `18001`     | 监听端口           |
| `--help` | -           | 显示帮助信息       |

## 数据格式

系统拓扑由 core 编译器写入 artifact 的 `system/system_ir.json`；Graph 不接受脱离 manifest 的裸 JSON：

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

- `interface` 是编译器生成的接口快照，按类别组织端口（inputs/outputs/states/discrete_states/params）
- `interface_aliases` 将多个编译变量端口按语义名分组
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
packages/fly_ruler/graph/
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
