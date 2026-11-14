# 排障

对应主题：`std.*` 的通用排障。报错大致落在四段：声明与配置、编译、运行与推进、记录与回读。先按这个顺序定位，再去对应的章节看细节。

另见[错误与诊断参照](/errors/)；其中的稳定码属于具体异常类型，记录与数据读取故障按下面的文件和列信息定位。

## 先做这三件事

1. **打印路径清单**。`model.x.keys`、`model.u.keys`、`model.p.names`、`model.y.keys` 给出这个模型真实存在的路径；std 的块都在实例路径下（`Root.plant::x`），系统输入在根路径下（`Root::command`）。
2. **确认模型与设置**。`model.backend.name` 说明后端，`model.dt` 说明步长，`model.target_program.description` 说明产物来源；配平与线性化只支持 CasADi 模型。
3. **缩到最小**。`packages/fly_ruler/examples/std/` 下的示例都能独立运行，把出错系统删到只剩一个块与一条连接，问题通常自己现形。

## 声明与配置

| 报错或现象 | 原因 | 处理 |
| --- | --- | --- |
| 实例化块时报校验错误 | 必填维度缺失或非正（`xdim`、`udim`、`ydim`、`adim` 都必须大于 0） | 补齐配置；维度要为正整数 |
| 报实例名相关错误 | 标准块第一个位置参数是实例名 | 写成 `StateSpace("plant", config)` |
| 同层块名重复 | 实例名是路径的一部分 | 换实例名；同名块在不同父块下才允许重名 |
| `position_lower` / `position_upper` 校验失败 | 下界必须小于上界，长度要与 `adim` 一致 | 按维数成对给值 |
| `GroundContactConfig` 校验失败 | 接触点列表为空或名称重复 | 至少一个接触点，名称互不重复 |
| 找不到变量路径 | 少写了实例名 | 用 `model.x.keys` 对照；完整路径不省略块名 |

## 编译

| 报错或现象 | 原因 | 处理 |
| --- | --- | --- |
| 导入后端失败 | std 不额外装后端，JAX 需要 `uv add "fly-ruler[jax]"` | 装好 extras 再编 |
| 配平/线性化报「不是 CasADi 模型」 | 目标后端不对 | 用 `targets.casadi` 重新编译 |
| 改了矩阵结果没变 | 混淆固定资源与运行参数 | 参数模式用 `model.p.build(...)`；固定 SS 配置或 LPV 表改值后重新 build/compile，保留 reuse 缓存策略 |
| 参数 SS 设置 sparse=True 报错 | 参数默认零值不能确定未来非零结构 | 保留 dense 参数；矩阵不需要运行时修改时，在配置中一起给出固定 A/B/C/D |
| 离散块不前进 | 只调了 `continuous_fn` | 用 `discrete_fn`，并接住返回的 `x_next`、`xd_next` |
| SO(3) 状态漂移 | 普通积分器不满足正交约束 | 配 `so3_integrator`（`"rkmk"` 或 `"projected"`） |

## 运行与推进

| 报错或现象 | 原因 | 处理 |
| --- | --- | --- |
| 结果全零 | `build({...})` 没给的项按默认值或零填充；路径拼错同样静默 | 用 `keys` / `names` 核对路径 |
| 值取错位置 | 按索引取结果前没看键的顺序 | 用 `x_keys`、`u_keys`、`y_keys` 或 `read(..., by="path")` |
| 循环顺序不对 | 任务按 `stage` / `order` 排序 | 看 `loop.tasks`；`wait_for` 只能等更早的任务 |
| 实时循环追不上 | 软实时无法保证 | 看 `LoopStats.missed_deadlines` 与 `max_lag_s`，调整频率或 `overrun` |
| 循环退不出来 | 退出条件没触发 | 用 `ctx.request_stop("原因")`，并读 `ctx.stop_reason` |
| 传感器/风没有输出 | 输入端口没接或有零输入 | 检查连接与 `model.u.build(...)` 的入参 |

## 记录与回读

| 报错或现象 | 原因 | 处理 |
| --- | --- | --- |
| 列名对不上 | 列按完整路径生成 | 用同一个模型回读；路径形如 `Root.plant::state` |
| `Loader` 取到空 | `filename` 与 `save(...)` 不一致，或过滤区间过窄 | 对齐名字，放宽 `time_range` / `batch_id` |
| 类型不对 | 传入的值不属于该模型的后端 | `DM`、JAX 数组都可直接记录，无需先转换 |
| 异步记录丢尾部 | 队列还在写 | 退出前 `await flush()` 与 `await close()` |
| `record_nowait` 总是 `False` | 队列满 | 用 `await record(...)` 落一次，或调大队列 / 改 `drop_policy` |
| 批量形状报错 | 批量数组形状是 `(batch, steps, dim)` | 按该形状构造 `x`/`y`/`u` /`p` |
| 图工具打不开数据 | 目录里缺 `.parquet` 或元数据 | 用 Loader 指向记录目录与文件名，再通过 record_line 选择完整列和 batch |

## 需要更多帮助时

- 最小复现脚本（只用 `fly_ruler_core` 与 `fly_ruler_std`），说明是否跑过 `just test-examples`
- 报错全文与 `model.dump()` 的输出，配平/线性化问题再附上 `TrimSpec` / `LinearizationSpec`
- 后端名（`model.backend.name`）、`ModelSettings` 设置与 `fly_ruler_std` 的版本

## 相关页面

- [标准块与配置](/guide/components/std/01-blocks)：配置校验与参数覆盖
- [循环与调度](/guide/components/std/02-loops)：任务排序与超限统计
- [记录与回读](/guide/components/std/03-record)：Parquet 列名与批量形状
- [配平与线性化](/guide/components/std/06-analysis)：CasADi 前置条件与结果字段
- [core 排障](/guide/components/core/07-troubleshooting)：声明、编译与运行期的通用问题
