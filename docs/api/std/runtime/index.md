# fly_ruler_std.runtime

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

标准运行时子包：记录、循环、配平与线性化工具。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`AsyncRealtimeLoop`](loop/runner.md#asyncrealtimeloop) | 类 | [fly_ruler_std.runtime.loop.runner](loop/runner.md) |
| [`AsyncRecorder`](record/async_recorder.md#asyncrecorder) | 类 | [fly_ruler_std.runtime.record.async_recorder](record/async_recorder.md) |
| [`LinearizationSolver`](linearize/solver.md#linearizationsolver) | 类 | [fly_ruler_std.runtime.linearize.solver](linearize/solver.md) |
| [`LinearizationSpec`](linearize/spec.md#linearizationspec) | 类 | [fly_ruler_std.runtime.linearize.spec](linearize/spec.md) |
| [`Loader`](record/loader.md#loader) | 类 | [fly_ruler_std.runtime.record.loader](record/loader.md) |
| [`LoopStats`](loop/task.md#loopstats) | 类 | [fly_ruler_std.runtime.loop.task](loop/task.md) |
| [`LoopTask`](loop/task.md#looptask) | 类 | [fly_ruler_std.runtime.loop.task](loop/task.md) |
| [`OverrunPolicy`](loop/task.md#overrunpolicy) | 类 | [fly_ruler_std.runtime.loop.task](loop/task.md) |
| [`Recorder`](record/recorder.md#recorder) | 类 | [fly_ruler_std.runtime.record.recorder](record/recorder.md) |
| [`SimulationContext`](loop/context.md#simulationcontext) | 类 | [fly_ruler_std.runtime.loop.context](loop/context.md) |
| [`SyncLoop`](loop/runner.md#syncloop) | 类 | [fly_ruler_std.runtime.loop.runner](loop/runner.md) |
| [`TaskMode`](loop/task.md#taskmode) | 类 | [fly_ruler_std.runtime.loop.task](loop/task.md) |
| [`TrimSolver`](trim/solver.md#trimsolver) | 类 | [fly_ruler_std.runtime.trim.solver](trim/solver.md) |
| [`TrimSpec`](trim/spec.md#trimspec) | 类 | [fly_ruler_std.runtime.trim.spec](trim/spec.md) |
| [`make_discrete_model_task`](loop/helpers.md#make_discrete_model_task) | 函数 | [fly_ruler_std.runtime.loop.helpers](loop/helpers.md) |
| [`run_async_realtime`](loop/runner.md#run_async_realtime) | 函数 | [fly_ruler_std.runtime.loop.runner](loop/runner.md) |
| [`run_sync`](loop/runner.md#run_sync) | 函数 | [fly_ruler_std.runtime.loop.runner](loop/runner.md) |
