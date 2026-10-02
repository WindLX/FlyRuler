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

graph 随 `fly-ruler` 发行：`packages/fly_ruler/justfile` 的 `build-tools` 把两个 Deno 工具的本地可执行程序收进 `packages/fly_ruler/build/wheel-data/scripts/`，wheel 安装后 `fr-graph` 出现在环境 PATH 上。

从源码构建并把可执行程序装进 PATH：

```bash
cd packages/fly_ruler/graph
pnpm build            # 构建前端 dist/
deno task compile     # 编译单文件可执行程序，产物在 packages/fly_ruler/build/wheel-data/scripts/

# install.sh 依次查找 wheel 数据目录与 packages/fly_ruler/graph/bin 下的 fr-graph
bash scripts/install.sh
```

`bash scripts/install.sh` 先找 `packages/fly_ruler/build/wheel-data/scripts/fr-graph`，再找 `packages/fly_ruler/graph/bin/fr-graph`，找到后复制到 `~/.local/bin`；该目录不可写时才退回 `/usr/local/bin`（可能要求 `sudo`）。用 `--dir <目录>` 指定安装位置、`--system` 强制装到 `/usr/local/bin`、`--uninstall` 移除已装程序、`--help` 打印用法。`deno task compile` 经仓库根目录的 `scripts/build_tools.py graph` 产出 wheel 数据目录里的程序，`deno task compile:windows` 直接写出 `bin/fr-graph.exe`。运行期只需要 `--allow-read` 与 `--allow-net`。

## 使用范式

从编译产物到浏览器窗口的完整流程：

```bash
# 1. 主仓根目录：首次构建两个图工具
cd packages/fly_ruler
just build-tools
cd ../..

# 2. 编译模型，产物目录由编译程序打印；也可用 results/ 下已有的产物
#    uv run --no-sync python ...

# 3. 启动 Graph
uv run --no-sync fr-graph serve --artifact results/hybrid_recording/numpy/artifacts --port 8001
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
