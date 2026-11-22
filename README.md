# FlyRuler

飞行器建模、仿真、控制与可视化的多仓工作区。Python 包 `fly-ruler` 提供 core/std/docs，保留 `fly_ruler_core`、`fly_ruler_std`、`fly_ruler_docs` 三个导入名；Graph 网页与 `fr-graph` Python CLI 随包安装；Plot 通过 `fly_ruler_std.runtime.plot` 使用，网页同样随 Python 包安装，不提供独立 CLI。Docs 静态站点与 `fr-docs` 阅读命令也随同一 wheel/sdist 安装。

- 想先跑起来：安装 `fly-ruler`，按[快速上手](docs/start/index.md)运行并修改模型；安装后用 `fr-docs` 本地阅读整套文档
- 想知道能做什么：[文档站首页](docs/index.md)与[深度指南](docs/guide/index.md)
- 想换飞行器或接外部系统：[模型与集成](docs/guide/handbooks.md)，含 [proto](docs/guide/components/proto.md)、[fly_stick](docs/guide/components/fly_stick.md) 和 [ROS 2](docs/guide/components/ros2.md)
- 想读接口定义：[API 参考](docs/api/index.md)
- 想改代码：先看[开发者手册](docs/dev/index.md)，再看[贡献与开发约定](CONTRIBUTING.md)

## 仓库布局

主仓管理统一四件套、eVTOL 模型、正式文档和 Itemark；quad、F16、GTM、proto、PX4、fly_stick 与 Godot 可视化保留为独立子模块。修改任何目录前先读该目录最近的 `AGENTS.md`。

| 路径 | 回答的问题 |
| --- | --- |
| `packages/fly_ruler/python/fly_ruler_core/` | 声明、编译、代码生成与执行 |
| `packages/fly_ruler/python/fly_ruler_std/` | 标准能力、分析与记录回读 |
| `packages/fly_ruler/rust/` | Rust 模型、IR、编译器与 FFI |
| `packages/fly_ruler/graph/` | Graph 前端；Python 服务位于 std 的 `runtime/graph/` |
| `packages/fly_ruler/plot/` | Python 交互绘图的前端源码 |
| `packages/fly_ruler/tests/core/`、`packages/fly_ruler/tests/std/` | 语义与工程回归 |
| `packages/fly_ruler/examples/` | 完整入门主线与独立专题用法 |
| `models/fr_quad/`、`models/fr_gtm/`、`models/fr_f16/`、`models/fr_evtol/` | 模型参数、结构与回归 |
| `packages/fly_ruler_proto/`、`packages/fly_ruler_px4/`、`packages/fly_stick/` | 通信协议与硬件 SDK |
| `packages/fly_ruler_ros2/` | 实验性 ROS 2 工程生成与节点学习，使用独立源码环境 |
| `toolkit/fly-ruler-viz/` | 场景、HUD 与渲染 |
| `docs/` | 正式说明与教学源引用 |
| `itemark-records/` | 事实、术语与工作接续 |
| `archive/legacy-docs/` | 原记录、原路径与附件 |

## 依赖与命令

根工作区使用根 `uv.lock` 和共享的根 `.venv`。eVTOL 是显式 workspace 成员；quad、F16、GTM 作为独立仓子模块，各自使用自己的锁文件和环境，依赖 PyPI 的 `fly-ruler>=0.3.4`（见 [quad](models/fr_quad/README.md)、[F16](models/fr_f16/README.md)、[GTM](models/fr_gtm/README.md) 安装说明）。基础安装提供 core/std/docs；JAX、模型按需安装，Graph 网页与 Python CLI 随 wheel 安装，Plot 网页随 wheel/sdist 分发。硬件 SDK 的本地来源不在默认解析图内，各自保留独立环境和 Cargo 工程。

```bash
just setup        # 安装基础 Python 包与开发依赖
just setup jax    # 额外安装 CPU JAX
just setup-dev    # 共享包、模型、CPU JAX、工具与文档开发依赖
just --list       # 查看日常命令及逐项说明
```

按改动范围选择检查入口：`just check-packages`、`just check-models`、`just check-toolkit`、`just check-docs` 按逻辑分组，对应测试使用同名 `test-*` recipe。默认 `check/test/pre-commit` 聚合这四组；SDK 独立环境使用 `check-sdk/test-sdk`，Godot 使用 `*-viz-sensitive`。组件细项由所属目录的 justfile 管理。core 的 strict mypy 与 std 的类型边界分开维护，合并配置不得降低 core 的严格度。默认安装不需要初始化子模块；完整文档检查需要 quad/F16/GTM/proto/fly_stick 的手册和 ROS 2 的示例及 API 源码，先执行 `git submodule update --init models/fr_quad models/fr_f16 models/fr_gtm packages/fly_ruler_proto packages/fly_stick packages/fly_ruler_ros2`。

## 怎样修改或扩展

1. 确认改动落在哪一层，明确职责、单位、shape、时序和公开接口。
2. 用 Itemark 的 work 记录定下目标与验收，读该目录 `AGENTS.md` 和 `justfile`。
3. 行为变化先补真实回归，再改最小实现层；数学与物理能力给出推导和来源。
4. 先跑最窄检查，再跑适用的分组入口；准确记录失败和未运行的项。
5. 同步公共 API、`.pyi` 声明、下游实现与文档。
6. 提交标题使用 `类型(范围): 中文说明`，例如 `fix(std): 修复完整路径回读`。

## 生成物与发行

根或包目录的 `just build` 先构建 Graph/Plot/Docs 网页，再构建包含 core/std/docs、原生扩展、类型声明、代码生成模板与网页资源的 Python wheel。两个前端的 `just build` 准备 Python 包资源；使用见 [Graph](docs/guide/observe/graph.md)与[Plot](docs/guide/observe/plot.md)。

普通分支 push/PR 的 CI 运行检查与测试；`v*` 版本 tag 先校验版本和项目，再向 PyPI 发布 Python wheel/sdist，Graph/Plot/Docs 网页包含在同一 Python wheel/sdist 中，不另外发布工具二进制包；手动发行例外与平台范围见 [RELEASING.md](RELEASING.md)。可视化的 addon 属于安装生成物，不进入版本控制；资产许可证留在可视化子仓，大模型与纹理由 Git LFS 管理。
