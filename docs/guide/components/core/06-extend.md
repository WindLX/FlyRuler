# 扩展 core

core 的公开面支持用户算子、自定义后端、自定义运行期数组操作和带类型校验的声明配置。它们都通过公开协议接入，不需要改内核代码，也不需要碰 `fly_ruler_core._core` 里的内部类型。

对应示例：`packages/fly_ruler/examples/core/extensions.py`（自定义后端）与 `packages/fly_ruler/examples/core/types_contracts.py`（公开类型契约）。

只需要专门求值或自定义导数时，优先注册用户算子，不必实现整个 backend。见[用户算子与自定义导数](08-operators.md)；本章的 backend 协议用于替换整条生成与执行链路。

## 最小可运行：自定义后端

一个后端由两部分组成：代码生成器（`BackendGenerator`）与运行期操作（`RuntimeOps`）。运行期操作负责把宿主数据打包成后端自己的数组类型：

<<< @/../packages/fly_ruler/examples/core/extensions.py#06-extend-1

代码生成器保留 `compile` / `restore` 两个入口，前者从编译计划产出后端程序，后者按已有源码与资源映射恢复。两个入口都带 `prune_unused` 参数，需要遵守它：开启时只生成连续与约束切片选中的活根，关闭时按完整计划生成；`restore` 在产物缓存命中时也会收到调用方设置里的同一个值，不能忽略。后端实现不支持某一策略时显式抛能力错误，不要静默改用自己以为合理的默认值：

<<< @/../packages/fly_ruler/examples/core/extensions.py#06-extend-2

把两者装进 `fr.Backend` 就得到了可用的 target：

<<< @/../packages/fly_ruler/examples/core/extensions.py#06-extend-3

然后在 `fr.targets.PythonTarget(backend)` 里指名用它，其余流程与内建后端完全一样：

<<< @/../packages/fly_ruler/examples/core/extensions.py#06-extend-4

自定义后端同样享受产物机制——`model.artifact` 上有路径，也能按文件种类取出单项产物：

<<< @/../packages/fly_ruler/examples/core/extensions.py#06-extend-5

## 带类型的声明配置

`@fr.block(config=ConfigType)` 与 `@fr.system(config=ConfigType)` 关联配置类型，并检查声明函数的首参数注解与它完全一致；参数仍按原签名传给函数体，不会自动创建配置或省略实例名。配置模型用 Pydantic 定义，嵌套系统会把它一路带下去：

<<< @/../packages/fly_ruler/examples/core/types_contracts.py#06-extend-1

配置字段的类型与默认值跟着模型走。Pydantic 字段使用 `Field(default=...)` 或 `Field(default_factory=...)`，让 IDE 识别可省略参数。

配置型定义仍继承普通定义的接口：`Block.Config` 是配置类，`Block("name", cfg)` 返回 `fr.BlockHandle`（底层 `PyBlockHandle`）；`System("name", cfg)` 返回 `fr.SubsystemHandle`，`System.build("Root", cfg)` 返回 `fr.PyIrBuilder`。`config=` 不会把第二种调用改成 `Block(cfg)`。漏掉实例名时调用签名不匹配，类型分析器可能把调用结果降为 `Unknown`，继而丢失端口补全。声明回调统一标注 `-> None`，与调用定义对象后返回句柄是两回事。

## 公开类型契约

`packages/fly_ruler/examples/core/types_contracts.py` 用 `typing.assert_type` 把公开面逐条钉住：`BackendGenerator` 的方法签名与 `BackendProgram` 的产出结构、`fr.Backend` 工厂保留的数组泛型、真实编译模型持有的回调协议与返回结构、根与嵌套系统的 `ParamSpec` 返回类型、`compile` / `load` / `convert` 的精确返回类型、`ResourceMap` 的映射别名层级，以及 `BuildValue` / `NumpyArray` / `RuntimeInput` 三个宿主值别名的边界。写自定义后端时照这些契约声明类型，strict mypy 与运行期行为就能保持一致。

## 边界与常见坑

| 现象 | 先查什么 |
| --- | --- |
| 自定义后端报数组尺寸不符 | `RuntimeOps.array` 要自己校验元素个数与形状是否匹配，否则错误会推迟到运行期才暴露 |
| 编译通过但运行期类型不对 | `codegen_factory` 与 `runtime_factory` 必须用同一种数组类型（泛型参数） |
| `load` 回来的模型不能用 | 自定义生成器要实现 `restore`，只实现 `compile` 时无法从产物恢复 |
| 想复用内建语义 | 用委派方式包装标准生成器（`standard.codegen_factory()`），只替换需要变的部分 |
| 类型检查报错但示例能跑 | 契约在 `types_contracts.py` 里，按那里的签名补齐注解 |
| 想直接改内核类型 | 公开扩展点足够覆盖后端与算子需求；内部 `Py*` 类型不属于公开面 |

## 这一章用到的 API

- [后端协议](/api/core/backend_spec)：`BackendGenerator`、`RuntimeOps`
- [后端实现](/api/core/backends)：`Backend`、`backends.numpy`
- [后端与目标](/api/core/targets)：`PythonTarget`
- [代码生成接口](/api/core/codegen/index)：`BackendProgram`、`ResourceMap`
- [编译产物](/api/core/artifacts/index)：`ArtifactFile`、`artifact.file(...)`
- [运行期别名](/api/core/runtime/index)：`BuildValue`、`NumpyArray`、`RuntimeInput`
- 开发者手册[扩展核心](/dev/components/core/06-extending)：从内核侧看这些协议的实现位置
