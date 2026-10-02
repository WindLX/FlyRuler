# FlyRuler

飞行器建模、仿真、控制与可视化的多仓工作区。日常建模工具统一发行为 `fly-ruler`，保留 `fly_ruler_core`、`fly_ruler_std` 两个导入名，并附带 `fr-graph`、`fr-plot` 两个工具。

- 想先跑起来：`just setup` 安装，然后按[用户手册](docs/guide/quickstart.md)完成首个任务
- 想知道能做什么：[文档站首页](docs/index.md)与[生态一览](docs/guide/index.md)
- 想读接口定义：[API 参考](docs/api/index.md)
- 想改代码：先看[开发者手册](docs/dev/index.md)，再看[贡献与开发约定](CONTRIBUTING.md)

## 仓库布局

主仓管理统一四件套、RL、四个模型、正式文档和 Itemark；proto、PX4、fly_stick 与 Godot 可视化保留为独立子模块。修改任何目录前先读该目录最近的 `AGENTS.md`。

| 路径 | 回答的问题 |
| --- | --- |
| `packages/fly_ruler/python/fly_ruler_core/` | 声明、编译、代码生成与执行 |
| `packages/fly_ruler/python/fly_ruler_std/` | 标准能力、分析与记录回读 |
| `packages/fly_ruler/rust/` | Rust 模型、IR、编译器与 FFI |
| `packages/fly_ruler/graph/`、`packages/fly_ruler/plot/` | 模型拓扑与结果浏览工具 |
| `packages/fly_ruler/tests/core/`、`packages/fly_ruler/tests/std/` | 语义与工程回归 |
| `packages/fly_ruler/examples/` | 完整入门主线与独立专题用法 |
| `packages/fly_ruler_rl/` | RL 环境、算法与实验 |
| `models/fr_quad/`、`models/fr_gtm/`、`models/fr_f16/`、`models/fr_evtol/` | 模型参数、结构与回归 |
| `packages/fly_ruler_proto/`、`packages/fly_ruler_px4/`、`packages/fly_stick/` | 通信协议与硬件 SDK |
| `toolkit/fly-ruler-viz/` | 场景、HUD 与渲染 |
| `docs/` | 正式说明与教学源引用 |
| `itemark-records/` | 事实、术语与工作接续 |
| `archive/legacy-docs/` | 原记录、原路径与附件 |

十个子仓以原历史非 squash 导入，旧目录与 ignored 数据保留在外部备份；紧耦合源码由本工作区统一管理，不再依赖十个 gitlink。

## 依赖与命令

根工作区只有一份 `uv.lock` 和共享的根 `.venv`。RL 与四个模型是显式 workspace 成员，默认安装只包含四件套，JAX、模型与 RL 通过 extras 获取。硬件 SDK 的本地来源不在默认解析图内，各自保留独立环境和 Cargo 工程。

```bash
just setup        # 安装 workspace、开发依赖与四件套
just setup-jax    # 额外安装 CPU JAX
just setup-dev    # 共享包、模型、RL、CPU JAX、工具与文档开发依赖
just --list       # 查看按用途分组的日常入口
```

按改动范围选择检查入口：`just check-packages`、`just check-models`、`just check-toolkit`、`just check-docs` 按逻辑分组，对应测试使用同名 `test-*` recipe。默认 `check/test/pre-commit` 聚合这四组；SDK 独立环境使用 `check-sdk/test-sdk`，Godot 使用 `*-viz-sensitive`。组件细项由所属目录的 justfile 管理。core 的 strict mypy 与 std 的类型边界分开维护，合并配置不得降低 core 的严格度。默认安装不需要初始化子模块；完整文档检查需要 proto/fly_stick 的文档源码，使用 `bootstrap` 显式初始化。

## 怎样修改或扩展

1. 确认改动落在哪一层，明确职责、单位、shape、时序和公开接口。
2. 用 Itemark 的 work 记录定下目标与验收，读该目录 `AGENTS.md` 和 `justfile`。
3. 行为变化先补真实回归，再改最小实现层；数学与物理能力给出推导和来源。
4. 先跑最窄检查，再跑适用的分组入口；准确记录失败和未运行的项。
5. 同步公共 API、`.pyi` 声明、下游实现与文档。
6. 提交标题使用 `类型(范围): 中文说明`，例如 `fix(std): 修复完整路径回读`。

## 生成物与发行

Graph 与 Plot 从干净的 staging 构建，前端资源和运行依赖随工具进入 wheel。`fly-ruler` 保留导入名、原生模块名、类型声明、`py.typed` 与代码生成模板。可视化的 addon 属于安装生成物，不进入版本控制；资产许可证留在可视化子仓，大模型与纹理由 Git LFS 管理。PyPI 发布、其他平台、体积瘦身和 proto 拆包各自建立独立工作事项。
