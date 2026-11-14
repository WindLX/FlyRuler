# 错误与诊断参照

先保留异常全文和模型路径，再判断失败发生在声明、模型准备、目标生成还是运行阶段。已有稳定错误码时，用它定位下面的说明；普通 `ValueError`、`OSError` 等异常按症状排查。

## 带 code 属性的 Python 错误

- [`flyruler.codegen.backend_capability`](python.md#目标不支持算子语义)：`BackendCapabilityError`，先确认目标是否能保持算子语义。
- [`flyruler.operator.contract`](python.md#用户算子契约不满足)：`OperatorError`，先检查算子定义、提供者及目标能力。

这两个异常分别由 `fly_ruler_core.codegen` 和 `fly_ruler_core.model.operators` 公开。`code` 识别错误类别，`path` 定位模型节点；具体原因读取 `reason` 或异常消息。完整属性与签名见 [API](../api/index.md#错误与诊断)。

## Rust 模型检查诊断

检查器使用 `flyruler::check::…` 标识连接、表达式、资源和状态规则错误，也包含警告。逐项含义与源码位置见[模型检查诊断表](model-checks.md)。

当前 `compiler.prepare` 将错误诊断汇总为 `ValueError`，公开异常文本形如：

```text
FlyRuler compilation failed:
error[1]: Dim mismatch: 'Root::u' Vector(3) → 'Root.sink::u' Vector(2)
```

其中 `error[1]` 是这一组消息的序号。该异常没有公开的 `code` 属性；请保留消息里的两端路径和形状，按诊断表中的条件定位。可运行的[连接维度复现](model-checks.md#复现与修复连接维度错误)展示了失败与修复后的模型准备。

## 声明预算消息标识

`BuildBudgetError` 的消息含 `declaration_budget_exceeded`，并给出 `stage/path/operation`；首次超预算还给出 `metric/actual/limit`。它通过异常类型和消息识别，没有 `code` 属性。

先减小表达式图或检查是否重复展开；确需提高预算时，在顶层 `System.build` 开始前设置 `BuildOptions`。预算失败后丢弃此次声明，重新构建。完整例子见[声明预算](../guide/components/core/10-compilation-resources.md)，接口见 [`BuildBudgetError` 与 `build_options`](../api/core/api/index.md#build_options)。实现来源：`packages/fly_ruler/rust/src/ffi/budget.rs`。

## 没有稳定码的异常与常见故障

| 现象 | 先做什么 | 详细说明 |
| --- | --- | --- |
| `Unknown integrator`、声明维度或连接错误 | 核对模型设置、两端 shape 和路径 | [core 排障](../guide/components/core/07-troubleshooting.md) |
| 选择 JAX 后缺依赖、精度与参考不符 | 安装对应 extra；需要 x64 时在首次导入前配置 | [编译与后端](../guide/concepts/compilation.md) |
| 只读缓存未命中、产物缺失或格式不匹配 | 确认路径与缓存策略，缺失时显式重新生成 | [产物与缓存](../guide/concepts/compilation.md#缓存策略与产物) |
| native/C++ 构建失败 | 读取 configure/build 日志，核对本机工具链 | [代码生成与依赖](../guide/components/core/05-codegen.md) |
| 状态、输出或记录错一拍 | 先核对步末连续状态和提交前离散状态的区别 | [状态时序](../guide/concepts/state-timing.md) |
| `Loader` 文件或列查找失败 | 检查 stem、Parquet/metadata 配对和完整列名 | [记录排障](../guide/components/std/07-troubleshooting.md) |
| Docs 端口冲突、站点资源缺失 | 换空闲端口或让系统分配；资源缺失时安装完整 wheel | [Docs API](../api/docs/server.md#start)与[阅读服务](../guide/components/docs.md) |
| Graph 路径错误或 Plot 曲线取数错误 | 区分模型产物与记录目录，检查数据选择 | [Graph](../guide/components/graph.md)、[Plot](../guide/components/plot.md) |

模型与桥接工具的专门故障，在对应[组件或模型手册](../guide/index.md)内查找。

## 提供可定位的问题报告

附上最小声明脚本、运行命令、异常全文、安装版本与 Python 版本。若已经生成目标，再提供 `model.backend.name`、`model.target_program.description` 与所用 `ModelSettings`；native 构建同时附日志。模型还未准备成功时，直接提供声明和设置即可。

继续学习：[快速上手](../guide/quickstart.md) · [术语表](../guide/glossary.md) · [API 参考](../api/index.md)。
