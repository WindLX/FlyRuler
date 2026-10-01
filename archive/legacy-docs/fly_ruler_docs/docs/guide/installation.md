# 环境搭建

## Python 环境

FlyRuler 需要 Python 3.12 或更高版本。推荐使用 `uv` 管理依赖：

```bash
# 在仓库根目录
uv sync
```

根目录 `pyproject.toml` 声明了 editable 源映射，但核心包和标准库需要在各自目录中独立安装：

```bash
# 构建内核扩展
cd packages/fly_ruler_core
just setup

# 安装标准库（基础依赖，不含 JAX）
cd packages/fly_ruler_std
just setup

# 若需跨平台 CPU JAX 后端（自动微分 / jit / vmap）
cd packages/fly_ruler_core
uv sync --extra jax

# GPU wheel 必须显式选择 CUDA 版本
uv sync --extra jax-cuda12

# （可选）安装 RL 环境
cd packages/fly_ruler_rl
just setup
```

各包的依赖通过 `[tool.uv.sources]` 以 editable 路径方式解析，修改源码后无需重新 `uv sync`。

## Rust 工具链

内核 `fly_ruler_core` 用 Rust 编写，通过 PyO3 绑定为 Python 扩展模块。需要安装：

```bash
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | $\mathrm{sh}$
```

构建内核：

```bash
cd packages/fly_ruler_core
just setup      # 创建虚拟环境 + 安装 maturin
just build-dev  # 开发模式构建 Python 扩展
just test       # 运行测试
```

## Node.js 环境

`fly_ruler_plot` 可视化工具需要 Node.js 20+ 和 pnpm：

```bash
cd toolkit/fly_ruler_plot
pnpm install
```

## `just` 命令参考

项目使用 `just` 作为跨仓库的任务运行器。根目录 `justfile` 提供：

| 命令              | 作用               |
| ----------------- | ------------------ |
| `just bootstrap`  | 初始化所有子模块   |
| `just check-core` | 检查内核代码       |
| `just check-std`  | 检查标准库代码     |
| `just check-plot` | 检查 plot 工具代码 |
| `just check-docs` | 检查文档站构建     |
| `just check`      | 运行全部检查       |

## 验证环境

确认一切就绪：

```bash
python -c "import fly_ruler_core; print('core OK')"
python -c "import fly_ruler_std; print('std OK')"
python -c "import fly_ruler_rl; print('rl OK')"
```
