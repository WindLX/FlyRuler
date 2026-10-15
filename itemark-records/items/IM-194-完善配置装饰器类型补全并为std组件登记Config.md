---
id: IM-194
kind: work
group: core
title: 完善配置装饰器类型补全并为std组件登记Config
status: done
completion_note: std 的17个配置声明已登记，默认配置静态提示与调用后类型契约已覆盖；用户确认实际IDE问题已恢复。未改变Configured子类继承关系。
completion_evidence: packages/fly_ruler/tests/std/blocks/test_config_definitions.py；packages/fly_ruler/tests/std/typing/block_configs.py；packages/fly_ruler/tests/core/typing/declarations.py；std blocks 44项、core declarations 20项、docs工具23项通过；mypy与Pyright通过；just _check-python-core、just _check-python-std、根just check-docs通过。
---

## 目标

为 std 所有接收 Pydantic 配置的 Block/System 显式登记 config 类型，核验配置定义与实例句柄的 IDE 类型契约。

## 验收

17 个配置声明均提供精确 Config 类型；保留调用参数、默认值、基类成员与句柄返回类型；mypy/Pyright、std 组件运行回归与文档检查通过。

## 当前下一步

按用户授权整理为本地提交；不发布、不推送。

## 进展

std 共 16 个 Block 与 GroundContact System 显式关联 config，全部声明回调补 -> None，保留原配置默认值与调用约定；默认 Field 改用显式 default=，修复 Pyright 将默认字段当必填的实测问题。为定义属性、Config 构造、调用后句柄及 system.build 添加静态与运行时回归。补齐标准块与扩展指南、修正源码旧式 name= 示例。API 生成器同步支持 Field(default=...) 并用 AST 保留嵌套默认值。Configured 定义的继承关系无需改动。

## 历史进展

## 类型诊断

用户报告的调用结果 Any 已在实际独立消费项目中定位并修复，项目细节与证据归 models/fr_flexop/itemark-records/ 的 IM-13；用户确认 IDE 正常。当前源码与独立 0.1.2 的合法配置调用均保留具体句柄，未为此添加转发方法或重构继承层次。

## 验证

配置关联回归在修复前16失败/1通过，修复后17通过；std blocks整体44通过，声明定义20通过。Pyright默认配置最小探针修复前报udim/ydim必填，修复后0错误；持久化core/std静态契约在Pyright和mypy通过。core/std项目Python检查、23项文档工具回归、最终根just check-docs（含API漂移）通过。未运行无关模型、SDK、Godot、Rust或全仓测试。
提交准备：隔离候选64项组件/装饰器回归、core/std静态契约mypy及文档工具23项回归通过；范围排除编译资源治理、FLEXOP及归档清理。
隔离候选的文档构建、链接、正文和API注释检查通过；临时目录直接复用已安装的固定版本工具，不修改共享环境。
