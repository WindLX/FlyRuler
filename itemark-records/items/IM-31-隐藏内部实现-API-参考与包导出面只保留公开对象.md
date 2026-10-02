---
id: IM-31
kind: work
group: docs
title: 隐藏内部实现：API 参考与包导出面只保留公开对象
status: in_progress
completion_note: ''
completion_evidence: ''
parent: IM-9
---

## 目标

core 与 std 中完全属于内部实现的函数、类、字段与常量目前仍能被看到：`docs/scripts/gen_api_reference.py` 只按「下划线前缀 / `__all__`」判断公开面，粒度较粗；包顶层与子模块的导出面也没有统一的「内部对象」约定。需要在两层同时收敛：

- **文档生成层**：`gen_api_reference.py` 的 `public_names()`、`documented_modules()`、`render_object()` 只渲染公开对象，并让「内部」有明确、可机检的判据。
- **代码导出层**：各包 `__init__.py` 的 `__all__` 与顶层名字只包含公开面，内部对象不以公开名字导出。

## 验收

确定并写入 `AGENTS.md` / `CONTRIBUTING.md` 的「内部对象」标记约定（下划线前缀、`__all__` 排除或显式标记三者择一并说明理由）；逐包审计 core 与 std 的导出面，列出被误暴露的内部对象清单；生成层与导出层改完后 API 页不再出现内部对象、`__all__` 只含公开面；门禁新增一条「内部对象不得出现在导出面与 API 参考页」的检查；`just test` 与 `just api-drift` 通过；用户确认取舍。

## 当前下一步

std 阶段已完成：入口规则、loop/record 精简清单、rotation 实现与下游迁移、完整参考及覆盖目录均已验收。继续与用户逐项确认 core 的六个实现模块（47 条候选路径），再实施 core 公开面收敛；本轮不修改用户正在重构的 core。

## 初步方案

审计读数（实测）：core 包顶层 `__all__` 49 个，API 页上但不在导出面的对象 83 个，其中「零外部引用」16 个（`api.definitions::first_config`、`api.shape::ScalarLike`、`artifact_store::`+PLAN_SCHEMA_VERSION/BackendArtifactLocation、`artifacts::`+ArrayCovT/ResourceSpec、`codegen.casadi.project::CodegenProjectTarget`、`codegen.casadi.spec::NativeBuildType`、`codegen.python.expression_program::`+ExpressionBinding/ExpressionResult/ExpressionProgram、`compiler::LoadArrayT`、`jax_runtime::`+JaxPlatform/JaxAllocator、`payloads::PayloadMode`、`runtime.variable::NumpyDTypeT`）；std 的顶层没有 `__all__`（只有 `__version__`），三个子包各自声明，所以「页上未导出 136」是口径假象。四个模型包的顶层 `__all__` 只导出工厂函数与少量类，可作为目标形态的参照。教训：引用计数必须限定一方源码（排除 `packages/fly_ruler_proto/.msfs2024-sdk/`、`actions-runner/`、`.venv`、`node_modules`、`target`），否则 `zeros`、`Length`、`place`、`normalize` 这类常见名虚高。

三种标记方案：A（推荐）只认 `__all__` 闭包——公开面 = 包根 `__all__` 可达闭包（名字加被声明公开的子模块），`documented_modules()` 只为承载公开对象的模块出页，`render_object()` 只渲染公开对象；与 Python 语义一致、可机检、和模型包现状一致，代价是 core 的 `codegen` 不在 `__all__` 里，相关页面会消失，需要在「把 `codegen` 补进 `__all__`」与「承认它是内部并移出参考」之间选一个。B 下划线前缀——把内部对象改名加 `_`，改动最大且影响导入面。C 显式标记（如 `__internal__` 列表）——需要新约定与门禁，收益不明确。建议 A：把 `codegen` 入口补进 core `__all__`（文档把它描述为原生后端的工作流，且 `fly_ruler_rl` 与 f16 的示例在用），而 `codegen.python.*` 的 lowering 细节留在内部。门禁新增一条：API 页上出现的对象必须能从包根 `__all__` 闭包解析到，否则失败（可先带基线过渡）。

前置与风险：改 `__all__` 属于代码导出面改动，用户已安排其它 agent 重构代码，需等那批落定或由用户指定执行者，避免并发冲突。

## 进展

- 2026-10-01：用户确认：IM-31（内部实现收敛）由用户单独安排 agent 实现，我这边不再动手；本记录里的「初步方案 A（包根 `__all__` 可达闭包）+ codegen 入口补进 `__all__`」与审计读数保留供该 agent 参考。
- 2026-10-02：用户已明确授权本轮执行；历史初步方案 A 不作为本轮接口规则，以上已确认方案优先。
- 2026-10-02：三项确认对象私有化，53个确认公开leaf显式声明导出，Python lowering各leaf明确无公开对象；空列表不屏蔽独立公共子模块。API/漂移回归6 passed、GroundContact9 passed、core/std 770 passed/4 skipped、类型与根包/模型/工具检查、docs完整门禁和最终wheel六环境通过。复核修复了追加导出表时的SO3 projected缩进错误，AST核对确认无其他算法修改。[[IM-34]] 已关闭。
2026-10-02：实施用户 rotation 类接口与有效域契约；GroundContact 参数块内聚到局部 block 并保持 Root.params 路径；入口迁移、真实三后端数学回归和 API 生成规则正在验收。
- 2026-10-02：已确认 loop/record 的精简导出并增加真实入口回归；GroundContact 9 项回归通过。std 参考从实现文件散页收敛为18个入口与导航页面，函数/类定义在入口页完整展示，内部签名别名自动解释但不作为可导入 API。
2026-10-02：std Ruff/format/mypy（78源文件）通过，完整 std 193 passed；rotation 16项包含NumPy/CasADi/JAX精确半转与Jacobian，GroundContact 10项包含非零参数默认值、路径布局与单位。API生成及覆盖目录11项通过，docs build/api-drift/links/docstring与两教学脚本通过，模型静态检查通过。根check-packages被并行core格式改动阻断，合并Python测试因core旧infer_dim导入收集失败；未改该范围。
- 2026-10-02：最终下游回归完成：just test-models 的 quad35、GTM65、F16 24、eVTOL6 全部通过，共130项；std完整193项、生成/覆盖11项及模型静态检查均通过。源码与调用迁移、正式参考和公开规则已按中文规范分别本地提交，未推送。std阶段完成；core候选与全面示例审阅继续由IM-31/IM-24接续。

## 已确认方案

用户选择显式 __all__ 与 Python 下划线惯例；空 __all__ 表示无公开对象。支持的子模块独立声明公开面，不以包根闭包裁掉现行子模块接口。PythonModuleGenerator、PythonBackend、GroundPlaneParameters 直接私有化，不保留兼容别名；接受后者 type_id 改名和缓存重新编译，保持路径、布局与数值。保留公共协议、回调、类型别名及结果结构。生成器漂移检查采用临时目录与逐字节比较，复用 [[IM-34]]。
2026-10-02 用户确认 std 只声明公开入口：独立模块声明 __all__，功能包只在 __init__.py 声明，内部叶文件不独立出 API 页，四个根命名空间只作导航。loop 保留七类及三个便利函数，record 保留三主类及 RecordSample；其余签名别名和默认常量内部化。直接迁移，无兼容层。
