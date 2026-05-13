# 快速开始

把 FlyRuler 跑通的最短路径。

## 前提

- Python 3.12+
- Rust 工具链（`rustup`）
- Node.js 20+
- [uv](https://docs.astral.sh/uv/)
- [just](https://github.com/casey/just)
- [pnpm](https://pnpm.io/)

## 1. 克隆并初始化

```bash
git clone <repo-url>
cd FlyRuler
git submodule update --init --recursive
```

## 2. 构建内核扩展

```bash
cd packages/fly_ruler_core
just setup
just develop
just test
```

## 3. 安装标准库

```bash
cd packages/fly_ruler_std
just setup
just test
```

## 4. 跑一个示例

生成示例仿真数据：

```bash
cd packages/fly_ruler_std
just examples-recorder
```

这会在 `results_batch/` 目录输出 Parquet 文件和 metadata JSON。

## 5. 可视化结果

```bash
cd toolkit/fly_ruler_plot
pnpm install
pnpm dev --data-dir ../../packages/fly_ruler_std/results_batch
```

打开浏览器访问 `http://127.0.0.1:5173`，在变量树中选择信号拖入图表即可查看仿真曲线。

## 下一步

- 想看完整的端到端示例：[端到端工作流](/guide/workflow)
- 想了解每个 Block 怎么用：[Block 总览](/guide/blocks/)
- 想深入内核：看[开发者手册](/dev/)
