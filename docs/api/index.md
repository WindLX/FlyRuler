# API 参考

这里是 FlyRuler 公开接口的完整参考，覆盖 Python 接口，包括 `fly_ruler_core`、`fly_ruler_std`、`fly_ruler_docs`、四个模型包与两个桥接包。每一页对应一个模块或一个子包，列出它对使用者公开的名字、完整的签名和源码 docstring 中的说明。

## 从任务找到接口

| 要做什么 | 查阅入口 | 先看教程 |
| --- | --- | --- |
| 声明状态、参数、方程与连接 | [声明 API](core/api/index.md) | [声明式建模](../guide/concepts/modeling.md) |
| 准备、生成、绑定和保存模型 | [编译与资源接口](#编译、求值与资源接口) | [编译与后端](../guide/concepts/compilation.md) |
| 推进一步、构造或读取变量 | [运行实例](core/runtime/index.md) | [运行与变量视图](/guide/runtime/run) |
| 保存和回读仿真数据 | [记录 API](std/runtime/record/index.md) | [记录与回读](../guide/runtime/recording.md) |
| 打开本地文档、后台管理服务 | [Docs start / serve / DocsServer](docs/server.md) | [文档阅读服务](/start/local-docs) |
| 根据异常定位失败 | [错误与诊断](#错误与诊断) | [错误参照](/reference/errors/) |

## Plot Python 接口

[Plot Python API](std/runtime/plot/index.md) 收录 View、Panel、Presentation 与服务入口；使用方式见[Plot 用户手册](/guide/observe/plot)。

## 覆盖的 Python 包

| 包 | 页面 | 内容 |
| --- | --- | --- |
| `fly_ruler_core` | [核心](./core/) | 显式 DSL、模型与目标程序、编译、产物、源码工程、运行实例与后端 |
| `fly_ruler_std` | [标准库](./std/) | 标准 Block、工程函数、线性系统工具、记录与回读、仿真循环、配平与线性化、Graph 拓扑查看 |
| `fly_ruler_docs` | [文档阅读](./docs/) | 内置静态文档服务、后台句柄与生命周期 |
| `fly_ruler_ros2` | [ROS 2](./ros2/) | 工程生成、构建与部署；节点只读查询 |
| `fr_quad` | [quad](./quad/) | 四旋翼模型的块、参数与配平入口 |
| `fr_gtm` | [gtm](./gtm/) | 运输机模型的块、参数与激励入口 |
| `fr_f16` | [f16](./f16/) | F-16 模型的块、气动查表与参数 |
| `fr_evtol` | [evtol](./evtol/) | eVTOL 模型的块与参数 |
| `fly_ruler_proto_python` | [proto](./proto/) | 与 Godot 视景之间的协议类型与客户端 |
| `fly_stick` | [fly_stick](./fly_stick/) | 实体手柄设备的读取接口 |

`fly_ruler_core`、`fly_ruler_std` 与 `fly_ruler_docs` 由发行包 `fly-ruler` 提供；模型包各自独立发行，导入名分别是 `fr_quad`、`fr_gtm`、`fr_f16`、`fr_evtol`。[Graph Python API](./std/runtime/graph/) 收录 `serve`、`start` 与 `GraphServer`；CLI、HTTP 与构建职责见 [Graph 开发者手册](../dev/components/graph.md)。[文档阅读 API](./docs/) 收录 `serve`、`start` 与 `DocsServer`；维护工程接口见 [Docs 开发者手册](../dev/components/docs.md)；Plot 的 View、Panel、Presentation 与网页入口属于 std，HTTP 与构建职责见 [Plot 开发者手册](../dev/components/plot.md)。

## 用户算子接口

[算子数学契约](./core/model/operators.md) 给出 `OperatorDefinition`、`TensorSpec`、`AttributeSpec` 和错误；[提供者 API](./core/operators/index.md) 给出 `BackendImplementation`、能力及 `register` 的完整契约。声明调用入口是 [`fr.math.call`](./core/api/index.md#math-call)，学习完整定义与加载流程见[用户章节](/guide/modeling/operators)，IR 与绑定实现见[开发者章节](../dev/components/core/14-operators.md)。

## 编译、求值与资源接口

| 任务 | 精确接口 |
| --- | --- |
| 声明预算与规模诊断 | [编译资源](./core/api/index.md#build_options)：`BuildOptions`、`build_options`、`BuildBudgetError` |
| 准备模型与生成目标 | [编译](./core/compiler/index.md)：`prepare`、`compile`；[模型设置](./core/model/settings.md)：`ModelSettings`；[生成选项](./core/codegen/options.md)：`CompileOptions`；[操作环境](./core/operation.md)：`OperationContext` |
| 保存、只读检查与恢复 | [产物](./core/artifacts/index.md)：`save`、`open`、`read_program`、`read_target`；执行绑定用 [runtime.bind](./core/runtime/loading.md#bind) |
| 导出源码工程 | [工程导出](./core/projects.md)：`export`；[源码工程](./core/artifacts/project.md)：`SourceProject`、`ProjectDescription` |
| 选择 Block 表示 | [CasADi 配置](./core/codegen/options.md)：`CasadiOptions` |
| 控制 native 构建 | [目标与构建选项](./core/targets.md)：`NativeBuildOptions`、`NativeTarget`、`NativeBatchTarget` |
| 可变时长流、批量与符号视图 | [运行时](./core/runtime/index.md)：`FlowFn`、`RuntimeInstance`、`BatchModel`、`CasadiModel` |
| 步初/步末离散更新 | [`next_step`](./core/api/index.md#next_step)：每条规则的 `sample_at` |
| 固定表与动态稀疏乘积 | [`matrix_table`](./core/api/index.md#resource-matrix_table)、[`matrix`](./core/api/index.md#math-matrix)、[`interpolator`](./core/api/index.md#resource-interpolator) |

用户代码统一使用 `import fly_ruler_core as fr`：声明直接调用 `fr.block`、`fr.state`、`fr.effect` 等，后续操作使用 `fr.compiler`、`fr.targets`、`fr.runtime`、`fr.artifacts` 与 `fr.projects`。包根提供常用入口，详细契约仍链接到所属模块。

## 错误与诊断

- [`BackendCapabilityError`](core/codegen/index.md#backendcapabilityerror)：目标无法实现合法算子的语义；[复现与修复](/reference/errors/python#目标不支持算子语义)。
- [`OperatorError`](core/model/operators.md#operatorerror)：定义、后端提供者或能力不匹配；[复现与修复](/reference/errors/python#用户算子契约不满足)。
- [`BuildBudgetError` 与声明选项](core/api/index.md#build_options)：声明超出预算；[消息标识与处理](/reference/errors/#声明预算消息标识)。
- [`compiler.prepare`](core/compiler/index.md#prepare)：模型检查失败时汇总为 `ValueError`；[Rust 诊断表](/reference/errors/model-checks)说明现有标识与触发条件。
- [`Docs start`](docs/server.md#start) 与 [`serve`](docs/server.md#serve)：缺站点资源、非法端口、绑定和后台服务错误。

## 阅读方式

先看包根页面的公开成员表，那里按名字列出全部导出项并指向定义它们的页面；再从模块页面读取签名和说明。名字在表格里标注为「本页」的，就是这一页给出的完整定义。

## 参考来源

参考页按显式公开面（`__all__`）由 Griffe 静态解析源码签名与 docstring；维护命令为 `cd docs && just api`。模块生成页由源码维护，当前文档对应当前源码；本机 `fr-docs` 读取安装包携带的版本快照。文档维护工具 `fr-docs-dev` 属于开发流程，不是阅读包的用户 API。

## 相关页面

- [用户手册](../guide/)：安装、首个任务、概念与运行设施
- [开发者手册](../dev/)：分层、实现导航与扩展方式
- [记录与回读](../guide/runtime/recording.md)：`Recorder` 与 `Loader` 的使用方式
- [术语表](/reference/)：声明、模型程序、目标程序和运行实例的含义
- [错误参照](/reference/errors/)：稳定错误码、模型诊断与无编号排障
