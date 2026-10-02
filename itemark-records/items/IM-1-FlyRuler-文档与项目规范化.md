---
id: IM-1
kind: work
group: workspace
title: FlyRuler 文档与项目规范化
status: in_progress
completion_note: ''
completion_evidence: ''
---

## 目标

收敛既有修改、统一主仓与fly-ruler发行项目，重写正式文档，并用Itemark接续工作。当前批次先推进到首个文档样板审阅节点。

## 验收

现有工作安全保留且按逻辑验证和本地提交；十仓完整历史导入；默认四件套和统一文档入口可用；首个样板经三后端与真实回读验证，并由用户明确同意。获同意后再完成全组件文档及Linux本地wheel验收。

## 当前下一步

文档类事项本轮收口（IM-18/20/21/28/29/42 已关闭）。仍开放：IM-19（eVTOL 缺可运行最小示例，待用户决定补齐或调整验收）、IM-24（two_order.py/plot_demo.py 的正文引用迁移与旧池删除）、IM-15/IM-23/IM-39/IM-52/IM-54/IM-60/IM-62 按各自记录推进。IM-61 接续发行准备：三包版本脚本与 CI 已就位，PyPI pending publisher 与 GitHub pypi Environment 未配置，未获授权打标签或上传。

## 进展

用户已确认：统一发行名fly-ruler；保留两个Python导入名；四个独立子模块保留；旧说明集中归档；不额外记录源SHA或计算比对哈希；不创建分支、不推送。首个样板完成必须等待用户明确同意。
- 2026-10-02：完成当前工程/文档准确性收尾及分组本地提交。最终Linux wheel为98,571,670字节、安装295,502,517字节，3.12/3.13/3.14×pip/uv六环境和glibc2.28通过，96份Python源零字节差异；体积低于100,000,000字节限制。总事项继续进行中，首组与组件文档仍需用户审阅。
2026-10-02：按用户追加决定改为Python wheel只含core/std+Rust，Graph/Plot独立工具。同版本0.1.0最终manylinux_2_28 wheel为2,524,290字节，六环境及glibc2.28完整通过；旧98MB四件套结论仅为历史证据。完善root/包平铺justfile中文注释、标签校验后发布CI、用户空间installer、新专题示例及现行建模skill，并本地分组提交。用户删除.codex及其他并行修改原样保留；项目总事项继续进行中。
2026-10-02：用户要求废弃IM-14/22，合并IM-26/27/55为IM-61，归档历史事项。已归档21项已完成事项以及两项废弃条目；合并三份来源由CLI自动归档，ID/正文/证据与可达引用保留。未移动当前其他AI正在编辑的记录。
- 2026-10-02：按用户「把一些IM结束」收口六项，IM-18/20/21/28/29/42 已标 done（依据 cd docs && just check 与 just test EXIT=0、packages/fly_ruler just check 与 just test-examples EXIT=0、docs 内 568 处 just 引用 0 失效、三包版本一致）；IM-19 与 IM-24 保留开放并写入确切剩余项。

## 历史进展
