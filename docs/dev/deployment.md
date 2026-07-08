# 部署指南

## `fly_ruler_core`

开发模式构建 Python 扩展：

```bash
cd packages/fly_ruler_core
just develop
```

运行测试：

```bash
just test              # Rust + Python 测试
just test-rs           # 仅 cargo test
just test-py           # 仅 pytest
```

针对 CodeGen 后端的测试：

```bash
pytest python/tests/test_codegen_numpy.py
pytest python/tests/test_codegen_casadi.py
pytest python/tests/test_codegen_jax.py
```

打包 Wheel：

```bash
just wheel
# 输出在 target/wheels/
```

## `fly_ruler_std`

作为 Python 包部署在建模环境中：

```bash
cd packages/fly_ruler_std
just setup
```

## `fly_ruler_plot`

### 单文件 CLI 部署（推荐）

编译为独立可执行文件，无需 Node/Deno 运行时：

```bash
cd toolkit/fly_ruler_plot
pnpm build                         # 构建前端 dist/
deno task compile:linux             # Linux 二进制 → bin/fr-plot
deno task compile:windows           # Windows 二进制 → bin/fr-plot.exe
```

分发二进制到目标机器后直接运行：

```bash
./bin/fr-plot serve --data-dir /path/to/results
```

### 安装到系统 PATH

```bash
bash scripts/install.sh             # 安装到 ~/.local/bin
bash scripts/install.sh --uninstall # 卸载
```

### Deno 源码部署

在已安装 Deno 的环境中直接运行：

```bash
cd toolkit/fly_ruler_plot
deno task dev -- --data-dir /path/to/results
```

### 缓存管理

程序运行时会在平台缓存目录存储 workspace 状态：

- Linux: `~/.cache/fr-plot/`
- macOS: `~/Library/Caches/fr-plot/`
- Windows: `%LOCALAPPDATA%/fr-plot/Cache/`

清理缓存：

```bash
fr-plot cache clear
```

### 部署关注点

- 数据目录需可读
- 运行端口未被占用（默认 18000）
- 开发模式下前端（Vite 5173）与后端（Deno 18000）分离，通过 Vite proxy 通信

## 文档站

```bash
cd fly_ruler_docs
pnpm install
pnpm docs:dev           # 本地开发
pnpm docs:build         # 构建静态站点
pnpm docs:preview       # 预览构建结果
```

构建输出在 `fly_ruler_docs/docs/.vitepress/dist/`。

## `fly_stick`

`fly_stick` 是 Linux-only 的 Rust + PyO3 Python 扩展，依赖系统 `evdev` 输入设备。

开发模式：

```bash
cd toolkit/fly_stick
uv sync
uv run maturin develop
```

测试与发布构建：

```bash
cargo test
uv run pytest
uv run maturin build --release
```

部署关注点：

- 目标系统必须是 Linux。
- 运行用户需要读取 `/dev/input/event*` 的权限。
- 如需源码构建，需要 Rust toolchain 和 `maturin`。

## 相关页面

- [快速开始](/guide/quickstart)
- [环境搭建](/guide/installation)
