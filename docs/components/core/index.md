# core：声明、编译与后端

core 把具名信号模型编译成可执行系统，负责 DSL、Rust 模型/IR/编译器、后端 lowering、artifact 与代码生成。具体飞机参数和业务循环由模型与调用者负责。

它属于 `fly-ruler`，导入 `fly_ruler_core`。[完整任务](../../start/first-task.md)展示日常范式，[参考](../../reference/hybrid-runtime.md)给出这条路径的接口。

## 日常范式

1. Block 定义状态、输入、参数、方程和输出。
2. System 组合、命名、连接，export 对外输出。
3. 配置后端、积分器、dt 和 artifact 策略，调用 Compiler。
4. 用变量视图按完整路径构造数组，再执行循环。
5. 问题先看诊断与路径，用 Graph 检查拓扑。

`Root.plant::x` 是 Root 下 plant 拥有的 x；`Root::position` 是根 export 的输出。完整路径是公共定位契约；短名只有唯一解析时方便，模型增大时不宜依赖。

## 数值与约束

连续导数与离散更新不同。Euler 是样板为了手算，真实模型的精度与稳定性需独立分析。单位、坐标、shape 和时间由模型设计声明，不能从名称推断。

后端共享编译语义；[输出时序](../../concepts/state-timing.md)解释新离散状态与输出为何不总同步。数组下标来自编译布局，优先变量视图。

artifact 供复用与 Graph，Parquet 供分析与 Plot；不把缓存内部目录当成永久公共命名。

## 实现导航与修改边界

以下路径相对 `packages/fly_ruler/`。

| 修改目标 | 源码位置 | 首先验证 |
| --- | --- | --- |
| Python 声明与符号 | `python/fly_ruler_core/` 声明模块 | DSL/authoring 回归 |
| Rust 模型、IR、规划 | `rust/src/model`、`ir`、`compiler` | test-rust-one |
| PyO3 公共入口 | `rust/src/ffi` 与 `python/fly_ruler_core/_core.pyi` | Rust、wrapper、strict mypy |
| NumPy/JAX lowering | `python/fly_ruler_core/codegen/python/` | 操作一致性与轨迹 |
| CasADi/native/codegen | `python/fly_ruler_core/codegen/casadi/` | 实际生成、编译、执行 |
| artifact、变量视图 | `python/fly_ruler_core/runtime/` 与 artifact 模块 | 恢复和路径读写 |

日常使用无需追踪每个 Rust 节点或 FFI 方法；真正更改实现时，从职责明确的模块进入。

## 排障、扩展与验证

先区分声明、编译、数值失败。路径查变量视图，shape 查声明与输入，后端差异用同一个小模型比较，不加入静默 fallback。

新增符号操作先明确参数、shape、后端、数学依据、错误行为，同步 IR/编译/lowering，并用独立预期验证。PyO3 同步 .pyi；codegen 改模板并运行生成物。

在统一包运行 `just --list`。窄入口是 `check-python-core`、`test-rust-one`、`test-python-one`；共享门为 check/test。本页是样板，不替代尚待重写的全量操作、代码生成和 artifact 参考。
