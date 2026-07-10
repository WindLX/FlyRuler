# 系统架构

FlyRuler 采用「Rust 内核 + Python 标准库 + Deno/Node 工具链」三层结构，并通过 `fly_ruler_proto` 连接实时状态流和外部仿真器。

## 总体视图

```text
User / Engineer
   │
   ├── fly_ruler_graph (Deno)     ← 拓扑可视化浏览
   │
   ├── fly_ruler_plot (Deno)      ← Parquet / live samples 数据可视化
   │
   ├── fly_ruler_proto (Rust)     ← 实时协议、时序数据和外部桥接
   │
   ├── fly_ruler_px4 (Python)     ← PX4 MAVLink/HIL 通信 SDK
   │
   ├── fly_stick (Rust/PyO3)      ← Linux 摇杆/手柄输入
   │
   ├── fly_ruler_rl (Python)      ← RL 训练环境（可选）
   │
   └── fly_ruler_std (Python)     ← 建模、运行、记录
         │
         ▼
      fly_ruler_core (Rust)       ← 拓扑、分析、编译
```

## 分层职责

### `fly_ruler_core` — 内核

| 模块 | 职责 |
| --- | --- |
| `model` | System / Block / Port / Topology 数据结构 |
| `ir` | 中间表示（SystemIr / ExprNode / OpRegistry） |
| `compiler` | 7 步编译管线 + CodeGen 后端（NumPy / CasADi / JAX） |
| `ffi` | PyO3 绑定：`PyIrBuilder`、`PyCompiler`、`PyCompiledPlan` 等 |
| `integrator` | `ButcherTableau` + Jinja2 模板内联积分（替代运行时 integrator 类） |
| `error` | 统一错误类型，可安全暴露给 Python |

Python 侧对应：建模 DSL（`@fr.block` / `@fr.system`）、`Compiler` / `CompilerSpec`、CodeGen 后端（NumPy / CasADi / JAX）和运行时产物 `CompiledModel`。

不包含：物理模型、Parquet 输出、Web 界面。

### `fly_ruler_std` — 标准库

| 模块       | 职责                                                          |
| ---------- | ------------------------------------------------------------- |
| `blocks/`  | 18 个标准 Block（物理、风场、连续/离散系统、执行器、连接）    |
| `libs/`    | 坐标、姿态、大气、单位、线性系统工具函数                      |
| `runtime/` | Recorder/AsyncRecorder、Loop、TrimSolver、LinearizationSolver |
| `codegen/` | CasADi 模型 → Python native、通用 C++ project 或 PX4 module   |

### `fly_ruler_rl` — 强化学习环境

| 模块 | 职责 |
| --- | --- |
| `envs/base.py` | `FlyRulerEnv` / `FlyRulerVectorizedEnv` 抽象基类与 JAX PyTree `State` |
| `envs/numpy.py` | `NumpyEnv` — NumPy backend 单环境 |
| `envs/casadi.py` | `CasADiEnv` / `CasADiVectorizedEnv` — CasADi model 经 std native codegen 后执行 |
| `envs/jax.py` | `JaxEnv` / `JaxVectorizedEnv` — JAX backend，单环境或内部 `vmap` |
| `rollout.py` | 可组合、可 `jit` 的 rollout、done 后 reset 与 batch `vmap` |
| `algorithms/` | PPO、SAC、DPC、PIDM 的 JAX/Flax NNX 算法原语，不绑定具体飞行器 |
| `nn.py` / `logging.py` / `checkpoint.py` | 网络、实验指标/manifest/TensorBoard、Orbax 与 safetensors checkpoint |

### `fly_ruler_graph` — 拓扑浏览工具

Deno 单进程应用：Hono + Vue 3 + Vue Flow + dagre。

读取 `fly_ruler_core.serializers` 输出的系统 JSON，渲染交互式节点图，支持层级导航、端口检查和接口别名展示。支持编译为单文件 CLI 可执行程序，无需运行时依赖。

### `fly_ruler_plot` — 数据可视化工具

Deno 单进程应用：Hono + DuckDB + Vue 3 + ECharts。

读取 Recorder 生成的 Parquet 结果，也可以通过 `/api/live/ws` 接收实时 samples。支持编译为单文件 CLI 可执行程序，无需运行时依赖。Parquet 是归档/离线分析格式；live samples 只保存在 Plot server 的内存环形缓冲中。

### `fly_ruler_proto` — 协议运行时

Rust + Vue 应用：protobuf/UDP 状态流、内存时序 Store、Parquet 持久化、HTTP/WS 管理 API 和内置 Web 控制台。

它面向实时状态流、会话回放和外部仿真器桥接。Python、Godot 和 MSFS 2024 绑定复用同一套 `proto/fly_ruler.proto` wire schema。

### `fly_ruler_px4` — PX4 通信 SDK

Python SDK：pymavlink transport、HIL actuator 接收、HIL sensor/GPS 发送、坐标和传感器辅助函数。

它不是仿真应用，不内置模型 adapter 或 loop。用户使用 `fly_ruler_std.runtime.loop` 组织 FlyRuler 模型、控制映射、Recorder、Plot live sink 与 PX4 I/O。

### `fly_stick` — 实时输入工具

Rust + PyO3 扩展：通过 Linux `evdev` 读取摇杆、油门杆、脚舵和手柄输入，并向 Python 暴露单设备和多设备池 API。

它位于仿真推进链路外侧，通常作为控制循环的输入源。设备描述使用 TOML 文件维护 axis / button / hat code 与工程 alias 的映射。

## 数据流

```text
Python 建模              编译                      仿真推进              持久化        可视化 / 浏览
──────────            ──────                    ────────             ────────       ─────────────
@fr.system body    PyCompiler.compile       discrete_fn           Recorder      fly_ruler_plot
  ↓                  from_builder()            ↓                    ↓               ↓
PyIrBuilder   →   Rust 7-step pipeline   continuous_fn          .save()        Hono API
  ↓             →   PyCompiledPlan      constrain_fn            → .parquet    → ECharts
fr.connect          ↓                     (x_next, xd_next, y, effects)      + .json       (数据)
fr.export      CodeGen backend
               (NumPy / CasADi / JAX)
                   ↓
                CompiledModel                                  fly_ruler_graph
                   ↓                                                ↓
            fly_ruler_rl                                     Hono API
            (reset / step)                                   → Vue Flow
                                                                (拓扑)

fly_ruler_plot 面向模型仿真数据曲线查看，支持 Parquet 文件和 live samples。

fly_ruler_proto 位于仿真推进链路外侧，接收外部状态流并提供实时监控、会话保存和回放；它可与 FlyRuler 生成的模型配合使用，也可作为独立状态中间件运行。它和 plot 的差异是：proto 管理外部飞行器状态流和会话，plot 检查模型仿真记录和实时曲线。

fly_ruler_px4 是 PX4 MAVLink/HIL 通信边界，负责消息收发和传感器 payload 辅助；模型推进、调度和安全策略留在用户 loop 中。

fly_stick 同样位于编译链路外侧，读取真实输入设备并把状态交给用户控制逻辑；用户再将其转换为模型的 `u` 向量或外部协议事件。
```

## 分析管线（Rust Core 内部）

```text
SystemIr
  → validate → materialize → route → layout → schedule → plan → artifact
  → PyCompiledPlan
```

1. **validate**：检查端口连接、维度/类型兼容性和 Block 接口契约，输出 `Diagnostic` 列表
2. **materialize**：将 `SystemIr` 实例化为 Rust `Topology`
3. **route**：解析端口连接，穿透代理链路，输出 `Routing`（旧名 `RoutingTable`）
4. **layout**：将逻辑端口映射到扁平向量空间，输出 `VectorLayout`、`SignalMapping`、`EffectLayout`（旧名 `ProbeMapping`）等；系统级输入和输出按暴露名称排序后分配 offset，避免 `HashMap` 迭代顺序导致跨进程布局漂移
5. **schedule**：按拓扑依赖生成 Block 执行顺序
6. **plan**：生成 `BlockContext`、`SlicePlan`、`VariableSpacePlan`、`VariableRefPlan`
7. **artifact**：打包为 `PyCompiledPlan`，供 Python CodeGen 后端生成 `CompiledModel` 中的 `continuous_fn`、`discrete_fn`、`constrain_fn`

参数默认值存在于 Python 元数据层，由 `fly_ruler_core` 在编译阶段收集，不影响 Rust 拓扑语义。`model.p.default()` 读取默认向量，`model.p.build({...})` 在缺失参数时自动填充。

## 扩展原则

- 新增 Block：在 `fly_ruler_std` 中实现并在对应子包显式导出
- 新增分析步骤：在 Rust `compiler/` 中添加（`check.rs` → `artifact.rs` 之间的任意步骤），保持输入/输出独立可测
- 新增 Python 绑定：通过 `ffi/` 暴露稳定抽象，不直接映射内部结构

## 非目标

以下能力不在 core 职责范围：

- 图形化建模编辑器（`fly_ruler_graph` 是只读拓扑浏览工具，不支持图形化编辑）
- 实时仿真调度器
- 分布式计算
- 内置气动数据库

## 相关页面

- [内核概览](/dev/core/)
- [拓扑模型](/dev/core/model)
- [分析管线](/dev/core/analysis)
- [编译器](/dev/core/compiler)
- [Graph 开发](/dev/graph-dev)
- [Plot 开发](/dev/plot-dev)
- [fly_ruler_proto](/dev/proto)
- [fly_ruler_px4](/dev/px4)
