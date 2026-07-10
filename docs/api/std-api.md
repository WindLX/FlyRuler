# Std Python API

`fly_ruler_std` 在 core 上提供标准 Block、工程函数、运行时工具和多目标 codegen。所有模型公式通过 core Signal 与 backend 协议表达，不直接绑定某一种数组后端。

## Block 与函数库

```python
from fly_ruler_std.blocks.actuator import SimpleActuator, SimpleActuatorConfig
from fly_ruler_std.blocks.continous import StateSpace, StateSpaceConfig
from fly_ruler_std.blocks.discrete import Delay, DelayConfig, Memory, MemoryConfig
from fly_ruler_std.blocks.physics import ConstantGravity, RigidBody6DOF, WGS84Gravity
from fly_ruler_std.blocks.wind import DrydenTurbulence, SteadyWind, WindShear
from fly_ruler_std.libs import atmosphere, coordinates, rotation, units
```

每个 Block 以 Pydantic config 初始化，例如 `StateSpace(StateSpaceConfig(xdim=2, udim=1, ydim=1), name="plant")`。Block 端口、状态和参数以其页面及实际 config 为准；不要使用旧的嵌套 `StateSpace.Config` 写法或 runtime backend 类。

函数库包含 `atmos76`、坐标变换、SO3/quaternion 运算、单位转换和 `linear_system` 的分析、综合、离散化与变换函数。

## Runtime

```python
from fly_ruler_std.runtime import (
    AsyncLivePlotSink,
    AsyncRecorder,
    AsyncRealtimeLoop,
    LinearizationSolver,
    LinearizationSpec,
    LivePlotSink,
    LoopTask,
    OverrunPolicy,
    Recorder,
    SimulationContext,
    TaskMode,
    TrimSolver,
    TrimSpec,
    run_async_realtime,
    run_sync,
)
```

- `Recorder` 写入 Parquet 与 metadata；`AsyncRecorder` 在 asyncio worker 中排队记录。
- `LivePlotSink` / `AsyncLivePlotSink` 接受 base URL 或完整 WebSocket URL，并自动规范化到 `/api/live/ws`。
- `LoopTask` 使用 `TaskMode.BLOCKING`、`TaskMode.BACKGROUND` 或 `TaskMode.DETACHED`，并用 `OverrunPolicy` 表示慢任务策略；`run_sync()` 用于确定性固定步长，`run_async_realtime()` 用于 soft realtime。
- Trim 和 Linearization 需要 CasADi backend；变量访问和约束使用完整路径。

<<< @/snippets/std_runtime.py

## Codegen

`codegen(model, CodegenConfig())` 保持现有 Python native module 行为。`export_codegen_project()` 生成可二次开发的源码工程：

```python
from fly_ruler_std.codegen import CodegenConfig, export_codegen_project

project = export_codegen_project(
    casadi_model,
    CodegenConfig(target="cpp_project", output_dir="generated/controller"),
)
```

`CodegenConfig.target` 为 `"native_python"`、`"cpp_project"` 或 `"px4_module"`。PX4 target 生成 out-of-tree external module skeleton，不决定 uORB topic、控制器接口或板级配置；它拒绝 batch/vectorized codegen。

<<< @/snippets/codegen_project.py

相关页面：[Block 总览](/guide/blocks/)、[运行时工具](/guide/runtime)、[PX4 SDK](/guide/px4)、[标准库架构](/dev/std/)。
