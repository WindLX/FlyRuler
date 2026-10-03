---
id: IM-1
kind: work
group: workspace
title: FlyRuler 文档与项目规范化
status: done
completion_note: 用户明确确认本轮文档与项目规范化完成；统一源码、公开接口、示例、命令与fly-ruler0.1.0正式发行已交付。后续需求独立工作事项追踪。
completion_evidence: IM-9、IM-24、IM-31、IM-42、IM-46、IM-60、IM-61、IM-62、IM-63；https://pypi.org/project/fly-ruler/0.1.0/；用户2026-10-03明确要求标done
---

## 目标

完成工作区文档与项目规范化的持续收敛：统一源码与工程入口、正式文档及公开API、示例和Itemark追踪，并建立可重复的发行流程。首组示例审阅已通过，fly-ruler 0.1.0已正式发布；后续工作按真实未完成事项推进。

## 验收

既有工作安全保留并按逻辑验证提交，十仓完整历史导入；core/std Python包与同版本独立Graph/Plot发行可用，统一正式文档及公开API入口清晰；首组样例已获用户审阅同意，十一项组件文档与示例通过适用门禁。fly-ruler 0.1.0五平台发行及公开安装已有IM-61证据；剩余模型文档审阅与明确未完成工作按各子事项接续，不重复等待已完成节点。

## 当前下一步

本事项已完成并归档。原下一步与能力边界保留在历史进展；新需求或环境敏感验证以独立事项接续，不重新打开已交付范围。

## 进展

用户已确认：统一发行名fly-ruler；保留两个Python导入名；四个独立子模块保留；旧说明集中归档；不额外记录源SHA或计算比对哈希；不创建分支、不推送。首个样板完成必须等待用户明确同意。
- 2026-10-02：完成当前工程/文档准确性收尾及分组本地提交。最终Linux wheel为98,571,670字节、安装295,502,517字节，3.12/3.13/3.14×pip/uv六环境和glibc2.28通过，96份Python源零字节差异；体积低于100,000,000字节限制。总事项继续进行中，首组与组件文档仍需用户审阅。
2026-10-02：按用户追加决定改为Python wheel只含core/std+Rust，Graph/Plot独立工具。同版本0.1.0最终manylinux_2_28 wheel为2,524,290字节，六环境及glibc2.28完整通过；旧98MB四件套结论仅为历史证据。完善root/包平铺justfile中文注释、标签校验后发布CI、用户空间installer、新专题示例及现行建模skill，并本地分组提交。用户删除.codex及其他并行修改原样保留；项目总事项继续进行中。
2026-10-02：用户要求废弃IM-14/22，合并IM-26/27/55为IM-61，归档历史事项。已归档21项已完成事项以及两项废弃条目；合并三份来源由CLI自动归档，ID/正文/证据与可达引用保留。未移动当前其他AI正在编辑的记录。
- 2026-10-02：按用户「把一些IM结束」收口六项，IM-18/20/21/28/29/42 已标 done（依据 cd docs && just check 与 just test EXIT=0、packages/fly_ruler just check 与 just test-examples EXIT=0、docs 内 568 处 just 引用 0 失效、三包版本一致）；IM-19 与 IM-24 保留开放并写入确切剩余项。
2026-10-03：用户确认fly-ruler成功发布；复核IM-61发行闭环和公开PyPI版本页，GitHub v0.1.0现有18个资产（5 wheel、sdist、10工具包、2安装脚本）。五平台构建与隔离验收来自Release run https://github.com/WindLX/FlyRuler/actions/runs/37083955963，公开版本https://pypi.org/project/fly-ruler/0.1.0/，Release https://github.com/WindLX/FlyRuler/releases/tag/v0.1.0。工程发行完成不自动关闭eVTOL功能与模型文档审阅条件。
- 2026-10-03：新增项目技能.agents/skills/flyruler-release（个人技能目录链接同一原稿），描述三包所属Git仓、pre-commit、统一set-version、审核提交、分支CI、版本tag发布、远程作业排障和公开安装核对。仅实现技能，不执行新版本更新或外部发布；quick_validate通过。JAX精度专项记录为IM-63，用户确认默认f32、需要时开启f64。
2026-10-03：用户明确要求本事项标记为done；依据已交付成果和既有验证关闭，保留历史正文及真实能力边界。

## 历史进展

归档时保留原下一步：本事项按用户2026-10-03明确要求关闭，无需继续等待原审阅节点。新的能力迁移和后续实现独立追踪；eVTOL闭环仍归IM-15。
