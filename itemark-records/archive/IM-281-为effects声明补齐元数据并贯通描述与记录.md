---
id: IM-281
kind: work
group: core
title: 为effects声明补齐元数据并贯通描述与记录
status: done
completion_note: 已统一为fr.effect并删除fr.effects；诊断元数据从Rust声明/计划贯通VariableInfo、闭包保存恢复和Recorder/Loader，标量与批量实际执行、非法声明及元数据缓存隔离通过；同步本包、std、示例、测试与用户/开发者/API文档。独立GTM迁移交给IM-289，不破坏其PyPI日常环境。
completion_evidence: packages/fly_ruler/python/fly_ruler_core/api/_declarations.py；rust/src/ffi/builder.rs、compiler/materialize.rs、compiler/layout.rs；model/description.py；fly_ruler_std/runtime/record/{recorder,loader}.py；tests/core/test_effect_metadata.py。新增元数据18项（12项错误路径、5目标执行/闭包/记录及1项注释缓存隔离）通过，API/Signal/NumPy184项、effects/闭包/记录80项、记录修复9项、历史C++及缓存2项、示例2项通过；Rust233项通过。check-packages、check-docs与API漂移通过，扩展已重建。
---

## 目标

统一使用单项fr.effect(name, value, *, unit="", description="", dim=None, dtype=None)，删除fr.effects而不保留兼容别名。诊断量携带单位、说明与表达式推断的形状/逻辑dtype，贯通IR、模型描述、保存恢复和记录回读；不成为状态、参数或连接端口。

## 验收

Block、System和嵌套System均能声明并读取完整公开路径、unit、description、shape和逻辑dtype，synthetic Block不泄漏为诊断身份。相同作用域多次单项声明支持不同名；重复名与非法dim/dtype/字段类型明确失败。保存恢复、缓存命中与Record/Loader回读保留元数据；标量及批量数值语义不变。迁移本包代码、std、示例和测试到fr.effect，不保留批量声明入口；只增加真实行为验收。

## 当前下一步

本功能完成，改动保留待审查与提交。模型闭包格式3，Rust计划写12/读11；旧外层模型闭包需更新声明重新prepare。GTM四处旧批量调用按其PyPI约束由IM-289在独立候选迁移中处理，ROS2仍不修改；未发布新版本。

## 进展

IM-288已先提交为ad5f1f7。Rust BlockIr/EffectLayout持有诊断注释与逻辑类型，FFI和VariableInfo提供dtype；模型闭包格式升3，Rust计划写12并可从11原表达式恢复诊断逻辑类型。Recorder保存spaces规范描述，Loader.info返回VariableInfo，新增记录可无模型按路径回读，既有数值接口仍返回二维展平数组。
元数据新JSON字段spaces经类型化边界解码，Loader.info(kind,path)返回保存的VariableInfo；无原模型也能解析显示名/完整路径并回读，get_*仍保持二维展平返回，不改变原记录接口。扩展测试夹具补齐真实ModelDescription，未在生产代码添加duck typing或fallback；删除effects求值测试中只检查生成常量文本的断言。
最终通过Rust233项、相关Python数值与记录行为验收、core/std类型和示例检查、Rust fmt/clippy、文档站构建/链接/API/docstring/漂移。未跑全量1420项core数值、GPU或真实Windows构建；首次检查的Clippy条件格式、测试路径/形状预期及API文档未转义路径均已修复，并完成受影响的复验。

## 历史进展

## 接口候选

已按用户确认实施fr.effect(name, value, *, unit="", description="", dim=None, dtype=None)，返回None。dim/dtype省略时推断，提供时只做一致性检查，不广播、不reshape、不转换。fr.effects删除，不保留兼容别名。

## 依赖与范围

先处理 [[IM-280]] 的effects ABI与目标身份正确性，防止将错误槽位贯通到更多元数据消费者。与 [[IM-76]] 临时诊断探针分开：本事项针对模型正式声明的持久诊断元数据。由上游core实施，记录回读的必要联动属于同一功能；本轮仅登记。
