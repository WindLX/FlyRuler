# FlyRuler Core

`fly_ruler_core` 是 FlyRuler 的核心内核包。它使用 Rust 实现系统拓扑、模型分析、执行调度与 Python 绑定，为上层标准库和用户建模代码提供稳定底座。

## 功能概览

- 系统、Block、端口与连接的拓扑建模
- 连续状态、离散状态、输入、输出、参数的统一表达
- 路由分析、向量布局分析、执行顺序分析
- 参数默认值：`declare_param(..., default=...)` 可为缺失参数提供安全默认值
- Python 绑定与序列化支持
- 面向标准库与运行时的低层基础能力

## 适用场景

`fly_ruler_core` 适合以下工作：

- 构建分层系统模型
- 对模型进行静态结构分析
- 为运行时求解器准备编译结果
- 从 Python 使用高性能核心逻辑

如果你需要标准 Block、积分器、记录器和示例，应该配合 `fly_ruler_std` 使用。

## 安装与构建

### 开发环境

```bash
cd packages/fly_ruler_core
just setup
just develop
```

### 常用命令

```bash
just test
just test-rs
just test-py
just check
just fmt
```

## 使用方式

### Python 侧基本流程

```python
from fly_ruler_core import BlockDefinition, Compiler, CompilerSpec, System

definition = BlockDefinition().declare_param("gain", dim=(1,), default=[1.0])

system = System(...)
compiled = Compiler(CompilerSpec(...)).compile(system)
p = compiled.build_p({})  # 缺失参数会使用声明时的 default；没有 default 时补 0
```

`default` 存在于 Python Block 元数据层，Rust 侧仍只负责拓扑、布局和调度。
因此它不会改变端口维度或布局，只影响 `CompiledModel.build_p()` 以及编译期
probe tracing 使用的参数值。

### Rust 侧能力边界

Rust 侧主要负责：

- 拓扑实体管理
- 结构合法性检查
- 端口连接关系解析
- 稳定的向量布局与执行计划准备

Python 侧主要负责：

- 面向用户的建模体验
- 高层对象包装
- 标准库 Block 定义
- 参数默认值与运行时向量构建
- 与运行时工具协作

## 对外接口

### Rust 模块

| 模块       | 职责                                  |
| ---------- | ------------------------------------- |
| `model`    | 系统、Block、端口、类型与拓扑数据结构 |
| `analysis` | 路由、布局、调度与上下文分析          |
| `ffi`      | PyO3 绑定层                           |
| `error`    | 错误类型与诊断                        |

### Python 包

| 路径                                | 职责                   |
| ----------------------------------- | ---------------------- |
| `python/fly_ruler_core/core`        | 用户可见的核心对象封装 |
| `python/fly_ruler_core/compiler.py` | 编译入口               |
| `python/fly_ruler_core/serializers` | 模型序列化与反序列化   |

## 开发说明

### 开发重点

- 保持 Rust 数据模型与 Python API 的语义一致
- 新增类型或分析步骤时同步考虑 FFI 暴露方式
- 对拓扑、端口、调度相关变更优先补充测试

### 代码质量

建议每次提交前至少运行：

```bash
just test
just check
```

### 相关文档

- [DEVELOPMENT.md](./DEVELOPMENT.md)
- [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md)

## 与其他项目的关系

- `fly_ruler_core` 提供内核能力
- `fly_ruler_std` 基于 core 构建标准库与运行时
- `fly_ruler_plot` 消费 `fly_ruler_std` 记录出的 Parquet 数据


## TODO

- [x] fanout 问题，一个输入应该可直接连接多个输入，不需要手动创建 fanout 组件，可能通过 systeminputprxy支持代理多个来实现？还是为 system 显式引入 input port 更好？
- [ ] subsystem 增强，应该支持 param 代理和显示，且支持为多个 param slot 代理同一个 param
- [x] 匿名 block，来简化常见的 block 代数操作，如切片，拼接等等
- [x] fr_graph Node 的最大宽度
- [ ] fr_graph 的连接点排序似乎有问题? 但是现在又没有了
