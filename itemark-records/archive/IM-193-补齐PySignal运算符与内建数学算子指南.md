---
id: IM-193
kind: work
group: docs
title: 补齐PySignal运算符与内建数学算子指南
status: done
completion_note: 新增完整 PySignal/math 指南，补齐公开运算符注释并修复 dunder 表格渲染；本事项完成，整站门禁的并行编译预算改动缺口单独列明。
completion_evidence: docs/guide/components/core/09-signal-math.md；docs/tests/test_reference_render.py；docs/api/core/index.md；22 项文档工具单测、10 项最终定向回归、生产构建、links/prose/ruff/docstring 风格通过；0.1.2 本地 wheel 示例数值与浏览器渲染核对通过。
---

## 目标

为 PySignal/公开别名 Signal 补齐运算符说明，提供覆盖 fr.math 全部公开算子的分类指南。

## 验收

API 运算符说明无空白，dunder 方法名保持字面值；指南覆盖全部公开数学方法并纳入导航；相关回归与文档门禁通过。

## 当前下一步

本地提交本事项与std配置改动；其他在途修改不纳入，不推送。

## 进展

新增分类指南覆盖 82 个 fr.math 公开方法及 22 个 Signal 运算符方法；说明形状、逐元素与矩阵运算、条件/索引、光滑公式及后端边界。生成器从 .pyi 读取注释，并以实体保护 dunder 下划线，重新生成 API。纠正表达式原章节的标量写法与 norm 形状说明。

## 历史进展

## 验证

just check-docs 的构建、格式、类型、链接与正文通过，API 门禁被并行新增的 compilation/telemetry/PyIrBuilder 注释缺口阻断；独立 check-docstrings 通过。API 漂移检查发现并行修改中的 core/compiler/index.md 与 core/index.md 继续变化，需编译预算工作稳定后由其维护者重新 just api 并跑 just check-docs。本机源码因 BuildBudgetError 原生扩展未同步而无法导入，未重建或修改对方环境；使用已有 0.1.2 wheel 隔离核验教程 force=[1,5,-5]、power=11。未运行整站图示/全部教学源或其他分组测试。
提交准备：从HEAD只叠加本次PySignal与std改动构造隔离候选，重新生成API，避免混入编译预算接口/导航和行号变化；候选23项文档工具回归通过。
隔离候选文档生产构建、链接、正文和API注释检查通过；API仅从候选源码重新生成并格式化。临时目录复用node_modules时pnpm的依赖自检不接受搬迁路径，改用既有锁定版本的prettier/vitepress可执行入口完成生成与构建，不安装或修改共享依赖。
