# 扩展 std

std 的扩展几乎都在 Python 侧完成：新增块、库函数或运行设施都不需要改 Rust。代价是必须自己守住约定——不复制物理、不绑定后端、公开面同步。

## 新增一个块

清单：

1. **配置类**：Pydantic 模型，字段带 `gt=0` 之类校验与 `description`；默认实例只构造一次。
2. **声明函数**：`@fr.block(config=...)`，函数体只用 `fr.state`/`fr.input`/`fr.param`/`fr.output`/`fr.export` 与 `fr.dynamics`/`fr.next_step`。
3. **参数策略**：哪些量固定、哪些暴露成运行期参数，用配置字段表达（`expose_params`、`expose_*` 这类开关）。
4. **docstring**：`Args:` / `Note:` / `Examples:` 小节，字段描述进 API 页。
5. **测试**：用解析解或已知配平点做基准，写在 `tests/std/`；不要用块自身输出当基准。
6. **示例**：使用者能跑的路径至少覆盖一次（`packages/fly_ruler/examples/std/`）。

放到 `blocks/<类目>/` 下：`actuator`、`continous`（连续）、`discrete`、`physics`、`wind`。

## 新增一个库函数

先决定形态：

| 形态 | 判据 | 写法 |
| --- | --- | --- |
| Signal 函数 | 在表达式里被调用（大气、坐标、姿态） | 入参与返回值都是 `fr.Signal`，内部只用 `fr.math.*` |
| 数组工具 | 设计期计算（线性系统） | 入参与返回值是数组，纯数值，不参与编译 |

约定必须写进 docstring：单位、坐标系（BODY-FRD / NED）、返回值结构。加进 `libs/` 时同时把它挂到 `fly_ruler_std` 的公开面。

## 新增运行设施

- **任务**：实现符合 `runtime/loop` 约定的一组回调，交给 `SyncLoop`/`AsyncRealtimeLoop` 调度；不要在任务里自己 sleep 或写循环，超限统计与停止语义都靠调度器。
- **记录器**：如果要换落盘格式，基于 `record/layout.py` 的列命名规则做，避免 `Loader` 读不了；改动规则时同时改 `loader.py`。
- **求解器**：配平与线性化只支持 CasADi 模型；新增求解能力要沿用「按类别展开 → 拼向量 → 按切片组装约束」的结构，并在 `spec.py` 里做键与映射的校验。

## 公开面同步

| 位置 | 同步内容 |
| --- | --- |
| `python/fly_ruler_std/__init__.py` | `__all__` 与再导出：std 的公开名都在这里 |
| `docs/api/std/` | 由源码注释生成；改注释后跑 `cd docs && just api` |
| `packages/fly_ruler/examples/std/` | 示例脚本；新增能力时补一个能跑的入口 |
| `docs/guide/components/std/` 与 `docs/dev/components/std/` | 使用者与开发者文档；章节与侧边栏登记在 `docs/.vitepress/config.mts` |
| 下游模型与 `bindings` | `runtime` 公共 API 变化时必须同步 |

## 验证矩阵

在 `packages/fly_ruler/` 下：

| 命令 | 覆盖 |
| --- | --- |
| `just test-python-one tests/std/blocks` | 块的测试 |
| `just test-python-one tests/std/libs` | 库与线性系统工具 |
| `just test-python-one tests/std/runtime` | 循环、记录、配平、线性化 |
| `just test-python-one <path>` | 单个测试文件 |
| `just check` | std 的 ruff 与 mypy |
| `python examples/std/record.py`、`python examples/std/rotation_matrix_6dof.py` | 相关示例可跑 |
| `just pre-commit` | 交付前完整门禁 |

在 `docs/` 下：

| 命令           | 覆盖                        |
| -------------- | --------------------------- |
| `just api`     | 重生成 `docs/api/std`       |
| `just _drift`  | 生成结果与源码注释一致      |
| `just _report` | 缺摘要或 docstring 风格问题 |
| `just check`   | 链接、锚点、正文与图示门禁  |
| `just test`    | 文档站全部门禁              |

## 不要做的事

- 不要在 std 里重写 core 已有的能力（大气、风、六自由度方程一律复用）。
- 不要在块或库里直接调用 NumPy/CasADi/JAX 的 API 做数值；数组操作走后端协议。
- 不要给标准块加后端分支；语义差异属于 core 的 lowering。
- 不要让配置在运行期改变结构；运行期只能覆盖参数值。

## 相关页面

- [架构与分层](01-architecture.md)：三个分区与不变量
- [块实现](02-blocks.md)：配置与声明原语的用法
- [库与求解器](04-libs-solvers.md)：两类库函数与求解器结构
- [扩展 core](../core/06-extending.md)：跨到 Rust 的改动清单
