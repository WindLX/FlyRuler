# 编译资源：声明预算与阶段诊断

递归使用中间表达式的声明可能在 `System.build()` 中就耗尽内存，还没进入 `Compiler.compile()`。用声明预算提前拒绝过大的表达式，利用阶段诊断定位编译开销；进程内存限额由应用的运行环境管理。

## 给现有声明加预算

不需要修改模型回调、端口或配置，只在调用现有 `System.build()` 时增加上下文：

```python
import fly_ruler_core as fr

with fr.build_limits(fr.BuildLimits(max_expression_nodes=200_000)):
    source = Aircraft.build("Root", cfg)
model = fr.Compiler().compile(source, target=fr.targets.numpy)
```

预算超过上限时抛出 `fr.BuildBudgetError`，错误包含 `stage=declaration`、完整块路径、算子、指标、预测规模和上限。错误在构造表达式之前产生，不会自动减少迭代次数、修改容差、降低精度或更换后端。声明失败后应重新调用 `build()`，不能继续使用半成品 IR。

默认预算如下，三项都必须是正整数，可以显式提高：

| 设置 | 默认值 | 约束什么 |
| --- | --: | --- |
| `max_expression_nodes` | 1,000,000 | 单个表达式的展开节点数，包含透明信号包装 |
| `max_expression_depth` | 512 | 依赖深度，包含信号包装 |
| `max_total_nodes` | 20,000,000 | 一次顶层构建中，构造与复制的累计预计展开工作量 |

预算采用预计展开工作量，不等于实际存活节点或字节数。同一个中间表达式被引用多次时，每次引用都计入预计展开量；内核以共享 DAG 存储表达式，不会因此复制整棵子图。`source.build_stats` 同时提供预计展开量、最大表达式、最大深度和 `stored_expression_nodes`（共享体只计一次）。数值数组大小和后端展开成本不由实际节点数代表。这些观测不进入数值 IR 或缓存身份。

上下文只影响其中新启动的构建，支持嵌套，退出时恢复外层策略，不占用模型回调的关键字参数。直接使用低层 `PyIrBuilder` 时，在 `begin_system()` 前调用 `set_build_limits()`；普通 `System.build()` 已自动应用默认或当前上下文预算。

下面的可执行示例故意声明一个过大的递归表达式，捕获错误后再编译正常模型：

<<< @/../packages/fly_ruler/examples/core/compilation_resources.py#build-limits

完整运行：

```bash
python packages/fly_ruler/examples/core/compilation_resources.py --output results/compile_resources
```

## 查看阶段与规模

`source.build_stats` 提供声明规模；`model.compilation_report` 保留既有编译事件和耗时，并补充声明规模与生成源码字节数。设置 `CompilerSpec(verbosity="detailed")` 可以在终端看到缓存定位、Rust 编译、后端生成与产物发布等阶段的开始与完成。诊断不进入缓存键。

FlyRuler 不创建受限进程或管理系统服务。需要内存隔离时由调用方配置容器、作业调度器或系统资源限制。

## 导出与加载不会恢复成展开树

`source.to_json()` 和 `Signal.to_expr_dict()` 中的表达式使用局部节点表：`kind="dag"`、`version=1`、`nodes` 与 `root`。表内整数引用表达式子节点，避免 JSON 重复嵌套同一子图。保存的 artifact、缓存定位和 inspection 使用相同的紧凑表示；加载后恢复共享表达式。

正常使用 `Compiler.compile/save/load` 不需要手工解析节点表。已有模型的端口、配置和数值行为不变。旧版本编译计划不能混用；遇到计划版本错误时，从模型声明重新 compile 生成缓存和搬迁包。

## 迭代仍应留在后端

预算是提前拒绝策略，不会把普通 Python 循环自动改成结构化循环。大量迭代优先通过 [`fr.math.call`](08-operators.md) 在 provider 中保留后端循环；同时确认其符号展开与导数能力。JAX 动态 `while_loop` 与固定长度 `scan` 的反向能力不同，CasADi 的 SX 展开也可能增加图大小。

实现原理见[开发者章节](../../../dev/components/core/15-compilation-resources.md)，精确接口见[编译资源 API](../../../api/core/compilation.md)。
