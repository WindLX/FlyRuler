# 端到端工作流

FlyRuler 的常见工作流是：声明 System → 用指定 backend 编译 → 构建 `x/xd/u/p` → 单步推进或交给 runtime loop → Recorder/Plot 检查结果。模型本身不隐式执行多步 rollout。

## 1. 建模与编译

使用 canonical snippet 中的最小 System。真实模型通常把 Block、参数和导出信号拆到独立模块，但编译契约不变：backend 只在 `CompilerSpec` 中指定，`compile()` 只接收 builder。

<<< @/snippets/core_minimal.py

如需检查拓扑，导出轻量 JSON：

```python
fr.dump_system_to_file(builder, "demo_system.json")
```

Graph 默认展示语义 Block、subsystem 和 mini expression 节点；大 resource/参数 payload 只以外置引用摘要出现。

## 2. 仿真、记录与可视化

<<< @/snippets/std_runtime.py

离线仿真可直接循环调用 `model.discrete_fn()` 或使用 `run_sync()`。输入、控制器、动力学、传感器和 I/O 有独立频率时，使用 `LoopTask` + `run_async_realtime()`，并通过 `wait_for`、`TaskMode` 和 `OverrunPolicy` 明确依赖和慢任务策略。

`Recorder` 保存 Parquet；实时曲线使用 `LivePlotSink` 或 `AsyncLivePlotSink` 连接 `fly_ruler_plot`。Plot 既可读取落盘 Parquet，也可把 `/api/live/ws` source 当作普通数据源。

## 3. 进入其他目标

- 配平与线性化：以 CasADi backend 编译，使用 [TrimSolver](/guide/runtime/trim-solver) 与 [LinearizationSolver](/guide/runtime/linearization-solver)。
- 原生或嵌入式模型：使用 [Codegen API](/api/std-api) 导出 Python native、通用 C++ 或 PX4 external module。
- PX4：用户拥有自己的模型 loop 与输入映射，使用 [PX4 SDK](/guide/px4) 发送 HIL 传感器、接收 actuator controls。
- 参考模型：从 [模型库](/guide/models/) 选择 quad、GTM 或 F-16。
