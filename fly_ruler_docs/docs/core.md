# fly_ruler_core

## 定位

`fly_ruler_core` 是整个工作区的内核层，面向结构建模与分析，而不是直接面向最终用户的完整仿真工作流。

## 主要功能

- 系统、Block、端口、连接的统一拓扑表达
- 路由分析
- 信号与状态布局分析
- 执行顺序分析
- Python 绑定

## 使用场景

- 作为 `fly_ruler_std` 的底层依赖
- 为高层建模代码提供编译目标
- 为运行时求解器提供结构化分析结果

## 开发命令

```bash
cd packages/fly_ruler_core
just setup
just develop
just test
just check
```

## 接口视角

### Rust 侧

- `model`
- `analysis`
- `ffi`
- `error`

### Python 侧

- `fly_ruler_core.core`
- `fly_ruler_core.compiler`
- `fly_ruler_core.serializers`

## 文档入口

- 项目 README
- `docs/ARCHITECTURE.md`
- `DEVELOPMENT.md`
