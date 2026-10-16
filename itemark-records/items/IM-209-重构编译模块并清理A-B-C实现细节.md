---
id: IM-209
kind: work
group: core
title: 重构编译模块并清理A/B/C实现细节
status: done
completion_note: 四项重构已实施并同步用户/开发/API文档、教学源和发行验收。根四组静态检查通过；全量包回归1446通过54跳过，唯一旧模板数量失败已修正并由发行26项复测覆盖；新增恢复/资产/构建命令检查通过，四模型201通过2跳过，文档24单测与25脚本、图示/API漂移通过。用户已授权提交本轮重构，不推送或发布，不包含fr_flexop。
completion_evidence: packages/fly_ruler/python/fly_ruler_core/codegen/casadi/blocks.py; packages/fly_ruler/python/fly_ruler_core/compiler/program_loading.py; packages/fly_ruler/python/fly_ruler_core/codegen/casadi/persistence.py; packages/fly_ruler/python/fly_ruler_core/codegen/casadi/units.py; docs/dev/components/core/09-backend-lowering.md; /tmp/fr-refactor-final-tests.log; /tmp/fr-refactor-release-recheck.log; /tmp/fr-refactor-root-checks2.log; /tmp/fr-refactor-model-tests.log; /tmp/fr-refactor-doc-tests.log; /tmp/fr-refactor-final-adapters.log; /tmp/fr-refactor-single-asset-load.log; /tmp/fr-refactor-torch-loaded-assets.log; /tmp/fr-refactor-loaded-core-check.log
---

## 目标

按用户2026-10-16授权，以ff7b9f7为实现起点，落地IM-208审查的四项重构：删除确定冗余、深化CasADi Block编译module、统一恢复与持久化、整理C发射内部计划。自行实施，不用subagent，不修改fr_flexop，不推送发布。

## 验收

- 删除未导出的无调用渲染簇、纯转发方法和内部失效参数；导入保持可选后端的惰性合同，移除依赖del的持久化完成顺序。
- CasADi Block module集中拥有表示/内联决策、最小依赖、阶段共享和初始化；计划使用显式类型，序列化时才转字典。
- 缓存直接命中、锁后命中和bundle加载共享恢复实现；加载已保存CasADi图不再exec/构造局部内核，保留原产物可读、provider校验、默认参数和共享身份。
- C发射先形成有类型符号/文件计划再发射，保留现有emit_c_units消费方式、C ABI、唯一表与独立工作区；构建策略不再伪装成符号事实。
- 更新相关测试、教学源和正式文档；运行窄回归、strict类型、适用根检查、core/std与四模型行为回归。

## 当前下一步

按用户授权提交本轮四项重构；随后继续从88f7b8a起的架构分析。Windows工具链、GPU与PX4真实构建不在本机此次验证内；Linux C/native与生成C++工程、内存ABI已实际执行。

## 进展

确认已有A/B/C提交为ff7b9f7；当前仅有既有未提交事项记录。StringSerializer.encode的标准编码可由现有FileDeserializer读取，已用原生CasADi探针确认，可在保留文件格式的同时去掉FileSerializer析构刷盘。
- 2026-10-16：四项实现已落地：删除死渲染簇/纯转发/失效dt；BlockCompilation拥有策略、阶段共享与唯一初始化；cache和bundle共用restore_program，CasADi直接还原保存图；C发射拆为类型化内存分析/归属计划/写出。已修复source-free CasADi bundle回归；C/混合图/稀疏窄回归44项通过。新增共享合成场景和CMake测试adapter，移除私有测试互导及GNU专属构建命令。正在完成文档和完整回归。
- 2026-10-16：共享恢复同时覆盖Torch标量/批量；四模型回归与包级完整回归正在执行。strict检查发现同一函数内泛型结果变量复用导致mypy推断为Torch类型，已分别命名修正，没有改变运行协议。正式文档同步BlockCompilation、共享图恢复与C类型计划，并明确既有性能系列采用cache_policy=off、不含持久化发布。
- 2026-10-16：根四组静态检查、四模型201项（另2跳过）、文档24单测/25教学脚本/图示与API漂移均通过。完整包回归发现发行模板数量仍固定26，新专用模板实际为27；同步wheel/sdist验收与fixture，补充新模板缺失拒绝测试，不涉及发布操作。共享恢复另确认新进程NumPy/CasADi/JAX资产只加载一次，Torch保存加载及梯度回归通过。
