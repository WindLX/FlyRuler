# 样板使用的运行接口

本页查阅教学使用的接口，不声明全量 API 已覆盖。导入为 `import fly_ruler_core as fr`、`from fly_ruler_std.runtime import Recorder, Loader`。源码位置相对 `packages/fly_ruler/`。

## 声明接口

| 接口 | 输入与默认 | 结果及边界 |
| --- | --- | --- |
| @fr.block | 声明函数 | 调用时构建块描述，不是逐步执行数值 |
| state/dstate | 名称、dim；本例 (1,) | 连续/离散符号信号，初值在视图 build 时指定 |
| input | 名称、dim | 符号输入，不自动采样外部设备 |
| param | 名称、default；本例 [2.0] | 未覆盖时由 p.default 使用默认值 |
| dynamics | 状态到导数的映射 | 声明方程，不立即积分 |
| next_step | 离散状态到下一步的映射 | 本步计算下一离散状态 |
| output | 输出名、表达式 | 块输出，由 System 显式 export |
| `u >> plant.u` / export | 连接或输出映射 | 建立拓扑，不代替运行循环 |

本任务除时间按秒外都是无量纲教学量。真实模型需声明单位、坐标、shape；符号表达式不可用 Python 真值分支。

## CompilerSpec 和 Compiler

| 设置 | 实际默认 | 样板含义 |
| --- | --- | --- |
| backend | `fr.backends.numpy` | 三 backend 对象分别编译 |
| integrator | None | 明确 "euler"，不依赖隐式选择 |
| dt | 0.01 | 本例 0.1 秒 |
| artifact_dir | `Path("build/flyruler")` | 各后端独立目录 |
| cache_policy | "reuse" | 本例 "rebuild"；其他合法值 readonly/off |
| so3_integrator | "rkmk" | 本例无 SO3 状态 |
| verbosity / color | "quiet" / True | 显示设置，不改数值 |

`Compiler(spec).compile(builder)` 返回 CompiledModel。非法 backend/cache 设置产生 TypeError/ValueError；结构问题查看编译诊断。artifact 不等于记录。

源码：`python/fly_ruler_core/compiler.py`、`runtime/model.py`。

## 变量视图和数组表示

x/xd/u/p/y 是描述布局的 VariableView。`build({完整路径: 值})` 合成后端向量；未给项使用声明默认值或零。`p.default()` 使用默认参数。不能 build 的视图产生 TypeError，值与声明不符产生含路径的 ValueError。

`read(array, by="path")` 返回完整路径到对应数组的映射，by 默认 name；非法 by 或元素数不匹配产生 ValueError。短名只有唯一解析时成立，正式用法优先完整路径。

| 后端 | 函数数组 | 单信号声明 | 宿主转换注意 |
| --- | --- | --- | --- |
| NumPy | ndarray 平铺 (n,) | 本例 (1,) | read 按信号切片 |
| CasADi | DM 列向量 (n,1) | 同一声明 | to_numpy 保留列形状，断言显式 reshape(-1) |
| JAX | Array 向量 (n,) | 同一声明 | 首次使用前 CPU x64，记录前转 NumPy |

`backend.runtime.to_numpy(value)` 显式转换，不改状态时序。宿主输入 shape 影响 read 切片表示，样板比较时统一一维。

源码：`runtime/variable.py`、`runtime/backend.py`。

## discrete_fn

`discrete_fn(t, x, xd, u, p) → (x_next, xd_next, y, effects)`。

t 是本次推进前时间，x/xd 是旧状态，u/p 是本步输入/参数，均按变量视图布局构造。本例 n_x=n_xd=n_u=n_p=1。y 可能包含块内和根导出输出，按视图定位，不假设只有两项。

x_next/xd_next 是新状态，y/effects 使用新连续状态和旧离散状态，不用新 xd 再求一次输出。见[时序](../concepts/state-timing.md)。函数不自动记录，不管理外部硬件生命周期。本例零 effects 仍返回空数组。

三后端十步验收 abs tol=1e-12、rtol=0，适用于 NumPy/CasADi/JAX CPU x64；不宣称 GPU/native 验收。

## Recorder

`Recorder(model, output_dir="./results")` 创建输出目录并维护内存样本。record 的 step/time 必填，x/xd/y/u/p/effect 默认 None，batch_idx 默认 0。支持 NumPy、数值序列或路径/名称映射；本样板显式转换后端数组，不直接传 DM/JAX Array。

不传某类就不记录该类，不替你填状态或安排时间戳。样板没有记录 p/effect，不能假定文件包含它们。

`save(filename="simulation_data")` 写 `<stem>.parquet` 与 `<stem>_metadata.json`。无样本时提示并返回，不生成空的“成功文件”；同名文件写入覆盖，应选任务专属目录。record 只是内存写入，save 不推进状态。clear 清内存样本与记录类别，不删除落盘文件。

源码：`python/fly_ruler_std/runtime/record/recorder.py` 及同目录 types.py/layout.py。

## Loader

`Loader(data_dir, filename="simulation_data", *, model)` 读取两文件，model 为必需关键字。文件缺失、JSON/Parquet 无效，错误来自相应读取边界，不能当作无数据。

get_x/get_xd/get_y/get_u/get_p/get_effect 参数结构相同：

```python
get_x(path=None, index=None, time_range=None, *, batch_id=None)
```

| 参数                   | 语义和返回                               |
| ---------------------- | ---------------------------------------- |
| path=None              | 类别全部列 (N,total_dim)，缺类别则 (N,0) |
| 完整 path              | 信号 (N,signal_dim)，缺数据 KeyError     |
| index=None             | 保留二维                                 |
| index + 多分量 path    | 选分量为 (N,)，越界 IndexError           |
| index + 标量 path      | 现行实现忽略 index，仍为 (N,1)           |
| index + path=None      | 类别拼接数组的列索引                     |
| time_range=(start,end) | time 闭区间，不插值或重采样              |
| batch_id               | 筛指定 batch，默认全部                   |

Loader 将记录布局简写映射为完整路径，不修改旧列格式；支持对应记录名别名，不承诺任意局部短名都可用。重复局部名使用完整路径。

`get_dataframe(batch_id=None)` 返回 Polars DataFrame，也含 batch/step/time。教学文件十行、time 0.1~1.0，不自动解释步前/步后。

源码：`python/fly_ruler_std/runtime/record/loader.py`；真实回归：`tests/std/runtime/test_record_loader_roundtrip.py`。
