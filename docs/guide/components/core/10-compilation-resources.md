# 编译资源：声明预算与阶段诊断

大量表达式的声明可能在 `System.build()` 中就耗尽内存，还没进入 `compiler.prepare()`。共享表达式按实际 DAG 计量，重复使用中间结果不会按虚拟展开树误拦。用声明预算提前拒绝过大的表达式，利用阶段诊断定位编译开销；进程内存限额由应用的运行环境管理。

## 给现有声明加预算

不需要修改模型回调、端口或配置，只在调用现有 `System.build()` 时增加上下文：

```python
from fly_ruler_core import runtime

from fly_ruler_core import ModelSettings, artifacts, compiler, targets
from fly_ruler_core.api import BuildOptions, build_options

with build_options(BuildOptions(max_expression_nodes=200_000)):
    source = Aircraft.build("Root", cfg)
program = compiler.prepare(source, settings=ModelSettings())
target_program = compiler.compile(program, target=targets.numpy)
model = runtime.bind(target_program)
```

预算超过上限时抛出 `BuildBudgetError`，错误包含 `stage=declaration`、完整块路径、算子、指标、实际规模和上限。新节点创建前检查累计量与深度；方程、输出和连接登记时检查单根可达节点数，不会自动减少迭代次数、修改容差、降低精度或更换后端。声明失败后应重新调用 `build()`，不能继续使用半成品 IR。

默认预算如下，三项都必须是正整数，可以显式提高：

| 设置 | 默认值 | 约束什么 |
| --- | --: | --- |
| `max_expression_nodes` | 1,000,000 | 单个已登记表达式根可达的去重节点数，包含信号包装 |
| `max_expression_depth` | 512 | 依赖深度，包含信号包装 |
| `max_total_nodes` | 20,000,000 | 累计新建声明节点和最终 IR 保留节点各自的上限 |

`source.build_stats` 中的 `largest_expression_nodes` 是最大表达式根的实际可达节点数，`expression_depth` 是最长依赖路径。`created_nodes` 累计本次声明中新建的节点；重复使用表达式只计新包装和新运算，不重计共享体，句柄克隆不计新节点。临时表达式即使最终没有接到输出，也消耗创建预算。`stored_expression_nodes` 则统计构建完成后 IR 仍持有的去重节点，不含已丢弃的临时表达式，但包含系统表达式装配生成的节点，两者不保证大小关系。封口时也用 `max_total_nodes` 核对 IR 保留总量，不把创建量与保留量相加。

这些计数不是字节数：一个 literal 可以持有大数组，后端也可能展开很大的符号图。后端展开应在对应生成或编译阶段评估，声明预算不预先按展开树收费。预算与观测不进入数值 IR 或缓存身份。

`BuildOptions` 同时包含声明预算和 `externalize_threshold` 数组编码阈值，不需要再嵌套另一种策略上下文。`build_options` 只影响其中新启动的顶层构建：在构建之外可以嵌套，内层值整体替换外层值，退出或异常时恢复；每次 build 开始固定一份配置，不能在 Block/Subsystem 回调中切换。它不占用模型回调的关键字参数。直接使用低层 `PyIrBuilder` 时，在 `begin_system()` 前调用 `set_build_limits()`；普通 `System.build()` 已自动应用默认或当前上下文预算。

下面的可执行示例故意声明一个过大的递归表达式，捕获错误后再编译正常模型：

<<< @/../packages/fly_ruler/examples/core/compilation_resources.py#build-limits

完整运行：

```bash
python packages/fly_ruler/examples/core/compilation_resources.py --output results/compile_resources
```

## 查看阶段与规模

`source.build_stats` 提供声明规模；`model.compilation_report` 记录目标生成、产物发布及 native 工具链的事件和耗时，并包含生成源码字节数。设置 `OperationContext(verbosity="detailed")` 可以在终端查看这些事件。报告不包含之前的 `System.build()` 与 `compiler.prepare()`；需要总耗时时，应分别测量声明、准备、编译和绑定。诊断不进入缓存键。

FlyRuler 不创建受限进程或管理系统服务。需要内存隔离时由调用方配置容器、作业调度器或系统资源限制。

## 导出与加载不会恢复成展开树

`source.ir.to_json()` 和 `Signal.to_expr_dict()` 中的表达式使用局部节点表：`kind="dag"`、`version=1`、`nodes` 与 `root`。表内整数引用表达式子节点，避免 JSON 重复嵌套同一子图。保存的 artifact、缓存定位和 `program.system_ir` 使用相同的紧凑表示；加载后恢复共享表达式。

正常使用 `compiler.prepare`、`compiler.compile`、`artifacts.save` 与 `runtime.bind` 不需要手工解析节点表。已有模型的端口、配置和数值行为不变。旧版本编译计划不能混用；遇到计划版本错误时，从模型声明重新 `prepare`、`compile`，再保存产物。

## 区分构建期循环与模型循环

普通 Python `for` 在模型声明时执行，用来生成方程或重复的静态结构；FlyRuler 不改写它的语义。只要实际 DAG 节点和深度在预算内，共享递推可以正常声明。

模型运行时的迭代是另一种数学操作，需要明确迭代状态、停止条件和导数语义。已有 [`fr.math.call`](08-operators.md) 允许用户在 provider 内用后端循环实现这样的算子，并声明各后端能力。不需要为了构建期循环引入通用循环算子；只有真实运行时模型需求出现时，再设计相应控制流接口。

实现原理见[开发者章节](../../../dev/components/core/15-compilation-resources.md)，精确接口见[编译资源 API](../../../api/core/api/index.md#build_options)。
