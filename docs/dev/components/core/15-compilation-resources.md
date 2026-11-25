# 编译资源：预算与阶段诊断

声明层限制实际 DAG 的节点数与依赖深度，编译器在阶段边界提供表达式规模与耗时观测。进程生命周期与内存隔离由调用方管理。用户入口与示例见[编译资源指南](/guide/delivery/compile-budget)。

## 一次声明固定一份选项

`api/_build.py` 定义公开的 `BuildOptions` 与 `build_options`，由 `api` 入口导出。前者是不可变配置，后者仅临时设置随后顶层构建的默认值。`System.build()` 开始时读取一次：三个预算和 `include_effects` 交给 Rust builder，数组外置阈值传给本次资产收集器。未选中的 effect 不登记为执行图的根，但 Python 参数仍会求值，临时表达式仍计入声明创建预算。

Rust builder 以公开完整路径统一登记整树诊断目录并检查重复声明，封口时核对组保留名单。根 SystemIR 的 `effect_catalog` 进入规范源 IR 和准备缓存身份，`ModelProgram` 从该源构造只读目录。编译计划、变量布局和目标 ABI 仅由保留的根派生，不按组重新排序；旧产物没有完整目录时查询显式返回 `None`。

外层上下文可以涵盖多个顺序构建，也可以在构建之外嵌套覆盖；退出时通过 ContextVar token 恢复。活动声明内进入上下文明示失败，不把局部 with 误认为子树选项。全局累计预算不会因进入嵌套系统重置。ContextVar 只隔离绑定，不赋予 Rust 线程局部 builder 异步并发构建能力。

## 预算与共享存储使用同一 DAG 口径

`PySignal.expr` 和 `ExprNode::Signal.expr` 以不可变 `Arc<ExprNode>` 持有表达式体。复用信号只克隆引用和小型包装元数据，不复制整个子图。声明层不增加第二套 Python 图，也不使用全局节点仓库；句柄和 IR 的生命周期共同管理共享内存。

对表达式根 $r$，预算使用可达节点集合和最长依赖路径：

$$
N(r)=|V_r|,\qquad D(v)=1+\max_{c\in children(v)}D(c),\qquad D(leaf)=1.
$$

`ExpressionSize::from_node` 按节点身份消重并后序计算深度；单根统计成本为 $O(V_r+E_r)$，同一共享体只计一次。它在输出、方程或连接的登记边界检查 `max_expression_nodes`。每次运算只复用操作数已缓存的深度，按新包装与运算层更新，不重扫整个旧图。

`max_total_nodes` 在创建声明节点前累计预留新节点，包含之后丢弃的临时表达式，暴露为 `created_nodes`。共享引用只计新建的 Signal 包装，句柄克隆不收费，纯数值容器按一个 literal 计数。`stored_expression_nodes` 则统计完成的 IR 保留的唯一节点；它不包含已丢弃的临时表达式，但包含系统表达式装配生成的节点，可能大于 `created_nodes`。封口时同样以 `max_total_nodes` 独立限制 IR 保留总量，不与创建量相加；错误后先清理上下文，再拒绝封口。这些计数针对声明表达式，不是编译器中所有临时对象或内存分配次数。

预算状态与 builder 的可变借用分离，放在线程局部上下文中，避免在已经借用 builder 的声明函数内再次借用。进入顶层系统重置计数，嵌套块/系统更新诊断路径，退出顶层取回统计并清理。发生预算错误后状态保持失败，即便用户吞掉异常，builder 也不能正常封口。Python `ContextVar` 只负责为新构建选择 `BuildOptions`，不会改模型回调参数。

默认单根一百万可达节点、深度 512、累计两千万新建声明节点；这是模型构建规模限制，不是内存字节预测。payload 大小、第三方图和编译优化器可能在很少 IR 节点下占用大量内存，需要由调用方的运行环境管理。预算与统计不写入持久化 IR，不改变相同数值模型的 artifact key。

## 持久化保留局部节点引用

每个表达式根序列化为 `{"kind":"dag","version":1,"root":N,"nodes":[...]}`。节点表按拓扑顺序存储，`args`、`kwargs`、符号 `items` 与信号 `expr` 使用表内整数引用；literal 数组、静态属性、索引选择器与资源元数据沿用原编码，不把它们误当节点引用。引用必须指向更早的节点，加载拒绝前向引用、环、越界根和未知 DAG 版本。

表局部于表达式根；不同输出根各有自己的表。单根文档的时间和空间随存储节点与边数增长，多个根的成本是各根可达子图之和。加载以共享节点池重建表达式体，不重新展开为树。编号由结构遍历生成，关键字按名称排序，内存地址与声明会话的 `expr_id` 不参与规范内容键。

同一编码用于声明 JSON、完整 artifact schema、`ModelProgram.system_ir`、`PyExprNode.to_dict()` 与压缩 CBOR plan；Graph 使用的无表达式拓扑摘要保持原有结构。读取既有树形声明 IR 仍受支持，构建器与规范化 artifact 导出使用 DAG。计划缓存 schema 为 v9，Rust plan envelope 为 v11；旧计划按版本边界拒绝，从原声明重新 `prepare`，再 `compile`。Manifest 为 schema v7，布局版本为 v2。

## 分析和 lowering 不能重新遍历虚拟树

操作检查、资源/信号依赖分析按共享节点消重；信号路径替换、系统 Jacobian 展开和元数据推断在一次查询内复用结果。路径替换和查询保留各自作用域的 memo，不能把一个查询的局部路径映射带入另一个查询。元数据推断仍核对持久化 IR 的显式形状和实际算子结果，不靠跳过子图校验获得加速。

后端使用既有 `PyExprNode` 的 `kind/args/expr` 只读视图，不直接解析 DAG 文档；`kind` 仍表示数学节点种类。Python SSA 构建继续按表达式身份和结构去重，生成的数值语义与端口布局不变。

## 诊断沿用编译报告

`_CompilationReporter` 在目标生成时记录 `program` 的缓存命中或生成、`artifact` 的发布，以及 native 的 lowering、C 生成和工具链阶段。`compiler.prepare` 的 IR 规范化、计划缓存与 Rust 规划先于这份报告，不应把 `compilation_report.total_seconds` 当作声明到运行的总耗时；需要端到端测量时，调用方分别测量 `build`、`prepare`、`compile` 和 `runtime.bind`。生成源码字节数附在相应生成事件中，默认不输出终端日志。

耗时和日志不参与内容身份。FlyRuler 不另建诊断文件通道，不创建受限进程，也不管理系统服务。SIGKILL 无法在被杀进程内捕获；最后一条进入事件只能定位中断阶段，不能独立证明 OOM。

## 修改入口与回归

| 入口 | 责任 |
| --- | --- |
| `rust/src/ir/dag.rs` | 紧凑文档、拓扑引用、共享加载和遍历 |
| `rust/src/ir/budget.rs` | 实际可达节点数与最长依赖路径 |
| `rust/src/ffi/budget.rs` | 当前声明预算、路径、累计预留与错误 |
| `rust/src/ffi/authoring.rs`、`builder.rs` | 新节点预留、根登记检查、作用域生命周期与统计 |
| `python/fly_ruler_core/api/_build.py` | Python 声明策略上下文 |

回归覆盖小型共享递推不被虚拟展开量误拦、实际根节点超限拒绝、深度/累计预算、嵌套上下文与失败清理、call/容器输入、相同模型的缓存和数值，以及编译报告的阶段进入与完成。`test_expression_dag.py` 覆盖重复引用规模、五后端值、缓存命中、保存/加载与新进程加载；Rust DAG 测试核对共享指针恢复和无效引用拒绝。

Python 循环属于构建期声明语义，不自动转换为模型运行时循环。后者需要显式数学与导数契约，现有 `fr.math.call` provider 可以承载；当前不新增通用控制流框架。共享 DAG 限制声明规模，后端符号展开或机器码优化的预算应放在相应阶段，不能用虚拟展开树代替实际声明成本。
