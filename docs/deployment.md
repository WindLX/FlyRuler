# 部署指南

本页描述当前主线组件的部署方式。FlyRuler 目前以本地开发和工程环境集成为主，不强调多租户在线部署。

## `fly_ruler_core`

部署重点是构建 Python 扩展：

```bash
cd packages/fly_ruler_core
just develop
```

如果需要打包：

```bash
just wheel
```

## `fly_ruler_std`

`fly_ruler_std` 通常作为 Python 包部署在建模与仿真环境中：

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
pnpm start -- --data-dir ../../results_batch
```

### 部署关注点

- 确保数据目录可读
- 确保运行端口未被占用
- 若开发模式使用 HMR，默认与主服务共用同一端口

## 文档站

```bash
cd fly_ruler_docs
pnpm docs:dev
pnpm docs:build
pnpm docs:preview
```
