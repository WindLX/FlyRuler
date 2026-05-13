# 系统架构

FlyRuler 采用「Rust 内核 + Python 标准库 + Deno 可视化工具」三层结构。

## 总体视图

```text
User / Engineer
   │
   ├── fly_ruler_plot (Deno)      ← Parquet 可视化
   │
   ├── fly_ruler_env (Python)     ← RL 训练环境（可选）
   │
   └── fly_ruler_std (Python)     ← 建模、运行、记录
         │
         ▼
      fly_ruler_core (Rust)       ← 拓扑、分析、编译
```

## 分层职责

### `fly_ruler_core` — 内核

| 模块       | 职责                                      |
| ---------- | ----------------------------------------- |
| `model`    | System / Block / Port / Topology 数据结构 |
| `analysis` | Routing → Layout → Schedule 分析管线      |
| `ffi`      | PyO3 绑定，Rust ↔ Python 桥接             |
| `error`    | 统一错误类型，可安全暴露给 Python         |

不包含：物理模型、积分算法、Parquet 输出、Web 界面。

### `fly_ruler_std` — 标准库

| 模块          | 职责                                                       |
| ------------- | ---------------------------------------------------------- |
| `blocks/`     | 18 个标准 Block（物理、风场、连续/离散系统、执行器、连接） |
| `libs/`       | 坐标、姿态、大气、单位、线性系统工具函数                   |
| `backends/`   | NumPy / CasADi / JAX 三种数学后端                          |
| `runtime/`    | Recorder、TrimSolver、LinearizationSolver                  |
| `integrator/` | Euler / Midpoint / RK4 积分器 + 流形投影                   |
| `codegen/`    | CasADi 模型 → C++ 原生代码生成（含 OpenMP 批量执行）       |

### `fly_ruler_env` — 强化学习环境

| 模块            | 职责                                                           |
| --------------- | -------------------------------------------------------------- |
| `env.py`        | `FlyRulerEnv` / `FlyRulerVectorizedEnv` 抽象基类，`State` 容器 |
| `numpy_env.py`  | `NumpyEnv` — NumPy 后端单环境                                  |
| `casadi_env.py` | `CasADiEnv` / `CasADiVectorizedEnv` — 自动 codegen 原生加速    |
| `jax_env.py`    | `JaxEnv` / `JaxVectorizedEnv` — JAX 后端，兼容 `vmap` / `jit`  |

### `fly_ruler_plot` — 可视化工具

Deno 单进程应用：Hono + DuckDB + Vue 3 + ECharts。

支持编译为单文件 CLI 可执行程序，无需运行时依赖。

## 数据流

```text
Python 建模          编译          仿真推进         持久化        可视化 / RL
──────────        ──────        ────────        ────────       ─────────
System           Compiler      discrete_fn      Recorder      fly_ruler_plot
  ↓                              ↓                ↓               ↓
Block.connect    Analysis        discrete_fn     .save()        Hono
  ↓              Pipeline        (t,x,xd,u,p)     → .parquet     API
Block.add        (Routing →      → (x', y)        + .json        API
                 Layout →                                               ECharts
                 Schedule)
                                      ↓
                              fly_ruler_env
                              (reset / step)
```

## 分析管线（Rust Core 内部）

```text
Topology → Routing → Layout → Schedule → ExecutionPlan
```

1. **Routing**：解析端口连接，穿透代理链路，建立源端口映射
2. **Layout**：将逻辑端口映射到扁平向量空间，确定状态/输入/输出/参数布局。系统级输入和输出按暴露名称排序后分配 offset，避免 `HashMap` 迭代顺序导致跨进程布局漂移
3. **Schedule**：按拓扑依赖生成 Block 执行顺序
4. **ExecutionPlan**：最终输出 `CompiledModel`，包含 `discrete_fn` 和各类构建器

参数默认值存在于 Python 元数据层，由 `fly_ruler_core` 在编译阶段收集，不影响 Rust 拓扑语义。`CompiledModel.param_defaults` 供 `build_p()` 在缺失参数时自动填充。

## 扩展原则

- 新增 Block：在 `fly_ruler_std` 中实现，使用 `@register` 自动注册
- 新增分析步骤：在 Rust `analysis/` 中添加，保持输入/输出独立可测
- 新增 Python 绑定：通过 `ffi/` 暴露稳定抽象，不直接映射内部结构

## 非目标

以下能力不在 core 职责范围：
- 图形化建模编辑器
- 实时仿真调度器
- 分布式计算
- 内置气动数据库

## 相关页面

- [内核概览](/dev/core/)
- [拓扑模型](/dev/core/model)
- [分析管线](/dev/core/analysis)
- [编译器](/dev/core/compiler)
