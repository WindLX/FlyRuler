# 安装

FlyRuler 以 `fly-ruler` 为发行名发布，导入名是 `fly_ruler_core` 与 `fly_ruler_std`。在项目里用它，从 PyPI 安装；要跟着本手册跑示例、改源码或做贡献，从源码工作区安装；`fr-graph` 与 `fr-plot` 两个图工具是独立二进制，从 GitHub Release 下载后解压安装。

## 选哪条路径

| 你的情况 | 走哪条 |
| --- | --- |
| 在项目里 `import fly_ruler_core`、`fly_ruler_std` | 下面的《从 PyPI 安装》 |
| 跟着本手册跑示例、改源码、做贡献 | 下面的《从源码工作区安装》 |
| 只想用 `fr-graph` 看模型拓扑、用 `fr-plot` 画曲线 | [graph](components/graph.md) 与 [plot](components/plot.md) 里的二进制安装说明 |
| 用 Windows | Python 包有 wheel；两个图工具从 Release 下载 ZIP 解压 |

## 平台

| 平台                | Python 包            | 两个图工具           |
| ------------------- | -------------------- | -------------------- |
| Linux x86_64        | 官方验证             | 官方验证             |
| Linux arm64         | 由 CI 构建，尚未实测 | 由 CI 构建，尚未实测 |
| macOS x86_64、arm64 | 由 CI 构建，尚未实测 | 由 CI 构建，尚未实测 |
| Windows x86_64      | 由 CI 构建，尚未实测 | 下载 Release ZIP     |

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

模型（`fr-quad`、`fr-gtm`、`fr-f16`、`fr-evtol`）与 RL 算法包（`fly-ruler-rl`）是各自独立的发行包，按各自页面的说明安装。编译模型的环境单步接口属于随 `fly-ruler` 提供的 std，不需要安装 RL 算法包。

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
| pnpm、Node、Deno | 只在你从源码构建 `fr-graph` 与 `fr-plot` 前端时需要 | Node 20+ |

命令以根 `justfile` 为准，随时用 `just --list` 查看当前可用入口。

工作区只有一个 `uv.lock` 和一份根 `.venv`；`fly_ruler_core`、`fly_ruler_std`、`fly_ruler_rl` 与四个模型都以工作区成员的形式解析到同一环境，不会各自建立虚拟环境。`setup-dev` 还安装 Graph、Plot 与 docs 各自锁文件所管理的前端和站点依赖；独立 SDK 环境仍由 `check-sdk`、`test-sdk` 对应的子模块 setup 建立。

### 选择可选能力

需要模型、PyTorch 或强化学习时再显式追加 extras：

```bash
uv sync --extra models                                   # fr_quad、fr_gtm、fr_f16、fr_evtol
uv sync --extra rl                                       # fly_ruler_rl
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

## 安装两个图工具

`fr-graph` 与 `fr-plot` 从 GitHub Release 独立分发，不随 Python wheel 安装，也不附带安装脚本。以下以 Linux x86_64 为例；私有仓库需先用 `gh auth login` 登录有仓库权限的账号：

```bash
gh release download --repo WindLX/FlyRuler --pattern 'fr-*-linux-x86_64.tar.gz'
tar -xzf fr-graph-linux-x86_64.tar.gz
tar -xzf fr-plot-linux-x86_64.tar.gz
install -Dm755 fr-graph/fr-graph ~/.local/bin/fr-graph
install -Dm755 fr-plot/fr-plot ~/.local/bin/fr-plot
```

确保 `~/.local/bin` 在 PATH 中。Windows 下载对应 ZIP，解压后把程序目录加入 PATH；其他平台以目标 Release 的实际附件为准。完整用法见 [graph](components/graph.md) 与 [plot](components/plot.md)。只有改工具源码时才需要从源码构建，分别在 `packages/fly_ruler/graph` 与 `packages/fly_ruler/plot` 下执行 `just build`。

想把自己仓库里的源码直接装上，用源码树内安装脚本的 `--source DIR`（`DIR` 指仓库根、包目录或工具目录），它优先使用已构建的 `bin/`，缺失时执行 `just build`；加 `--no-build` 就要求二进制已经构建好，缺失即报错：

```bash
sh packages/fly_ruler/graph/scripts/install.sh --source /path/to/FlyRuler
sh packages/fly_ruler/plot/scripts/install.sh --source /path/to/FlyRuler --no-build
```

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
- [graph](components/graph.md)、[plot](components/plot.md)：两个图工具的安装与用法
- [记录与回读](runtime/recording.md)：结果落盘与读取的完整接口
- [开发者手册](../dev/)：源码分层、验证入口与文档规范
