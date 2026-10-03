# graph：把编译产物读成系统拓扑

`fr-graph` 读取编译产物里的轻量系统描述 `system/system_ir.json`，在浏览器里把模型拓扑画成可交互的节点图。服务端确认清单是 schema-v3 的 `system` 产物，再按清单里的 SHA-256 校验和核对系统 IR 原文，然后把这份描述交给前端；压缩后的可执行计划与外部数值载荷留在磁盘上。

graph 只读编译产物，不参与建模、编译和仿真；要改模型请回到 core 或模型包。

## 用途

| 你想要的能力 | 入口 |
| --- | --- |
| 看一个模型的块、子系统与连接 | `fr-graph serve --artifact <产物目录>`，浏览器打开服务打印的地址 |
| 进入子系统层级与回退 | 双击子系统节点，或用面包屑回到上层 |
| 确认当前打开的是哪份产物 | `GET /api/health` 返回 `artifact` 与 `system` 两个路径 |
| 让脚本读取系统描述 | `GET /api/system` 返回完整 `SystemData` |
| 在源码里调前端 | `just dev-server` 与 `just dev-web` |
| 对照数据格式 | `packages/fly_ruler/graph/test_data/test_system.json` |

产物清单的 `schema_version` 必须是 3，系统产物清单的 `kind` 是 `system`。给一个构建目录时，服务按清单 mtime 选择最新的 schema-v3 产物，再沿 `dependencies` 找到系统层产物；系统、计划、后端、native 与工程产物目录都能作为输入，直接指向其中的 `manifest.json` 也可以。

## 安装

`fr-graph` 以独立二进制分发：每个平台的 Release 里各有 `fr-graph-<平台>.tar.gz`（Windows 是 `.zip`），随 Release 一起发布的 `install-graph.sh` 负责把它装到用户空间。

```bash
curl -fsSL https://raw.githubusercontent.com/WindLX/FlyRuler/main/packages/fly_ruler/graph/scripts/install.sh | bash
```

脚本按 `uname` 判断系统与架构，从 GitHub Release 下载对应的 `fr-graph-<系统>-<架构>.tar.gz`，取出其中的 `fr-graph` 装进 `~/.local/bin`：

| 选项               | 作用                                            |
| ------------------ | ----------------------------------------------- |
| `--version vX.Y.Z` | 取指定版本的 Release 资产；默认 `latest`        |
| `--source DIR`     | 从本地源码树安装，不下载 Release 资产           |
| `--no-build`       | 配合 `--source`：只用已构建的二进制，缺失即报错 |
| `--prefix DIR`     | 装到 `DIR/bin`；默认 `~/.local`                 |
| `--dir BIN_DIR`    | 直接指定可执行文件目录                          |
| `--uninstall`      | 只删除该目录里的 `fr-graph`，缓存与用户数据保留 |
| `--dry-run`        | 只打印下载地址与目标路径，不下载、不构建        |
| `--help`           | 打印用法                                        |

平台：Linux x86_64 官方验证；Linux arm64、macOS x86_64 与 arm64 由 CI 构建、尚未实测；Windows 用户从 Release 下载 `fr-graph-windows-x86_64.zip`，解压后直接运行 `fr-graph.exe`。

改工具源码时可以用 `--source` 直接从本地仓库安装：`DIR` 可以是仓库根、包目录或工具目录，脚本体认含 `justfile` 与 `version.json` 的那一层，优先使用已构建的 `bin/fr-graph`，没有就用 `just build` 现场构建（要求 PATH 里有 `just`）。`--source` 与 `--version` 互斥，`--no-build` 只与 `--source` 一起用，`--dry-run` 只打印计划、不构建也不写入；源码安装的目标版本号取自工具目录的 `version.json`。

```bash
# 从仓库根安装（自动定位到 packages/fly_ruler/graph）
sh packages/fly_ruler/graph/scripts/install.sh --source /path/to/FlyRuler

# 只用已经构建好的二进制，不在安装时构建
sh packages/fly_ruler/graph/scripts/install.sh --source /path/to/FlyRuler --no-build
```

改工具源码时才需要从源码构建：

```bash
cd packages/fly_ruler/graph
just setup            # pnpm install
just build            # 先构建前端 dist/，再编译出 bin/fr-graph
```

从源码构建后直接运行 `packages/fly_ruler/graph/bin/fr-graph`（Windows 下 `just build` 写出 `bin/fr-graph.exe`）。运行期只需要 `--allow-read` 与 `--allow-net`。

## 使用范式

从编译产物到浏览器窗口的完整流程：

```bash
# 1. 编译模型，产物目录由编译程序打印；也可用 results/ 下已有的产物
uv run --extra jax python packages/fly_ruler/examples/mainline/hybrid_system.py \
  --backend all --output results/hybrid_recording

# 2. 启动 Graph
fr-graph serve --artifact results/hybrid_recording/numpy/artifacts --port 8001
```

服务启动后打印实际监听的地址与选中的产物目录，浏览器打开该地址即可看到节点图。

`serve` 是默认子命令，`fr-graph` 后面不写子命令时按 `serve` 执行。`--artifact` 没有默认值，缺省时取进程工作目录下的 `build/flyruler`，并在其中选择最新的 schema-v3 产物：

```bash
# 在仓库根目录执行
fr-graph serve                                       # 等价于 --artifact build/flyruler
fr-graph serve --artifact build/flyruler             # 显式指定搜索根目录
fr-graph serve --artifact build/flyruler/Root        # 指向某个产物所在的层级

# 用仓库里的样例产物直接启动
fr-graph serve --artifact packages/fly_ruler/graph/test_data/artifact/system/manifest.json
```

`--host` 默认 `127.0.0.1`，`--port` 默认 `18001`，两者只影响监听本身。`system_ir.path` 按清单所在目录解析，允许指向产物目录之外；`packages/fly_ruler/graph/test_data/artifact/system/manifest.json` 的路径就写成 `../../test_system.json`。

## 示例

- `packages/fly_ruler/graph/test_data/artifact/` 与 `packages/fly_ruler/graph/test_data/test_system.json`：可直接启动的样例产物
- `packages/fly_ruler/graph/README.md`：命令、产物约定与数据格式
- [首个完整任务](../quickstart.md)：编译一次记录并与 Graph、Plot 对照

## 排障

| 现象 | 先查什么 |
| --- | --- |
| 提示 `No schema-v3 FlyRuler artifact found under:` | `--artifact` 是否指向编译产物或其上层构建目录；模型是否用当前 `fly-ruler` 编译 |
| 提示 `Artifact checksum mismatch:` | 产物里的 `system_ir.json` 是否被手工改动，或换行、编码被改写 |
| 提示 `Unsupported FlyRuler artifact schema` | 清单里的 `schema_version` 是否为 3，旧产物需要重新编译 |
| 提示 `Artifact has no system dependency:` | 该产物的 `dependencies` 是否指向系统产物 |
| 页面能开但没有图 | `GET /api/system` 是否返回系统描述；产物是否为 schema-v3 系统产物 |
| 端口被占用 | 换一个 `--port`，或确认没有另一个 `fr-graph` 在监听 |
| 用 `deno run` 直接启动时报缺少权限 | 加上 `--allow-read` 与 `--allow-net`，或改用 `deno task dev`；编译后的单文件可执行程序把这两项权限写进了程序本身 |

## 相关页面

- [graph 实现](../../dev/components/graph.md)：Deno 服务、公开接口与扩展点
- [core 组件](core.md)：产物的编译与后端
- [开发者手册](../../dev/index.md)：分层与验证入口
