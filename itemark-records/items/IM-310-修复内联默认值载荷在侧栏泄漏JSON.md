---
id: IM-310
kind: work
group: graph
title: 修复内联默认值载荷在侧栏泄漏JSON
status: done
completion_note: 共享UI现已识别inline_array并仅展示values；标量和短向量紧凑展示，超过12元素的数组显示前三个数值并可原生展开完整值。external_array保持摘要；存储格式与模型数值不改。Graph/Plot静态网页已重新构建并暂存到包资源，用户/开发文档同步。
completion_evidence: packages/fly_ruler/ui/src/utils/payload.ts、components/MetaCard.vue；Graph新增格式化回归tests/frontend/payload_test.ts旧版2项失败(/tmp/fr-graph-inline-red.log)，修复后Graph40项单测通过(/tmp/fr-graph-inline-test.log)。真实侧栏回归与全部10项浏览器回归通过(/tmp/fr-graph-inline-browser.log、/tmp/fr-graph-inline-browser-all.log)，覆盖50维state内联、短向量param、外置矩阵摘要、展开完整数值与无内部标记；实际截图/tmp/fr-graph-inline-sidebar.png已查看。Graph/Plot check通过(/tmp/fr-graph-inline-check.log、/tmp/fr-graph-inline-plot-check.log)，Plot17项回归通过(/tmp/fr-graph-inline-plot-test.log)，两者构建与prepare_web包资源通过(/tmp/fr-graph-inline-build.log、/tmp/fr-graph-inline-plot-build.log)。docs/guide/components/graph.md、docs/dev/components/graph.md说明展示契约，prose通过(/tmp/fr-graph-inline-docs.log)，git diff --check通过。
---

## 目标

修复Graph状态/参数卡片把inline_array默认值的内部存储对象显示成JSON的问题。共享UI层内联载荷显示实际数值，长数组默认短预览并支持展开，保留外置数组摘要及原模型数值和存储格式。

## 验收

格式化与真实侧栏回归可复现旧问题并在修复后通过；标量、向量、矩阵保留原数值形状，内部载荷键不出现在默认值区；大数组可展开查看完整值。Graph静态检查、行为及浏览器验收，检查Plot共享消费方，构建更新包内静态网页资源。

## 当前下一步

源码与包内网页修复完成，待后续0.3.1发行携带；已安装的PyPI0.3.0不会自动获得本次修复。不替换独立模型日常环境或停止用户已有服务。

## 进展

2026-11-16：确认core已有内联/外置两类引用，旧前端仅识别external_array，inline_array落到普通JSON展示。修复共享格式化与卡片，不改Python资产序列化。视觉检查后将短向量改为单行，长数组默认折叠，右侧栏不再被元数据占满。构建仅有既有chunk-size提示；未提交、推送或发布。
