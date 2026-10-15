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

预算超过上限时抛出 `fr.BuildBudgetError`，错误包含 `stage=declaration`、完整块路径、算子、指标、预测规模和上限。错误在复制操作数之前产生，不会自动减少迭代次数、修改容差、降低精度或更换后端。声明失败后应重新调用 `build()`，不能继续使用半成品 IR。

默认预算如下，三项都必须是正整数，可以显式提高：

| 设置 | 默认值 | 约束什么 |
| --- | --: | --- |
| `max_expression_nodes` | 1,000,000 | 单个表达式的展开节点数，包含透明信号包装 |
| `max_expression_depth` | 512 | 表达式树的深度 |
| `max_total_nodes` | 20,000,000 | 一次顶层构建中，构造与复制的累计预计展开工作量 |

累计工作量不等于当前存活节点或字节数。同一个中间表达式被引用多次时，树中的每次出现都会计数；数值数组的存储大小不由节点数代表。`source.build_stats` 返回累计展开量、最大表达式和最大深度；这些观测不进入数值 IR 或缓存身份。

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

## 迭代仍应留在后端

预算是提前拒绝策略，不会把普通 Python 循环自动改成结构化循环。大量迭代优先通过 [`fr.math.call`](08-operators.md) 在 provider 中保留后端循环；同时确认其符号展开与导数能力。JAX 动态 `while_loop` 与固定长度 `scan` 的反向能力不同，CasADi 的 SX 展开也可能增加图大小。

实现原理见[开发者章节](../../../dev/components/core/15-compilation-resources.md)，精确接口见[编译资源 API](../../../api/core/compilation.md)。
