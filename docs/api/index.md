# API 参考

这里是 FlyRuler 公开接口的完整参考，覆盖 Python 接口，包括 `fly_ruler_core`、`fly_ruler_std`、`fly_ruler_docs`、四个模型包与两个桥接包。每一页对应一个模块或一个子包，列出它对使用者公开的名字、完整的签名和源码 docstring 中的说明。

参考页由 `uv run fr-docs-dev gen-api` 从 Python 源码静态解析签名与 docstring，重新生成并格式化执行：

```bash
cd docs && just api
```

参考对应当前源码；已发布版本的接口以对应版本源码为准。需要按任务组织的过程说明请看[用户手册](../guide/)；要理解实现分层与源码位置请看[开发者手册](../dev/)。

## Plot Python 接口

[Plot Python API](std/runtime/plot/index.md) 收录 View、Panel、Presentation 与服务入口；使用方式见[Plot 用户手册](../guide/components/plot.md)。

## 覆盖的 Python 包

| 包 | 页面 | 内容 |
| --- | --- | --- |
| `fly_ruler_core` | [核心](./core/) | 显式 DSL、模型与目标程序、编译、产物、源码工程、运行实例与后端 |
| `fly_ruler_std` | [标准库](./std/) | 标准 Block、工程函数、线性系统工具、记录与回读、仿真循环、配平与线性化、Graph 拓扑查看 |
| `fly_ruler_docs` | [文档阅读](./docs/) | 内置静态文档服务、后台句柄与生命周期 |
| `fr_quad` | [quad](./quad/) | 四旋翼模型的块、参数与配平入口 |
| `fr_gtm` | [gtm](./gtm/) | 运输机模型的块、参数与激励入口 |
| `fr_f16` | [f16](./f16/) | F-16 模型的块、气动查表与参数 |
| `fr_evtol` | [evtol](./evtol/) | eVTOL 模型的块与参数 |
| `fly_ruler_proto_python` | [proto](./proto/) | 与 Godot 视景之间的协议类型与客户端 |
| `fly_stick` | [fly_stick](./fly_stick/) | 实体手柄设备的读取接口 |

`fly_ruler_core` 与 `fly_ruler_std` 由发行包 `fly-ruler` 提供；模型包各自独立发行，导入名分别是 `fr_quad`、`fr_gtm`、`fr_f16`、`fr_evtol`。[Graph Python API](./std/runtime/graph/) 收录 `serve`、`start` 与 `GraphServer`；CLI、HTTP 与构建职责见 [Graph 开发者手册](../dev/components/graph.md)。[文档阅读 API](./docs/) 收录 `serve`、`start` 与 `DocsServer`；维护工程接口见 [Docs 开发者手册](../dev/components/docs.md)；Plot 的 View、Panel、Presentation 与网页入口属于 std，HTTP 与构建职责见 [Plot 开发者手册](../dev/components/plot.md)。

## 用户算子接口

[算子数学契约](./core/model/operators.md) 给出 `OperatorDefinition`、`TensorSpec`、`AttributeSpec` 和错误；[提供者 API](./core/operators/index.md) 给出 `BackendImplementation`、能力及 `register` 的完整契约。声明调用入口是 [`fr.math.call`](./core/api/index.md#math-call)，学习完整定义与加载流程见[用户章节](../guide/components/core/08-operators.md)，IR 与绑定实现见[开发者章节](../dev/components/core/14-operators.md)。

## 编译、求值与资源接口

| 任务 | 精确接口 |
| --- | --- |
| 声明预算与规模诊断 | [编译资源](./core/api/index.md#build_options)：`BuildOptions`、`build_options`、`BuildBudgetError` |
| 准备模型与生成目标 | [编译](./core/compiler/index.md)：`prepare`、`compile`；[模型设置](./core/model/settings.md)：`ModelSettings`；[生成选项](./core/codegen/options.md)：`CompileOptions`；[操作环境](./core/operation.md)：`OperationContext` |
| 保存、只读检查与恢复 | [产物](./core/artifacts/index.md)：`save`、`open`、`read_program`、`read_target`；执行绑定用 [runtime.bind](./core/runtime/loading.md#bind) |
| 导出源码工程 | [工程](./core/projects.md)：`export`、`SourceProject` |
| 选择 Block 表示 | [CasADi 配置](./core/codegen/options.md)：`CasadiOptions` |
| 控制 native 构建 | [目标与构建选项](./core/targets.md)：`NativeBuildOptions`、`NativeTarget`、`NativeBatchTarget` |
| 可变时长流、批量与符号视图 | [运行时](./core/runtime/index.md)：`FlowFn`、`RuntimeInstance`、`BatchModel`、`CasadiModel` |
| 步初/步末离散更新 | [`next_step`](./core/api/index.md#next_step)：每条规则的 `sample_at` |
| 固定表与动态稀疏乘积 | [`matrix_table`](./core/api/index.md#resource-matrix_table)、[`matrix`](./core/api/index.md#math-matrix)、[`interpolator`](./core/api/index.md#resource-interpolator) |

## 阅读方式

先看包根页面的公开成员表，那里按名字列出全部导出项并指向定义它们的页面；再从模块页面读取签名和说明。名字在表格里标注为「本页」的，就是这一页给出的完整定义。

## 相关页面

- [用户手册](../guide/)：安装、首个任务、概念与运行设施
- [开发者手册](../dev/)：分层、实现导航与扩展方式
- [记录与回读](../guide/runtime/recording.md)：`Recorder` 与 `Loader` 的使用方式
