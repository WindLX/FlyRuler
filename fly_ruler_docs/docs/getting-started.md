# 快速开始

本页提供当前主线工作区的最短上手路径。

## 1. 仓库组成

```text
packages/fly_ruler_core   核心内核
packages/fly_ruler_std    标准库与运行时
toolkit/fly_ruler_plot    数据检查工具
fly_ruler_docs            文档站
```

## 2. 基础环境

建议准备：

- Python 3.12+
- Rust 工具链
- Node.js 20+
- `uv`
- `just`
- `pnpm`

## 3. 开发 core

```bash
cd packages/fly_ruler_core
just setup
just develop
just test
```

## 4. 开发 std

```bash
cd packages/fly_ruler_std
just setup
just test
```

## 5. 生成示例数据

```bash
cd packages/fly_ruler_std
just example-recorder
```

如果要生成用于绘图演示的数据：

```bash
just example-plot
```

## 6. 启动结果检查工具

```bash
cd toolkit/fly_ruler_plot
pnpm install
pnpm dev -- --data-dir ../../results_batch
```

然后访问：

```text
http://127.0.0.1:5173
```

## 7. 推荐阅读顺序

1. [系统架构](/architecture)
2. [fly_ruler_core](/core)
3. [fly_ruler_std](/std)
4. [fly_ruler_plot](/plot)
