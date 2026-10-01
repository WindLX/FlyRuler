# std：标准能力、记录与回读

std 提供复用 Block、工程函数、配平、线性化、仿真循环和记录工具。属于同一个 `fly-ruler`，导入 `fly_ruler_std`。本样板深入说明 Recorder/Loader；全量物理块与求解器参考在审阅同意后重写。

## 使用范式

std 的通用物理与工程块供模型组合；具体飞机的气动、推进、布局与控制映射留在模型侧。Block/libs 使用 core Signal 操作，不另写只支持 NumPy 的符号方程。

执行可用 std 运行设施，也可以像[教学程序](../../start/first-task.md)显式调用函数。显式循环展示初值、输入、更新、时序和记录位置；先确认业务时间与生命周期，再选循环方式。

## Recorder → Parquet → Loader

Recorder 用模型布局解释数组，调用者给 step/time/x/xd/y/u。每个后端先转 NumPy，再 record。save 写出 Parquet 和同 stem metadata；record 并不等于已落盘。

Loader 的 `model=` 是必需关键字，filename 不带扩展名。

| 读取 | 含义 | 样板 shape |
| --- | --- | --- |
| `get_x("Root.plant::x")` | 连续状态全部行 | `(10, 1)` |
| `get_xd("Root.plant::xd")` | 离散状态全部行 | `(10, 1)` |
| `get_y("Root::position")` | 导出输出全部行 | `(10, 1)` |
| `get_x("Root.plant::x", index=0)` | 标量保持原形状，index 不降维 | `(10, 1)` |

列名采用 `category:path[index]`；系统列 batch/step/time 不进入变量树。Recorder 当前可能写布局简写，Loader 借传入模型恢复完整路径，不改变 Parquet。局部名重复时用完整路径。

筛选参数实际为 `time_range`、`batch_id`，见[接口参考](../../reference/hybrid-runtime.md)。

## 原理和边界

Parquet 保存数值列，metadata 保存说明；Loader 根据模型 shape 与路径恢复信号。记录边界转换不改变状态与输出时序。

Recorder 不推断 SI 单位，不修正坐标，也不安排时间戳。真实模型必须声明这些契约；教学量仅用于说明运行范式。

## 排障与维护

| 问题         | 检查                                 |
| ------------ | ------------------------------------ |
| 文件不存在   | 目录、stem、save 是否执行            |
| 信号无法解析 | model 是否对应记录、完整路径是否存在 |
| 向量维度错误 | 声明 shape、记录数组与 index         |
| 时间错位     | 步前/步后、是否有初始行              |
| 求解失败     | 约束、初值、求解器诊断，不吞异常     |

| 修改目标           | 相对统一包的源码位置                              |
| ------------------ | ------------------------------------------------- |
| 写入               | `python/fly_ruler_std/runtime/record/recorder.py` |
| 路径、shape 与回读 | 同目录 `loader.py`                                |
| 循环与求解         | `python/fly_ruler_std/runtime/`                   |
| 配平/线性化        | `runtime/trim/`、`runtime/linearize/`             |
| 物理块、函数       | `python/fly_ruler_std/blocks/`、`libs/`           |

修复路径先建立真实 Recorder→Loader 往返，覆盖完整路径、重复局部名、向量 index、根输入，不只手写一份“正确文件”。

运行 `just test-runtime` 或 `just test-python-one tests/std/runtime/test_record_loader_roundtrip.py`，类型门为 `check-python-std`。新增物理能力写推导和来源，同步模型下游。
