---
id: IM-46
kind: work
group: core
title: 重构core声明运行类型与编译产物
status: done
completion_note: core声明、稳定运行类型、目标编译、独立批量模型及可搬迁产物工程已完成；正文及示例后续分别由IM-51和IM-24接续。
completion_evidence: 已核验IM-47/48/37/38完成记录及build/reports/core-refactor/delivery-wheel-evidence.json、delivery-glibc228-evidence.json：98,564,438字节wheel、295,480,501字节安装内容、23模板，CPython3.12/3.13/3.14的pip/uv六环境及glibc2.28验收成功；工程回归826通过/4跳过、Rust215通过、模型128与RL36通过见既有进展。本轮不将旧证据冒充新改动验收。
parent: IM-1
---

## 目标

实施用户已确认的core声明、运行类型与compiler/codegen/artifacts重构。统一目标编译、CasADi Function、独立批量模型及可搬迁运行包；保持版本0.1.0、数值与输出时序。文档正文、说明性注释和docstring由并行AI维护；本轮只做必要接口引用和自动参考同步。

## 验收

根与嵌套构造返回类型明确；配置关联和失败清理通过；core strict类型、三后端数值、native标量及B=1/4批量、独立运行包搬迁恢复、C++/PX4导出与目录保护、std/四模型/RL适用检查、Linux wheel隔离验收通过。保留并行改动、不推送、不记录源SHA。

## 当前下一步

工程事项已结账；IM-51同步正文与注释、IM-24交付审阅示例。后续变更独立验收，不重复实施core架构重构。

## 进展

2026-10-02：用户明确确认Q1～33及完整计划并授权实施；只读基线core mypy41文件通过，所选pytest29通过/4依赖已安装而跳过。
- 2026-10-02：按用户最新规则收敛目录：compiler/compiler.py与compiler/model_loading.py、artifacts/store.py与artifacts/io.py；integrator保留原名且不进入公开参考，普通Python文件无私有前缀。contextmanager返回标注改Generator。真实native标量/B=1/4、C++构建执行通过；运行包新增8项回归通过（NumPy/CasADi/JAX搬迁新进程、移除缓存、外置资源、默认值、native独立恢复、目录保护与完整性）。RL check/test通过36项。正在迁移四模型及全部core/std测试调用并收敛自动参考。
2026-10-02：最新core/std826通过/4跳过、Rust215通过；四模型128项及全部类型检查通过，RL36项通过；真实C++/native、Graph/Plot、三后端记录回读与搬迁恢复通过。目录按compiler/codegen/runtime/artifacts划分，integrator原名不公开；所有contextmanager为Generator。临时目录已清理约45GB，证据保存在build/reports/core-refactor。
- 2026-10-02：最终manylinux_2_28 wheel为98,564,438字节，安装内容295,480,501字节；CPython3.12/3.13/3.14分别pip与uv六个隔离环境全部通过，包含只读安装目录、可写用户缓存、23模板、三后端十步、Recorder→Loader、Graph/Plot真实查询、C++构建及native/B=1包搬迁恢复。工程分4个逻辑提交收敛；另有Itemark交接提交。最终验收临时环境删除，JSON证据保存在build/reports/core-refactor/delivery-wheel-evidence.json。
- 2026-10-02：最终目录版wheel在glibc2.28容器复验通过，证据为build/reports/core-refactor/delivery-glibc228-evidence.json；最终验收环境已清理，/tmp回到约4.1GB。std完整静态检查、core lint/strict类型、四模型根分组检查、RL、发行脚本检查均通过；core完整check仅受3个既有并行源文件格式偏差影响，docs check仅剩注释内容门禁，已交IM-51。

## 历史进展
