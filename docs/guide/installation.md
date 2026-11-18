# 安装

FlyRuler 以 `fly-ruler` 为发行名发布，提供 `fly_ruler_core`、`fly_ruler_std` 与 `fly_ruler_docs` 三个导入包。Graph、Plot 与 Docs 网页随同一 wheel 安装。跟着快速上手学习只需安装发行包；源码工作区面向修改实现和运行完整仓库回归的人。

## 从哪开始

| 你的任务                         | 安装方式                                |
| -------------------------------- | --------------------------------------- |
| 学习建模、运行首课、在项目里仿真 | [安装发行包](#安装发行包)，基础依赖即可 |
| 比较 JAX 或使用 GPU              | 基础包加[可选后端](#可选后端)           |
| 查看文档、模型拓扑或曲线         | 同一个发行包，见[随包工具](#随包工具)   |
| 修改源码、贡献代码、运行全套回归 | [源码工作区](#从源码工作区安装)         |

## 平台

| 平台                | CI 发行目标          |
| ------------------- | -------------------- |
| Linux x86_64、arm64 | manylinux 2.28 wheel |
| macOS x86_64、arm64 | 对应架构的 wheel     |
| Windows x86_64      | Windows wheel        |

Graph/Plot/Docs 网页收录在同一 wheel 中，没有独立平台工具包。0.3.0 的手动发行目标为 Linux x86_64 manylinux 2.28、Windows x86_64 wheel 与 sdist；macOS/ARM 无此版本的预编译 wheel。

Python 要求 3.12 及以上。安装匹配平台的预编译 wheel 不需要 Rust、CMake 或 Node。

## 安装发行包

如果还没有独立 Python 环境，用 uv 创建一个学习项目：

```bash
uv init --python 3.12 flyruler-start
cd flyruler-start
uv add "fly-ruler>=0.3.0"
```

将[首课](quickstart.md)代码保存到这个目录，使用 `uv run python first_order.py` 运行。下文的 `python`、`fr-docs` 等命令在 uv 项目中都可加 `uv run` 前缀。

已有 Python 3.12+ 环境时，也可以直接使用 pip：

```bash
python -m pip install "fly-ruler>=0.3.0"
python -c "import fly_ruler_core, fly_ruler_std, fly_ruler_docs"
```

然后进入[快速上手](quickstart.md)，复制代码即可运行，不依赖仓库路径。

## 可选后端

NumPy 与 CasADi 两个后端随包自带。要用 JAX 后端时加 extras：

```bash
uv add "fly-ruler[jax]"           # CPU 版 JAX
uv add "fly-ruler[jax-cuda12]"    # 有对应 CUDA 驱动的机器
```

安装 JAX extras 不会启用 x64。JAX 默认使用 float32，FlyRuler 也不会自动打开 x64；只有需要 float64 时，才在首次导入 JAX 前通过 `configure_jax_runtime(JaxRuntimePolicy(enable_x64=True))` 显式开启，配置细节见[编译与后端](concepts/compilation.md)。

CUDA 13 环境可选 `jax-cuda13`。装好后可以确认建模与运行模块可导入：

```bash
python -c "import fly_ruler_core, fly_ruler_std"
```

模型（`fr-quad`、`fr-gtm`、`fr-f16`、`fr-evtol`）是各自独立的发行包，按各自页面的说明安装。编译模型的环境单步接口属于随 `fly-ruler` 提供的 std；训练算法和实验由应用项目自行管理。

## 从源码工作区安装

克隆仓库后在主仓根目录执行下面之一：

| 命令 | 得到什么 |
| --- | --- |
| `just setup` | 根 `.venv`、`fly-ruler` 必需依赖与开发工具（mypy、pytest、ruff、griffe、maturin） |
| `just setup jax` | 上者加 CPU 版 JAX，`compiler` 的 JAX 后端可用 |
| `just setup-dev` | 工作区全部 Python 成员、CPU JAX、Graph/Plot 前端依赖与文档站依赖，适合跨包开发 |

基础学习用 `just setup` 即可。只有选择 `--backend all` 或 JAX 的专题，才需要 `just setup jax`；完整示例回归会使用三后端。

```bash
just setup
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

core/std、eVTOL 使用根 `uv.lock` 与共享根 `.venv`；quad、F16、GTM 是独立仓子模块，依赖官方 PyPI 的 `fly-ruler>=0.3.3`，各自使用独立锁文件和虚拟环境。先执行 `git submodule update --init models/fr_quad models/fr_f16 models/fr_gtm`，再进入目标模型目录运行 `just setup`。根 `setup-dev`、`check-models/test-models` 不安装或验证这些独立模型。`setup-dev` 还安装 Graph、Plot 与 docs 各自锁文件所管理的前端和站点依赖；独立 SDK 环境仍由 `check-sdk`、`test-sdk` 对应的子模块 setup 建立。

### 选择可选能力

需要模型或 JAX 时再显式追加 extras：

```bash
uv sync --extra models                                   # 仅根工作区的 fr_evtol
uv sync --extra jax --extra models                       # 需要同时装两项时全部写出
uv sync --extra jax-cuda12                               # 有对应驱动的机器，替换 CPU JAX
```

`uv sync` 会按你选择的 extras 同步当前环境，之前装过但这次没写的能力会被移除，因此请在一条命令里写全本次需要的 extras。

proto、PX4、fly_stick 与 viz 是独立子模块，保留各自的依赖和 Cargo 项目，默认不进入工作区环境。硬件联调前先用 `git submodule update --init packages/fly_ruler_proto packages/fly_ruler_px4 packages/fly_stick toolkit/fly-ruler-viz` 拉取子模块，再按对应子模块的说明单独建立环境。

### 验证安装

运行首课验证基础安装；想继续验证混合状态、记录和三后端一致性时，再安装 JAX 并运行：

```bash
uv run --extra jax python packages/fly_ruler/examples/mainline/hybrid_system.py --backend all --output results/hybrid_recording
```

三个后端各打印一行 artifact 路径和一行 recording 目录即表示安装成功。包内完整示例回归使用 `cd packages/fly_ruler && just test-examples`；独立运行时显式给 `--output` 可保留 Graph/Plot 使用的数据。

## 随包工具

三套网页在安装后均可使用，无需 Node、Deno 或独立前端安装：

- **Docs**：运行 `fr-docs` 打开与包同版本的本地文档；无桌面环境用 `fr-docs --no-open`，再访问打印的地址，见[文档阅读服务](components/docs.md)。
- **Graph**：运行 `fr-graph serve --artifact <产物路径>`，或在 Python 中使用 `graph.serve(model)`，见[模型拓扑](components/graph.md)。
- **Plot**：在 Python 中构造曲线并调用 `plot.serve(view)`，见[绘图](components/plot.md)。它没有独立 CLI。

修改文档内容、维护站点和生成 API 的开发环境，见[文档维护](../dev/components/docs.md)。

## 相关页面

- [快速上手](quickstart.md)：运行一阶模型并修改参数
- [混合系统实作](tutorials/hybrid-system.md)：加入离散状态，完成记录与回读
- [graph](components/graph.md)、[plot](components/plot.md)：两个图工具的安装与用法
- [记录与回读](runtime/recording.md)：结果落盘与读取的完整接口
- [开发者手册](../dev/)：源码分层、验证入口与文档规范
