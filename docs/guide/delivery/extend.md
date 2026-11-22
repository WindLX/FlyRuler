# 扩展后端

FlyRuler 的公开扩展协议允许在不修改内核或触碰底层 `fly_ruler_core._core` 类型的情况下，接入自定义编译后端、运行期数组操作以及带类型校验的配置声明。

对应示例：`packages/fly_ruler/examples/core/extensions.py`（自定义后端）、`packages/fly_ruler/examples/core/types_contracts.py`（公开类型契约）。

::: tip 仅需自定义求值或导数？

如果只需要接入特定数值求解器或自定义微分规则，优先使用[接入自定义算子](/guide/modeling/operators)（`fr.math.call`），无需实现整套后端。

:::

## 最小可运行：实现自定义后端

自定义后端由两部分组成：负责生成文件的**代码生成器（`BackendGenerator`）**，以及负责绑定文件与包装数组操作的**执行提供者（`BackendRuntime` 与 `RuntimeOps`）**：

<<< @/../packages/fly_ruler/examples/core/extensions.py#06-extend-1

- `emit(program, stage, *, options)` 读取已准备的 `ModelProgram` 与 `CompileOptions`，在给定暂存目录 `stage` 中写出产物并返回 `ArtifactDraft`（开启 `options.prune_unused` 时只生成活跃执行根）。

<<< @/../packages/fly_ruler/examples/core/extensions.py#06-extend-2

将生成器与运行时打包为 `Backend`，通过 `targets.PythonTarget(backend)` 即可接入标准的 `compiler.compile` 与 `runtime.bind` 流程：

<<< @/../packages/fly_ruler/examples/core/extensions.py#06-extend-3

<<< @/../packages/fly_ruler/examples/core/extensions.py#06-extend-4

从磁盘恢复自定义后端产物时，需显式传入 `backend.runtime_factory()`：

<<< @/../packages/fly_ruler/examples/core/extensions.py#06-extend-5

## 带类型的声明配置

通过 `@fr.block(config=ConfigType)` 与 `@fr.system(config=ConfigType)` 可将 Pydantic 配置模型绑定到块或系统声明上，静态类型检查器会自动校验实例化的配置参数：

<<< @/../packages/fly_ruler/examples/core/types_contracts.py#06-extend-1

::: tip 实例名不可省略

配置型块与系统仍沿用 `Block("name", cfg)` 与 `System.build("Root", cfg)` 的调用签名（`Block.Config` 挂载在定义对象上），建议为 Pydantic 字段提供 `Field(default=...)` 以获得完整的 IDE 补全体验。

:::

`packages/fly_ruler/examples/core/types_contracts.py` 使用 `typing.assert_type` 锁定了 `BackendGenerator`、`Backend`、`ResourceMap` 与宿主值别名的公开类型契约，编写自定义后端时可对照其签名保持与 strict mypy 一致。

## 常见报错排查

| 现象 | 排查方向 |
| --- | --- |
| 自定义后端运行期报数组尺寸错误 | 在 `RuntimeOps.array` 中显式校验元素数量与 shape |
| 从磁盘 `load` 恢复的模型不可用 | 确保 `BackendRuntime.bind` 仅消费已生成的文件，不要在绑定阶段重新生成 |
| 想在标准后端基础上做微调 | 委派包装标准生成器 `standard.codegen_factory()`，仅替换需要定制的步骤 |
| 静态类型检查报错 | 对照 `types_contracts.py` 补全泛型与协议注解 |

## 下一步

- [生成协议](/api/core/codegen/protocols) 与 [执行协议](/api/core/runtime/protocols)：`BackendGenerator`、`BackendRuntime`、`RuntimeOps`
- [后端实现](/api/core/backends) 与 [目标类型](/api/core/targets)：`Backend`、`PythonTarget`
- [开发者手册：扩展核心](/dev/components/core/06-extending)
