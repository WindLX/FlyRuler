# 声明、编译与执行

模型先描述信号与关系，再选择后端。Python 声明函数构造模型，不是每个时间步都调用的数值函数。

## 三个阶段

| 阶段 | 输入 | 输出 | 你负责什么 |
| --- | --- | --- | --- |
| 声明 | Block/System、信号、连接 | Rust builder 中的模型 | 方程、单位、shape、名称和组合边界 |
| 编译 | builder 与 CompilerSpec | CompiledModel、诊断、artifact | 后端、积分器、dt、缓存和产物位置 |
| 执行 | time、x、xd、u、p | 更新状态、输出、effects | 初值、输入策略、循环和记录 |

Block 中的 state/input/param 是符号信号。dynamics 声明导数，next_step 声明离散更新。用 Python if 判断符号表达式的数值并不等于声明分段动力学，应使用 core 支持的符号操作。

System 实例化、命名、连接并 export。先把单块方程写清，再组合成可检查的系统；复用 std 物理和工程能力，避免每个模型复制公式。

## 实现边界

使用者通过 DSL、Compiler 和变量视图操作系统，不依赖 Rust 的数字 PortId。不同后端的数组表示可以不同，连续/离散状态与输出时序必须一致。

内部 model、ir、compiler、ffi 分层；FFI 暴露入口，不承载平行算法。Python 资源 payload 留在 Python，Rust 消费编译元数据。见 [core 实现导航](../components/core/index.md#实现导航与修改边界)。

## 编译后先看什么

先看诊断、系统名称与变量路径，再构建状态/输入/参数。不假定固定数组下标永远对应某个状态；变量视图把具名契约转换成后端布局。

artifact 保存编译产物、支持 Graph 与恢复。缓存策略决定是否重建，不改变物理含义。样板用 rebuild 明确生成本次产物。

接下来读[混合状态时序](state-timing.md)，运行[完整任务](../start/first-task.md)。
