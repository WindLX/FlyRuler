# 安装

FlyRuler 以统一发行名 `fly-ruler` 发布（当前版本 `0.3.3`），安装后即可导入 `fly_ruler_core`、`fly_ruler_std` 与 `fly_ruler_docs`，并随包获得 **Graph（`fr-graph`）**、**Plot** 与 **Docs（`fr-docs`）** 三套网页工具。

| 你的目标                         | 推荐安装方式                              |
| -------------------------------- | ----------------------------------------- |
| 学习建模、运行示例或在项目中使用 | [安装发行包](#安装发行包)（仅需基础依赖） |
| 使用 JAX 后端或 GPU 加速         | 安装基础包后追加[可选后端](#可选后端)     |
| 参与内核或生态源码开发           | [从源码工作区安装](#从源码工作区安装)     |

## 安装发行包

需要 **Python 3.12 或更高版本**。安装对应平台的预编译 wheel 无需 Rust、CMake 或 Node。

::: code-group

```bash [uv（推荐）]
uv init --python 3.12 flyruler-start
cd flyruler-start
uv add "fly-ruler>=0.3.3"
```

```bash [pip]
python -m pip install "fly-ruler>=0.3.3"
```

:::

验证安装是否成功：

```bash
python -c "import fly_ruler_core, fly_ruler_std, fly_ruler_docs; print('OK')"
```

::: details 支持的平台与发行产物

- **Linux**：x86_64、arm64（`manylinux 2.28` wheel）
- **macOS**：x86_64、arm64
- **Windows**：x86_64
- 三套网页工具资源均打包在同一 wheel 中，无需单独安装前端或桌面运行时。

:::

## 可选后端

NumPy 与 CasADi 后端随基础包自动安装。如果需要使用 JAX 后端或 GPU 加速，按需安装对应 extras：

```bash
uv add "fly-ruler[jax]"           # CPU 版 JAX
uv add "fly-ruler[jax-cuda12]"    # CUDA 12 环境（CUDA 13 可选 jax-cuda13）
```

::: tip 关于 JAX 的 float64 精度

JAX 默认使用 `float32`。如果模型或对比实验需要 `float64` 精度，请在首次导入 JAX 之前调用 `configure_jax_runtime(JaxRuntimePolicy(enable_x64=True))` 显式开启，详见[选择数值后端](/guide/concepts/compilation)。

:::

### 独立飞行器模型包

四旋翼（`fr-quad`）、GTM（`fr-gtm`）、F-16（`fr-f16`）与 eVTOL（`fr-evtol`）各自作为独立包分发，可按[模型手册](/guide/handbooks#模型)或[示例中心](/examples/)中的说明按需安装。

## 随包工具

安装 `fly-ruler` 后，三套内置网页工具立即可用：

- **Docs（`fr-docs`）**：在终端执行 `fr-docs` 打开与当前包版本匹配的离线文档；无桌面环境可使用 `fr-docs serve --no-open`，详见[离线阅读文档](/start/local-docs)。
- **Graph（`fr-graph`）**：执行 `fr-graph serve --artifact <产物路径>` 或在 Python 中调用 `graph.serve(model)` 交互查看模型拓扑，详见[查看模型连线](/guide/observe/graph)。
- **Plot**：在 Python 中构造曲线视图并调用 `plot.serve(view)` 对比仿真曲线，详见[绘制与比较曲线](/guide/observe/plot)。

## 从源码工作区安装

如果你需要修改 FlyRuler 内核、标准库、前端工具或运行仓库回归测试，请克隆主仓并在根目录执行：

```bash
just setup       # 安装根 .venv、fly-ruler 必需依赖与开发工具
just setup jax   # 额外安装 CPU 版 JAX
```

如需同时开发 eVTOL 模型、Graph/Plot 前端与文档站，可运行 `just setup-dev`（需预先安装 `uv`、Rust 工具链、`just`、`pnpm`/Node 与 Deno）。

::: details 工作区依赖、子模块与验证说明

- **共享工作区与独立模型**：`core`/`std` 与 `fr_evtol` 使用根目录 `uv.lock`；`fr_quad`、`fr_f16`、`fr_gtm` 位于独立子模块并依赖 `fly-ruler>=0.3.3`，初始化子模块（`git submodule update --init models/fr_quad models/fr_f16 models/fr_gtm`）后进入对应目录运行 `just setup`。
- **硬件与视景子模块**：`fly_ruler_proto`、`fly_ruler_px4`、`fly_stick` 与 `fly-ruler-viz` 保留各自独立环境，硬件联调前按对应子模块说明单独初始化。
- **可选能力同步**：在根目录使用 `uv sync --extra models` 或 `uv sync --extra jax --extra models` 同步可选依赖；`uv sync` 会按当次命令指定的 extras 同步环境，需要多组能力时请在一条命令中写全。
- **验证安装**：运行 `uv run --extra jax python packages/fly_ruler/examples/mainline/hybrid_system.py --backend all --output results/hybrid_recording`，三个后端各输出一行产物路径与记录目录即表示环境就绪。

:::

## 下一步

- [快速上手](/start/)：复制首课脚本，5 分钟跑出第一条响应曲线
- [混合系统实作](/examples/hybrid-system)：体验连续/离散状态、三后端比对与 Parquet 记录
- [开发者手册](/dev/)：了解源码分层、构建与测试入口
