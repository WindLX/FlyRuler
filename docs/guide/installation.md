# 安装

FlyRuler 以 `fly-ruler` 为发行名发布，导入名保持 `fly_ruler_core` 与 `fly_ruler_std`。它目前从源码工作区安装：下面几步会在主仓根目录建立 `.venv`，编译 Rust 扩展，并装好运行示例所需的全部依赖。

## 前置要求

| 依赖 | 用途 | 最低版本 |
| --- | --- | --- |
| Linux x86_64 | 官方支持并验证的平台 | — |
| Python | 运行声明层与运行时 | 3.12 |
| [uv](https://docs.astral.sh/uv/) | 建立虚拟环境、解析依赖并调用 `uv run` | 最新稳定版 |
| Rust 工具链 | 用 Maturin 编译 `fly_ruler_core._core` 扩展模块 | 稳定版 |
| [just](https://just.systems/) | 执行仓库里的标准命令 | 最新稳定版 |
| pnpm、Node、Deno | 只在你从源码构建 `fr-graph` 与 `fr-plot` 前端时需要 | Node 20+ |

命令以根 `justfile` 为准，随时用 `just --list` 查看当前可用入口。

## 建立环境

在主仓根目录执行下面之一：

| 命令 | 得到什么 |
| --- | --- |
| `just setup` | 根 `.venv`、`fly-ruler` 必需依赖与开发工具（mypy、pytest、ruff、griffe、maturin） |
| `just setup-jax` | 上者加 CPU 版 JAX，`fr.Compiler` 的 JAX 后端可用 |
| `just setup-dev` | 工作区全部 Python 成员、CPU JAX、Graph/Plot 前端依赖与文档站依赖，适合跨包开发 |

`just setup-jax` 是跟随本手册运行示例时最常用的一个：示例要在 NumPy、CasADi、CPU JAX 三个后端上跑同一个模型，缺少 JAX 时会直接报 `Backend 'jax' is not available`。

```bash
just setup-jax
```

工作区只有一个 `uv.lock` 和一份根 `.venv`；`fly_ruler_core`、`fly_ruler_std`、`fly_ruler_rl` 与四个模型都以工作区成员的形式解析到同一环境，不会各自建立虚拟环境。`setup-dev` 还安装 Graph、Plot 与 docs 各自锁文件所管理的前端和站点依赖；独立 SDK 环境仍由 `check-sdk`、`test-sdk` 对应的子模块 setup 建立。

## 选择可选能力

需要模型或强化学习时再显式追加 extras：

```bash
uv sync --extra models                                   # fr_quad、fr_gtm、fr_f16、fr_evtol
uv sync --extra rl                                       # fly_ruler_rl
uv sync --extra jax --extra models                       # 需要同时装两项时全部写出
uv sync --extra jax-cuda12                               # 有对应驱动的机器，替换 CPU JAX
```

`uv sync` 会按你选择的 extras 同步当前环境，之前装过但这次没写的能力会被移除，因此请在一条命令里写全本次需要的 extras。

proto、PX4、fly_stick 与 viz 是独立子模块，保留各自的依赖和 Cargo 项目，默认不进入工作区环境。硬件联调前用 `just bootstrap` 拉取子模块，再按对应子模块的说明单独建立环境。

## 验证安装

跑一遍文档示例，它会在三个后端上编译同一个模型、逐步比对解析解、记录 Parquet 并回读：

```bash
uv run --extra jax python packages/fly_ruler/examples/mainline/hybrid_system.py --backend all --output results/hybrid_recording
```

三个后端各打印一行 artifact 路径和一行 recording 目录即表示安装成功。包内完整示例回归使用 `cd packages/fly_ruler && just test-examples`；独立运行时显式给 `--output` 可保留 Graph/Plot 使用的数据。

## 构建 Graph 与 Plot

`fr-graph` 与 `fr-plot` 的前端源码不在 Python 包里，需要单独构建一次：

```bash
just build-tools
```

构建先编译前端，再从干净的 staging 目录打包，产物落在 `packages/fly_ruler/build/wheel-data/scripts/`，Maturin 会把它们收进 wheel 的 `fr-graph`、`fr-plot` 入口。构建过之后，用 `uv run --no-sync fr-graph serve --help` 检查入口是否可用。

## 本地运行文档站

文档站是独立的 uv + deno + pnpm 项目，锁文件在 `docs/uv.lock`、`docs/deno.lock` 与 `docs/pnpm-lock.yaml`：

```bash
cd docs
just setup     # CI=true pnpm install --frozen-lockfile && uv sync
just dev       # 带热更新的本地开发服务器
just preview   # 构建后预览（会自动先执行私有的 _build）
```

修改正式页面后请至少跑一次 `just check`（无需浏览器），交付前跑 `just test`，它会在此之上检查图示、执行片段源并确认 API 参考没有漂移。

## 相关页面

- [首个完整任务](quickstart.md)：跑通建模、编译、推进、记录与回读
- [记录与回读](runtime/recording.md)：结果落盘与读取的完整接口
- [开发者手册](../dev/)：源码分层、验证入口与文档规范
