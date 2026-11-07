# 安装

FlyRuler 以 `fly-ruler` 为发行名发布，导入名是 `fly_ruler_core` 与 `fly_ruler_std`。在项目里用它，从 PyPI 安装；要跟着本手册跑示例、改源码或做贡献，从源码工作区安装；Graph 网页与 `fr-graph` Python CLI 随 wheel 安装；Plot 网页同样随包安装，通过 `fly_ruler_std.runtime.plot` 使用，不提供独立 CLI。

## 选哪条路径

| 你的情况 | 走哪条 |
| --- | --- |
| 在项目里 `import fly_ruler_core`、`fly_ruler_std` | 下面的《从 PyPI 安装》 |
| 跟着本手册跑示例、改源码、做贡献 | 下面的《从源码工作区安装》 |
| 只想用 Graph 看模型拓扑、用 Plot 比较曲线 | [graph](components/graph.md) 与 [plot](components/plot.md) 里的安装说明 |
| 用 Windows | Graph/Plot 网页均随 Python wheel 安装 |

## 平台

| 平台                | CI 发行目标          |
| ------------------- | -------------------- |
| Linux x86_64、arm64 | manylinux 2.28 wheel |
| macOS x86_64、arm64 | 对应架构的 wheel     |
| Windows x86_64      | Windows wheel        |

Graph/Plot 网页收录在同一 wheel 中，没有独立平台工具包。0.1.7 按手动发行范围提供 Linux x86_64 manylinux 2.28、Windows x86_64 wheel 与 sdist；macOS/ARM 无此版本的预编译 wheel。

Python 侧要求 3.12 及以上（`packages/fly_ruler/pyproject.toml:9`）。wheel 由 Maturin 构建，Linux 侧产出 manylinux 2_28 标签（`.github/workflows/build-wheels.yml:59-76`）。

## 从 PyPI 安装

```bash
uv add fly-ruler          # 写进项目依赖
pip install fly-ruler     # 不用 uv 时的等价写法
```

NumPy 与 CasADi 两个后端随包自带。要用 JAX 后端时加 extras：

```bash
uv add "fly-ruler[jax]"           # CPU 版 JAX
uv add "fly-ruler[jax-cuda12]"    # 有对应 CUDA 驱动的机器
```

安装 JAX extras 不会启用 x64。JAX 默认使用 float32，FlyRuler 也不会自动打开 x64；只有需要 float64 时，才在首次导入 JAX 前通过 `fr.configure_jax_runtime(fr.JaxRuntimePolicy(enable_x64=True))` 显式开启，配置细节见[编译与后端](concepts/compilation.md)。

要用 PyTorch 后端时加 `torch` extras：

```bash
uv add "fly-ruler[torch]"
```

PyTorch 的设备与精度写在编译目标上，随模型走，不需要进程级配置；CPU 与 CUDA、float32 与 float64 都支持，见[编译与后端](concepts/compilation.md)。

可选的 extras 还有 `jax-cuda13` 与 `all`（`packages/fly_ruler/pyproject.toml:28-32`），其中 `all` 同时包含 CPU JAX 与 PyTorch。装好后确认两个导入名都在：

```bash
python -c "import fly_ruler_core, fly_ruler_std"
```

模型（`fr-quad`、`fr-gtm`、`fr-f16`、`fr-evtol`）是各自独立的发行包，按各自页面的说明安装。编译模型的环境单步接口属于随 `fly-ruler` 提供的 std；训练算法和实验由应用项目自行管理。

## 从源码工作区安装

克隆仓库后在主仓根目录执行下面之一：

| 命令 | 得到什么 |
| --- | --- |
| `just setup` | 根 `.venv`、`fly-ruler` 必需依赖与开发工具（mypy、pytest、ruff、griffe、maturin） |
| `just setup jax` | 上者加 CPU 版 JAX，`fr.Compiler` 的 JAX 后端可用 |
| `just setup torch` | 上者加 PyTorch，`fr.Compiler` 的 PyTorch 后端可用 |
| `just setup-dev` | 工作区全部 Python 成员、CPU JAX、Graph/Plot 前端依赖与文档站依赖，适合跨包开发 |

`just setup jax` 是跟着本手册运行示例时最常用的一个：示例要在 NumPy、CasADi、CPU JAX 三个后端上跑同一个模型，缺少 JAX 时会直接报 `Backend 'jax' is not available`。

```bash
just setup jax
```

源码安装还要求下列工具：

| 依赖 | 用途 | 最低版本 |
| --- | --- | --- |
| [uv](https://docs.astral.sh/uv/) | 建立虚拟环境、解析依赖并调用 `uv run` | 最新稳定版 |
| Rust 工具链 | 用 Maturin 编译 `fly_ruler_core._core` 扩展模块 | 稳定版 |
| [just](https://just.systems/) | 执行仓库里的标准命令 | 最新稳定版 |
| pnpm、Node | Graph/Plot 前端构建及包含网页的完整源码测试 | 使用各前端 package.json 声明的包管理器版本与 CI 固定的 Node 版本 |
| Deno | 文档站的类型、链接、正文和图示门禁；Graph/Plot 不依赖它 | 见 docs/deno.jsonc 与 CI 固定版本 |

命令以根 `justfile` 为准，随时用 `just --list` 查看当前可用入口。

core/std、quad、F16、eVTOL 使用根 `uv.lock` 与共享根 `.venv`；GTM 是独立仓子模块，固定依赖 PyPI 的 `fly-ruler==0.1.7`，使用独立锁文件和虚拟环境；先 `git submodule update --init models/fr_gtm`，再进入 `models/fr_gtm` 按其 README 安装。`setup-dev` 还安装 Graph、Plot 与 docs 各自锁文件所管理的前端和站点依赖；独立 SDK 环境仍由 `check-sdk`、`test-sdk` 对应的子模块 setup 建立。

### 选择可选能力

需要模型、PyTorch 或 JAX 时再显式追加 extras：

```bash
uv sync --extra models                                   # fr_quad、fr_f16、fr_evtol
uv sync --extra torch                                    # PyTorch 后端
uv sync --extra jax --extra models                       # 需要同时装两项时全部写出
uv sync --extra jax-cuda12                               # 有对应驱动的机器，替换 CPU JAX
```

`uv sync` 会按你选择的 extras 同步当前环境，之前装过但这次没写的能力会被移除，因此请在一条命令里写全本次需要的 extras。

proto、PX4、fly_stick 与 viz 是独立子模块，保留各自的依赖和 Cargo 项目，默认不进入工作区环境。硬件联调前先用 `git submodule update --init packages/fly_ruler_proto packages/fly_ruler_px4 packages/fly_stick toolkit/fly-ruler-viz` 拉取子模块，再按对应子模块的说明单独建立环境。

### 验证安装

跑一遍文档示例，它会在三个后端上编译同一个模型、逐步比对解析解、记录 Parquet 并回读：

```bash
uv run --extra jax python packages/fly_ruler/examples/mainline/hybrid_system.py --backend all --output results/hybrid_recording
```

三个后端各打印一行 artifact 路径和一行 recording 目录即表示安装成功。包内完整示例回归使用 `cd packages/fly_ruler && just test-examples`；独立运行时显式给 `--output` 可保留 Graph/Plot 使用的数据。

## Graph 与 Plot

两者的网页随 `fly-ruler` Python 包安装，无需额外下载二进制或安装 Node/Deno。Graph 提供 `fr-graph` 命令，也可通过 `graph.serve(model)` 调用；Plot 由 Python 构建曲线后调用 `plot.serve(view)`，不提供独立 CLI。详见 [Graph](components/graph.md) 与 [Plot](components/plot.md)。

## 本地运行文档站

文档站是独立的 uv + deno + pnpm 项目，锁文件在 `docs/uv.lock`、`docs/deno.lock` 与 `docs/pnpm-lock.yaml`：

```bash
git submodule update --init models/fr_gtm packages/fly_ruler_proto packages/fly_stick
cd docs
just setup     # CI=true pnpm install --frozen-lockfile && uv sync
just dev       # 带热更新的本地开发服务器
just preview   # 构建后预览（会自动先执行私有的 _build）
```

修改正式页面后请至少跑一次 `just check`（无需浏览器），交付前跑 `just test`，它会在此之上检查图示、执行片段源并确认 API 参考没有漂移。

## 相关页面

- [首个完整任务](quickstart.md)：跑通建模、编译、推进、记录与回读
- [graph](components/graph.md)、[plot](components/plot.md)：两个图工具的安装与用法
- [记录与回读](runtime/recording.md)：结果落盘与读取的完整接口
- [开发者手册](../dev/)：源码分层、验证入口与文档规范
