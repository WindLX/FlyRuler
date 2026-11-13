---
id: IM-246
kind: work
group: core
title: 重构core编译产物与工程导出编排
status: done
completion_note: 完成编译、产物、运行绑定、工程导出与目录结构的破坏式重构及全部实际消费者迁移，删除配置/源码文本与重复测试，保留数值和真实功能验收。用户批准的最后analysis接缝已落实，所有本轮要求与阶段依赖验收完成。
completion_evidence: IM-247至IM-256及IM-261全部done；原设计现归档archive/legacy-docs/core/16-model-artifact-export-design.md，核心新pipeline/operator fresh-process/C++与ROS2隔离wheel数值验收；root静态、文档/图示/API、四模型、std150行为、Rust231、release44及示例组结果已逐项记录。一次core1329通过/55失败/51环境skip后，55逐项闭环为45迁移+6生产修复通过及4纯文本删除；后续接缝18无skip通过，未重复无变化全套。
---

## 目标

按docs/dev/components/core/16-model-artifact-export-design.md重构fly_ruler_core的Python编译、产物、运行绑定与工程导出编排。破坏式迁移旧公共入口，不保留兼容加载器或转发；稳定区api/integrator/Rust不改内部实现，codegen只允许用户后续批准的analyze_plan显式已存算子声明接缝，不下沉无Python编译引擎。

## 验收

- 子事项全部完成，身份、闭合保存、纯读、运行恢复、编译设置、工程导出及下游迁移通过真实interface验收。
- api/integrator/Rust无内部改动，codegen仅含已获准的现有分析接缝；C++ flow/静态dt/模板初始化等codegen缺口保留为后续独立授权，不作为本轮隐藏前置。
- 适用项目级检查、类型、示例及文档通过；外部环境缺口附责任人和恢复条件，不用skip或推测替代。

## 当前下一步

本目标完成；可使用新compiler/artifacts/projects入口和候选wheel。正式发布及ROS节点手工学习按原事项继续，IM-262为另行授权的前存缺陷。

## 进展

- 2026-11-11：规划交付：正式设计242行，已加入core专题导航和术语表，IM-247至IM-256共10个实现子项已设置parent/depends_on，全部todo；IM-257至IM-260记录4个设计术语。明确不下沉无Python编译引擎，api/codegen/integrator/Rust冻结，C++flow/静态dt/模板初始化缺口后续单独授权；不新增NativeCode格式、统一C ABI或求值重命名。just check-docs完整通过；真实Chromium图示检查23页通过，新设计图10个标签无裁切；itemark check通过，只有IM-104至107原有4项废弃依赖警告；git diff --check通过。未修改业务实现、测试、稳定区或版本，未执行Git提交/推送。当前等待用户独立授权开始实现。
- 2026-11-11：用户授权完整实现并要求多agent监管，goal已建立。已明确删除配置文本测试而非只跑配置测试，新增IM-261测试治理。core_refactor统一核心生产，test_governance负责core测试与耗时，std_tools和model_sdk分别负责下游。稳定区冻结、无兼容、不发布/推送约束继续有效。
- 2026-11-11：用户确认允许GTM仅在临时独立环境安装本地候选core做迁移验收，不改日常环境、正式版本或锁文件。已交model_sdk执行。新增core_examples负责core教学源，documentation负责正式文档；各agent独占写区，核心public interface已由core_refactor交付，下游已消费。
- 2026-11-11：模型迁移清点超过100处compile调用、约70文件；为避免阻塞，ROS2整体转交ros2_migration，model_sdk继续四模型。核心owner已确认删除CompilerSpec及混合spec，内部builder直接依赖ModelSettings/CompileOptions/OperationContext；等待实际运行与架构验收。
- 2026-11-11：用户追加要求整理目录结构，已纳入本轮核心重构：按compiler/artifacts/projects/runtime职责归位，根保留精简公共入口与共享契约，清理旧混合编排层。core_refactor负责实际移动与接缝处理，冻结api/codegen/integrator/Rust不变。已有下游采用的program/settings公共路径优先保持；冻结区引用造成的保留项需给出具体依据。
- 2026-11-11：主agent已迁移航空模型skill脚手架及其说明，实际生成临时trainer项目：7项行为回归通过（1.93s），inspect与100步仿真/Parquet记录成功。严格类型发现TargetProgram不带目标泛型造成union污染，已交核心owner修复公共类型关联，避免下游批量cast。目录归位采用target_builder/runtime loading/artifacts分责；冻结区直接引用的根共享协议保留。
- 2026-11-11：接口补强：TargetProgram泛型保留明确target到RuntimeInstance的静态关联，路径恢复才返回union；已补typing-extensions直接依赖且uv lock --offline通过。文档生成发现冻结api/__init__.py旧root DSL导入说明，允许仅修已漂移docstring/文档示例，不改冻结区符号、签名、运行或数学实现；避免在生成器维护文本替换。
- 2026-11-11：根级just check-toolkit已通过：Graph/Plot格式、lint、vue-tsc与工具验收源码检查。主agent初审要求修复部署描述能力不能虚列C++ flow、补完整初始化向量、SourceProject清单纳入真实工程文件、custom provider恢复核对options；已返核心owner，避免仅新门面通过即收口。
- 2026-11-11：just check-models根级门禁通过：quad20/F1627/eVTOL7源文件的lint、格式与严格类型均通过。核心owner已落实初审：initial_values完整向量、逻辑能力与实际部署flow区分、输出本地工程文件inventory、provider options匹配、lowered native/Casadi无编译provider恢复；相关行为回归交测试owner，API文档缺口已补至0。
- 2026-11-11：集成门禁发现两处遗漏：check-packages在benchmark_cubic_pair/jax_pair旧root类型/运行策略入口停下，已返core_examples修；check-docs站点构建成功，链接只剩Signal与GTM VariableView旧root锚点，分别返documentation/model_sdk。其余已跑的格式/类型证据保留，随后从受影响门禁继续。开始统一core候选wheel构建供ROS2隔离安装复用。
- 2026-11-11：根check-packages修复遗漏后完整通过（core84源文件+24教学源，std127+21教学源，Rust fmt/clippy、发行源码检查）。文档最终build与275页链接通过，API漂移通过，23页Mermaid真实Chromium标签检查通过；其他文档静态/正文/工具证据复用。共享候选wheel已构建，ROS2隔离安装+CLI恢复/导出+真实CMake 1通过/5.87s，基础wheel和14项工程行为均通过。剩余集中在core完整组迁移失败清单及新增算子闭合回归。
- 2026-11-11：本轮主体与目录归位已交付，core一次完整组及55失败逐项定向修复全部闭环，未重跑全套。更新后候选wheel的ROS2隔离安装/CLI/CMake再次1 passed/4.67s；最终API重生成、站点build、275页链接和漂移通过，diff-check与Itemark通过（4原有废弃依赖警告）。IM-247/248/249/250/251/252/254/261已完成。剩余决策仅IM-253冻结codegen最小接缝：用户尚未答复，原owner不越界；IM-255交付证据已完，IM-256与parent待此边界收口。
- 2026-11-11：自动续轮审计：前一轮产生真实实现与验收进展；本轮复核IM-253验收、当前projects.export源码与冻结区diff。核心生成仍经plan分析并要求provider，codegen未擅自加入新参数（仅原有获准文案diff）。全部独立验收已结束，无在跑进程可等待；同一授权问题仍未收到用户选择，当前无法安全推进该接缝实现。继续保留goal active，不把等待授权当作已完成。
阻塞审计达到三轮阈值：唯一条件仍是IM-253的codegen边界选择，全部独立实现与验收已完成，无存活构建/测试进程可等待。goal标记blocked而非继续空转；用户选择到达后按原owner继续，不重复已有效全套。
- 2026-11-11：用户明确允许最小codegen接缝调整，原授权阻塞解除，已唤醒原生产与测试owner继续。例外仅现有分析器显式使用已存operator声明及对应编排，不改数学、模板、Rust；保留资源重lower真实provider要求。
- 2026-11-11：获准接缝与refresh修复已验收，IM-253完成。最终core85源文件+24教学源静态检查通过，API缺口0、docstrings0、275页链接与漂移通过，最新候选wheel已更新。完成审计另发现ROS2 CLI总read_program会丢失新直接图能力，已交原ROS2 owner用公开reader保留Casadi TargetProgram并补真实无provider CLI/CMake验收，作为IM-255最后消费者收口。
- 2026-11-11：核心接缝和ROS2 CLI有效候选安装均完成，最终消费者数值[2.25,4]通过。另发现未涉及本轮生成编排的用户op放入dynamics触发冻结block生成器KeyError，已交原核心owner只读提供最小复现与前存证据，不擅改冻结数学；确认后另记独立work。主agent继续最终文档产物与完成审计。
- 2026-11-11：最终完成审计通过：全部子阶段完成，最新源代码/生成API/文档构建/已安装候选CLI一致。额外用户op参与dynamics的KeyError已在HEAD完整旧Python树+同一Rust扩展复现，判定前存冻结数学缺陷，独立记录IM-262与最小复现，不改本轮范围。未运行的CUDA47及缺失后端代理4、PX4 SITL/ROS/Docker/硬件环境均按实际记录，不计入成功。

## 历史进展

## 设计与范围

正式设计：docs/dev/components/core/16-model-artifact-export-design.md。四module为compiler、artifacts、projects与Store；核心稳定区调用协议保持，公共Compiler/CompilerSpec入口在新调用全面迁移后删除。设计不授权真实设备、Git提交/推送或发布。

## 实施分解

- [[IM-247]] 身份正确性与 [[IM-248]] 对象契约无前置，可在获授权后开始。
- [[IM-249]] Store依赖IM-247/248。
- [[IM-250]] 产物依赖IM-248/249。
- [[IM-251]] 编译依赖IM-248/249/250；[[IM-252]] 运行拆分依赖IM-250/251。
- [[IM-253]] 工程依赖IM-250/251/252。
- [[IM-254]] std/Graph/Plot依赖IM-252；[[IM-255]] 模型/SDK依赖IM-252/253。
- [[IM-256]] 最终收口依赖IM-254/255。
