---
id: IM-208
kind: work
group: core
title: 审查A/B/C全部改动并提出模块深化方案
status: done
completion_note: 已完成固定基线之后全部88文件的架构与细节写法审查，交付18项可核查发现、4项深化候选及逐文件覆盖的HTML报告；当前只分析，不修改重构实现。
completion_evidence: /tmp/architecture-review-20261016-092515.html; ff7b9f7a73cb305081e6690aa12d4148f0836c37; packages/fly_ruler/python/fly_ruler_core/codegen/python/generator.py; packages/fly_ruler/python/fly_ruler_core/codegen/casadi/units.py
---

## 目标

以1e0c7dac7bea6071d6717cd93a3850628e654a51为固定基线，全面审查其后本会话A/B/C提交ff7b9f7的全部88个改动文件：架构、细节写法、无效函数/参数、导入和资源生命周期、测试与文档。自行完成，不用subagent，不改fr_flexop，不推送发布。当前阶段交付分析与HTML候选报告，不直接实施架构重构。

## 验收

- 所有改动文件在报告中有覆盖索引；明确区分本轮新增问题、触及处的遗留问题及应保留的有效实现。
- 结论引用源码行及真实调用关系，考虑模板/生成源码，不能用引用计数代替判断。
- 重点建议提供before/after视觉、deletion test、locality/leverage和测试迁移说明；报告写OS临时目录并打开。
- 对del、函数内import、shallow module、字符串字典和生命周期给出具体删除/合并/保留清单。
- 推荐实施顺序，等待用户选择，不新增通用插件平台或更换控制数学。

## 当前下一步

用户选择深化方向后进入约束与方案讨论。推荐先删除明确无用实现和失效参数，再收敛CasADi Block编译module，随后统一恢复生命周期，最后整理C发射内部计划。浏览器安全策略禁止file://自动观察，HTML实际显示由用户已打开的报告确认；本轮无重构代码、无推送发布。

## 进展

已确认本轮只有一个提交、88个改动文件；未提交此前发行事项IM-202/203。初查新增的del dt、del serializer、CasADi策略在通用generator/Compiler之间散落；触及文件中还保留原有无调用layout渲染簇、纯转发编译方法和忽略参数的局部lower helper。将以新旧来源分开展示，不把遗留代码说成本轮新增。
- 2026-10-16：固定基线全量审查已完成：1e0c7da..ff7b9f7共88文件，报告逐文件覆盖并给出18项源码发现、4个before/after候选，分清新增与遗留。确认死代码簇5函数和3纯转发方法属于遗留；del dt为本轮新增但参数原已无效；共享QR叶、形状重塑、AST字节改写和可选后端adapter有真实职责应保留。基准headline已与原始系列中位数复核，cache_policy=off的测量条件在报告单列。HTML已通过xdg-open打开；浏览器工具明确禁止读取file://，因此未自动核验实际渲染，不绕过该限制。静态HTML源码链接、锚点和候选数量检查通过。
