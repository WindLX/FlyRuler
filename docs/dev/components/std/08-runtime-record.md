# 记录器、Parquet 布局与回读

`fly_ruler_std.runtime.record` 将模型数组转换为列式数据。`Recorder` 收集样本并整体保存，`AsyncRecorder` 提供异步入队，`Loader` 依据同一模型的布局还原信号索引。本章说明生成文件的逻辑结构，供记录器开发、数据分析和图工具集成使用。

## 从采样到文件

路径相对 `packages/fly_ruler/python/fly_ruler_std/runtime/`：

| 文件 | 职责 |
| --- | --- |
| `record/layout.py` | `RecordSample`、取值规范化、类别排序与分量列名展开 |
| `record/recorder.py` | 累积样本、批量展开、构造 Polars 表、保存 Parquet 与 JSON |
| `record/async_recorder.py` | 队列、背压与丢弃策略、后台转交同步记录器 |
| `record/loader.py` | 读取文件、按模型解析名称、路径/时间/batch 筛选 |
| `record/types.py` | `RecordKind`、`RecordValue` 与 JSON 类型 |

`record` 将各类别数组展平成宿主向量，追加一条 `RecordSample(batch_idx, step, time, values)`。路径映射通过模型变量空间组装；`y` 与 `effect` 映射中未给出的变量补零。整个类别传 `None` 表示该样本不记录该类别。设备数组应在调用边界先转换为 `model.to_numpy(...)`。

`save` 一次性构造整张表并调用 Polars 的 `write_parquet`。这是内存累积后的整体写入，不是按采样追加 Parquet，也不是流式分区存储。长运行的内存开销随样本数与记录维度增长，异步队列不会消除底层样本的内存占用。

`Recorder`、`AsyncRecorder` 和 `Loader` 接受标量 `CompiledModel` 或固定批大小 `BatchModel`。批量模型直接提供摘要、NumPy 转换和路径索引；记录器按相同单实例布局生成列名。对 `record` 的状态/输入/参数路径映射，`layout.py` 使用单行变量视图组装并保留默认值，不将单条样本解释成整个 `(B,D)` 调用。`record_batch` 仍接收时间堆叠后的 `(B,T,D)` 数组。

## 输出目录与生命周期

```text
results/takeoff/
├── takeoff.parquet
└── takeoff_metadata.json
```

`Recorder(model, output_dir="results/takeoff").save("takeoff")` 使用不带扩展名的 stem；默认 stem 是 `simulation_data`。两个文件位于同一目录。JSON 是独立的旁置文件，不是嵌入 Parquet 的 FlyRuler 元数据。

- 构造时创建输出目录，`record` 只追加内存样本。
- `save` 写出全部现存样本，同名文件覆盖；保存后不清空样本。
- `clear` 清空样本和活跃类别，不删除文件，也不重新设置构造时间戳。
- 没有样本时，`save` 打印提示并返回，不生成文件。
- Parquet 先写、JSON 后写，两次写入没有事务封装；中途失败可能留下不成对的文件。

## Parquet 的行布局

每行代表某个 batch 的一次采样。前三列固定按 `batch`、`step`、`time` 排列，其后是变量的标量分量列。

| 列 | 含义 | 典型 Polars 类型 |
| --- | --- | --- |
| `batch` | `record(batch_idx=...)` 给定的轨迹编号，默认 0 | `Int64` |
| `step` | 调用方给定的步号 | `Int64` |
| `time` | 调用方给定的仿真时间，约定单位秒 | `Float64` |
| 变量列 | 该信号的一个数值分量 | 有数值时为 `Float64`，缺失值为 null |

表的 dtype 由 `pl.DataFrame(data_dict)` 推断，没有固定 Arrow schema；整列均为 `None` 时可能推断为 `Null`。底层压缩、row group 和编码使用所安装 Polars 的默认值，FlyRuler 没有额外指定这些物理参数。

行顺序与调用顺序相同，不按时间或步号自动排序，也不去重。`step` 和 `time` 不必从零开始，记录器不会自动加入初始状态。把不同 batch 混在一起分析前，应先过滤 batch，再按需要排序。

`record_batch` 接受 `(B, T, D)` 的变量数组；`times` 可以是共享的 `(T,)` 或各 batch 独立的 `(B, T)`。`p` 还可以是 `(B, D)`，在每一步重复。批量展开先遍历 batch，再遍历 step，生成 `B × T` 行，batch 为 `0..B-1`、step 为 `0..T-1`。至少需要提供 `x`、`xd`、`y`、`u`、`effect` 中一种数组以确定 `B` 和 `T`，仅传 `p` 不够；多次批量调用会再次从 batch 0 开始。

例如两个 batch、各两次采样，三分量位置会形成这样的逻辑表（数值仅示意）：

| batch | step | time | x:pos_ned[0] | x:pos_ned[1] | x:pos_ned[2] |
| ----- | ---- | ---- | ------------ | ------------ | ------------ |
| 0     | 0    | 0.0  | 0.0          | 0.0          | 0.0          |
| 0     | 1    | 0.1  | 1.0          | 0.0          | -0.2         |
| 1     | 0    | 0.0  | 0.0          | 1.0          | 0.0          |
| 1     | 1    | 0.1  | 1.2          | 1.0          | -0.3         |

## 变量列名与排列

类别的固定顺序是 `x`、`xd`、`y`、`u`、`p`、`effect`，只输出至少一次传入过的类别。类别内部按模型 `infos` 的布局顺序展开，不按字母排序。

| 前缀      | 变量空间                           |
| --------- | ---------------------------------- |
| `x:`      | 连续状态                           |
| `xd:`     | 离散状态                           |
| `y:`      | 输出                               |
| `u:`      | 输入                               |
| `p:`      | 参数                               |
| `effect:` | 效果或探测量，对应 `model.effects` |

列名是 `类别:布局名称[分量]`。`x`、`xd`、`y`、`u`、`p` 使用 `VariableInfo.name`，局部名唯一时直接使用局部名（如 `pos_ned`），重名时增加所属块路径（如 `left.x`），并省去开头的 `Root`；`effect` 使用 `info.path` 的完整路径。不能假定所有变量列均包含 `Root...::...`，也不能用冒号的简单切分代替完整解析。

| 信号形状 | 列名示例 | 展开顺序 |
| --- | --- | --- |
| `()` 或 `(1,)` | `u:throttle` | 单列，无下标后缀 |
| `(3,)` | `x:pos_ned[0]`、`[1]`、`[2]` | 从 0 开始 |
| `(2,2)` | `y:dcm[0,0]`、`[0,1]`、`[1,0]`、`[1,1]` | C 行优先，先行后列 |
| 三维及更高 | `y:tensor[0]`、`[1]`、… | 使用展平的一维下标 |

矩阵分量值与列名都遵循公共 ABI 的行优先顺序，CasADi 内部的列优先存储不能泄露到此边界。Parquet 中没有向量或矩阵的嵌套列：每个分量都是独立列。

某类别在一个样本中未提供，则该样本在该类别的所有列写 null；若整个记录从未提供该类别，则该类别没有列。传入数组比模型空间短时，未覆盖的分量也写 null，因此调用方应先保证数组与模型维度一致。null 表示缺失，不等于零，也不等于 NaN。

## JSON 元数据布局

顶层字段由 `Recorder` 构造与 `save` 填写：

| 字段 | 内容 |
| --- | --- |
| `timestamp` | 记录器构造时的本地时间，`datetime.now().isoformat()`，不带时区偏移 |
| `compiled_model` | `model.dump()` 的可 JSON 序列化摘要 |
| `total_records` | 此次保存的行数，包含所有 batch |
| `save_timestamp` | 本次保存的本地时间，格式同 `timestamp` |
| `columns` | 与 Parquet 表顺序一致的完整列名列表，包括三个系统列 |

`compiled_model` 当前包含以下字段：

| 字段                       | 含义                                           |
| -------------------------- | ---------------------------------------------- |
| `backend`、`target`        | 数值后端与执行目标                             |
| `dt`                       | 编译模型的步长                                 |
| `n_x`、`n_u`、`n_y`、`n_e` | 连续状态、输入、输出和效果空间大小             |
| `execution_order`          | 模型执行顺序                                   |
| `artifact_key`             | 已关联产物的键，无产物时为 null                |
| `batch_size`               | 仅批量模型包含，表示 native batch 的固定实例数 |

这个摘要不是模型归档：不包含完整的变量路径映射、类型、单位、描述或默认值，也没有记录格式版本字段。列名的分量后缀不足以恢复全部形状，例如单列不能区分 `()` 和 `(1,)`，高阶张量只保留展平索引。不要把 `compiled_model` 当作可独立重建 `CompiledModel` 的序列化结果。

Graph/Plot 可以读数值列；展示完整端口信息时还需要能够关联模型产物中的描述。仅复制 Parquet 与 JSON 可以携带记录数据，但不保证携带完整的模型说明。

## Loader 如何回读

`Loader(data_dir, filename=..., model=model)` 先读取 JSON，再读取 Parquet。`model` 是必需参数，应使用与记录匹配的路径、名称和形状布局。Loader 将变量列按类别与名称分组，以模型解析布局简写到完整路径，并保存对应的列下标与形状；元数据不会替代这个模型。

- `get_dataframe(batch_id=...)` 返回 Polars 表，保持文件行顺序。
- `get_x` 等方法返回 `(N, D)` 的宿主数组，矩阵也保持展平，不恢复为 `(N, rows, cols)`。
- 非标量路径使用 `index` 选取展平分量时返回 `(N,)`；标量路径忽略 `index`，保持 `(N, 1)`。
- `time_range=(start, end)` 是闭区间过滤，不插值；不指定 `batch_id` 会返回全部 batch。
- `columns`、`total_records` 从 JSON 读取；`batches` 和 `time_range` 从实际数据计算。

不需要模型解析时，也可以直接使用 Polars 分析原始表：

```python
import polars as pl

frame = pl.read_parquet("results/takeoff/takeoff.parquet")
print(frame.schema)
print(frame.columns)
trajectory = frame.filter(pl.col("batch") == 0).sort("time")
```

选择列名应以文件中的 `frame.columns` 为准；文件本身不执行单位或坐标系转换。

## 异步队列与落盘

`AsyncRecorder` 在入队前规范化取值，后台工作协程将样本交给 `Recorder.record`。`max_queue_size=0` 表示无界；正数表示有限容量。

| 操作或策略 | 实际行为 |
| --- | --- |
| `await record(...)` | 自动启动工作协程，队列满时等待空位 |
| `record_nowait(...)` | 尝试立即入队，不等待 |
| `drop_policy="raise"` | `record_nowait` 队列满时抛 `asyncio.QueueFull` |
| `drop_newest` | 丢弃当前样本，返回 `False` |
| `drop_oldest` | 移除最旧待处理样本，放入当前样本，返回 `True` |
| `await flush()` | 等待队列处理完，将样本转入底层记录器内存 |
| `await save(stem)` | 先 flush，再在线程池中保存两个文件 |
| `await close()` | 收尾并关闭工作协程，默认不落盘 |
| `await close(save=True, filename=stem)` | 保存后关闭 |

`pending` 是队列中的待处理数量，不含已转入内存的样本，也不能表示文件中尚未保存的全部记录数。上下文管理器退出时调用默认的 `close()`，需要文件时仍应显式 `await save(...)`。

## 改动影响与验证

列名、类别顺序或展平规则变化时，同步修改 `layout.py`、`loader.py`、Graph/Plot 的数据解析与 Python 导出。异步记录必须继续使用相同的布局规则，不能引入独立的文件格式。元数据字段变化还影响产物关联与工具中的端口展示。

在 `packages/fly_ruler/` 运行：

| 命令 | 覆盖 |
| --- | --- |
| `just test-python-one tests/std/runtime/test_record_loader_roundtrip.py` | 完整路径、布局简写和重复局部名往返 |
| `just test-python-one tests/std/runtime/test_loader.py` | 列映射、路径和筛选 |
| `just test-python-one tests/std/runtime/test_async_recorder.py` | 队列与丢弃策略 |

教学示例 `examples/std/record.py` 展示同步、批量、异步与回读；跨后端记录可参照 `examples/mainline/hybrid_system.py`。

## 相关页面

- [运行时导览](03-runtime.md)
- [循环与记录调度](07-runtime-loop.md)
- [记录与回读（用户手册）](/guide/components/std/03-record)
- [记录目录的使用方式](/guide/runtime/recording)
- [Record API](/api/std/runtime/record/index)
