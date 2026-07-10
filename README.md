# FlyRuler Std

`fly_ruler_std` 是 FlyRuler 的 Python 标准库。它建立在 `fly_ruler_core` 之上，负责提供建模、仿真与结果记录所需的标准组件与运行时工具。

## 功能概览

- backend-independent 标准 Block 库
- CasADi 配平、线性化与原生代码生成
- 同步/异步仿真循环辅助工具
- Parquet 结果记录与 `fly_ruler_plot` 实时曲线推送
- 标准 Block 参数默认值，缺省运行时避免常见除零/非法限幅
- 面向示例和测试的参考实现

## 模块结构

| 模块            | 职责                                   |
| --------------- | -------------------------------------- |
| `blocks`        | 标准 Block 定义                        |
| `codegen`       | CasADi 模型 → 原生 C++ 代码生成        |
| `libs`          | 数学与工程工具函数                     |
| `runtime`       | Recorder、仿真循环、配平、线性化与运行时支持 |
| `examples`      | 示例程序                               |

## 安装

### 工作区开发

```bash
cd packages/fly_ruler_std
just setup
```

### Python 包使用

```bash
uv add fly-ruler-std
```

具体数值后端由 `fly_ruler_core` 的 `fr.backends` 提供。

## 使用

### 1. 声明并编译系统

```python
import fly_ruler_core as fr
from fly_ruler_std.blocks.continous import StateSpace

@fr.system
def Demo():
    u = fr.input("u", (1,))
    plant = StateSpace(
        StateSpace.Config(xdim=2, udim=1, ydim=1),
        name="plant",
    )
    u >> plant.u
    fr.export(y=plant.y)

model = fr.Compiler(
    fr.CompilerSpec(
        backend=fr.backends.numpy,
        integrator="rk4",
        dt=0.01,
    )
).compile(Demo())
```

编译后的模型推荐通过顶层变量空间构造和读取数据：

```python
p = model.p.default()
u = model.u.build({"Root::u": [0.5]})
x = model.x.build()
xd = model.xd.build()

xdot, xd_next, y, effects = model.continuous_fn(0.0, x, xd, u, p)
outputs = model.y.read(y, by="path")
```

### 2. 原生代码生成（可选）

若模型使用 `fr.backends.casadi` 编译，可进一步生成 C++ 原生实现，
获得更高执行效率并支持 OpenMP 批量化：

```python
from fly_ruler_std.codegen import codegen, CodegenConfig

# 单例 native 模型，与 core CompiledModel 保持相同 discrete_fn 契约
native = codegen(model, CodegenConfig(batch_size=1))
x_next, xd_next, y, effects = native.discrete_fn(t, x, xd, u, p)

# OpenMP 批量 native 模型（batch_size 编译时固定）
native_batch = codegen(
    model,
    CodegenConfig(vectorize=True, batch_size=16, num_threads=4),
)
# 输入增加 batch 维度：x.shape == (16, n_x)
xs_b, xds_b, ys_b, effects_b = native_batch.discrete_fn(
    t, x_b, xd_b, u_b, p_b
)
```

关键特性：
- `codegen()` 将 `continuous_fn`、`discrete_fn`、`constrain_fn` 全部下沉到 C++
- 基于内容哈希的缓存机制，相同模型重复调用直接加载缓存
- 构建时显式绑定当前运行 `codegen()` 的 Python 解释器，避免 CMake 误选系统 Python
- 自动检测 OpenMP 依赖，无 OpenMP 时回退到串行执行

### 3. 记录仿真结果

```python
from fly_ruler_std.runtime import Recorder

recorder = Recorder(model, output_dir="./results")
recorder.record(step=0, time=0.0, x=x, y=y, u=u)
recorder.save()
```

推荐传入已经构造好的 `np.ndarray` 扁平向量。为了写脚本方便，`Recorder`
仍接受 `list` / `tuple` 以及按完整路径或变量名索引的 `Mapping`；这些值会在
`record()` 边界统一转换成 `np.ndarray`，后续保存和实时推送共用同一套列布局。

异步实时仿真中推荐使用 `AsyncRecorder`。它会把记录操作放入后台队列，避免
Parquet 写入或向量转换阻塞主仿真 tick：

```python
from fly_ruler_std.runtime import AsyncRecorder

async with AsyncRecorder(model, output_dir="./results") as recorder:
    recorder.record_nowait(step=i, time=t, x=x, xd=xd, u=u, y=y)

    # 仿真结束时落盘
    await recorder.save("simulation_data")
```

如果需要实时查看曲线，可以把记录器连接到 `fly_ruler_plot` 的 live WebSocket：

```python
from fly_ruler_std.runtime import AsyncLivePlotSink, AsyncRecorder

sink = AsyncLivePlotSink(
    url="ws://127.0.0.1:18000",
    source_id="gtm_hil",
    flush_interval=0.05,
    max_batch=256,
    drop_policy="drop_oldest",
)

async with AsyncRecorder(model, output_dir="./results", live_sink=sink) as recorder:
    recorder.record_nowait(step=i, time=t, x=x, xd=xd, u=u, y=y)
```

同步代码也可以使用 `LivePlotSink`：

```python
from fly_ruler_std.runtime import LivePlotSink, Recorder

with LivePlotSink("ws://127.0.0.1:18000", source_id="sim") as sink:
    recorder = Recorder(model, output_dir="./results", live_sink=sink)
    recorder.record(step=0, time=0.0, x=x, y=y, u=u)
```

实时推送是附加路径，不替代 Parquet。`Recorder.save()` 仍会生成普通结果文件，
供离线检查和复现实验使用。

### 4. 搭建仿真循环

`fly_ruler_std.runtime.loop` 提供轻量 loop 工具，适合把 aircraft、controller、
sensor、PX4/proto/fly_stick I/O 等任务组合起来。它不隐藏用户模型逻辑，只负责
固定步长调度、任务频率、阶段顺序和慢任务策略。

确定性离线仿真可使用 `run_sync()`：

```python
from fly_ruler_std.runtime import LoopTask, SimulationContext, run_sync

ctx = SimulationContext(dt=1.0 / 400.0)
ctx.state.update({"x": x0, "xd": xd0, "u": u0, "p": p})

def aircraft_step(ctx):
    t = ctx.time
    x = ctx.state["x"]
    xd = ctx.state["xd"]
    u = ctx.state["u"]
    p = ctx.state["p"]
    x_next, xd_next, y, effects = model.discrete_fn(t, x, xd, u, p)
    ctx.state.update({"x": x_next, "xd": xd_next, "y": y, "effects": effects})

run_sync(
    ctx,
    [LoopTask("aircraft", aircraft_step, rate_hz=400, stage="dynamics")],
    duration=5.0,
)
```

实时联调可使用 `run_async_realtime()`，同步函数和 `async` 函数可以混合：

```python
from fly_ruler_std.runtime import LoopTask, SimulationContext, run_async_realtime

ctx = SimulationContext(dt=1.0 / 400.0)

tasks = [
    LoopTask("input", recv_input, rate_hz=100, stage="input"),
    LoopTask("controller", controller, rate_hz=100, stage="control", wait_for=["input"]),
    LoopTask("aircraft", aircraft_step, rate_hz=400, stage="dynamics"),
    LoopTask("record", record_step, rate_hz=50, stage="record", mode="background"),
]

await run_async_realtime(ctx, tasks)
```

常用调度参数：

| 参数 | 说明 |
| ---- | ---- |
| `rate_hz` | task 独立触发频率 |
| `stage` / `order` | 同 tick 内的阶段和顺序 |
| `wait_for` | 当前 task 需要等待的同 tick 依赖 |
| `mode` | `blocking`、`background` 或 `detached` |
| `overrun` | 慢任务处理策略：`block`、`skip`、`cancel_previous`、`queue_latest`、`allow_overlap` |

## 主要能力

### Codegen

`fly_ruler_std.codegen` 提供将 `CasADiBackend` 编译产物转换为原生 C++
实现的能力：

| 功能              | 说明                                    |
| ----------------- | --------------------------------------- |
| `codegen()`       | 顶层 API：CompiledModel → NativeCompiledModel |
| `CodegenConfig`   | 配置：vectorize、batch_size、num_threads、build_type、cache_dir |
| `NativeCompiledModel` | 原生 C++ 执行包装器 |

生成流程：
1. 将 CasADi backend 的生成函数封装为 `ca.Function`
2. `ca.CodeGenerator` 生成 `combined.c` + `combined.h`
3. 渲染 `wrapper.cpp`（pybind11 numpy binding）和 `CMakeLists.txt`
4. CMake 使用 `sys.executable` 对应的 Python 编译 `.so`
5. 动态加载并构造 `NativeCompiledModel`

缓存 key 由 CasADi 生成的 C 源码和 codegen 配置共同决定。core 会稳定系统级
输入/输出布局，因此同一模型跨进程重复 codegen 时应命中缓存。

### Backends

| 后端                  | 用途                             |
| --------------------- | -------------------------------- |
| `fr.backends.numpy`   | 调试、单元测试、快速原型         |
| `fr.backends.casadi`  | 符号推导、优化、代码生成相关工作 |
| `fr.backends.jax`     | 高性能数值计算与自动微分         |

约束原则：

- Block 实现必须面向 backend 抽象编程
- 不要在 Block 逻辑中直接绑定 `numpy`、`casadi` 或 `jax`

### Blocks

当前主库覆盖的类别包括：

- `physics`
- `continous`
- `discrete`
- `connection`
- `actuator`
- `wind`

标准 Block 的参数都声明了默认值。默认策略尽量保持中性且数值安全：

- 物理常量使用常见工程默认值，例如 `g0=9.80665`
- 矩阵模型默认静止系统，`A/B/D=0`，`C` 为可用的矩形单位阵
- 限幅类参数使用较大的有限边界，避免默认把信号夹到 0
- 会参与除法的参数使用非零默认值，例如质量、惯量、时间常数、翼展

用户仍应在真实模型中用 `model.p.build({...})` 覆盖物理参数；默认值主要用于
快速原型、测试和避免缺省参数造成的无意义 warning。

### Runtime

运行时工具当前重点是：

- `Recorder`
- `AsyncRecorder`
- `LivePlotSink` / `AsyncLivePlotSink`
- `SyncLoop` / `AsyncRealtimeLoop`
- 积分器支持
- 与编译结果协同的运行时调用

积分器由 `CompilerSpec(integrator="...")` 选择。普通状态按欧氏空间积分；
`SO3` 状态由 core 的 RKMK 代码生成路径推进。

## 输出数据与 Plot 工具

`Recorder` 会把仿真结果保存为 Parquet 数据目录，供 `toolkit/fly_ruler_plot` 直接读取。

标准约定列包括：

- `batch`
- `step`
- `time`
- 形如 `x:...`、`y:...`、`u:...` 的变量列

实时查看时，`LivePlotSink` / `AsyncLivePlotSink` 会把同样的列结构通过 WebSocket
推送到 `fly_ruler_plot`：

- 默认地址：`ws://127.0.0.1:18000/api/live/ws`
- `LivePlotSink("127.0.0.1:18000")`、`LivePlotSink("http://127.0.0.1:18000")`
  和完整 WebSocket 地址都会自动规范化到 `/api/live/ws`
- 每个实时数据源通过 `source_id` 区分
- sink 会先发送 schema，再批量发送 rows
- 默认队列策略适合实时仿真：网络慢或 plot 未启动时丢弃旧数据，不阻塞主循环
- plot 前端会把 live source 作为普通数据源展示，并支持暂停、follow latest 和清空本地 live 缓存

Parquet 不作为实时传输格式。实时数据只保存在 plot server 的内存环形缓冲中；
需要长期保存时仍应调用 `Recorder.save()`。

## 开发

### 常用命令

```bash
cd packages/fly_ruler_std
just setup
just test
just check
just fmt
```

### 示例命令

```bash
just example-recorder
just example-ss
just example-plot
just example-codegen
```

### 添加新 Block

建议流程：

1. 在合适的 `blocks/` 子模块中新增文件
2. 定义配置对象与结构
3. 为每个 `fr.param()` 提供合理 `default`
4. 保持 backend 无关实现
5. 补充测试
6. 在注册表中登记

## API 关注点

从使用者视角，最常接触的接口通常是：

- `fly_ruler_core.backends.*`
- `fly_ruler_std.blocks.*`
- `fly_ruler_std.runtime.*`

如果要理解这些 API 如何建立在核心拓扑和编译结果之上，请结合：

- `packages/fly_ruler_core/README.md`
- `packages/fly_ruler_core/docs/ARCHITECTURE.md`

## 相关项目

- `fly_ruler_core`：内核
- `fly_ruler_plot`：结果检查工具
- `fly_ruler_docs`：正式文档站


## TODO

- [x] trim
- [x] linearize
- [x] codegen (CasADi → native C++ with OpenMP batch)
- [x] sync / async realtime loop helpers
- [x] async recorder and live plot sink
- [ ] debugger
- [x] jax 为可选依赖
