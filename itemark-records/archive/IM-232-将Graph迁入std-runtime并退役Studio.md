---
id: IM-232
kind: work
group: graph
title: 将Graph迁入std runtime并退役Studio
status: done
completion_note: Graph迁移及五项复审的本地缺陷已修复并验证，文档/CI配置/示例/IM/just入口均同步。远程候选验收独立由阻塞事项IM-237跟踪，不宣称远程流水线已通过。
completion_evidence: tests/std/runtime/graph/test_graph.py、tests/release/test_graph_entrypoints.py、tests/release/test_versions.py、tests/examples/test_examples.py及.github/scripts/test_release_assets.py（均在实际所属目录）；61+18+38+9项对应回归通过，新增6项回归、CI本地12项通过；results/graph-audit-acceptance-6WY9CA/evidence.json；文档check/API漂移与相关静态检查通过。
---

## 目标

将Graph迁为fly_ruler_std.runtime.graph的Python只读拓扑工具；提供模型与磁盘产物输入、serve/start和fr-graph CLI，网页随wheel/sdist分发。删除Graph旧Deno实现和独立发行链，同步CI/CD、示例及文档；退役Studio并保留历史。Plot迁移由独立事项负责。

## 验收

Python模型（含cache off）和当前磁盘产物均可查看，不加载数值资产或执行后端；前端交互不变；后台就绪、关闭、端口与CLI正常；wheel和sdist含网页并可独立安装；旧Graph/Studio设施清理；相关回归、项目静态检查与文档门禁通过。

## 当前下一步

本机验收通过；Graph迁移、Studio退役及本记录已按用户授权纳入同一本地提交。远程CI/CD验收由IM-237跟踪，未推送或发布。Plot专项资料和ROS2修改留给原事项。

## 进展

已核对：当前 Graph 为 Deno/Hono 服务，前端 Vue，接口为 /api/health 与 /api/system，读取编译产物拓扑快照；发行二进制不要求用户另装 Deno。CompiledModel 已有内存 inspection.system_ir，cache off 可无 artifact。Studio 对应 feat/studio-ide-workbench，在独立 worktree，工作区无修改，但有 main 未包含的提交且有远端分支，尚未删除。环境只有 itemark 命令，无 im 可执行文件，使用 itemark CLI 管理本事项。
用户确认第一轮：CompiledModel与磁盘编译产物作为输入；默认阻塞并提供显式后台句柄；只读模型快照与现有前端交互保持不变。Graph作为std新功能，CLI按uv脚本使用方式设计，静态资源随wheel打包并保留fr-graph；清理Graph的Deno与just依赖，更新CI/CD、配套文档。Studio本地/远端分支、worktree及main中的studio目录均要求彻底删除，记录保留历史并标记退役。
进一步核对：main也跟踪packages/fly_ruler/studio，目录含依赖/构建文件约2.5G；Studio worktree干净，子模块未初始化；远端确有feat/studio-ide-workbench。尚未开始删除。模型实际公开快照入口为model.inspect.system_ir（前次记录inspection为内部概念，不作为公开属性名）。
用户确认CLI采用A：wheel通过project.scripts声明fr-graph，配合uv run/uvx使用，不引入PEP 723独立启动脚本。用户明确下一阶段继续讨论技术选型与接口功能设计，当前不实施迁移或Studio删除。
用户确认Q7–Q9：默认安装Starlette+Uvicorn，CLI复用Typer；serve默认18001，start默认port=0且固定端口冲突不自动切换；只读取与校验拓扑所需文件，不加载执行后端或数值资产。继续细化模块、HTTP字段兼容与构建链，仍处设计阶段。
设计核对：现有前端SystemData类型由server/schema.ts再导出，删除Deno server前须迁入前端类型目录；healthCheck只定义未被界面调用，可为内存源将artifact/system改为nullable而不修改可见交互。当前build-wheels工作流独立构建Graph/Plot二进制，迁移后Graph需接入Python wheel/sdist构建链，Plot独立发行保持。以上细化设计待本轮讨论确认。
用户同意Q10：不提交生成的前端资源，wheel与sdist均自带网页；随后要求解释所谓兼容处理，并希望清理更彻底。澄清：保持现有前端交互与保留fr-graph命令不意味着保留Deno适配层。修订建议为删除未使用的前端healthCheck封装，health仅返回status，不再为旧artifact/system字段设计nullable兼容；来源信息通过启动日志提供。该字段精简方案作为本轮建议，待用户确认。
用户确认删除旧兼容设施并进入实施。已开始新增Python Graph与core共用清单/拓扑读取，迁移前端类型与Vitest测试，清除Graph旧Deno后端及主仓Studio目录。未提交、发布或推送代码。
- 2026-11-01：已删除主仓packages/fly_ruler/studio目录、Studio独立worktree及本地分支feat/studio-ide-workbench，并成功删除origin同名远端分支；未推送main或发布产物。
- 2026-11-01：Studio分支专有记录与编号冲突记录已原文保存在归档记录IM-235；原ID只存在于历史快照内，不覆盖main索引。
实现已通过38项Node/Vitest前端回归、9项Playwright浏览器回归（含Python服务实际托管网页）、16项Graph服务/输入回归；core产物、包结构、版本与Plot安装器共88项相关回归通过。本机构建sdist并由其重建wheel成功；干净Python3.12环境安装wheel后Graph网页、JavaScript、模型快照与fr-graph命令通过，证据results/graph-wheel-acceptance/evidence.json。项目check-packages/check-models/check-toolkit通过。正在完成文档和全部教学示例门禁。
开发依赖同步曾裁剪共享环境，已恢复原有JAX/CUDA、PyTorch、FLEXOP和相关第三方固定版本；已删除源码的旧RL editable元数据未恢复。后续验证均使用--no-sync，不再裁剪共享环境。
最终验收：check-packages、check-models、check-toolkit及test-docs（含check-docs、API漂移、文档工具、图示和28个教学源执行）均通过。全部教学示例60 passed/3 skipped，跳过项是显式native/C++/PX4环境目标；新增Graph示例通过。Graph服务16项通过后新增SIGTERM参数回归，SIGINT/SIGTERM两项均通过，当前共17个Graph用例。CI本地11项回归与YAML解析通过。Windows/macOS与远程GitHub Actions未执行；未变更版本、提交、发布或推送main。
用户追问三层文档完整性；复查发现根README、快速入门、用户流程图/术语、std运行时章节与Graph用户指南HTTP表仍有旧二进制、旧health路径字段和Graph读取记录的表述，已重开事项补齐，原实现验收证据保持有效。
- 2026-11-01：已补齐三层文档跨页遗漏：根README和快速入门安装路径、Graph用户页内存模型入口及health/static协议、std架构/运行时/Record职责、用户流程图与术语、core拓扑读取说明和API入口。API参考本身保持源码生成且漂移检查通过。文档构建/格式/链接/正文/API/docstring通过；图示检查发现Mermaid节点名graph为保留词，已改为topology并复验。
五项复审发现：干净源码树的Python/教学/浏览器测试未声明网页构建依赖；version.py的非dry-run输出和no-docs集合仍残留Studio；示例需补磁盘路径。已修正just依赖，普通CI增加Graph网页构建/包资源准备，正在补回归与双来源教学。远程最新check工作流38926371963和build-wheels工作流38747371493均为旧提交失败，不代表本轮未提交候选。
- 2026-11-01：审查实证：远程check 38926371963和release 38747371493的job均0 steps，GitHub annotations明确付款失败或spending limit不足，账号侧阻止runner启动。本轮候选尚未提交/推送，不能宣称远程CI通过；责任人与恢复条件已独立录入阻塞事项。
- 2026-11-01：追加生命周期审查：隔离子进程复现graph.serve收到Ctrl+C后返回时监听仍未释放；原因是可中断的Thread.join影响线程完成状态判断。已将阻塞等待改为sleep，close统一join；新增复用端口/线程已退出回归，修复前红、修复后验证中。
- 2026-11-01：远程状态限定：上述计费错误解释的是10月16日/15日的最近历史失败，不是本轮候选结果，也不能据此断言11月1日账号仍受限；IM-237要求先核对账号，再经授权推送候选后验收。
五项复审收尾：清除version.py中Studio操作提示和过时skip来源、修正just旧说明；新增build-graph，完整Python/教学测试及浏览器测试显式先准备网页，构建显式--package fly-ruler。示例新增--save/--artifact并有真实进程回归。普通CI的Graph分支增加网页构建与Python资源准备。Ctrl+C端口未释放缺陷已红/绿回归修复。
本轮实际验证：61项教学回归通过、3项显式native/C++/PX4环境目标跳过；18项Graph回归、38项前端回归、9项浏览器回归通过。新增just入口/隔离版本更新/双来源示例6项回归通过；CI本地12项回归、YAML解析、版本/std/release静态检查、文档check与API漂移通过。最终sdist重建wheel和干净Python3.12安装Graph网页/CLI通过，证据results/graph-audit-acceptance-6WY9CA/evidence.json。全量Itemark检查通过，4条告警来自已废弃的IM-104至IM-107依赖链，保留历史不改写。
- 2026-11-01：用户确认本机验收状态后授权本地提交；本提交仅包含Graph迁移、Studio退役及相关文档/测试/构建和IM记录，排除Plot专项设计、导航/术语新增与ROS2修改，不推送。远程验收仍归IM-237。
已完成用户授权的本地提交，Graph/Studio实现、配套文档/测试/构建配置和工作记录一并交付；Plot设计ADR、专属导航/术语/IM记录及ROS2改动未纳入。

## 历史进展
