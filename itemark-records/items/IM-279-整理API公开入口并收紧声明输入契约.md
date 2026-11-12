---
id: IM-279
kind: work
group: core
title: 整理API公开入口并收紧声明输入契约
status: done
completion_note: 完成前两步：明确三个公开入口与六个私有实现文件，完善声明和数学操作说明；统一数值转换并严格检查维度，移除 Any、属性猜测与未知标量回落，保持原有作用域和数值语义。第三步未实施。
completion_evidence: tests/core/test_declaration_inference.py 43；test_api_compliance.py 74；test_declaration_definitions.py 20；test_state_default_declarations.py 12；test_regularized_math.py 8；test_compilation_resources.py 23；test_codegen_numpy.py 104；test_codegen_backends.py 35；test_reshape_order.py 3；tests/std/blocks/test_config_definitions.py 20；矩阵资源选定回归78；共420 passed。core/std静态检查通过；docs just check、just _drift、just _links通过。
---

## 目标

执行已同意的前两步：整理 API 公开入口、私有实现和说明；集中输入转换并拒绝非法维度与未知字面量。资源准备与 codegen 拆分留待第三步讨论。

## 验收

保留 api、api.types、api.build_limits 公开入口和既有 DSL；私有文件不独立导出；去掉 DeclValue=Any、属性猜测与未知标量回落；合法 NumPy/JAX/CasADi 数值输入和符号数组构造继续工作；异常作用域清理、数值、快照和下游类型检查通过；文档与生成 API 一致。

## 当前下一步

等待讨论第三步：资源声明准备与 codegen 消费的职责和事实源。当前没有改动 codegen 或 Rust。

## 进展

内部文件迁为 _definitions/_declarations/_values/_math/_resources/_matrices；公开类型增加 NumericValue、ExpressionValue、ArrayValue，输入边界统一用数组转换。
维度拒绝 bool/浮点/字符串；字面量拒绝未知对象、对象数组、复数和不规则序列；测试覆盖可变原数组快照、Bool、非连续数组和可选数组提供者。保留非有限普通常量的旧契约，没有改资源算法。
声明输入/维度 43、API 合规 74、定义生命周期 20、默认值 12、正则化数学 8、构建预算 23、NumPy codegen 104、跨后端 35、行主序 reshape 3、下游配置定义 20、矩阵资源 78（排除 native/cpp/compile_c 名称）通过，共 420 项。
core strict mypy/lint/格式与 std 类型检查通过；用户、开发者和生成 API 已更新，文档 check、API drift、链接门禁通过；没有执行第三步或全仓 pre-commit。

## 历史进展
