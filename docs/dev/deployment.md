# 部署指南

## `fly_ruler_core`

开发模式构建 Python 扩展：

```bash
cd packages/fly_ruler_core
just develop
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
deno task compile:linux             # Linux 二进制 → bin/fly-ruler-plot
deno task compile:windows           # Windows 二进制 → bin/fly-ruler-plot.exe
```

分发二进制到目标机器后直接运行：

```bash
./bin/fly-ruler-plot --data-dir /path/to/results
```

### Deno 源码部署

在已安装 Deno 的环境中直接运行：

```bash
cd toolkit/fly_ruler_plot
deno task dev -- --data-dir /path/to/results
```

### 部署关注点

- 数据目录需可读
- 运行端口未被占用（默认 5173）
- 开发模式下前端（Vite 5173）与后端（Deno 5174）分离，通过 Vite proxy 通信

## 文档站

```bash
cd fly_ruler_docs
pnpm install
pnpm docs:dev           # 本地开发
pnpm docs:build         # 构建静态站点
pnpm docs:preview       # 预览构建结果
```

构建输出在 `fly_ruler_docs/docs/.vitepress/dist/`。

## 相关页面

- [快速开始](/guide/quickstart)
- [环境搭建](/guide/installation)
