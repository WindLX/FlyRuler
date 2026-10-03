# 运行时

`runtime/` 包含 `env/`、`loop/` 与 `record/` 三类设施：`env/` 为已编译模型提供环境状态与单步适配，`loop/` 驱动仿真时间，`record/` 把样本落成 Parquet 与元数据。它们都消费编译模型或执行函数，不碰声明期。

## 环境包装

`runtime/env/` 提供 `State`、`FlyRulerEnv`、`FlyRulerVectorizedEnv` 与 NumPy、JAX、CasADi/native 后端的构造器。其职责是把已编译模型的默认状态、单步推进结果和 effects 封装为 `reset` / `step` 接口；reward、done、episode 策略、rollout 与 Gym 注册属于上层 RL 应用，不进入该子包。内部 `EnvironmentRuntime` 只连接模型执行函数、变量布局、默认值、时间步长和可选资源所有者，不是公开入口。

后端构造器分别位于 `env/numpy.py`、`env/jax.py` 与 `env/casadi.py`，共享状态和通用适配逻辑由 `env/base.py` 维护。NumPy 环境不导入 JAX；JAX 依赖在构造 JAX 环境时加载并把 `State` 注册为 PyTree；CasADi 环境将符号模型转换为 native NumPy 执行，批量构造依赖 C++ 工具链。转换得到的 native 模型运行时持有临时模块目录的所有者，因此目录随环境运行时存活。

### 环境状态流

`reset(x=None, xd=None, p=None, u=None, custom_data=None)` 创建一次新的状态：缺省 `x`、`xd` 分别由 `model.x.build()`、`model.xd.build()` 构造，缺省 `p` 来自 `model.p.default()`，`u` 为零；批量包装器将这些默认向量按环境数重复为 `(B, n)` 布局，时间和步数仍为共享标量。它用 `t=0` 调用连续函数计算初始 `y` 与 `effects`，再将这些值及输入写入 `State`。

`step(state, u)` 将当前时间、状态、离散状态、输入和参数交给 `discrete_fn`，用结果构造新的 `State`，递增步数并将时间加上 `dt`；返回的 info 只含本步 `effects`。包装器不持有可变 episode 状态，不隐式 reset，也不复制 `custom_data`。`State` 是 `frozen=True` dataclass，限制字段重新赋值但不深度冻结数组或字典；`step` 将同一 `custom_data` 对象引用带到新状态，由调用者管理其修改与所有权。

JAX 构造器惰性导入 JAX 并显式注册 `State.tree_flatten` / `tree_unflatten`，让状态本身可作为 `jax.jit`、`jax.vmap` 的输入输出。NumPy 导入路径保持无 JAX 依赖。批量 JAX 包装用 `jax.vmap` 适配单环境模型函数；CasADi 批量包装则将 CasADi 模型转换为 native `BatchModel`，把 native 模型的临时目录所有权交给环境运行时。

| 模块            | 内容                                                 |
| --------------- | ---------------------------------------------------- |
| `env/base.py`   | `State`、单步与批量基类、后端无关运行时和默认状态流  |
| `env/numpy.py`  | 直接包装 NumPy `CompiledModel`，不加载 JAX           |
| `env/jax.py`    | 惰性加载 JAX，构造单环境或经 `vmap` 包装的定长批次   |
| `env/casadi.py` | 转换为 native NumPy 模型，并由运行时持有临时模块目录 |

## 循环

| 模块 | 内容 |
| --- | --- |
| `loop/task.py` | `LoopTask`（任务描述，`__post_init__` 做校验）、`TaskMode`、`OverrunPolicy`、`LoopStats` |
| `loop/context.py` | `SimulationContext`：任务间共享状态，`request_stop(reason)` 请求收尾，`advance()` 推进内部计数 |
| `loop/runner.py` | `SyncLoop`（确定性定步长）、`AsyncRealtimeLoop`（软实时）、`run_sync(...)` 入口；内部有 `_TaskRuntime._due`、`_sort_tasks`、`_interval_steps`、`_validate_tasks` |
| `loop/helpers.py` | `make_discrete_model_task(...)`：为离散编译模型造一个标准任务 |

设计要点：

- **排序先于执行**：`_validate_tasks` 与 `_sort_tasks` 在开跑前把任务顺序定下来，`wait_for` 只能依赖更早的任务，环依赖直接报错。
- **确定性**：`SyncLoop` 按固定步长推进，同一输入与同一后端重复运行结果一致；`AsyncRealtimeLoop` 只保证软实时。
- **超限可见**：每个任务一份 `LoopStats`，`_record_runtime` 记录运行时与超限次数；`OverrunPolicy` 决定追不上时是继续、跳过还是停。
- **停止是协作的**：任务里调 `ctx.request_stop("原因")`，循环在步边界收尾并保留 `ctx.stop_reason`。

`make_discrete_model_task` 是最常用的起步方式：给定模型、步长与记录回调，它产生一个符合调度协议的任务，把 `discrete_fn` 的结果写回上下文。

## 记录

| 模块 | 内容 |
| --- | --- |
| `record/layout.py` | `RecordSample`、`normalize_record_value`、`columnar_data`、`column_names`、`ordered_kinds`：样本布局与列命名 |
| `record/recorder.py` | `Recorder`：`record`、`record_batch`、`clear`、`save(filename="simulation_data")`、`samples`、`metadata` |
| `record/async_recorder.py` | `AsyncRecorder`：用 asyncio 队列包同步记录器，`pending` 看积压，`record_nowait` 不阻塞，队列满时按 `_drop_oldest` 策略处理 |
| `record/loader.py` | `Loader`：解析列名（`_parse_column_name`、`_build_column_map`），`get_dataframe`、`get_x`/`get_xd`/`get_y`/`get_u`/`get_p`/`get_effect`、`metadata`、`columns`、`total_records`、`timestamp`、`save_timestamp` |
| `record/types.py` | 记录子包共用的类型别名 |

列名规则是 `类别:完整路径[分量]`，由 `layout.py` 统一生成；`Loader` 反向解析时靠同一套规则，所以**记录与回读必须用同一个模型**。

落盘形态：`save(filename)` 把样本写成同名 Parquet，并写一份 JSON 元数据（含模型路径、时间戳与列信息）。图工具（`fr-plot serve --data-dir <目录>`）直接读这个目录。

## 典型用法

```python
from fly_ruler_std.runtime.loop import (
    LoopTask,
    SimulationContext,
    SyncLoop,
    make_discrete_model_task,
)
from fly_ruler_std.runtime.record import Loader, Recorder

ctx = SimulationContext(dt=model.dt)
ctx.state["x"] = model.x.build({...})
ctx.state["xd"] = model.xd.build()
ctx.state["u"] = model.u.default()  # 输入没有缺省值时改用 model.u.build({路径: 值})
ctx.state["p"] = model.p.default()

recorder = Recorder(model, output_dir="results/hover")


def record_step(ctx: SimulationContext) -> None:
    recorder.record(
        ctx.step,
        (ctx.step + 1) * ctx.dt,
        x=ctx.state["x"],
        xd=ctx.state["xd"],
        y=ctx.state["y"],
        u=ctx.state["u"],
        p=ctx.state["p"],
        effect=ctx.state["effects"],
    )


model_task = make_discrete_model_task(model, name="integrate", rate_hz=100.0)
record_task = LoopTask(
    name="record",
    fn=record_step,
    rate_hz=100.0,
    stage="record",
    wait_for=("integrate",),
)
loop = SyncLoop(ctx, [model_task, record_task])
loop.run(max_steps=2000)
recorder.save("hover")

# 回读
loader = Loader("results/hover", filename="hover", model=model)
df = loader.get_dataframe()
u = loader.get_u()
```

`SyncLoop` 不内置记录参数：记录是挂在 `record` 阶段的一个 `LoopTask`，回调里自己调 `recorder.record(...)`。`make_discrete_model_task` 把 `x`、`xd`、`u`、`p` 从 `ctx.state` 取出、推进一次并写回 `x`、`xd`、`y`、`effects`，所以记录任务要 `wait_for=("integrate",)`。

异步场景把 `Recorder` 换成 `AsyncRecorder`：实时循环里用 `record_nowait` 避免阻塞推进，退出前 `await flush()` 与 `await close()`，否则尾部样本会丢在队列里。

## 二次开发注意

- **新任务类型走 `LoopTask`**：不要绕过调度自己写 while 循环，否则超限统计、停止语义与确定性都会破。
- **记录与回读成对修改**：改动列命名规则要同时改 `layout.py` 与 `loader.py`，并让旧数据不可读（宁可直接报错，也别猜）。
- **队列有界**：异步记录器的队列长度与丢弃策略是显式的取舍，写清楚给使用者。
- **形状先归一**：样本进记录器前用 `normalize_record_value` 统一形状，别让下游各取所需。

## 验证

| 命令 | 覆盖 |
| --- | --- |
| `just test-python-one tests/std/runtime` | 循环与记录的测试 |
| `just test-python-one tests/std/runtime/test_env.py` | 环境默认值、reset/step、PyTree 与 native 批次 |
| `python examples/std/env.py` | NumPy 环境默认演示；`--backend jax` 或 `casadi` 运行可选后端 |
| `python examples/std/record.py` | 记录与回读示例可跑 |
| `just test-python-one <path>` | 单个测试文件 |

## 相关页面

- [架构与分层](01-architecture.md)：运行设施的边界
- [库与求解器](04-libs-solvers.md)：配平与线性化
- [记录与回读（使用者视角）](/guide/components/std/03-record)：公开 API 与结果字段
