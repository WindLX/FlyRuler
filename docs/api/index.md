# API 参考

这里是 FlyRuler 公开接口的完整参考，包含 Plot 脚本的 TypeScript 契约，以及 Python 接口，覆盖 `fly_ruler_core`、`fly_ruler_std`、四个模型包与两个桥接包。每一页对应一个模块或一个子包，列出它对使用者公开的名字、完整的签名和源码 docstring 中的说明。

参考页由 `uv run fr-docs gen-api` 从源码静态解析生成：Python 读取 docstring，Plot 读取共享 TypeScript AST 与 JSDoc，重新生成并格式化执行：

```bash
cd docs && just api
```

因此页面上的签名和说明始终与当前源码一致。需要按任务组织的过程说明请看[用户手册](../guide/)；要理解实现分层与源码位置请看[开发者手册](../dev/)。

## Plot 脚本接口

[Plot 脚本 API](./plot/) 自动收录 `PlotScript` 的参数、返回视图及全部依赖类型，包含轨迹、时间规则、面板、曲线样式和数据结构。签名与字段来自 `packages/fly_ruler/plot/src/types/index.ts`，与 `fr-plot script init` 和类型下载接口同源。如何取得类型文件并自己写脚本见[渐进式教程](../guide/components/plot-scripting.md)。

## 覆盖的 Python 包

| 包 | 页面 | 内容 |
| --- | --- | --- |
| `fly_ruler_core` | [核心](./core/) | 声明函数与符号操作、编译器、后端、变量视图、编译产物、JAX 运行时配置 |
| `fly_ruler_std` | [标准库](./std/) | 标准 Block、工程函数、线性系统工具、记录与回读、仿真循环、配平与线性化、Graph 拓扑查看 |
| `fr_quad` | [quad](./quad/) | 四旋翼模型的块、参数与配平入口 |
| `fr_gtm` | [gtm](./gtm/) | 运输机模型的块、参数与激励入口 |
| `fr_f16` | [f16](./f16/) | F-16 模型的块、气动查表与参数 |
| `fr_evtol` | [evtol](./evtol/) | eVTOL 模型的块与参数 |
| `fly_ruler_proto_python` | [proto](./proto/) | 与 Godot 视景之间的协议类型与客户端 |
| `fly_stick` | [fly_stick](./fly_stick/) | 实体手柄设备的读取接口 |

`fly_ruler_core` 与 `fly_ruler_std` 由发行包 `fly-ruler` 提供；模型包各自独立发行，导入名分别是 `fr_quad`、`fr_gtm`、`fr_f16`、`fr_evtol`。[Graph Python API](./std/runtime/graph/) 收录 `serve`、`start` 与 `GraphServer`；CLI、HTTP 与构建职责见 [Graph 开发者手册](../dev/components/graph.md)。文档站的工程接口见其开发者手册；`fr-plot` 的脚本契约已收录到上述 TypeScript 参考，HTTP 与 CLI 行为见开发者手册。

## 用户算子接口

[用户算子 API](./core/ops.md) 给出 `OperatorDefinition`、`TensorSpec`、`AttributeSpec`、`BackendImplementation`、能力、错误及 `register` 的完整契约。声明调用入口是 [`fr.math.call`](./core/api/index.md#math-call)，学习完整定义与加载流程见[用户章节](../guide/components/core/08-operators.md)，IR 与绑定实现见[开发者章节](../dev/components/core/14-operators.md)。

## 编译、求值与资源接口

| 任务 | 精确接口 |
| --- | --- |
| 声明预算与规模诊断 | [编译资源](./core/compilation.md)：`BuildLimits`、`build_limits`、`BuildBudgetError` |
| 选择 Block 表示 | [CasADi 配置](./core/casadi_options.md)：`CasadiOptions` |
| 控制 native 构建 | [目标与构建选项](./core/targets.md)：`NativeBuildOptions`、`NativeTarget`、`NativeBatchTarget` |
| 可变时长流、批量与符号视图 | [运行时](./core/runtime/index.md)：`FlowFn`、`CompiledModel`、`BatchModel`、`CasadiModel`、`TorchModel` |
| 步初/步末离散更新 | [`next_step`](./core/api/index.md#next_step)：每条规则的 `sample_at` |
| 固定表与动态稀疏乘积 | [`matrix_table`](./core/api/index.md#resource-matrix_table)、[`matrix`](./core/api/index.md#math-matrix)、[`interpolator`](./core/api/index.md#resource-interpolator) |

## 阅读方式

先看包根页面的公开成员表，那里按名字列出全部导出项并指向定义它们的页面；再从模块页面读取签名和说明。名字在表格里标注为「本页」的，就是这一页给出的完整定义。

## 相关页面

- [用户手册](../guide/)：安装、首个任务、概念与运行设施
- [开发者手册](../dev/)：分层、实现导航与扩展方式
- [记录与回读](../guide/runtime/recording.md)：`Recorder` 与 `Loader` 的使用方式
