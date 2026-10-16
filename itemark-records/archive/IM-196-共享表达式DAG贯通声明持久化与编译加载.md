---
id: IM-196
kind: work
group: core
title: 共享表达式DAG贯通声明持久化与编译加载
status: done
completion_note: 共享表达式DAG贯通声明、紧凑持久化、缓存规范化、inspection和加载；分析查询消重，预计展开预算保持独立，补齐用户/开发/API文档、示例和回归。未修改fr_flexop，不使用subagent，不引入进程治理。
completion_evidence: build/oom-research/dag-accepted-tests.log（独立wheel环境1283通过、51能力/环境跳过、2子测试）；dag-isolated-rust.log（226通过）；dag-final-style.log；dag-isolated-docs-check.log；dag-isolated-api-drift.log；dag-isolated-examples.log（52通过、3显式工程环境跳过）；dag-gtm-tests.log、dag-f16-tests.log、dag-quad-tests.log、dag-evtol-tests.log（共34通过）；dag-measurements.jsonl；packages/fly_ruler/tests/core/test_expression_dag.py
---

## 目标

将声明表达式改为共享DAG，贯通Rust/Python边界、持久化、内容键、加载和inspection；不修改fr_flexop，不使用subagent，不新增进程治理。

## 验收

重复使用表达式不指数复制；序列化与编译规模随唯一节点近线性增长；保持后端数值、错误与缓存确定性，覆盖保存/加载/inspection和默认预算回归，同步文档。

## 当前下一步

按用户授权提交本事项与格式注释修正；不推送或移动标签，第三步后端循环边界未启动。

## 进展

共享表达式体、局部拓扑文档、共享恢复、查询内消重已贯通；存储统计与预计展开预算分开。计划缓存schema8/envelope10归本事项；sample_at事项独立占用9/11，未纳入本次暂存候选。
按用户反馈整理中文公开注释、Rust导入与函数布局、测试位置和拓扑不变量说明；独立候选通过Clippy、226项Rust测试、Ruff、mypy、docs check及core API漂移。四模型系统回归分别13/14/5/2通过；示例52通过、3项显式工程环境跳过。完整包级回归正在独立wheel环境执行，避免并行sample_at源码/模板的不完整状态影响本事项。
独立进程NumPy递推探针每个规模3次，原始系列见build/oom-research/dag-measurements.jsonl（运行时有其他检查负载，不作后端或完整飞机速度比较）。8/12/16/24次递推JSON为8420/11828/15250/22130字节，实际节点58/86/114/170；24次构建/冷compile/命中/load中位0.465/50.822/7.533/2.132毫秒。保留原预计展开预算，测试大规模时显式提高预算，不修改迭代或模型数学。
最终完整包级回归在独立安装wheel及完整候选源码环境通过：1283通过、51按能力/环境跳过、2子测试通过（372.82秒）。早期共享工作区回归被并行sample_at模板变化影响，早期不完整候选导出缺工作区文档/版本文件的失败均不作为产品结论；最终环境补齐原始文件、独立Python入口后上述路径全部通过。

## 历史进展
