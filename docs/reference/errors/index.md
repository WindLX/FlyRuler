---
prev: false
next: false
---

# 按现象查错 {#错误与诊断参照}

遇到报错时，先保留完整异常信息与模型路径（如 `Root.plant::x`），再对照下表按现象快速定位排查入口。

## 按现象速查

| 现象或报错特征 | 常见原因 | 下一步去哪里 |
| --- | --- | --- |
| `flyruler::ffi::signal_not_found` 或路径拼写报错 | 声明期访问了不存在的信号名，或路径前缀缺失 | [声明与编译排障](/guide/diagnostics/modeling) |
| `FlyRuler compilation failed`（如 `Dim mismatch`） | `compiler.prepare` 阶段检查出连接、维度、类型或状态规则错误 | [模型检查诊断表](/reference/errors/model-checks) |
| `declaration_budget_exceeded`（`BuildBudgetError`） | 声明期表达式 DAG 节点数或深度超出 `BuildOptions` 上限 | [控制编译开销](/guide/delivery/compile-budget) |
| `BackendCapabilityError` | 所选后端（如 CasADi SX）不支持某内建算子语义 | [Python 错误码](/reference/errors/python#目标不支持算子语义) |
| `OperatorError` | 自定义算子缺少定义、版本、能力或修订不匹配 | [Python 错误码](/reference/errors/python#用户算子契约不满足) |
| `Unknown integrator` 或设置字段错误 | `ModelSettings` 积分器名或参数不合法 | [选择数值后端](/guide/concepts/compilation) |
| JAX 缺依赖或精度与参考结果偏差较大 | 未安装 `[jax]`，或未在首次导入 JAX 前开启 `enable_x64=True` | [选择数值后端](/guide/concepts/compilation#三个后端) |
| `cache="readonly"` 报错缺失或产物不匹配 | 只读缓存未命中或目录指向了旧产物 | [缓存策略与产物](/guide/concepts/compilation#缓存策略与产物) |
| native / C++ 编译失败 | 缺少 CMake、编译器工具链或目标架构不匹配 | [保存与导出产物](/guide/delivery/artifacts) |
| 状态、输出或记录总是错开一拍 | 步末连续状态与提交前旧离散状态的求值时序差异 | [混合状态与输出时序](/guide/concepts/state-timing) |
| `Loader` 找不到文件或列名 | `filename` 误带扩展名、缺 `_metadata.json` 或未使用完整路径 | [运行与数值排障](/guide/diagnostics/runtime) |
| `fr-docs` 端口冲突或资源缺失 | 端口已被占用，或需安装完整发行 wheel | [离线阅读文档](/start/local-docs) · [Docs API](/api/docs/server#start) |
| `fr-graph` / `Plot` 读不到数据 | 混淆了编译产物目录（Graph）与记录目录（Plot） | [查看模型连线](/guide/observe/graph) · [绘制与比较曲线](/guide/observe/plot) |

## 结构化错误与诊断通道

### 带 `code` 属性的 Python 异常

`BackendCapabilityError`（`fly_ruler_core.codegen`）与 `OperatorError`（`fly_ruler_core.model.operators`）携带稳定的 `code`、`path` 与结构化定位字段，适合在脚本或测试中精确捕获，详见 [Python 错误码](/reference/errors/python)。

### Rust 模型检查诊断 {#rust-模型检查诊断}

`compiler.prepare` 在生成目标前执行图检查，使用 `flyruler::check::…` 标识所有连接、表达式、资源与状态错误，并在公开 Python 入口将错误汇总为 `ValueError`：

```text
FlyRuler compilation failed:
error[1]: Dim mismatch: 'Root::u' Vector(3) → 'Root.sink::u' Vector(2)
```

保留消息中的序号、两端完整路径与形状，前往[模型检查诊断表](/reference/errors/model-checks)对照触发条件与修复方法。

### 声明预算超限（`BuildBudgetError`） {#声明预算消息标识}

`BuildBudgetError` 在消息中包含 `declaration_budget_exceeded` 与 `stage/path/operation`（首次超限还给出 `metric/actual/limit`）。遇到该错误时应丢弃当前半成品声明，在缩减展开规模或调高 `BuildOptions` 后重新调用 `System.build()`，详见[控制编译开销](/guide/delivery/compile-budget)与 [`build_options` API](/api/core/api/#build_options)。

## 提交问题报告清单

需要反馈复杂问题时，附上下列最小信息可大幅缩短定位时间：

1. 最小复现脚本、运行命令与完整异常堆栈。
2. `fly-ruler` 版本与 Python 版本（模型已编译时附 `model.backend.name`、`model.target_program.description` 与 `ModelSettings`）。
3. 若为 native / C++ 编译问题，一并附上产物目录下的 `configure.log` 与 `build.log`。

继续查阅：[快速上手](/start/) · [术语表](/reference/) · [API 参考](/api/)
