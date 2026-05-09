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

### 本地部署

```bash
cd toolkit/fly_ruler_plot
pnpm install
pnpm build
pnpm start --data-dir /path/to/results_batch
```

### 部署关注点

- 数据目录需可读
- 运行端口未被占用（默认 5173）
- 开发模式 HMR 与主服务共用端口

### 自定义端口

```bash
pnpm start --data-dir /path/to/data --port 8080
```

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
