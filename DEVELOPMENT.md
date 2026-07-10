# FlyRuler Core Development Guide

本文档面向 `packages/fly_ruler_core` 的开发者，描述环境准备、常用命令、测试流程与开发约束。

## 目标

`fly_ruler_core` 是 Rust + Python 绑定混合项目。开发该项目时需要同时关注：

- Rust 内核实现
- Python 绑定行为
- 编译与打包流程
- Rust 与 Python 两侧测试

## 环境准备

建议准备：

- Rust 工具链
- Python 3.12+
- `uv`
- `just`

初始化命令：

```bash
cd packages/fly_ruler_core
just setup
```

## 常用命令

### 构建

```bash
just build-dev
just build
just build-clean
```

说明：

- `just build-dev` 用于开发模式构建并安装 Python 扩展
- `just build` 仅构建 Rust 侧
- `just build-clean` 用于全量重建

### 测试

```bash
just test
just test-rust
just test-python
```

如果需要聚焦某一侧问题，优先分别运行 Rust 和 Python 测试。

### 代码质量

```bash
just check
just fmt
just fix
```

## 推荐工作流

### 日常开发

1. 修改 Rust 或 Python 代码
2. 运行 `just build-dev`
3. 运行 `just test`
4. 运行 `just check`

### 提交前

```bash
just test
just check
```

如果修改涉及 Python 接口语义，也建议手动确认一遍导入与基础调用路径。

## 目录说明

```text
packages/fly_ruler_core/
├── src/                      Rust 核心源码
├── python/fly_ruler_core/    Python 包装层
├── python/tests/             Python 测试
├── docs/                     架构文档
├── Cargo.toml
└── pyproject.toml
```

## 开发约束

### Rust 侧

- 数据结构语义必须清晰可测试
- 拓扑、路由、布局、调度相关修改应补对应测试
- 错误应保持可诊断和可传播

### Python 侧

- 高层 API 语义应与底层 Rust 结构一致
- 绑定变更不要泄露不稳定的内部细节
- 对用户可见接口的变更要同步更新 README 与文档站

## 常见问题

### Python 无法导入扩展

优先执行：

```bash
just build-dev
```

### Rust 或 Python 测试不一致

先分开运行：

```bash
just test-rust
just test-python
```

### 结构变更后文档不同步

更新顺序建议：

1. `README.md`
2. `docs/ARCHITECTURE.md`
3. `fly_ruler_docs`
4. 仓库级 `AGENTS.md`
